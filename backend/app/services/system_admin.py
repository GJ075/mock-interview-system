import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import (
    AuditLog,
    Diagnosis,
    Evaluation,
    InterviewSession,
    InterviewTurn,
    KnowledgeChunk,
    KnowledgeDoc,
    ModelConfig,
    PlanTask,
    Position,
    PracticePlan,
    Question,
    Report,
    Resource,
    User,
)
from app.schemas.system import (
    AdminStatsOut,
    AuditLogListOut,
    AuditLogOut,
    CommonWeaknessDimensionOut,
    CommonWeaknessNodeOut,
    DeleteMyDataOut,
    FeedbackStatsOut,
    KnowledgeStatsOut,
    ModelConfigItemOut,
    ModelConfigOut,
    ModelConfigUpdateRequest,
    PositionStatsOut,
    ReportStatsOut,
    SessionStatsOut,
    UserStatsOut,
)
from app.services.asr import asr_client
from app.services.audio_storage import delete_audio
from app.services.embedding import embedding_client
from app.services.llm import llm_client

GRADES = ("优秀", "良好", "合格", "待提升")
SESSION_STATUSES = ("created", "in_progress", "completed", "evaluated")
MODES = ("text", "voice")
DIFFICULTIES = ("easy", "medium", "hard")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _round(value: float | None) -> float | None:
    return round(float(value), 1) if value is not None else None


def _key_present(value: str | None) -> bool:
    cleaned = (value or "").strip().lower()
    return bool(cleaned) and not cleaned.startswith("replace-with") and "placeholder" not in cleaned


def _key_status(provider: str) -> tuple[bool, str]:
    if provider == "deepseek":
        if llm_client.is_configured:
            return True, "DEEPSEEK_API_KEY 已在 .env 配置（只读，不落库）"
        return False, "DEEPSEEK_API_KEY 未配置或为占位符，调用时自动降级为模板话术与规则评分"
    if provider == "embedding":
        mode = embedding_client.mode
        if mode == "hash":
            return False, "EMBEDDING_MODE=hash（开发哈希降级，无需外部密钥）"
        if mode == "bge_http":
            if _key_present(embedding_client.api_key):
                return True, "EMBEDDING_API_KEY（BGE 内部 token）已在 .env 配置（只读）"
            return False, "bge_http 模式未配置 EMBEDDING_API_KEY，检索异常时降级为仅用参考要点"
        if _key_present(embedding_client.api_key):
            return True, "EMBEDDING_API_KEY 已在 .env 配置（只读）"
        return False, "EMBEDDING_MODE=openai 但未配置 EMBEDDING_API_KEY，检索异常时降级"
    mode = asr_client.mode
    if mode in {"", "disabled", "off", "none"}:
        return False, "ASR_MODE=disabled，语音上传时自动切换文字作答"
    if mode == "whisper_local":
        return False, "whisper_local 使用本地 faster-whisper 模型，无需云端密钥"
    if _key_present(asr_client.api_key):
        return True, "ASR_API_KEY 已在 .env 配置（只读）"
    return False, "ASR_MODE=openai 但未配置 ASR_API_KEY，识别失败时自动切换文字作答"


def _runtime_status(provider: str) -> dict:
    if provider == "deepseek":
        return {
            "configured": llm_client.is_configured,
            "model": llm_client.model_name,
            "base_url": llm_client.base_url,
            "temperature": llm_client.temperature,
            "timeout_seconds": llm_client.timeout,
            "credential_env": "DEEPSEEK_API_KEY",
        }
    if provider == "embedding":
        return {
            "mode": embedding_client.mode,
            "model_id": embedding_client.model_id,
            "configured_model": embedding_client.model_name,
            "base_url": embedding_client.base_url,
            "dim": embedding_client.dim,
            "timeout_seconds": embedding_client.timeout,
            "credential_env": "EMBEDDING_API_KEY" if embedding_client.mode != "hash" else None,
        }
    return {
        "mode": asr_client.mode,
        "enabled": asr_client.is_enabled,
        "provider": asr_client.provider_name,
        "model": asr_client.model,
        "base_url": asr_client.base_url,
        "language": asr_client.language,
        "credential_env": "ASR_API_KEY" if asr_client.mode == "openai" else None,
    }


MODEL_CONFIG_NOTE = (
    "密钥仅从容器环境变量 .env 读取（接口只返回是否配置，不返回明文，也不写入数据库）；"
    "此处登记 provider 的模型名、接口地址、配额与降级策略并写入审计日志。"
    "当前运行时生效值以各条目 runtime 字段（来自 .env/进程环境）为准。"
)


async def get_model_configs(db: AsyncSession) -> ModelConfigOut:
    rows = list(
        (
            await db.scalars(
                select(ModelConfig).order_by(ModelConfig.id)
            )
        ).all()
    )
    items: list[ModelConfigItemOut] = []
    for row in rows:
        configured, note = _key_status(row.provider)
        items.append(
            ModelConfigItemOut(
                id=row.id,
                provider=row.provider,
                model_name=row.model_name,
                base_url=row.base_url or "",
                quota=row.quota,
                degrade_policy=row.degrade_policy or {},
                is_active=row.is_active,
                key_source=".env（只读）",
                api_key_configured=configured,
                key_note=note,
                runtime=_runtime_status(row.provider),
                updated_at=row.updated_at,
            )
        )
    return ModelConfigOut(items=items, note=MODEL_CONFIG_NOTE)


async def update_model_configs(
    db: AsyncSession, admin: User, payload: ModelConfigUpdateRequest
) -> ModelConfigOut:
    now = _utcnow()
    for item in payload.items:
        row = (
            await db.execute(select(ModelConfig).where(ModelConfig.provider == item.provider))
        ).scalar_one_or_none()
        if row is None:
            raise AppError("MODEL_CONFIG_NOT_FOUND", f"未知的模型提供方：{item.provider}", 404)
        updates = item.model_dump(exclude_unset=True, exclude={"provider"})
        changed: dict = {}
        if "model_name" in updates:
            value = str(updates["model_name"] or "").strip()
            if not value:
                raise AppError("VALIDATION_ERROR", "model_name 不能为空", 422)
            if value != row.model_name:
                changed["model_name"] = {"from": row.model_name, "to": value}
                row.model_name = value
        if "base_url" in updates:
            value = str(updates["base_url"] or "").strip()
            if value != (row.base_url or ""):
                changed["base_url"] = {"from": row.base_url or "", "to": value}
                row.base_url = value
        if "quota" in updates:
            value = updates["quota"]
            if value != row.quota:
                changed["quota"] = {"from": row.quota, "to": value}
                row.quota = value
        if "degrade_policy" in updates:
            value = updates["degrade_policy"]
            if value is None:
                value = {}
            if not isinstance(value, dict):
                raise AppError("VALIDATION_ERROR", "degrade_policy 必须是 JSON 对象", 422)
            if value != (row.degrade_policy or {}):
                changed["degrade_policy"] = {"from": row.degrade_policy or {}, "to": value}
                row.degrade_policy = value
        if "is_active" in updates and updates["is_active"] is not None:
            value = bool(updates["is_active"])
            if value != row.is_active:
                changed["is_active"] = {"from": row.is_active, "to": value}
                row.is_active = value
        if changed:
            row.updated_at = now
            db.add(
                AuditLog(
                    user_id=admin.id,
                    action="model_config_update",
                    detail={"provider": row.provider, "changes": changed},
                )
            )
    await db.commit()
    return await get_model_configs(db)


async def get_stats(db: AsyncSession) -> AdminStatsOut:
    user_roles = list((await db.execute(select(User.role, func.count(User.id)).group_by(User.role))).all())
    role_counts = {str(role): int(count) for role, count in user_roles}

    positions = list((await db.scalars(select(Position).order_by(Position.id))).all())
    sessions = list(
        (
            await db.execute(
                select(
                    InterviewSession.id,
                    InterviewSession.position_id,
                    InterviewSession.status,
                    InterviewSession.mode,
                    InterviewSession.difficulty,
                    InterviewSession.is_retest_of,
                )
            )
        ).all()
    )
    reports = list(
        (
            await db.execute(
                select(
                    Report.total_score,
                    Report.grade,
                    Report.dimension_scores,
                    InterviewSession.position_id,
                ).join(InterviewSession, Report.session_id == InterviewSession.id)
            )
        ).all()
    )

    by_status = {status: 0 for status in SESSION_STATUSES}
    by_mode = {mode: 0 for mode in MODES}
    by_difficulty = {difficulty: 0 for difficulty in DIFFICULTIES}
    position_sessions: dict[int, int] = defaultdict(int)
    position_evaluated: dict[int, int] = defaultdict(int)
    for row in sessions:
        status = str(row[2])
        mode = str(row[3])
        difficulty = str(row[4])
        by_status[status] = by_status.get(status, 0) + 1
        by_mode[mode] = by_mode.get(mode, 0) + 1
        by_difficulty[difficulty] = by_difficulty.get(difficulty, 0) + 1
        position_sessions[int(row[1])] += 1
        if status == "evaluated":
            position_evaluated[int(row[1])] += 1

    grade_distribution = {grade: 0 for grade in GRADES}
    total_scores: list[float] = []
    content_scores: list[float] = []
    expression_scores: list[float] = []
    position_report_count: dict[int, int] = defaultdict(int)
    position_totals: dict[int, list[float]] = defaultdict(list)
    position_contents: dict[int, list[float]] = defaultdict(list)
    for row in reports:
        total_score = float(row[0])
        grade = str(row[1])
        scores = row[2] or {}
        position_id = int(row[3])
        total_scores.append(total_score)
        grade_distribution[grade] = grade_distribution.get(grade, 0) + 1
        content_score = scores.get("content_score")
        if isinstance(content_score, (int, float)) and not isinstance(content_score, bool):
            content_scores.append(float(content_score))
            position_contents[position_id].append(float(content_score))
        expression_score = scores.get("expression_score")
        if isinstance(expression_score, (int, float)) and not isinstance(expression_score, bool):
            expression_scores.append(float(expression_score))
        position_report_count[position_id] += 1
        position_totals[position_id].append(total_score)

    def _avg(values: list[float]) -> float | None:
        return _round(sum(values) / len(values)) if values else None

    position_stats: list[PositionStatsOut] = []
    for position in positions:
        position_stats.append(
            PositionStatsOut(
                position_id=position.id,
                name=position.name,
                code=position.code,
                session_count=position_sessions.get(position.id, 0),
                evaluated_count=position_evaluated.get(position.id, 0),
                report_count=position_report_count.get(position.id, 0),
                avg_total_score=_avg(position_totals.get(position.id, [])),
                avg_content_score=_avg(position_contents.get(position.id, [])),
            )
        )

    diagnoses = list(
        (await db.execute(select(Diagnosis.weak_skill_nodes, Diagnosis.weak_dimensions))).all()
    )
    node_agg: dict[int, dict] = {}
    dim_agg: dict[str, dict] = {}
    for weak_nodes, weak_dimensions in diagnoses:
        for node in weak_nodes or []:
            if not isinstance(node, dict) or node.get("skill_node_id") is None:
                continue
            node_id = int(node["skill_node_id"])
            entry = node_agg.setdefault(
                node_id,
                {
                    "skill_node_id": node_id,
                    "skill_node_name": str(node.get("skill_node_name") or f"节点#{node_id}"),
                    "count": 0,
                    "loss_total": 0.0,
                },
            )
            entry["count"] += 1
            entry["loss_total"] += float(node.get("loss_rate") or 0.0)
        for dim in weak_dimensions or []:
            if not isinstance(dim, dict) or not dim.get("dimension"):
                continue
            name = str(dim["dimension"])
            entry = dim_agg.setdefault(name, {"dimension": name, "count": 0, "score_total": 0.0})
            entry["count"] += 1
            entry["score_total"] += float(dim.get("avg_score") or 0.0)

    common_nodes = sorted(
        node_agg.values(),
        key=lambda item: (-item["count"], -(item["loss_total"] / item["count"]), item["skill_node_name"]),
    )[:5]
    common_dims = sorted(
        dim_agg.values(),
        key=lambda item: (-item["count"], item["score_total"] / item["count"], item["dimension"]),
    )[:5]
    common_weaknesses = {
        "based_on_diagnoses": len(diagnoses),
        "skill_nodes": [
            CommonWeaknessNodeOut(
                skill_node_id=item["skill_node_id"],
                skill_node_name=item["skill_node_name"],
                count=item["count"],
                avg_loss_rate=_round(item["loss_total"] / item["count"]) or 0.0,
            ).model_dump()
            for item in common_nodes
        ],
        "dimensions": [
            CommonWeaknessDimensionOut(
                dimension=item["dimension"],
                count=item["count"],
                avg_score=_round(item["score_total"] / item["count"]) or 0.0,
            ).model_dump()
            for item in common_dims
        ],
    }

    diagnosis_count = int(await db.scalar(select(func.count(Diagnosis.id))) or 0)
    plan_count = int(await db.scalar(select(func.count(PracticePlan.id))) or 0)
    task_total = int(await db.scalar(select(func.count(PlanTask.id))) or 0)
    task_done = int(
        await db.scalar(select(func.count(PlanTask.id)).where(PlanTask.done_at.is_not(None))) or 0
    )
    retest_count = sum(1 for row in sessions if row[5] is not None)

    question_count = int(await db.scalar(select(func.count(Question.id))) or 0)
    doc_count = int(await db.scalar(select(func.count(KnowledgeDoc.id))) or 0)
    chunk_count = int(await db.scalar(select(func.count(KnowledgeChunk.id))) or 0)
    resource_count = int(await db.scalar(select(func.count(Resource.id))) or 0)

    return AdminStatsOut(
        users=UserStatsOut(
            total=sum(role_counts.values()),
            students=role_counts.get("student", 0),
            teachers=role_counts.get("teacher", 0),
            admins=role_counts.get("admin", 0),
        ),
        positions=position_stats,
        sessions=SessionStatsOut(
            total=len(sessions),
            by_status=by_status,
            by_mode=by_mode,
            by_difficulty=by_difficulty,
        ),
        reports=ReportStatsOut(
            count=len(reports),
            avg_total_score=_avg(total_scores),
            avg_content_score=_avg(content_scores),
            avg_expression_score=_avg(expression_scores),
            grade_distribution=grade_distribution,
        ),
        feedback=FeedbackStatsOut(
            diagnosis_count=diagnosis_count,
            plan_count=plan_count,
            task_total=task_total,
            task_done=task_done,
            retest_count=retest_count,
        ),
        knowledge=KnowledgeStatsOut(
            questions=question_count,
            knowledge_docs=doc_count,
            knowledge_chunks=chunk_count,
            resources=resource_count,
        ),
        common_weaknesses=common_weaknesses,
        generated_at=_utcnow(),
    )


async def get_audit_logs(
    db: AsyncSession,
    *,
    action: str | None = None,
    user_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> AuditLogListOut:
    filters = []
    if action:
        filters.append(AuditLog.action == action.strip())
    if user_id is not None:
        filters.append(AuditLog.user_id == user_id)

    total = int(
        (await db.scalar(select(func.count(AuditLog.id)).where(*filters))) or 0
    )
    rows = (
        await db.execute(
            select(AuditLog, User.name, User.email, User.role)
            .outerjoin(User, AuditLog.user_id == User.id)
            .where(*filters)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    available_actions = [
        str(value)
        for value in (
            await db.scalars(select(AuditLog.action).distinct().order_by(AuditLog.action))
        ).all()
    ]
    items = [
        AuditLogOut(
            id=row[0].id,
            user_id=row[0].user_id,
            actor_name=row[1],
            actor_email=row[2],
            actor_role=row[3],
            action=row[0].action,
            detail=row[0].detail or {},
            created_at=row[0].created_at,
        )
        for row in rows
    ]
    return AuditLogListOut(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)) if total else 1,
        available_actions=available_actions,
    )


async def delete_my_data(db: AsyncSession, user: User) -> DeleteMyDataOut:
    session_ids = [
        int(sid)
        for sid in (
            await db.scalars(
                select(InterviewSession.id).where(InterviewSession.user_id == user.id)
            )
        ).all()
    ]
    turns: list[tuple[int, str | None]] = []
    if session_ids:
        turns = [
            (int(row[0]), row[1])
            for row in (
                await db.execute(
                    select(InterviewTurn.id, InterviewTurn.answer_audio_path).where(
                        InterviewTurn.session_id.in_(session_ids)
                    )
                )
            ).all()
        ]
    turn_ids = [turn_id for turn_id, _ in turns]
    audio_files = sorted({path for _, path in turns if path})

    evaluation_count = 0
    if turn_ids:
        evaluation_count = int(
            await db.scalar(
                select(func.count(Evaluation.id)).where(Evaluation.turn_id.in_(turn_ids))
            )
            or 0
        )
    report_count = 0
    if session_ids:
        report_count = int(
            await db.scalar(
                select(func.count(Report.id)).where(Report.session_id.in_(session_ids))
            )
            or 0
        )
    diagnosis_count = int(
        await db.scalar(select(func.count(Diagnosis.id)).where(Diagnosis.user_id == user.id)) or 0
    )
    plan_ids = [
        int(pid)
        for pid in (
            await db.scalars(
                select(PracticePlan.id).where(PracticePlan.user_id == user.id)
            )
        ).all()
    ]
    task_count = 0
    if plan_ids:
        task_count = int(
            await db.scalar(
                select(func.count(PlanTask.id)).where(PlanTask.plan_id.in_(plan_ids))
            )
            or 0
        )

    storage_dir = Path(settings.audio_storage_dir)
    audio_deleted = 0
    for filename in audio_files:
        safe_name = Path(filename).name
        path = storage_dir / safe_name
        existed = path.is_file()
        delete_audio(filename)
        if existed and not path.exists():
            audio_deleted += 1

    if session_ids:
        await db.execute(delete(InterviewSession).where(InterviewSession.id.in_(session_ids)))
    if plan_ids:
        await db.execute(delete(PracticePlan).where(PracticePlan.id.in_(plan_ids)))
    await db.execute(delete(Diagnosis).where(Diagnosis.user_id == user.id))

    deleted = {
        "sessions": len(session_ids),
        "turns": len(turn_ids),
        "evaluations": evaluation_count,
        "reports": report_count,
        "diagnoses": diagnosis_count,
        "practice_plans": len(plan_ids),
        "plan_tasks": task_count,
        "audio_files_found": len(audio_files),
        "audio_files_deleted": audio_deleted,
    }
    db.add(
        AuditLog(
            user_id=user.id,
            action="me_data_delete",
            detail={"deleted": deleted, "audit_logs_retained": True},
        )
    )
    await db.commit()
    return DeleteMyDataOut(
        deleted=deleted,
        retained_audit_logs=True,
        message=(
            "已删除本人全部面试会话、问答与评估记录、评估报告、短板诊断、练习计划及关联加密音频文件；"
            "账号资料与审计日志保留。"
        ),
    )
