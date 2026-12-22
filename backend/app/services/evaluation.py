from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import (
    AuditLog,
    CompetencyModel,
    Evaluation,
    InterviewSession,
    InterviewTurn,
    Position,
    Report,
    User,
    UserRole,
)
from app.schemas.evaluation import EvaluationOut, ReportOut, TurnEvaluationOut
from app.schemas.interview import DegradedEventOut
from app.services.knowledge import rag_mode_info, search_knowledge
from app.services.llm import llm_client
from app.services.llm_log import log_llm_call
from app.services.report_feedback import generate_report_feedback
from app.services.scoring_engine import (
    CONTENT_DIMENSIONS,
    CONTENT_PROMPT_VERSION,
    DEFAULT_WEIGHTS,
    EXPRESSION_DIMENSIONS,
    RULE_CONTENT_PROMPT_VERSION,
    DimensionScoreResult,
    grade_for_score,
    score_content_dimension,
    score_expression_dimension,
)

HIGH_PHRASES = {
    "技术正确性": "核心概念与关键结论总体准确，回答与题目要求匹配。",
    "知识深度": "能够展开原理、边界条件或工程取舍，而非停留在名词复述。",
    "逻辑严谨性": "回答有清晰结构，结论与论据之间衔接较好。",
    "岗位匹配度": "能够结合目标岗位场景与项目经验作答。",
    "语速": "语速处于 120–220 字/分钟参考区间，节奏平稳。",
    "清晰度": "ASR 置信度与低填充词比例反映出较好的表达清晰度。",
    "自信度": "停顿与静默控制处于较好水平，表达节奏较稳定（行为指标推断）。",
}
LOW_PHRASES = {
    "技术正确性": "部分回答未覆盖关键参考要点，存在概念或细节缺口。",
    "知识深度": "对底层原理、边界条件与工程取舍的展开不足。",
    "逻辑严谨性": "回答结构和因果链还可更清晰，部分内容偏散点罗列。",
    "岗位匹配度": "岗位场景与个人项目证据结合不足，建议补充具体职责与结果。",
    "语速": "语速偏离 120–220 字/分钟参考区间，需要调整节奏。",
    "清晰度": "ASR 置信度或填充词比例有待改善，表达清晰度可继续提升。",
    "自信度": "停顿或静默偏多、语速偏离区间，行为指标映射得分偏低（非心理测量）。",
}
SUGGESTIONS = {
    "技术正确性": "回答时先给结论，再逐条对照核心概念、参数与边界条件，避免只描述现象；复盘未命中的参考要点。",
    "知识深度": "采用“原理—边界—工程取舍—项目案例”四步展开，把“是什么”推进到“为什么”和“怎么取舍”。",
    "逻辑严谨性": "使用结论先行与分点结构，显式写出因果链、前提和反例，避免把多个观点平铺罗列。",
    "岗位匹配度": "结合目标岗位技能树与个人项目，说明你的具体职责、量化结果和复盘改进。",
    "语速": "将语速控制在 120–220 字/分钟，重点处适当停顿，避免连续快速输出。",
    "清晰度": "减少“嗯、那个、然后”等填充词，先列要点再展开；提交前修正 ASR 转写中的专业术语。",
    "自信度": "熟悉项目细节并用刻意停顿替代长时间静默，通过录音复听练习节奏（自信度为行为指标推断，非心理测量）。",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _add_degraded(session: InterviewSession, stage: str, reason: str, message: str) -> None:
    events = list(session.degraded_events or [])
    if any(event.get("stage") == stage and event.get("reason") == reason for event in events):
        return
    events.append({"stage": stage, "reason": reason, "message": message})
    session.degraded_events = events


async def _audit(db: AsyncSession, user_id: int, action: str, detail: dict) -> None:
    db.add(AuditLog(user_id=user_id, action=action, detail=detail))


async def _get_owned_session(
    db: AsyncSession, session_id: int, user: User
) -> InterviewSession:
    if user.role == UserRole.teacher.value:
        raise AppError("FORBIDDEN", "教师无权访问学生个人面试评估报告", 403)
    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise AppError("SESSION_NOT_FOUND", "面试记录不存在", 404)
    if session.user_id != user.id:
        raise AppError("FORBIDDEN", "无权访问该面试记录", 403)
    return session


def _weighted_average(
    scores: dict[str, float], weights: dict[str, float], dimensions: list[str] | tuple[str, ...]
) -> float | None:
    numerator = 0.0
    denominator = 0.0
    for dimension in dimensions:
        if dimension not in scores:
            continue
        weight = float(weights.get(dimension, DEFAULT_WEIGHTS.get(dimension, 0.1)))
        numerator += scores[dimension] * weight
        denominator += weight
    if denominator <= 0:
        return None
    return round(numerator / denominator, 1)


def _turn_weight(turn: InterviewTurn) -> float:
    """聚合权重：主问题 1.0，追问轮 0.5（追问是对同一题的补充，不与主问题等权）。"""
    return 0.5 if turn.is_followup else 1.0


def _weighted_mean(pairs: list[tuple[float, float]]) -> float | None:
    """[(score, weight)] 加权均值；无数据返回 None。"""
    total_weight = sum(weight for _score, weight in pairs)
    if not pairs or total_weight <= 0:
        return None
    return round(sum(score * weight for score, weight in pairs) / total_weight, 1)


def _has_voice_data(turn: InterviewTurn) -> bool:
    """该轮是否有真实语音数据（特征里有语速/时长/ASR 置信度，或有分段）。"""
    features = turn.speech_features if isinstance(turn.speech_features, dict) else {}
    for key in ("speech_rate_cpm", "duration_sec", "asr_confidence"):
        value = features.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
            return True
    return bool(getattr(turn, "asr_segments", None))


def _plan_item(session: InterviewSession, turn: InterviewTurn) -> dict:
    plan = session.question_plan or []
    if 0 <= turn.question_index < len(plan) and isinstance(plan[turn.question_index], dict):
        return plan[turn.question_index]
    return {
        "stem": turn.question_text,
        "reference_points": [],
        "followup_hints": [],
        "category": "tech",
        "difficulty": 3,
    }


async def _retrieve_chunks(
    db: AsyncSession, session: InterviewSession, plan_item: dict, turn: InterviewTurn
) -> tuple[list[dict], str | None]:
    query = "\n".join(
        part
        for part in (
            str(plan_item.get("stem") or ""),
            turn.question_text or "",
            turn.answer_text or "",
        )
        if part
    )[:1200]
    if not query.strip():
        return [], None
    mode_info = rag_mode_info()
    if not mode_info["rag_semantic"]:
        return [], "hash_embedding_degraded"
    try:
        result = await search_knowledge(
            db, position_id=session.position_id, query=query, top_k=3
        )
        return result["results"], None
    except AppError as exc:
        return [], exc.code.lower()
    except Exception:
        return [], "embedding_unavailable"


async def _competency_map(db: AsyncSession, position_id: int) -> dict[str, CompetencyModel]:
    rows = (
        await db.scalars(
            select(CompetencyModel).where(CompetencyModel.position_id == position_id)
        )
    ).all()
    return {row.dimension: row for row in rows}


async def _peer_average(db: AsyncSession, session: InterviewSession) -> dict:
    rows = (
        await db.execute(
            select(Report, InterviewSession)
            .join(InterviewSession, Report.session_id == InterviewSession.id)
            .where(
                InterviewSession.position_id == session.position_id,
                InterviewSession.id != session.id,
            )
        )
    ).all()
    if not rows:
        return {
            "sample_size": 0,
            "total_score": None,
            "content_score": None,
            "expression_score": None,
            "dimensions": {},
        }

    totals: list[float] = []
    content_scores: list[float] = []
    expression_scores: list[float] = []
    dimension_values: dict[str, list[float]] = defaultdict(list)
    for report, _peer_session in rows:
        totals.append(float(report.total_score))
        scores = report.dimension_scores or {}
        for group in ("content", "expression"):
            group_scores = scores.get(group) or {}
            if isinstance(group_scores, dict):
                for dimension, value in group_scores.items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        dimension_values[dimension].append(float(value))
        if isinstance(scores.get("content_score"), (int, float)):
            content_scores.append(float(scores["content_score"]))
        if isinstance(scores.get("expression_score"), (int, float)):
            expression_scores.append(float(scores["expression_score"]))

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 1) if values else None

    return {
        "sample_size": len(rows),
        "total_score": mean(totals),
        "content_score": mean(content_scores),
        "expression_score": mean(expression_scores),
        "dimensions": {
            dimension: round(sum(values) / len(values), 1)
            for dimension, values in dimension_values.items()
            if values
        },
    }


def _build_feedback(
    *,
    content_dim_scores: dict[str, float],
    expression_dim_scores: dict[str, float],
    scored_turns: list[InterviewTurn],
    turn_miss_points: dict[str, list[str]],
) -> tuple[list[str], list[str], list[str]]:
    all_scores = {**content_dim_scores, **expression_dim_scores}
    sorted_desc = sorted(all_scores.items(), key=lambda item: item[1], reverse=True)
    sorted_asc = sorted(all_scores.items(), key=lambda item: item[1])

    highlights: list[str] = []
    for dimension, score in sorted_desc:
        if len(highlights) >= 2:
            break
        if score >= 60:
            highlights.append(f"{dimension} {score:.1f} 分：{HIGH_PHRASES.get(dimension, '表现相对较好。')}")
    if not highlights:
        highlights.append(
            f"已完成 {len(scored_turns)} 轮有效作答并生成逐分可追溯评分，可作为后续提升基线。"
        )

    weaknesses: list[str] = []
    for dimension, score in sorted_asc:
        if len(weaknesses) >= 2:
            break
        if score < 82 or not weaknesses:
            weaknesses.append(f"{dimension} {score:.1f} 分：{LOW_PHRASES.get(dimension, '仍有提升空间。')}")

    suggestions: list[str] = []
    for dimension, _score in sorted_asc[:3]:
        suggestion = SUGGESTIONS.get(dimension)
        if suggestion:
            suggestions.append(suggestion)
    if any(turn.is_timeout for turn in scored_turns):
        suggestions.append("本场存在超时作答：建议先在草稿中列出发言框架，再按“结论—原因—例子”展开并控制单题时间。")
    if not expression_dim_scores:
        suggestions.append("本场为文字作答，无语音数据；如需评估语速、清晰度与自信度，请使用语音模式完成一场面试。")
    if content_dim_scores:
        lowest_content = min(content_dim_scores.items(), key=lambda item: item[1])[0]
        misses = [point for point in turn_miss_points.get(lowest_content, []) if point]
        if misses:
            example = misses[0] if len(misses[0]) <= 70 else misses[0][:70] + "…"
            suggestions.append(f"优先补齐「{lowest_content}」相关未覆盖要点，例如：{example}")
    suggestions = list(dict.fromkeys(suggestions))[:5]
    if not suggestions:
        suggestions.append("保持当前练习节奏，结合回放逐题复盘并在一周后安排复测。")
    return highlights, weaknesses, suggestions


async def evaluate_session(
    db: AsyncSession, session_id: int, user: User
) -> ReportOut:
    session = await _get_owned_session(db, session_id, user)
    if session.status not in {"completed", "evaluated"}:
        raise AppError("SESSION_NOT_COMPLETED", "请先完成面试再生成评估报告", 409)

    existing_report = await db.scalar(select(Report).where(Report.session_id == session.id))
    if existing_report is not None:
        if session.status != "evaluated":
            session.status = "evaluated"
            await db.commit()
        return await get_report(db, session.id, user)

    position = await db.get(Position, session.position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)

    turns = list(
        (
            await db.scalars(
                select(InterviewTurn)
                .where(InterviewTurn.session_id == session.id)
                .order_by(InterviewTurn.turn_index)
            )
        ).all()
    )
    scored_turns = [
        turn
        for turn in turns
        if turn.status in {"answered", "scored"} and (turn.answer_text or "").strip()
    ]
    if not scored_turns:
        raise AppError("NO_ANSWERS", "本场面试没有可评分的有效回答", 400)

    competency = await _competency_map(db, position.id)
    weights = {
        dimension: float(model.weight) for dimension, model in competency.items()
    }
    for dimension, default_weight in DEFAULT_WEIGHTS.items():
        weights.setdefault(dimension, default_weight)

    eval_objects: list[Evaluation] = []
    turn_results: dict[int, dict[str, DimensionScoreResult]] = {}
    turn_miss_points: dict[str, list[str]] = defaultdict(list)
    llm_fallback_used = False
    rag_available = True
    mode_info = rag_mode_info()
    rag_semantic = bool(mode_info["rag_semantic"])
    rag_degraded_reason: str | None = None if rag_semantic else "hash_embedding_degraded"

    for turn in scored_turns:
        plan_item = _plan_item(session, turn)
        answer = (turn.answer_text or "").strip()
        reference_points = [
            str(point).strip()
            for point in (plan_item.get("reference_points") or [])
            if str(point).strip()
        ]
        chunks, rag_error = await _retrieve_chunks(db, session, plan_item, turn)
        if rag_error:
            rag_available = False
            rag_degraded_reason = rag_error
            if rag_error == "hash_embedding_degraded":
                _add_degraded(
                    session,
                    "scoring_rag",
                    rag_error,
                    "当前为降级哈希检索（非语义），本次内容评分跳过 RAG 引用，仅依据回答原句与参考要点。",
                )
            else:
                _add_degraded(
                    session,
                    "scoring_rag",
                    rag_error,
                    "评分时知识库检索不可用，本次内容评分仅依据回答原句与参考要点。",
                )
        elif not rag_semantic:
            rag_available = False
            rag_degraded_reason = "hash_embedding_degraded"
        chunk_ids = [int(chunk["chunk_id"]) for chunk in chunks]

        results: dict[str, DimensionScoreResult] = {}
        for dimension in CONTENT_DIMENSIONS:
            model = competency.get(dimension)
            anchors = model.anchors if model is not None and isinstance(model.anchors, dict) else {}
            result = await score_content_dimension(
                dimension=dimension,
                anchors=anchors,
                question_stem=str(plan_item.get("stem") or ""),
                question_text=turn.question_text,
                answer_text=answer,
                reference_points=reference_points,
                retrieved_chunks=chunks,
                is_followup=turn.is_followup,
            )
            if llm_client.is_configured and result.llm_attempts > 0:
                log_llm_call(
                    db,
                    user.id,
                    purpose="content_scoring",
                    model_name=(
                        result.model_name if result.source == "llm" else llm_client.model_name
                    ),
                    success=result.source == "llm",
                    latency_ms=result.llm_latency_ms or 0,
                    error=result.llm_error,
                    session_id=session.id,
                    prompt_version=(
                        result.prompt_version if result.source == "llm" else CONTENT_PROMPT_VERSION
                    ),
                    temperature=(
                        result.temperature if result.source == "llm" else settings.deepseek_temperature
                    ),
                    extra={
                        "turn_id": turn.id,
                        "question_index": turn.question_index,
                        "is_followup": turn.is_followup,
                        "dimension": dimension,
                        "attempts": result.llm_attempts,
                        "score": result.score,
                        "source": result.source,
                    },
                )
            if result.degraded_reason:
                if result.degraded_reason == "llm_not_configured":
                    _add_degraded(
                        session,
                        "scoring_llm",
                        "llm_not_configured",
                        "未配置 DeepSeek API Key，内容维度使用规则降级评分；证据仍引用回答原句、参考要点与检索片段。",
                    )
                else:
                    _add_degraded(
                        session,
                        "scoring_llm",
                        "llm_request_failed",
                        "模型评分调用失败并重试 1 次，已切换规则降级评分。",
                    )
            if result.source != "llm":
                llm_fallback_used = True
            results[dimension] = result
            if result.miss_points:
                turn_miss_points[dimension].extend(result.miss_points)
            eval_objects.append(
                Evaluation(
                    turn_id=turn.id,
                    dimension=dimension,
                    score=result.score,
                    evidence=result.evidence,
                    retrieved_chunk_ids=chunk_ids,
                    model_name=result.model_name,
                    prompt_version=result.prompt_version,
                    temperature=result.temperature,
                )
            )

        # 只对有语音数据的 turn 算表达分；文字轮不产生表达评估行
        if _has_voice_data(turn):
            features = dict(turn.speech_features) if isinstance(turn.speech_features, dict) else {}
            if getattr(turn, "asr_segments", None):
                features.setdefault("asr_segments", turn.asr_segments)
            for dimension in EXPRESSION_DIMENSIONS:
                result = score_expression_dimension(dimension, features)
                if result.score is None:
                    # 无数据维度（如缺失语速）不落库、不参与聚合，绝不硬编码分
                    continue
                results[dimension] = result
                eval_objects.append(
                    Evaluation(
                        turn_id=turn.id,
                        dimension=dimension,
                        score=result.score,
                        evidence=result.evidence,
                        retrieved_chunk_ids=[],
                        model_name=result.model_name,
                        prompt_version=result.prompt_version,
                        temperature=result.temperature,
                    )
                )
        turn_results[turn.id] = results

    content_dim_scores: dict[str, float] = {}
    for dimension in CONTENT_DIMENSIONS:
        pairs = [
            (float(turn_results[turn.id][dimension].score), _turn_weight(turn))
            for turn in scored_turns
            if dimension in turn_results[turn.id]
            and turn_results[turn.id][dimension].score is not None
        ]
        content_dim_scores[dimension] = _weighted_mean(pairs) or 0.0

    voice_turns = [turn for turn in scored_turns if _has_voice_data(turn)]
    expression_basis = {
        "voice_turns": len(voice_turns),
        "total_turns": len(scored_turns),
        "label": f"{len(voice_turns)}/{len(scored_turns)}",
    }
    # 逐维加权聚合；某维无任何语音数据时标 None（无数据），不填硬编码分
    expression_dim_scores_nullable: dict[str, float | None] = {}
    for dimension in EXPRESSION_DIMENSIONS:
        pairs = [
            (float(turn_results[turn.id][dimension].score), _turn_weight(turn))
            for turn in voice_turns
            if dimension in turn_results[turn.id]
            and turn_results[turn.id][dimension].score is not None
        ]
        expression_dim_scores_nullable[dimension] = _weighted_mean(pairs)
    expression_dim_scores: dict[str, float] = {
        dimension: score
        for dimension, score in expression_dim_scores_nullable.items()
        if score is not None
    }

    content_score = _weighted_average(content_dim_scores, weights, CONTENT_DIMENSIONS) or 0.0
    expression_score = (
        _weighted_average(expression_dim_scores, weights, EXPRESSION_DIMENSIONS)
        if expression_dim_scores
        else None
    )
    all_means = {**content_dim_scores, **expression_dim_scores}
    total_score = _weighted_average(all_means, weights, list(all_means.keys())) or 0.0
    grade = grade_for_score(total_score)
    expression_available = bool(expression_dim_scores)
    if expression_available:
        expression_note = (
            f"表达分基于 {len(voice_turns)}/{len(scored_turns)} 轮语音作答的原始特征映射"
            "（仅语音轮计入，追问轮权重 0.5）；自信度为行为指标推断，非心理测量；"
            "原始特征值见逐轮记录。"
        )
    else:
        expression_note = (
            f"无语音数据（0/{len(scored_turns)} 轮，文字作答不计算表达 3 维，表达维标无数据），"
            "总分按内容 100% 归一。"
        )

    content_models = sorted(
        {
            item.model_name
            for item in eval_objects
            if item.dimension in CONTENT_DIMENSIONS
        }
    )
    dimension_scores_payload = {
        "content": content_dim_scores,
        "expression": expression_dim_scores_nullable,
        "expression_basis": expression_basis,
        "turn_weighting": {"main": 1.0, "followup": 0.5},
        "content_score": content_score,
        "expression_score": expression_score,
        "total_score": total_score,
        "grade": grade,
        "weights": {
            dimension: round(float(weights.get(dimension, 0.0)), 4)
            for dimension in (*CONTENT_DIMENSIONS, *EXPRESSION_DIMENSIONS)
        },
        "expression_available": expression_available,
        "expression_note": expression_note,
        "scored_turns": len(scored_turns),
        "voice_turns": len(voice_turns),
        "followup_turns": sum(1 for turn in scored_turns if turn.is_followup),
        "scoring": {
            "content_models": content_models,
            "llm_fallback_used": llm_fallback_used,
            "content_prompt_version": (
                CONTENT_PROMPT_VERSION if not llm_fallback_used else RULE_CONTENT_PROMPT_VERSION
            ),
            "rag_available": rag_available,
            "embedding_mode": mode_info["embedding_mode"],
            "embedding_model": mode_info["embedding_model"],
            "rag_semantic": rag_semantic,
            "rag_mode_label": mode_info["rag_mode_label"],
            "rag_degraded_reason": rag_degraded_reason,
            "min_similarity": settings.knowledge_min_similarity,
        },
    }

    highlights, weaknesses, suggestions = _build_feedback(
        content_dim_scores=content_dim_scores,
        expression_dim_scores=expression_dim_scores,
        scored_turns=scored_turns,
        turn_miss_points=turn_miss_points,
    )
    turns_evidence: list[dict] = []
    for turn in scored_turns:
        plan_item = _plan_item(session, turn)
        dimension_evidence = []
        for dimension in (*CONTENT_DIMENSIONS, *EXPRESSION_DIMENSIONS):
            result = turn_results[turn.id].get(dimension)
            if result is None:
                continue
            dimension_evidence.append(
                {
                    "dimension": dimension,
                    "score": result.score,
                    "evidence": result.evidence[:500],
                    "hit_points": result.hit_points[:6],
                    "miss_points": result.miss_points[:6],
                    "source": result.source,
                }
            )
        turns_evidence.append(
            {
                "turn_index": turn.turn_index,
                "question_index": turn.question_index,
                "is_followup": turn.is_followup,
                "question": turn.question_text,
                "reference_points": [
                    str(point).strip()
                    for point in (plan_item.get("reference_points") or [])
                    if str(point).strip()
                ],
                "answer_excerpt": (turn.answer_text or "").strip()[:400],
                "evaluations": dimension_evidence,
            }
        )
    feedback_generation = await generate_report_feedback(
        db,
        user.id,
        session_id=session.id,
        position={"code": position.code, "name": position.name},
        scores={
            "total_score": total_score,
            "grade": grade,
            "content_score": content_score,
            "expression_score": expression_score,
            "content_dimensions": content_dim_scores,
            "expression_dimensions": expression_dim_scores,
        },
        turns_evidence=turns_evidence,
        template_feedback=(highlights, weaknesses, suggestions),
    )
    if feedback_generation.method == "llm":
        highlights = feedback_generation.highlights
        weaknesses = feedback_generation.weaknesses
        suggestions = feedback_generation.suggestions
    elif feedback_generation.degraded_reason == "llm_not_configured":
        _add_degraded(
            session,
            "report_feedback",
            "llm_not_configured",
            "未配置 DeepSeek API Key，报告亮点/不足/建议由模板生成并标注生成方式。",
        )
    else:
        _add_degraded(
            session,
            "report_feedback",
            "llm_request_failed",
            "报告亮点/不足/建议模型生成失败并重试 1 次，已降级为模板生成并标注生成方式。",
        )
    dimension_scores_payload["feedback_generation"] = feedback_generation.metadata()
    peer_snapshot = await _peer_average(db, session)
    now = _utcnow()

    scored_turn_ids = [turn.id for turn in scored_turns]
    await db.execute(delete(Evaluation).where(Evaluation.turn_id.in_(scored_turn_ids)))
    db.add_all(eval_objects)
    report = Report(
        session_id=session.id,
        total_score=total_score,
        grade=grade,
        dimension_scores=dimension_scores_payload,
        highlights=highlights,
        weaknesses=weaknesses,
        suggestions=suggestions,
        peer_avg_snapshot=peer_snapshot,
    )
    db.add(report)
    session.status = "evaluated"
    session.updated_at = now
    await _audit(
        db,
        user.id,
        "session_evaluate",
        {
            "session_id": session.id,
            "total_score": total_score,
            "grade": grade,
            "scored_turns": len(scored_turns),
            "evaluation_count": len(eval_objects),
            "content_models": content_models,
            "llm_fallback_used": llm_fallback_used,
            "feedback_generation_method": feedback_generation.method,
            "feedback_model": feedback_generation.model,
            "feedback_degraded_reason": feedback_generation.degraded_reason,
            "rag_available": rag_available,
            "expression_available": expression_available,
            "expression_basis": expression_basis,
            "peer_sample_size": peer_snapshot.get("sample_size", 0),
            "degraded_events": list(session.degraded_events or []),
        },
    )
    await db.commit()
    await db.refresh(report)
    return await get_report(db, session.id, user)


async def reevaluate_session(
    db: AsyncSession, session_id: int, user: User
) -> ReportOut:
    """报告可重评：删旧 evaluations/report 后复用 evaluate_session 重跑。"""
    session = await _get_owned_session(db, session_id, user)
    if session.status not in {"completed", "evaluated"}:
        raise AppError("SESSION_NOT_COMPLETED", "请先完成面试再生成评估报告", 409)
    turns = list(
        (
            await db.scalars(
                select(InterviewTurn).where(InterviewTurn.session_id == session.id)
            )
        ).all()
    )
    # 先确认有可评分回答，避免删掉旧报告后重评失败、无报告可用
    if not any(
        turn.status in {"answered", "scored"} and (turn.answer_text or "").strip()
        for turn in turns
    ):
        raise AppError("NO_ANSWERS", "本场面试没有可评分的有效回答", 400)
    turn_ids = [turn.id for turn in turns]
    if turn_ids:
        await db.execute(delete(Evaluation).where(Evaluation.turn_id.in_(turn_ids)))
    await db.execute(delete(Report).where(Report.session_id == session.id))
    session.status = "completed"
    session.updated_at = _utcnow()
    await _audit(
        db,
        user.id,
        "session_reevaluate",
        {"session_id": session.id, "turn_count": len(turns)},
    )
    await db.commit()
    return await evaluate_session(db, session.id, user)


async def get_report(db: AsyncSession, session_id: int, user: User) -> ReportOut:
    session = await _get_owned_session(db, session_id, user)
    report = await db.scalar(select(Report).where(Report.session_id == session.id))
    if report is None:
        raise AppError("REPORT_NOT_FOUND", "评估报告尚未生成，请先触发评估", 404)

    position = await db.get(Position, session.position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)

    turn_rows = list(
        (
            await db.scalars(
                select(InterviewTurn)
                .where(InterviewTurn.session_id == session.id)
                .order_by(InterviewTurn.turn_index)
            )
        ).all()
    )
    evaluations = list(
        (
            await db.scalars(
                select(Evaluation)
                .join(InterviewTurn, Evaluation.turn_id == InterviewTurn.id)
                .where(InterviewTurn.session_id == session.id)
                .order_by(Evaluation.id)
            )
        ).all()
    )
    eval_by_turn: dict[int, list[Evaluation]] = defaultdict(list)
    for evaluation in evaluations:
        eval_by_turn[evaluation.turn_id].append(evaluation)

    weights = {
        **DEFAULT_WEIGHTS,
        **((report.dimension_scores or {}).get("weights") or {}),
    }
    order = {dimension: index for index, dimension in enumerate((*CONTENT_DIMENSIONS, *EXPRESSION_DIMENSIONS))}

    turn_outputs: list[TurnEvaluationOut] = []
    for turn in turn_rows:
        turn_evaluations = eval_by_turn.get(turn.id, [])
        if not turn_evaluations:
            continue
        turn_evaluations.sort(key=lambda item: order.get(item.dimension, 999))
        score_map = {item.dimension: item.score for item in turn_evaluations}
        content_score = (
            _weighted_average(
                {dimension: score_map[dimension] for dimension in CONTENT_DIMENSIONS if dimension in score_map},
                weights,
                CONTENT_DIMENSIONS,
            )
            or 0.0
        )
        expression_score = (
            _weighted_average(
                {
                    dimension: score_map[dimension]
                    for dimension in EXPRESSION_DIMENSIONS
                    if dimension in score_map
                },
                weights,
                EXPRESSION_DIMENSIONS,
            )
            if any(dimension in score_map for dimension in EXPRESSION_DIMENSIONS)
            else None
        )
        turn_outputs.append(
            TurnEvaluationOut(
                turn_id=turn.id,
                turn_index=turn.turn_index,
                question_index=turn.question_index,
                is_followup=turn.is_followup,
                question_text=turn.question_text,
                answer_text=turn.answer_text or "",
                duration_sec=turn.duration_sec,
                is_timeout=turn.is_timeout,
                has_audio=bool(turn.answer_audio_path),
                speech_features=turn.speech_features or None,
                content_score=content_score,
                expression_score=expression_score,
                evaluations=[EvaluationOut.model_validate(item) for item in turn_evaluations],
            )
        )

    degraded_events = [
        DegradedEventOut(**event)
        for event in (session.degraded_events or [])
        if isinstance(event, dict) and {"stage", "reason", "message"} <= set(event)
    ]
    feedback_meta = (report.dimension_scores or {}).get("feedback_generation") or {}
    if not isinstance(feedback_meta, dict):
        feedback_meta = {}
    return ReportOut(
        id=report.id,
        session_id=session.id,
        position_id=position.id,
        position_name=position.name,
        position_code=position.code,
        mode=session.mode,
        difficulty=session.difficulty,
        interviewer_style=session.interviewer_style,
        total_score=report.total_score,
        grade=report.grade,
        dimension_scores=report.dimension_scores or {},
        highlights=report.highlights or [],
        weaknesses=report.weaknesses or [],
        suggestions=report.suggestions or [],
        feedback_generation_method=feedback_meta.get("method") or "template",
        feedback_model=feedback_meta.get("model"),
        feedback_prompt_version=feedback_meta.get("prompt_version"),
        feedback_degraded_reason=feedback_meta.get("degraded_reason")
        or (None if feedback_meta else "legacy_template"),
        peer_avg_snapshot=report.peer_avg_snapshot or {},
        expression_basis=(
            (report.dimension_scores or {}).get("expression_basis")
            or {
                "voice_turns": int(
                    (report.dimension_scores or {}).get("voice_turns") or 0
                ),
                "total_turns": int(
                    (report.dimension_scores or {}).get("scored_turns")
                    or len(turn_outputs)
                ),
                "label": (
                    f"{int((report.dimension_scores or {}).get('voice_turns') or 0)}/"
                    f"{int((report.dimension_scores or {}).get('scored_turns') or len(turn_outputs))}"
                ),
            }
        ),
        created_at=report.created_at,
        evaluated_at=report.updated_at,
        turns=turn_outputs,
        degraded_events=degraded_events,
    )
