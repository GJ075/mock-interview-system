import json
import math
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import (
    AuditLog,
    Evaluation,
    InterviewSession,
    InterviewTurn,
    Position,
    Question,
    SkillNode,
    User,
    UserRole,
)
from app.schemas.common import SessionListOut, SessionSummary
from app.schemas.interview import (
    ASRCorrectionOut,
    AudioDeleteOut,
    ASRCorrectionRequest,
    AnswerOut,
    AnswerRequest,
    CurrentTurnOut,
    DecisionOut,
    DegradedEventOut,
    NextOut,
    ReplayEvaluationOut,
    ReplayOut,
    ReplayTurnOut,
    SessionCreateRequest,
    SessionDetailOut,
    VoiceAnswerOut,
)
from app.services.asr import ASRError, asr_client
from app.services.audio_processing import AudioProcessingError, decoded_audio
from app.services.audio_storage import (
    AudioStorageError,
    delete_audio,
    load_decrypted_audio,
    save_encrypted_audio,
)
from app.services.followup import (
    CoverageResult,
    evaluate_coverage,
    fallback_followup_question,
)
from app.services.knowledge import rag_mode_info, search_knowledge
from app.services.llm import LLMError, llm_client
from app.services.llm_log import log_llm_call
from app.services.speech_features import build_speech_features, recompute_text_features

CATEGORY_ORDER = ("tech", "project", "scenario", "behavior")
DEFAULT_CATEGORY_RATIOS = {"tech": 0.4, "project": 0.3, "scenario": 0.2, "behavior": 0.1}
DIFFICULTY_TARGET = {"easy": 2, "medium": 3, "hard": 4}
DIFFICULTY_LABEL = {"easy": "简单", "medium": "适中", "hard": "困难"}
MAX_FOLLOWUPS_PER_QUESTION = 2
# 离线暂停阈值：距最近活动超过该秒数后，超出部分视为离线不计入面试时长
OFFLINE_PAUSE_THRESHOLD_SECONDS = 300
# 内容维度（与 scoring_engine.CONTENT_DIMENSIONS 保持一致，回放逐题总分按内容维均值）
CONTENT_DIMENSIONS = ("技术正确性", "知识深度", "逻辑严谨性", "岗位匹配度")
_ALLOWED_AUDIO_SUFFIXES = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".flac"}
_AUDIO_SUFFIX_MIME = {
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".flac": "audio/flac",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _session_elapsed(session: InterviewSession, now: datetime) -> int:
    """面试已用时长（秒）。

    - 未开始（created/无 started_at）不计时；已完成/已评估冻结在 finished_at，不再增长。
    - 扣除已确认的离线暂停 paused_seconds；进行中且距最近活动
      （last_active_at，存量数据回退 updated_at）超过阈值的部分实时视为离线扣除，
      用户回来提交/下一步时由 _touch_session 把这段固化进 paused_seconds，避免时长跳变。
    - 上限不超过 duration_limit（到限即超时，调用方以 >= 判定）。
    """
    if session.started_at is None or session.status == "created":
        return 0
    if session.status in {"completed", "evaluated"}:
        end = session.finished_at or session.updated_at or now
        raw = (end - session.started_at).total_seconds()
    else:
        raw = (now - session.started_at).total_seconds()
        last_active = session.last_active_at or session.updated_at
        if last_active is not None:
            idle = (now - last_active).total_seconds()
            if idle > OFFLINE_PAUSE_THRESHOLD_SECONDS:
                raw -= idle - OFFLINE_PAUSE_THRESHOLD_SECONDS
    raw -= float(session.paused_seconds or 0)
    return max(0, min(int(raw), int(session.duration_limit)))


def _touch_session(session: InterviewSession, now: datetime) -> None:
    """记录一次有效活动：把超阈值的离线段固化为 paused_seconds 并刷新活动时间。"""
    if session.status == "in_progress":
        last_active = session.last_active_at or session.updated_at
        if last_active is not None:
            idle = (now - last_active).total_seconds()
            if idle > OFFLINE_PAUSE_THRESHOLD_SECONDS:
                session.paused_seconds = int(session.paused_seconds or 0) + int(
                    idle - OFFLINE_PAUSE_THRESHOLD_SECONDS
                )
    session.last_active_at = now
    session.updated_at = now


def _category_ratio_info(plan: list[dict]) -> tuple[dict, dict, dict, str]:
    """组卷配比明示：实际题量/目标比例/偏差（百分点）/说明。"""
    counts = {category: 0 for category in CATEGORY_ORDER}
    for item in plan:
        category = str(item.get("category") or "") if isinstance(item, dict) else ""
        if category in counts:
            counts[category] += 1
    total = sum(counts.values())
    targets = dict(DEFAULT_CATEGORY_RATIOS)
    deviation = {
        category: round(
            ((counts[category] / total) if total else 0.0) * 100 - targets[category] * 100, 1
        )
        for category in CATEGORY_ORDER
    }
    labels = {"tech": "技术", "project": "项目", "scenario": "场景", "behavior": "行为"}
    actual_text = "/".join(str(counts[c]) for c in CATEGORY_ORDER)
    note = (
        f"实际组卷（技术/项目/场景/行为）={actual_text} 题，"
        "目标配比 40%/30%/20%/10%"
    )
    if total and any(abs(value) >= 10 for value in deviation.values()):
        worst = max(CATEGORY_ORDER, key=lambda c: abs(deviation[c]))
        note += (
            f"；{labels[worst]}类偏差 {deviation[worst]:+.1f} 个百分点，"
            "多因该类题库不足或题量较小时取整所致，已按实际配比明示"
        )
    else:
        note += "，实际配比与目标基本一致（小题量取整偏差除外）"
    return counts, targets, deviation, note + "。"


def _per_question_limit(session: InterviewSession) -> int:
    return max(1, math.ceil(session.duration_limit / max(1, session.question_count)))


def _add_degraded(session: InterviewSession, stage: str, reason: str, message: str) -> None:
    events = list(session.degraded_events or [])
    if any(event.get("stage") == stage and event.get("reason") == reason for event in events):
        return
    events.append({"stage": stage, "reason": reason, "message": message})
    session.degraded_events = events


async def _audit(db: AsyncSession, user_id: int, action: str, detail: dict) -> None:
    db.add(AuditLog(user_id=user_id, action=action, detail=detail))


def _allocate_category_counts(question_count: int, ratios: dict) -> dict[str, int]:
    raw_ratios = {category: max(0.0, float(ratios.get(category, 0) or 0)) for category in CATEGORY_ORDER}
    total_ratio = sum(raw_ratios.values())
    if total_ratio <= 0:
        raw_ratios = dict(DEFAULT_CATEGORY_RATIOS)
        total_ratio = sum(raw_ratios.values())
    normalized = {category: value / total_ratio for category, value in raw_ratios.items()}

    exact = {category: question_count * normalized[category] for category in CATEGORY_ORDER}
    counts = {category: int(math.floor(exact[category])) for category in CATEGORY_ORDER}
    remainders = sorted(
        CATEGORY_ORDER,
        key=lambda category: exact[category] - counts[category],
        reverse=True,
    )
    index = 0
    while sum(counts.values()) < question_count:
        counts[remainders[index % len(remainders)]] += 1
        index += 1
    return counts


def _weighted_sample(
    items: list[tuple[Question, float]], count: int, rng: random.Random
) -> list[Question]:
    pool = list(items)
    selected: list[Question] = []
    for _ in range(min(count, len(pool))):
        if not pool:
            break
        best_index = 0
        best_key = -1.0
        for index, (_, weight) in enumerate(pool):
            key = rng.random() ** (1.0 / max(float(weight), 1e-6))
            if key > best_key:
                best_key = key
                best_index = index
        selected.append(pool.pop(best_index)[0])
    return selected


async def _build_question_plan(
    db: AsyncSession,
    position: Position,
    question_count: int,
    difficulty: str,
) -> list[dict]:
    rows = (
        await db.execute(
            select(Question, SkillNode.weight)
            .join(SkillNode, Question.skill_node_id == SkillNode.id)
            .where(Question.position_id == position.id)
        )
    ).all()
    if not rows:
        raise AppError("INSUFFICIENT_QUESTIONS", "该岗位暂无可用题目，请先在管理端导入题库", 400)

    template = position.interview_template or {}
    ratios = template.get("category_ratios") or DEFAULT_CATEGORY_RATIOS
    category_counts = _allocate_category_counts(question_count, ratios)
    target_difficulty = DIFFICULTY_TARGET.get(difficulty, 3)
    rng = random.Random()

    by_category: dict[str, list[tuple[Question, float]]] = {category: [] for category in CATEGORY_ORDER}
    for question, weight in rows:
        by_category.setdefault(question.category, []).append((question, float(weight)))

    selected: list[Question] = []
    selected_ids: set[int] = set()

    for category in CATEGORY_ORDER:
        need = category_counts.get(category, 0)
        if need <= 0:
            continue
        preferred = [
            (question, weight)
            for question, weight in by_category.get(category, [])
            if question.id not in selected_ids
            and abs(question.difficulty - target_difficulty) <= 1
        ]
        chosen = _weighted_sample(preferred, need, rng)
        for question in chosen:
            selected.append(question)
            selected_ids.add(question.id)
        if len(chosen) < need:
            fallback_pool = [
                (question, weight)
                for question, weight in by_category.get(category, [])
                if question.id not in selected_ids
            ]
            extra = _weighted_sample(fallback_pool, need - len(chosen), rng)
            for question in extra:
                selected.append(question)
                selected_ids.add(question.id)

    remaining = question_count - len(selected)
    if remaining > 0:
        preferred_any = [
            (question, weight)
            for question, weight in rows
            if question.id not in selected_ids
            and abs(question.difficulty - target_difficulty) <= 1
        ]
        for question in _weighted_sample(preferred_any, remaining, rng):
            selected.append(question)
            selected_ids.add(question.id)

    remaining = question_count - len(selected)
    if remaining > 0:
        fallback_any = [
            (question, weight) for question, weight in rows if question.id not in selected_ids
        ]
        for question in _weighted_sample(fallback_any, remaining, rng):
            selected.append(question)
            selected_ids.add(question.id)

    if len(selected) < question_count:
        raise AppError(
            "INSUFFICIENT_QUESTIONS",
            f"题目数量不足：需要 {question_count} 题，当前仅能抽取 {len(selected)} 题",
            400,
        )

    rng.shuffle(selected)
    return [
        {
            "question_id": question.id,
            "skill_node_id": question.skill_node_id,
            "category": question.category,
            "difficulty": question.difficulty,
            "stem": question.stem,
            "reference_points": list(question.reference_points or []),
            "followup_hints": list(question.followup_hints or []),
        }
        for question in selected
    ]


async def _get_turns(db: AsyncSession, session_id: int) -> list[InterviewTurn]:
    return list(
        (
            await db.scalars(
                select(InterviewTurn)
                .where(InterviewTurn.session_id == session_id)
                .order_by(InterviewTurn.turn_index)
            )
        ).all()
    )


async def _load_session_for_user(
    db: AsyncSession, session_id: int, user: User
) -> InterviewSession:
    if user.role == UserRole.teacher.value:
        raise AppError("AUDIO_ACCESS_FORBIDDEN", "教师无权访问学生个人面试与音频记录", 403)
    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise AppError("SESSION_NOT_FOUND", "面试记录不存在", 404)
    if session.user_id != user.id:
        raise AppError("FORBIDDEN", "无权访问该面试记录", 403)
    return session


def _build_detail(
    session: InterviewSession,
    position: Position,
    turns: list[InterviewTurn],
    now: datetime,
) -> SessionDetailOut:
    plan = session.question_plan or []
    elapsed = _session_elapsed(session, now)
    remaining = max(0, session.duration_limit - elapsed)
    # elapsed 已封顶 duration_limit，到限即超时
    session_timed_out = elapsed >= session.duration_limit
    pending_turn: CurrentTurnOut | None = None

    if session.status in {"in_progress", "created"} and turns:
        last_turn = turns[-1]
        # 断点续面：answered（已答未 next）/transcribed（待确认转写）也要返回该 turn
        # 并带 status，前端据此恢复到“待下一步/待确认”界面，而不是空白或重复答题。
        if last_turn.status in {"asking", "transcribed", "answered"} and (
            last_turn.status == "asking" or last_turn.decision is None
        ):
            plan_item = plan[last_turn.question_index] if last_turn.question_index < len(plan) else {}
            per_question = _per_question_limit(session)
            # 已答轮次的单题用时冻结在 answered_at，离线恢复后不虚增
            elapsed_reference = last_turn.answered_at or now
            question_elapsed = max(
                0, int((elapsed_reference - last_turn.asked_at).total_seconds())
            )
            followup_number = sum(
                1
                for turn in turns
                if turn.question_index == last_turn.question_index
                and turn.is_followup
                and turn.turn_index <= last_turn.turn_index
            )
            pending_turn = CurrentTurnOut(
                id=last_turn.id,
                turn_index=last_turn.turn_index,
                question_index=last_turn.question_index,
                is_followup=last_turn.is_followup,
                followup_number=followup_number,
                question_text=last_turn.question_text,
                question_id=last_turn.question_id,
                category=str(plan_item.get("category", "tech")),
                difficulty=int(plan_item.get("difficulty", 3)),
                status=last_turn.status,
                asked_at=last_turn.asked_at,
                per_question_limit_sec=per_question,
                question_elapsed_seconds=question_elapsed,
                question_remaining_seconds=max(0, per_question - question_elapsed),
                is_over_question_limit=question_elapsed > per_question,
                answer_text=last_turn.answer_text,
                asr_raw_text=last_turn.asr_raw_text,
                asr_confidence=last_turn.asr_confidence,
                speech_features=last_turn.speech_features,
                has_audio=bool(last_turn.answer_audio_path),
            )

    degraded_events = [
        DegradedEventOut(**event)
        for event in (session.degraded_events or [])
        if isinstance(event, dict) and {"stage", "reason", "message"} <= set(event)
    ]
    category_counts, category_targets, ratio_deviation, ratio_note = _category_ratio_info(plan)
    return SessionDetailOut(
        id=session.id,
        user_id=session.user_id,
        position_id=position.id,
        position_code=position.code,
        position_name=position.name,
        mode=session.mode,
        difficulty=session.difficulty,
        question_count=session.question_count,
        duration_limit=session.duration_limit,
        interviewer_style=session.interviewer_style,
        status=session.status,
        started_at=session.started_at,
        finished_at=session.finished_at,
        is_retest_of=session.is_retest_of,
        current_question_index=session.current_question_index,
        total_questions=len(plan),
        opening_text=session.opening_text,
        elapsed_seconds=elapsed,
        remaining_seconds=remaining,
        session_timed_out=session_timed_out,
        completed_main_questions=sum(
            1
            for turn in turns
            if not turn.is_followup and turn.status in {"answered", "scored"}
        ),
        followup_count=sum(1 for turn in turns if turn.is_followup),
        degraded_events=degraded_events,
        current_turn=pending_turn,
        category_counts=category_counts,
        category_target_ratios=category_targets,
        ratio_deviation=ratio_deviation,
        ratio_deviation_note=ratio_note,
    )


async def get_session_detail(
    db: AsyncSession, session_id: int, user: User
) -> SessionDetailOut:
    session = await _load_session_for_user(db, session_id, user)
    position = await db.get(Position, session.position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    turns = await _get_turns(db, session.id)
    return _build_detail(session, position, turns, _utcnow())


def _opening_fallback(position: Position, session: InterviewSession) -> str:
    greetings = {
        "温和": "你好，欢迎参加本次模拟面试。放轻松，就当是一次技术交流。",
        "严格": "你好，本次模拟面试会按真实面试标准进行，请直接、准确地回答问题。",
        "专业": "你好，欢迎参加本次模拟面试。我会从技术深度、项目经验和岗位匹配度等方面进行评估。",
    }
    greeting = greetings.get(session.interviewer_style, greetings["专业"])
    minutes = max(1, round(session.duration_limit / 60))
    return (
        f"{greeting} 本场共 {session.question_count} 道题，预计 {minutes} 分钟。"
        "请尽量用“结论—原因—例子”的结构清晰作答，我会根据你的回答进行追问。"
    )


async def _generate_opening(
    db: AsyncSession, user_id: int, session: InterviewSession, position: Position
) -> str:
    fallback = _opening_fallback(position, session)
    if not llm_client.is_configured:
        _add_degraded(
            session,
            "llm",
            "llm_not_configured",
            "未配置 DeepSeek API Key，已启用模板话术与规则追问降级。",
        )
        return fallback
    started = time.perf_counter()
    try:
        text = await llm_client.chat_text(
            f"你是一名{session.interviewer_style}风格的{position.name}面试官，请生成简洁自然的中文开场白。",
            (
                f"岗位：{position.name}\n题量：{session.question_count}\n"
                f"时长：{round(session.duration_limit / 60)}分钟\n风格：{session.interviewer_style}\n"
                "要求：不超过 100 字，说明会进行追问，不要透露题目答案。"
            ),
        )
        log_llm_call(
            db,
            user_id,
            purpose="opening",
            model_name=llm_client.model_name,
            success=True,
            latency_ms=round((time.perf_counter() - started) * 1000),
            session_id=session.id,
            prompt_version="opening-v1",
            temperature=settings.deepseek_temperature,
        )
        return text.strip()[:500]
    except LLMError as exc:
        log_llm_call(
            db,
            user_id,
            purpose="opening",
            model_name=llm_client.model_name,
            success=False,
            latency_ms=round((time.perf_counter() - started) * 1000),
            error=str(exc),
            session_id=session.id,
            prompt_version="opening-v1",
            temperature=settings.deepseek_temperature,
        )
        _add_degraded(
            session,
            "llm",
            "llm_request_failed",
            "模型调用失败，已启用模板话术与规则追问降级。",
        )
        return fallback


def _transition_fallback(session: InterviewSession) -> str:
    templates = {
        "温和": "好的，我们继续下一题，不用紧张。",
        "严格": "回答先到这里，我们进入下一题。",
        "专业": "好的，我们进入下一个问题。",
    }
    return templates.get(session.interviewer_style, templates["专业"])


async def _generate_transition(
    db: AsyncSession, user_id: int, session: InterviewSession, position: Position, next_item: dict
) -> str:
    fallback = _transition_fallback(session)
    if not llm_client.is_configured:
        _add_degraded(
            session,
            "llm",
            "llm_not_configured",
            "未配置 DeepSeek API Key，已启用模板话术与规则追问降级。",
        )
        return fallback
    started = time.perf_counter()
    try:
        text = await llm_client.chat_text(
            f"你是一名{session.interviewer_style}风格的{position.name}面试官，请生成一句自然的下一题过渡语。",
            (
                f"下一题类别：{next_item.get('category')}\n下一题题干：{next_item.get('stem')}\n"
                "要求：只输出一句不超过 40 字的中文过渡语，不要重复题目内容。"
            ),
        )
        log_llm_call(
            db,
            user_id,
            purpose="transition",
            model_name=llm_client.model_name,
            success=True,
            latency_ms=round((time.perf_counter() - started) * 1000),
            session_id=session.id,
            prompt_version="transition-v1",
            temperature=settings.deepseek_temperature,
        )
        return text.strip().strip('"')[:120] or fallback
    except LLMError as exc:
        log_llm_call(
            db,
            user_id,
            purpose="transition",
            model_name=llm_client.model_name,
            success=False,
            latency_ms=round((time.perf_counter() - started) * 1000),
            error=str(exc),
            session_id=session.id,
            prompt_version="transition-v1",
            temperature=settings.deepseek_temperature,
        )
        _add_degraded(
            session,
            "llm",
            "llm_request_failed",
            "模型调用失败，已启用模板话术与规则追问降级。",
        )
        return fallback


def _rule_reason(
    coverage: int, deep_keyword: bool, followup_allowed: bool, followup_count: int
) -> str:
    if not followup_allowed:
        return f"该题追问次数已达上限（{followup_count}/{MAX_FOLLOWUPS_PER_QUESTION}），不再追问。"
    reasons: list[str] = []
    if coverage < 60:
        reasons.append(f"要点覆盖率 {coverage}% 低于 60%")
    if deep_keyword:
        reasons.append("回答中出现可深挖关键词")
    if reasons:
        return "，".join(reasons) + "，决定继续追问。"
    return f"要点覆盖率 {coverage}%，覆盖较充分且未出现可深挖关键词，进入下一题或结束。"


def _coerce_string_list(value: object, fallback: list[str]) -> list[str]:
    if isinstance(value, list):
        cleaned = [str(item).strip() for item in value if str(item).strip()]
        if cleaned:
            return cleaned[:10]
    return fallback


def _coerce_bool(value: object, fallback: bool) -> bool:
    return value if isinstance(value, bool) else fallback


def _coerce_coverage(value: object, fallback: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return fallback
    return max(0, min(100, int(round(value))))


async def _llm_followup_decision(
    db: AsyncSession,
    user_id: int,
    session: InterviewSession,
    position: Position,
    plan_item: dict,
    turn: InterviewTurn,
    heuristic: CoverageResult,
    followup_count: int,
    followup_allowed: bool,
    retrieved_chunks: list[dict],
) -> dict:
    system_prompt = (
        f"你是一名{session.interviewer_style}风格的{position.name}面试官。"
        "请根据题目、参考要点、候选人回答和检索片段判断是否需要追问。"
        "should_followup 由你综合判断并真正生效：覆盖率与深挖关键词只是参考信号，不是机械阈值；"
        "回答已充分时即使出现关键词也应为 false，存在值得深挖的缺口/矛盾/含糊处时即使覆盖率较高也可为 true；"
        "单题最多追问2次（followup_allowed=false 时必须为 false）；"
        "追问必须聚焦一个具体缺口或回答中的细节，避免重复原题或一次提出多个问题；"
        "should_followup=false 时 followup_question 输出空字符串。"
        "只输出 JSON，不要输出额外文字，字段为："
        '{"coverage":0-100,"hit_points":["..."],"miss_points":["..."],'
        '"deep_keyword":true,"should_followup":true,"followup_question":"...","reason":"..."}'
    )
    user_payload = {
        "position": position.name,
        "question_stem": plan_item["stem"],
        "reference_points": plan_item["reference_points"],
        "followup_hints": plan_item["followup_hints"],
        "candidate_answer": turn.answer_text or "",
        "heuristic_coverage": heuristic.coverage,
        "heuristic_hit_points": heuristic.hit_points,
        "heuristic_miss_points": heuristic.miss_points,
        "heuristic_deep_keyword": heuristic.deep_keyword,
        "followup_count": followup_count,
        "max_followups": MAX_FOLLOWUPS_PER_QUESTION,
        "followup_allowed": followup_allowed,
        "retrieved_snippets": [
            {
                "chunk_id": chunk["chunk_id"],
                "title": chunk["doc_title"],
                "content": chunk["content"][:320],
            }
            for chunk in retrieved_chunks
        ],
    }
    started = time.perf_counter()
    try:
        data = await llm_client.chat_json(
            system_prompt, json.dumps(user_payload, ensure_ascii=False)
        )
        log_llm_call(
            db,
            user_id,
            purpose="followup_decision",
            model_name=llm_client.model_name,
            success=True,
            latency_ms=round((time.perf_counter() - started) * 1000),
            session_id=session.id,
            prompt_version="followup-v2",
            temperature=settings.deepseek_temperature,
            extra={"turn_id": turn.id, "question_index": turn.question_index},
        )
    except LLMError as exc:
        log_llm_call(
            db,
            user_id,
            purpose="followup_decision",
            model_name=llm_client.model_name,
            success=False,
            latency_ms=round((time.perf_counter() - started) * 1000),
            error=str(exc),
            session_id=session.id,
            prompt_version="followup-v2",
            temperature=settings.deepseek_temperature,
            extra={"turn_id": turn.id, "question_index": turn.question_index},
        )
        raise

    coverage = _coerce_coverage(data.get("coverage"), heuristic.coverage)
    hit_points = _coerce_string_list(data.get("hit_points"), heuristic.hit_points)
    miss_points = _coerce_string_list(data.get("miss_points"), heuristic.miss_points)
    deep_keyword = _coerce_bool(data.get("deep_keyword"), heuristic.deep_keyword)
    # LLM 的 should_followup 真正生效（决策优先）；规则只做两件事：
    # 1) 追问次数上限（followup_allowed）硬约束；2) LLM 未给出布尔决策时兜底。
    llm_should = data.get("should_followup")
    if isinstance(llm_should, bool):
        should_followup = followup_allowed and llm_should
        decision_source = "llm"
    else:
        should_followup = followup_allowed and (coverage < 60 or deep_keyword)
        decision_source = "llm_rule_fallback"
    followup_question = str(data.get("followup_question") or "").strip()[:500]
    if should_followup and not followup_question:
        followup_question = fallback_followup_question(
            plan_item,
            CoverageResult(coverage, hit_points, miss_points, deep_keyword),
            followup_count,
        )
    if not should_followup:
        followup_question = ""
    reason = str(data.get("reason") or "").strip()[:500]
    if not reason:
        reason = _rule_reason(coverage, deep_keyword, followup_allowed, followup_count)

    return {
        "coverage": coverage,
        "hit_points": hit_points,
        "miss_points": miss_points,
        "deep_keyword": deep_keyword,
        "should_followup": should_followup,
        "followup_question": followup_question,
        "reason": reason,
        "source": "llm",
        "decision_source": decision_source,
        "llm_should_followup": llm_should if isinstance(llm_should, bool) else None,
        "retrieved_chunk_ids": [int(chunk["chunk_id"]) for chunk in retrieved_chunks],
    }


async def _decide_followup(
    db: AsyncSession,
    user_id: int,
    session: InterviewSession,
    position: Position,
    plan_item: dict,
    turn: InterviewTurn,
    followup_count: int,
    followup_allowed: bool,
) -> dict:
    if not followup_allowed:
        return {
            "coverage": None,
            "hit_points": [],
            "miss_points": [],
            "deep_keyword": False,
            "should_followup": False,
            "followup_question": "",
            "reason": _rule_reason(0, False, False, followup_count),
            "source": "rule",
            "decision_source": "rule_cap",
            "retrieved_chunk_ids": [],
        }

    heuristic = evaluate_coverage(turn.answer_text or "", plan_item["reference_points"])
    retrieved_chunks: list[dict] = []
    mode_info = rag_mode_info()
    if not mode_info["rag_semantic"]:
        _add_degraded(
            session,
            "rag",
            "hash_embedding_degraded",
            "当前为降级哈希检索（非语义），已跳过 RAG 引用，仅使用参考要点。",
        )
    else:
        try:
            search_result = await search_knowledge(
                db,
                position_id=session.position_id,
                query=f"{plan_item['stem']}\n{turn.answer_text or ''}",
                top_k=3,
            )
            retrieved_chunks = search_result["results"]
        except AppError as exc:
            _add_degraded(
                session,
                "rag",
                exc.code.lower(),
                "知识库检索不可用，本次追问判定仅使用参考要点。",
            )
        except Exception:
            _add_degraded(
                session,
                "rag",
                "embedding_unavailable",
                "知识库检索不可用，本次追问判定仅使用参考要点。",
            )

    if llm_client.is_configured:
        try:
            return await _llm_followup_decision(
                db,
                user_id,
                session,
                position,
                plan_item,
                turn,
                heuristic,
                followup_count,
                followup_allowed,
                retrieved_chunks,
            )
        except LLMError:
            _add_degraded(
                session,
                "llm",
                "llm_request_failed",
                "模型调用失败，已启用模板话术与规则追问降级。",
            )
    else:
        _add_degraded(
            session,
            "llm",
            "llm_not_configured",
            "未配置 DeepSeek API Key，已启用模板话术与规则追问降级。",
        )

    should_followup = followup_allowed and (
        heuristic.coverage < 60 or heuristic.deep_keyword
    )
    return {
        "coverage": heuristic.coverage,
        "hit_points": heuristic.hit_points,
        "miss_points": heuristic.miss_points,
        "deep_keyword": heuristic.deep_keyword,
        "should_followup": should_followup,
        "followup_question": (
            fallback_followup_question(plan_item, heuristic, followup_count)
            if should_followup
            else ""
        ),
        "reason": _rule_reason(
            heuristic.coverage,
            heuristic.deep_keyword,
            followup_allowed,
            followup_count,
        ),
        "source": "fallback_rule",
        "decision_source": "fallback_rule",
        "retrieved_chunk_ids": [int(chunk["chunk_id"]) for chunk in retrieved_chunks],
    }


def _build_decision_record(
    action: str,
    question_index: int,
    followup_count: int,
    core: dict,
    reason_override: str | None = None,
) -> dict:
    return {
        "action": action,
        "reason": reason_override or core["reason"],
        "coverage": core.get("coverage"),
        "hit_points": core.get("hit_points") or [],
        "miss_points": core.get("miss_points") or [],
        "deep_keyword": bool(core.get("deep_keyword")),
        "retrieved_chunk_ids": core.get("retrieved_chunk_ids") or [],
        "source": core.get("source", "rule"),
        "decision_source": core.get("decision_source") or core.get("source", "rule"),
        "llm_should_followup": core.get("llm_should_followup"),
        "followup_count": followup_count,
        "question_index": question_index,
    }


def _decision_out(record: dict) -> DecisionOut:
    return DecisionOut(
        action=record["action"],
        reason=record["reason"],
        coverage=record.get("coverage"),
        hit_points=record.get("hit_points") or [],
        miss_points=record.get("miss_points") or [],
        deep_keyword=bool(record.get("deep_keyword")),
        retrieved_chunk_ids=record.get("retrieved_chunk_ids") or [],
        source=record.get("source", "rule"),
        decision_source=str(
            record.get("decision_source") or record.get("source", "rule")
        ),
        followup_count=int(record.get("followup_count", 0)),
        question_index=int(record.get("question_index", 0)),
    )


async def create_session(
    db: AsyncSession, user: User, payload: SessionCreateRequest
) -> SessionDetailOut:
    if user.role != UserRole.student.value:
        raise AppError("FORBIDDEN", "仅学生账号可以创建模拟面试", 403)

    position = await db.get(Position, payload.position_id)
    if position is None or not position.is_active:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在或已停用", 404)

    plan = await _build_question_plan(
        db, position, payload.question_count, payload.difficulty
    )
    template = position.interview_template or {}
    if payload.duration_limit is not None:
        duration_limit = payload.duration_limit
    else:
        default_minutes = template.get("default_duration_minutes", 25)
        try:
            duration_limit = int(default_minutes) * 60
        except (TypeError, ValueError):
            duration_limit = 25 * 60
        duration_limit = max(30, min(7200, duration_limit))

    now = _utcnow()
    session = InterviewSession(
        user_id=user.id,
        position_id=position.id,
        mode=payload.mode,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        duration_limit=duration_limit,
        interviewer_style=payload.interviewer_style,
        status="in_progress",
        started_at=now,
        last_active_at=now,
        paused_seconds=0,
        question_plan=plan,
        current_question_index=0,
        opening_text=None,
        degraded_events=[],
    )
    db.add(session)
    await db.flush()

    session.opening_text = await _generate_opening(db, user.id, session, position)
    first_turn = InterviewTurn(
        session_id=session.id,
        question_id=plan[0]["question_id"],
        question_index=0,
        turn_index=0,
        is_followup=False,
        question_text=plan[0]["stem"],
        status="asking",
        asked_at=now,
    )
    db.add(first_turn)
    await _audit(
        db,
        user.id,
        "session_create",
        {
            "session_id": session.id,
            "position_id": position.id,
            "position_code": position.code,
            "difficulty": payload.difficulty,
            "question_count": payload.question_count,
            "duration_limit": duration_limit,
            "interviewer_style": payload.interviewer_style,
            "mode": payload.mode,
            "question_ids": [item["question_id"] for item in plan],
            "degraded_events": list(session.degraded_events or []),
        },
    )
    await db.commit()
    return await get_session_detail(db, session.id, user)


async def submit_answer(
    db: AsyncSession, session_id: int, user: User, payload: AnswerRequest
) -> AnswerOut:
    session = await _load_session_for_user(db, session_id, user)
    if session.status != "in_progress":
        raise AppError("SESSION_NOT_IN_PROGRESS", "面试不在进行中", 409)

    turns = await _get_turns(db, session.id)
    if not turns or turns[-1].status != "asking":
        raise AppError("NO_PENDING_QUESTION", "当前没有等待回答的题目", 409)

    turn = turns[-1]
    now = _utcnow()
    _touch_session(session, now)  # 离线段先固化扣除，再判超时
    per_question = _per_question_limit(session)
    question_elapsed = max(0, int((now - turn.asked_at).total_seconds()))
    total_elapsed = _session_elapsed(session, now)
    session_timed_out = total_elapsed >= session.duration_limit
    is_timeout = question_elapsed > per_question or session_timed_out

    turn.answer_text = payload.answer_text
    turn.duration_sec = question_elapsed
    turn.is_timeout = is_timeout
    turn.answered_at = now
    turn.status = "answered"
    session.updated_at = now
    session.last_active_at = now
    await _audit(
        db,
        user.id,
        "answer_submit",
        {
            "session_id": session.id,
            "turn_id": turn.id,
            "question_index": turn.question_index,
            "is_followup": turn.is_followup,
            "answer_length": len(payload.answer_text),
            "duration_sec": question_elapsed,
            "is_timeout": is_timeout,
        },
    )
    await db.commit()
    return AnswerOut(
        turn_id=turn.id,
        status="answered",
        duration_sec=question_elapsed,
        is_timeout=is_timeout,
        per_question_limit_sec=per_question,
        session_timed_out=session_timed_out,
        message="回答已保存",
    )


async def process_next(db: AsyncSession, session_id: int, user: User) -> NextOut:
    session = await _load_session_for_user(db, session_id, user)
    if session.status != "in_progress":
        raise AppError("SESSION_NOT_IN_PROGRESS", "面试不在进行中", 409)

    turns = await _get_turns(db, session.id)
    if not turns:
        raise AppError("NO_PENDING_QUESTION", "没有可处理的问答记录", 409)
    last_turn = turns[-1]
    if last_turn.status == "asking":
        raise AppError("ANSWER_REQUIRED", "请先提交当前题目的回答", 409)
    if last_turn.status == "transcribed":
        raise AppError("ASR_CONFIRM_REQUIRED", "请先确认或修正语音转写文本", 409)
    if last_turn.decision is not None or last_turn.answer_text is None:
        raise AppError("NEXT_ALREADY_PROCESSED", "当前回答已处理，请刷新面试状态", 409)

    position = await db.get(Position, session.position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    plan = session.question_plan or []
    if last_turn.question_index >= len(plan):
        raise AppError("QUESTION_PLAN_INVALID", "面试题目计划数据异常", 500)

    plan_item = plan[last_turn.question_index]
    now = _utcnow()
    _touch_session(session, now)
    total_elapsed = _session_elapsed(session, now)
    followup_count = sum(
        1
        for turn in turns
        if turn.question_index == last_turn.question_index and turn.is_followup
    )

    async def finish_with(record: dict) -> NextOut:
        last_turn.decision = record
        session.status = "completed"
        session.finished_at = now
        session.updated_at = now
        await _audit(
            db,
            user.id,
            "followup_decision",
            {"session_id": session.id, "turn_id": last_turn.id, "degraded_events": list(session.degraded_events or []), **record},
        )
        await _audit(
            db,
            user.id,
            "session_finish",
            {
                "session_id": session.id,
                "reason": record["reason"],
                "status_record": "finish",
                "turn_count": len(turns),
            },
        )
        await db.commit()
        detail = await get_session_detail(db, session.id, user)
        return NextOut(decision=_decision_out(record), session=detail)

    if total_elapsed >= session.duration_limit:
        record = _build_decision_record(
            "finish",
            last_turn.question_index,
            followup_count,
            {
                "reason": "整场面试时长已到，自动结束面试。",
                "coverage": None,
                "hit_points": [],
                "miss_points": [],
                "deep_keyword": False,
                "retrieved_chunk_ids": [],
                "source": "rule",
            },
        )
        return await finish_with(record)

    followup_allowed = followup_count < MAX_FOLLOWUPS_PER_QUESTION
    core = await _decide_followup(
        db,
        user.id,
        session,
        position,
        plan_item,
        last_turn,
        followup_count,
        followup_allowed,
    )

    if core["should_followup"]:
        action = "followup"
        record = _build_decision_record(action, last_turn.question_index, followup_count, core)
        last_turn.decision = record
        new_turn = InterviewTurn(
            session_id=session.id,
            question_id=last_turn.question_id,
            question_index=last_turn.question_index,
            turn_index=len(turns),
            is_followup=True,
            question_text=core["followup_question"],
            status="asking",
            asked_at=now,
        )
        db.add(new_turn)
        session.updated_at = now
        await _audit(
            db,
            user.id,
            "followup_decision",
            {"session_id": session.id, "turn_id": last_turn.id, "degraded_events": list(session.degraded_events or []), **record},
        )
        await db.commit()
        detail = await get_session_detail(db, session.id, user)
        return NextOut(decision=_decision_out(record), session=detail)

    next_index = last_turn.question_index + 1
    if next_index >= len(plan):
        finish_reason = f"{core['reason']}题目已全部完成，结束面试。"
        record = _build_decision_record(
            "finish",
            last_turn.question_index,
            followup_count,
            core,
            reason_override=finish_reason,
        )
        return await finish_with(record)

    next_item = plan[next_index]
    transition = await _generate_transition(db, user.id, session, position, next_item)
    question_text = f"{transition}\n\n{next_item['stem']}" if transition else next_item["stem"]
    record = _build_decision_record("next", last_turn.question_index, followup_count, core)
    last_turn.decision = record
    new_turn = InterviewTurn(
        session_id=session.id,
        question_id=next_item["question_id"],
        question_index=next_index,
        turn_index=len(turns),
        is_followup=False,
        question_text=question_text,
        status="asking",
        asked_at=now,
    )
    db.add(new_turn)
    session.current_question_index = next_index
    session.updated_at = now
    await _audit(
        db,
        user.id,
        "followup_decision",
        {"session_id": session.id, "turn_id": last_turn.id, **record},
    )
    await db.commit()
    detail = await get_session_detail(db, session.id, user)
    return NextOut(decision=_decision_out(record), session=detail)


async def finish_session(db: AsyncSession, session_id: int, user: User) -> SessionDetailOut:
    session = await _load_session_for_user(db, session_id, user)
    if session.status in {"completed", "evaluated"}:
        return await get_session_detail(db, session.id, user)

    now = _utcnow()
    _touch_session(session, now)
    turns = await _get_turns(db, session.id)
    if turns and turns[-1].status == "answered" and turns[-1].decision is None:
        last_turn = turns[-1]
        last_turn.decision = _build_decision_record(
            "finish",
            last_turn.question_index,
            0,
            {
                "reason": "用户主动结束面试。",
                "coverage": None,
                "hit_points": [],
                "miss_points": [],
                "deep_keyword": False,
                "retrieved_chunk_ids": [],
                "source": "rule",
            },
        )
    session.status = "completed"
    session.finished_at = now
    session.updated_at = now
    await _audit(
        db,
        user.id,
        "session_finish",
        {
            "session_id": session.id,
            "reason": "user_finish",
            "turn_count": len(turns),
        },
    )
    await db.commit()
    return await get_session_detail(db, session.id, user)


async def get_replay(db: AsyncSession, session_id: int, user: User) -> ReplayOut:
    session = await _load_session_for_user(db, session_id, user)
    position = await db.get(Position, session.position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    turns = await _get_turns(db, session.id)
    now = _utcnow()
    elapsed = _session_elapsed(session, now)
    # 逐题得分：该 session 全部维度评估按 turn 分组
    evaluation_rows = list(
        (
            await db.scalars(
                select(Evaluation)
                .join(InterviewTurn, Evaluation.turn_id == InterviewTurn.id)
                .where(InterviewTurn.session_id == session.id)
                .order_by(Evaluation.id)
            )
        ).all()
    )
    evaluations_by_turn: dict[int, list[Evaluation]] = {}
    for item in evaluation_rows:
        evaluations_by_turn.setdefault(item.turn_id, []).append(item)

    def _turn_total(turn_id: int) -> float | None:
        content_scores = [
            item.score
            for item in evaluations_by_turn.get(turn_id, [])
            if item.dimension in CONTENT_DIMENSIONS
        ]
        if not content_scores:
            return None
        return round(sum(content_scores) / len(content_scores), 1)
    return ReplayOut(
        session_id=session.id,
        position_id=position.id,
        position_name=position.name,
        position_code=position.code,
        mode=session.mode,
        difficulty=session.difficulty,
        interviewer_style=session.interviewer_style,
        status=session.status,
        question_count=session.question_count,
        duration_limit=session.duration_limit,
        started_at=session.started_at,
        finished_at=session.finished_at,
        elapsed_seconds=elapsed,
        opening_text=session.opening_text,
        total_turns=len(turns),
        followup_count=sum(1 for turn in turns if turn.is_followup),
        turns=[
            ReplayTurnOut(
                id=turn.id,
                turn_index=turn.turn_index,
                question_index=turn.question_index,
                is_followup=turn.is_followup,
                question_text=turn.question_text,
                answer_text=turn.answer_text,
                duration_sec=turn.duration_sec,
                is_timeout=turn.is_timeout,
                status=turn.status,
                asked_at=turn.asked_at,
                answered_at=turn.answered_at,
                decision=turn.decision,
                has_audio=bool(turn.answer_audio_path),
                asr_raw_text=turn.asr_raw_text,
                asr_confidence=turn.asr_confidence,
                speech_features=turn.speech_features,
                evaluations=[
                    ReplayEvaluationOut(
                        dimension=item.dimension,
                        score=item.score,
                        evidence=item.evidence,
                    )
                    for item in evaluations_by_turn.get(turn.id, [])
                ],
                total_score=_turn_total(turn.id),
            )
            for turn in turns
        ],
        degraded_events=[
            DegradedEventOut(**event)
            for event in (session.degraded_events or [])
            if isinstance(event, dict) and {"stage", "reason", "message"} <= set(event)
        ],
    )


async def list_user_sessions(
    db: AsyncSession, user: User
) -> SessionListOut:
    rows = (
        await db.execute(
            select(InterviewSession, Position)
            .join(Position, InterviewSession.position_id == Position.id)
            .where(InterviewSession.user_id == user.id)
            .order_by(InterviewSession.id.desc())
        )
    ).all()
    if not rows:
        return SessionListOut(items=[], total=0)

    session_ids = [session.id for session, _ in rows]
    count_rows = (
        await db.execute(
            select(InterviewTurn.session_id, func.count(InterviewTurn.id))
            .where(InterviewTurn.session_id.in_(session_ids))
            .group_by(InterviewTurn.session_id)
        )
    ).all()
    turn_counts = {session_id: int(count) for session_id, count in count_rows}

    items = [
        SessionSummary(
            id=session.id,
            position_id=position.id,
            position_name=position.name,
            position_code=position.code,
            mode=session.mode,
            difficulty=session.difficulty,
            question_count=session.question_count,
            duration_limit=session.duration_limit,
            status=session.status,
            current_question_index=session.current_question_index,
            total_turns=turn_counts.get(session.id, 0),
            started_at=session.started_at,
            finished_at=session.finished_at,
            is_retest_of=session.is_retest_of,
        )
        for session, position in rows
    ]
    return SessionListOut(items=items, total=len(items))


def _normalize_audio_type(content_type: str, filename: str) -> str:
    base_mime = (content_type or "").split(";")[0].strip().lower()
    suffix = Path(filename or "").suffix.lower()
    if base_mime.startswith("audio/"):
        return base_mime
    if base_mime in {"application/ogg", "video/webm"}:
        return "audio/ogg" if base_mime == "application/ogg" else "audio/webm"
    if suffix in _ALLOWED_AUDIO_SUFFIXES:
        return _AUDIO_SUFFIX_MIME[suffix]
    raise AppError("UNSUPPORTED_AUDIO_TYPE", "不支持的音频格式，请使用 WebM/OGG/WAV/MP3/M4A", 400)


async def submit_voice_answer(
    db: AsyncSession,
    session_id: int,
    user: User,
    *,
    audio_bytes: bytes,
    filename: str,
    content_type: str,
    consent_audio: bool,
) -> VoiceAnswerOut:
    session = await _load_session_for_user(db, session_id, user)
    if session.mode != "voice":
        raise AppError("MODE_NOT_VOICE", "当前面试不是语音作答模式", 400)
    if session.status != "in_progress":
        raise AppError("SESSION_NOT_IN_PROGRESS", "面试不在进行中", 409)

    if not consent_audio:
        await _audit(
            db,
            user.id,
            "audio_consent_denied",
            {"session_id": session.id, "reason": "consent_required"},
        )
        await db.commit()
        raise AppError(
            "AUDIO_CONSENT_REQUIRED",
            "录音前必须明确授权，未授权不能上传或处理录音",
            403,
        )

    turns = await _get_turns(db, session.id)
    # asking 为首次录音；transcribed 为转写确认页“重新录音”，允许覆盖重传
    if not turns or turns[-1].status not in {"asking", "transcribed"}:
        raise AppError("NO_PENDING_QUESTION", "当前没有等待语音回答的题目", 409)
    turn = turns[-1]
    if turn.status == "transcribed" and turn.answer_audio_path:
        # 重录覆盖前先删旧录音文件，避免孤儿文件
        delete_audio(turn.answer_audio_path)
        turn.answer_audio_path = None
        turn.audio_mime_type = None

    if not audio_bytes:
        raise AppError("EMPTY_AUDIO", "录音内容为空", 400)
    if len(audio_bytes) > settings.audio_max_bytes:
        raise AppError("AUDIO_TOO_LARGE", "录音文件过大，请缩短单题录音时长", 413)
    normalized_mime = _normalize_audio_type(content_type, filename)
    now = _utcnow()

    try:
        with decoded_audio(audio_bytes, filename, normalized_mime) as (wav_path, stats):
            try:
                asr_result = await asr_client.transcribe(
                    audio_bytes, wav_path, filename, normalized_mime
                )
            except ASRError:
                _add_degraded(
                    session,
                    "asr",
                    "asr_unavailable",
                    "语音识别服务不可用，已自动切换为文字作答，请直接输入回答。",
                )
                # 已授权且录音已被处理，即使 ASR 降级也落库授权记录
                turn.consent_audio = True
                turn.consent_at = now
                turn.consent_version = "v1"
                _touch_session(session, now)
                await _audit(
                    db,
                    user.id,
                    "asr_degraded",
                    {
                        "session_id": session.id,
                        "turn_id": turn.id,
                        "reason": "asr_unavailable",
                        "asr_mode": asr_client.mode,
                        "fallback_mode": "text",
                    },
                )
                await db.commit()
                event = next(
                    (
                        item
                        for item in (session.degraded_events or [])
                        if item.get("stage") == "asr" and item.get("reason") == "asr_unavailable"
                    ),
                    None,
                )
                return VoiceAnswerOut(
                    turn_id=turn.id,
                    status="text_fallback",
                    asr_status="degraded",
                    consent_audio=True,
                    degraded=True,
                    fallback_mode="text",
                    message="语音识别服务不可用，已自动切换为文字作答，请直接输入回答。",
                    degraded_event=DegradedEventOut(**event) if event else None,
                )
            features = build_speech_features(
                stats,
                asr_result.text,
                asr_result.confidence,
                asr_result.provider,
                asr_result.model,
                segments=asr_result.segments,
            )
    except AudioProcessingError as exc:
        raise AppError("INVALID_AUDIO", str(exc), 400) from None

    # 加密密钥未配置/无效时明确降级标注：录音不落盘，但转写文本与特征保留，
    # 不因存储配置问题丢弃整轮回答；绝不回退到由 JWT 派生密钥。
    audio_filename: str | None
    audio_storage_degraded = False
    try:
        audio_filename = save_encrypted_audio(audio_bytes)
    except AudioStorageError as exc:
        audio_filename = None
        audio_storage_degraded = True
        _add_degraded(
            session,
            "audio_storage",
            "encryption_key_missing_or_invalid",
            f"录音未保存：{exc}；转写文本已保留，本轮无可回放录音。",
        )

    _touch_session(session, now)
    per_question = _per_question_limit(session)
    question_elapsed = max(0, int((now - turn.asked_at).total_seconds()))
    total_elapsed = _session_elapsed(session, now)

    turn.answer_audio_path = audio_filename
    turn.audio_mime_type = normalized_mime if audio_filename else None
    turn.consent_audio = True
    turn.consent_at = now
    turn.consent_version = "v1"
    turn.asr_segments = list(asr_result.segments or [])
    turn.asr_raw_text = asr_result.text
    turn.asr_confidence = asr_result.confidence
    turn.duration_sec = int(round(stats.duration_sec))
    turn.speech_features = features
    turn.answer_text = asr_result.text
    turn.status = "transcribed"
    turn.is_timeout = question_elapsed > per_question or total_elapsed >= session.duration_limit
    turn.answered_at = None
    turn.decision = None
    session.updated_at = now
    session.last_active_at = now

    await _audit(
        db,
        user.id,
        "audio_upload",
        {
            "session_id": session.id,
            "turn_id": turn.id,
            "consent_audio": True,
            "consent_at": now.isoformat(),
            "consent_version": "v1",
            "audio_stored": audio_filename is not None,
            "audio_storage_degraded": audio_storage_degraded,
            "asr_segment_count": len(turn.asr_segments or []),
            "audio_bytes": len(audio_bytes),
            "duration_sec": features["duration_sec"],
            "speech_rate_cpm": features["speech_rate_cpm"],
            "asr_provider": asr_result.provider,
            "asr_model": asr_result.model,
            "asr_confidence": asr_result.confidence,
            "is_timeout": turn.is_timeout,
            "speech_features": features,
        },
    )
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        delete_audio(audio_filename)
        raise AppError("AUDIO_SAVE_FAILED", "语音回答保存失败", 500) from None

    await db.refresh(turn)
    return VoiceAnswerOut(
        turn_id=turn.id,
        status="transcribed",
        asr_status="ok",
        asr_raw_text=turn.asr_raw_text,
        asr_confidence=turn.asr_confidence,
        answer_text=turn.answer_text,
        speech_features=turn.speech_features,
        duration_sec=float((turn.speech_features or {}).get("duration_sec", 0.0)),
        consent_audio=True,
        degraded=audio_storage_degraded,
        fallback_mode="transcript_only" if audio_storage_degraded else None,
        message=(
            "转写完成（录音因加密密钥未配置未保存，仅保留文本），请核对或修正后确认提交"
            if audio_storage_degraded
            else "转写完成，请核对或修正后确认提交"
        ),
        degraded_event=(
            DegradedEventOut(
                **next(
                    item
                    for item in (session.degraded_events or [])
                    if item.get("stage") == "audio_storage"
                )
            )
            if audio_storage_degraded
            else None
        ),
    )


async def correct_asr(
    db: AsyncSession,
    session_id: int,
    turn_id: int,
    user: User,
    payload: ASRCorrectionRequest,
) -> ASRCorrectionOut:
    session = await _load_session_for_user(db, session_id, user)
    if session.status != "in_progress":
        raise AppError("SESSION_NOT_IN_PROGRESS", "面试不在进行中", 409)

    turn = await db.get(InterviewTurn, turn_id)
    if turn is None or turn.session_id != session.id:
        raise AppError("TURN_NOT_FOUND", "问答记录不存在", 404)
    if turn.status != "transcribed":
        raise AppError("TURN_NOT_TRANSCRIBED", "当前问答不在待确认转写状态", 409)

    original_text = (turn.asr_raw_text or "").strip()
    corrected_text = payload.answer_text
    was_corrected = corrected_text != original_text
    features = recompute_text_features(
        turn.speech_features or {}, corrected_text, original_text
    )
    now = _utcnow()
    turn.answer_text = corrected_text
    turn.speech_features = features
    if payload.confirm:
        turn.status = "answered"
        turn.answered_at = now
    _touch_session(session, now)
    await _audit(
        db,
        user.id,
        "asr_correction",
        {
            "session_id": session.id,
            "turn_id": turn.id,
            "was_corrected": was_corrected,
            "confirmed": payload.confirm,
            "answer_length": len(corrected_text),
            "speech_rate_cpm": features.get("speech_rate_cpm"),
        },
    )
    await db.commit()
    await db.refresh(turn)
    return ASRCorrectionOut(
        turn_id=turn.id,
        status=turn.status,
        answer_text=turn.answer_text or corrected_text,
        asr_raw_text=turn.asr_raw_text,
        speech_features=turn.speech_features or features,
        was_corrected=was_corrected,
        confirmed=payload.confirm,
    )


async def get_turn_audio(
    db: AsyncSession, session_id: int, turn_id: int, user: User
) -> tuple[bytes, str]:
    session = await _load_session_for_user(db, session_id, user)
    turn = await db.get(InterviewTurn, turn_id)
    if turn is None or turn.session_id != session.id or not turn.answer_audio_path:
        raise AppError("AUDIO_NOT_FOUND", "该轮没有可播放的录音", 404)
    try:
        audio_bytes = load_decrypted_audio(turn.answer_audio_path)
    except AudioStorageError:
        raise AppError("AUDIO_UNAVAILABLE", "录音文件不可用", 404) from None
    return audio_bytes, turn.audio_mime_type or "audio/webm"


async def delete_turn_audio(
    db: AsyncSession, session_id: int, turn_id: int, user: User
) -> AudioDeleteOut:
    """删除单条录音：校验归属后删文件并清路径/类型，写审计日志。幂等。"""
    session = await _load_session_for_user(db, session_id, user)
    turn = await db.get(InterviewTurn, turn_id)
    if turn is None or turn.session_id != session.id:
        raise AppError("TURN_NOT_FOUND", "问答记录不存在", 404)
    filename = turn.answer_audio_path
    had_audio = bool(filename)
    if filename:
        delete_audio(filename)
        # delete_audio 吞掉 OSError；此处复核文件确已消失，否则不清 DB 以免假删
        remaining = Path(settings.audio_storage_dir) / Path(filename).name
        if remaining.is_file():
            raise AppError("AUDIO_DELETE_FAILED", "录音文件删除失败，请稍后重试", 500)
    turn.answer_audio_path = None
    turn.audio_mime_type = None
    await _audit(
        db,
        user.id,
        "audio_delete",
        {"session_id": session.id, "turn_id": turn.id, "had_audio": had_audio},
    )
    await db.commit()
    return AudioDeleteOut(deleted=True)
