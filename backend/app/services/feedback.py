import hashlib
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.models import (
    AuditLog,
    Diagnosis,
    Evaluation,
    InterviewSession,
    InterviewTurn,
    PlanTask,
    Position,
    PracticePlan,
    Question,
    Report,
    Resource,
    SkillNode,
    User,
    UserRole,
)
from app.schemas.feedback import (
    DiagnosisOut,
    DimensionAverageOut,
    DimensionDeltaOut,
    DimensionWeaknessOut,
    GrowthOut,
    GrowthRadarOut,
    GrowthSessionOut,
    ParallelQuestionOut,
    PlanOut,
    PlanSummaryOut,
    PlanTaskOut,
    RadarSnapshotOut,
    RecommendationsOut,
    ResourceRecommendationOut,
    RetestCompareOut,
    RetestCreateOut,
    ScoreComparisonOut,
    SkillNodeRecommendationOut,
    SkillNodeWeaknessOut,
)
from app.services import interview as interview_service
from app.services.scoring_engine import (
    CONTENT_DIMENSIONS,
    DEFAULT_WEIGHTS,
    EXPRESSION_DIMENSIONS,
)

ALL_DIMENSIONS = (*CONTENT_DIMENSIONS, *EXPRESSION_DIMENSIONS)
DIAGNOSIS_RECENT_SESSIONS = 2
PLAN_TEMPLATE_COUNT = 3
RETEST_MATCH_LABELS = {
    "same_node_difficulty": "同节点同难度",
    "same_node": "同节点（难度相近）",
    "same_category_difficulty": "同类别同难度",
    "same_category": "同类别（难度相近）",
    "any": "岗位内其他题目",
}
PLAN_TASK_TEMPLATES = (
    "学习资源《{resource_title}》，梳理「{node_name}」核心概念与边界条件",
    "围绕「{node_name}」不看资料口头复述原理与取舍（约 3 分钟）",
    "完成 1 道「{node_name}」模拟作答，并对照评分依据复盘失分点",
)
PLAN_TASK_TEMPLATES_NO_RESOURCE = (
    "梳理「{node_name}」核心概念与边界条件，整理 3 条要点",
    "围绕「{node_name}」不看资料口头复述原理与取舍（约 3 分钟）",
    "完成 1 道「{node_name}」模拟作答，并对照评分依据复盘失分点",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _today() -> date:
    return _utcnow().date()


def _require_student(user: User) -> None:
    if user.role != UserRole.student.value:
        raise AppError("FORBIDDEN", "仅学生账号可使用闭环反馈功能", 403)


async def _audit(db: AsyncSession, user_id: int, action: str, detail: dict) -> None:
    db.add(AuditLog(user_id=user_id, action=action, detail=detail))


def _round(value: float) -> float:
    return round(float(value), 1)


async def _resolve_position(
    db: AsyncSession, user: User, position_id: int | None
) -> Position:
    if position_id is not None:
        position = await db.get(Position, position_id)
        if position is None:
            raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
        return position
    if user.target_position_id is not None:
        position = await db.get(Position, user.target_position_id)
        if position is not None:
            return position
    latest_report = (
        await db.execute(
            select(Position)
            .join(InterviewSession, InterviewSession.position_id == Position.id)
            .join(Report, Report.session_id == InterviewSession.id)
            .where(InterviewSession.user_id == user.id)
            .order_by(Report.created_at.desc(), Report.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest_report is not None:
        return latest_report
    latest_session_position = (
        await db.execute(
            select(Position)
            .join(InterviewSession, InterviewSession.position_id == Position.id)
            .where(InterviewSession.user_id == user.id)
            .order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest_session_position is not None:
        return latest_session_position
    position = (
        await db.execute(
            select(Position)
            .where(Position.is_active.is_(True))
            .order_by(Position.id)
            .limit(1)
        )
    ).scalar_one_or_none()
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    return position


async def _recent_reports(
    db: AsyncSession, user_id: int, position_id: int, limit: int = DIAGNOSIS_RECENT_SESSIONS
) -> list[tuple[Report, InterviewSession]]:
    rows = (
        await db.execute(
            select(Report, InterviewSession)
            .join(InterviewSession, Report.session_id == InterviewSession.id)
            .where(
                InterviewSession.user_id == user_id,
                InterviewSession.position_id == position_id,
            )
            .order_by(Report.created_at.desc(), InterviewSession.id.desc())
            .limit(limit)
        )
    ).all()
    return [(row[0], row[1]) for row in rows]


def _weighted_content_score(
    scores: dict[str, float], weights: dict[str, float]
) -> float | None:
    numerator = 0.0
    denominator = 0.0
    for dimension in CONTENT_DIMENSIONS:
        if dimension not in scores:
            continue
        weight = float(weights.get(dimension, DEFAULT_WEIGHTS.get(dimension, 0.1)))
        numerator += scores[dimension] * weight
        denominator += weight
    if denominator <= 0:
        return None
    return round(numerator / denominator, 1)


async def _aggregate_skill_nodes(
    db: AsyncSession,
    reports: list[tuple[Report, InterviewSession]],
) -> list[dict]:
    session_ids = [session.id for _, session in reports]
    if not session_ids:
        return []
    weights = dict(DEFAULT_WEIGHTS)
    for report, _session in reports:
        report_weights = (report.dimension_scores or {}).get("weights") or {}
        if isinstance(report_weights, dict):
            weights.update(
                {
                    key: float(value)
                    for key, value in report_weights.items()
                    if isinstance(value, (int, float)) and not isinstance(value, bool)
                }
            )
            break

    rows = (
        await db.execute(
            select(
                InterviewTurn.id,
                InterviewTurn.session_id,
                InterviewTurn.question_id,
                Question.skill_node_id,
                SkillNode.name,
                SkillNode.parent_id,
                Evaluation.dimension,
                Evaluation.score,
            )
            .join(Evaluation, Evaluation.turn_id == InterviewTurn.id)
            .join(Question, InterviewTurn.question_id == Question.id)
            .join(SkillNode, Question.skill_node_id == SkillNode.id)
            .where(
                InterviewTurn.session_id.in_(session_ids),
                Evaluation.dimension.in_(CONTENT_DIMENSIONS),
            )
        )
    ).all()

    turns: dict[int, dict] = {}
    for row in rows:
        turn_id = int(row[0])
        entry = turns.setdefault(
            turn_id,
            {
                "session_id": int(row[1]),
                "question_id": row[2],
                "skill_node_id": int(row[3]),
                "skill_node_name": str(row[4]),
                "parent_id": row[5],
                "scores": {},
            },
        )
        entry["scores"][str(row[6])] = float(row[7])

    node_stats: dict[int, dict] = {}
    for entry in turns.values():
        content_score = _weighted_content_score(entry["scores"], weights)
        if content_score is None:
            continue
        node = node_stats.setdefault(
            entry["skill_node_id"],
            {
                "skill_node_id": entry["skill_node_id"],
                "skill_node_name": entry["skill_node_name"],
                "parent_id": entry["parent_id"],
                "scores": [],
                "sessions": set(),
                "questions": set(),
            },
        )
        node["scores"].append(content_score)
        node["sessions"].add(entry["session_id"])
        if entry["question_id"] is not None:
            node["questions"].add(int(entry["question_id"]))

    parent_ids = {node["parent_id"] for node in node_stats.values() if node["parent_id"]}
    parent_names: dict[int, str] = {}
    if parent_ids:
        parent_rows = (
            await db.execute(select(SkillNode.id, SkillNode.name).where(SkillNode.id.in_(parent_ids)))
        ).all()
        parent_names = {int(row[0]): str(row[1]) for row in parent_rows}

    aggregates: list[dict] = []
    for node in node_stats.values():
        values = node["scores"]
        if not values:
            continue
        avg_score = _round(sum(values) / len(values))
        loss_rate = _round(max(0.0, min(100.0, 100.0 - avg_score)))
        aggregates.append(
            {
                "skill_node_id": node["skill_node_id"],
                "skill_node_name": node["skill_node_name"],
                "parent_id": node["parent_id"],
                "parent_name": parent_names.get(node["parent_id"]) if node["parent_id"] else None,
                "avg_score": avg_score,
                "loss_rate": loss_rate,
                "turn_count": len(values),
                "question_count": len(node["questions"]),
                "sessions": sorted(node["sessions"]),
                # 样本量：该节点实际出现的已评轮次 / 场次，不等于诊断依据场次总数。
                "sample_turns": len(values),
                "sample_sessions": len(node["sessions"]),
            }
        )
    aggregates.sort(
        key=lambda item: (-item["loss_rate"], item["avg_score"], item["skill_node_id"])
    )
    return aggregates


def _dimension_stats(
    reports: list[tuple[Report, InterviewSession]],
) -> tuple[list[DimensionAverageOut], list[DimensionWeaknessOut]]:
    values: dict[str, list[float]] = defaultdict(list)
    sessions_by_dim: dict[str, set[int]] = defaultdict(set)
    peer_values: dict[str, list[float]] = defaultdict(list)

    for report, session in reports:
        scores = report.dimension_scores or {}
        for group in ("content", "expression"):
            group_scores = scores.get(group) or {}
            if not isinstance(group_scores, dict):
                continue
            for dimension, value in group_scores.items():
                if dimension not in ALL_DIMENSIONS:
                    continue
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    values[dimension].append(float(value))
                    sessions_by_dim[dimension].add(session.id)
        peer_dims = (report.peer_avg_snapshot or {}).get("dimensions") or {}
        if isinstance(peer_dims, dict):
            for dimension, value in peer_dims.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    peer_values[dimension].append(float(value))

    present = [dimension for dimension in ALL_DIMENSIONS if values.get(dimension)]
    averages = {
        dimension: _round(sum(values[dimension]) / len(values[dimension]))
        for dimension in present
    }
    overall_mean = _round(sum(averages.values()) / len(averages)) if averages else 0.0

    dimension_averages: list[DimensionAverageOut] = []
    weak_dimensions: list[DimensionWeaknessOut] = []
    for dimension in present:
        avg_score = averages[dimension]
        gap = round(avg_score - overall_mean, 1)
        below_mean = avg_score < overall_mean
        peer_avg = (
            _round(sum(peer_values[dimension]) / len(peer_values[dimension]))
            if peer_values.get(dimension)
            else None
        )
        group = "content" if dimension in CONTENT_DIMENSIONS else "expression"
        dimension_averages.append(
            DimensionAverageOut(
                dimension=dimension,
                group=group,
                avg_score=avg_score,
                peer_avg=peer_avg,
                overall_mean=overall_mean,
                gap=gap,
                below_mean=below_mean,
                sample_sessions=len(sessions_by_dim[dimension]),
            )
        )
        if below_mean:
            weak_dimensions.append(
                DimensionWeaknessOut(
                    dimension=dimension,
                    group=group,
                    avg_score=avg_score,
                    overall_mean=overall_mean,
                    gap=gap,
                    below_mean=True,
                    peer_avg=peer_avg,
                    sessions=sorted(sessions_by_dim[dimension]),
                    sample_sessions=len(sessions_by_dim[dimension]),
                )
            )

    order = {dimension: index for index, dimension in enumerate(ALL_DIMENSIONS)}
    weak_dimensions.sort(key=lambda item: (item.avg_score, order.get(item.dimension, 999)))
    return dimension_averages, weak_dimensions


async def _ensure_diagnosis(
    db: AsyncSession, user: User, position: Position
) -> tuple[Diagnosis, list[DimensionAverageOut], list[SkillNodeWeaknessOut], list[DimensionWeaknessOut]]:
    recent_reports = await _recent_reports(db, user.id, position.id)
    if len(recent_reports) < DIAGNOSIS_RECENT_SESSIONS:
        raise AppError(
            "INSUFFICIENT_EVALUATED_SESSIONS",
            f"需先完成至少 {DIAGNOSIS_RECENT_SESSIONS} 场已评估的「{position.name}」面试"
            f"（当前 {len(recent_reports)} 场），再生成短板诊断与练习计划",
            409,
        )
    basis_reports = list(reversed(recent_reports))
    basis_sessions = [session.id for _, session in basis_reports]

    node_aggregates = await _aggregate_skill_nodes(db, basis_reports)
    weak_node_dicts = node_aggregates[:3]
    dimension_averages, weak_dimension_models = _dimension_stats(basis_reports)
    weak_dimension_dicts = [item.model_dump() for item in weak_dimension_models]

    latest = (
        await db.execute(
            select(Diagnosis)
            .where(
                Diagnosis.user_id == user.id,
                Diagnosis.position_id == position.id,
            )
            .order_by(Diagnosis.generated_at.desc(), Diagnosis.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if (
        latest is not None
        and latest.based_on_sessions == basis_sessions
        and latest.weak_skill_nodes == weak_node_dicts
        and latest.weak_dimensions == weak_dimension_dicts
    ):
        diagnosis = latest
    else:
        diagnosis = Diagnosis(
            user_id=user.id,
            position_id=position.id,
            weak_skill_nodes=weak_node_dicts,
            weak_dimensions=weak_dimension_dicts,
            based_on_sessions=basis_sessions,
            generated_at=_utcnow(),
        )
        db.add(diagnosis)
        await db.flush()
        await _audit(
            db,
            user.id,
            "feedback_diagnosis_generate",
            {
                "diagnosis_id": diagnosis.id,
                "position_id": position.id,
                "based_on_sessions": basis_sessions,
                "weak_skill_node_ids": [item["skill_node_id"] for item in weak_node_dicts],
                "weak_dimensions": [item["dimension"] for item in weak_dimension_dicts],
            },
        )
        await db.commit()
        await db.refresh(diagnosis)

    weak_nodes = [SkillNodeWeaknessOut.model_validate(item) for item in diagnosis.weak_skill_nodes]
    weak_dims = [DimensionWeaknessOut.model_validate(item) for item in diagnosis.weak_dimensions]
    return diagnosis, dimension_averages, weak_nodes, weak_dims


async def get_diagnosis(
    db: AsyncSession, user: User, position_id: int | None
) -> DiagnosisOut:
    _require_student(user)
    position = await _resolve_position(db, user, position_id)
    diagnosis, dimension_averages, weak_nodes, weak_dims = await _ensure_diagnosis(
        db, user, position
    )
    sessions_text = "、".join(f"#{sid}" for sid in diagnosis.based_on_sessions)
    note = (
        f"基于本人「{position.name}」最近 {len(diagnosis.based_on_sessions)} 场已评估面试"
        f"（依据场次 {sessions_text}）聚合：技能节点失分率 = 100 − 该节点已评作答轮次内容得分均值"
        "（内容 4 维按岗位权重归一），取失分率前 3 节点；维度均值为依据场次各维度得分均值，"
        "低于本人各维度总均值的维度列为短板；文字场次无语音数据，表达 3 维仅统计含语音数据的场次。"
        "每个短板节点标注样本量 sample_turns（该节点已评轮次）与 sample_sessions"
        "（该节点实际出现的场次）：节点可能只在依据场次中的部分场次出现，"
        "其失分率只按该节点实际样本计算，不代表全部依据场次均出现该节点。"
    )
    return DiagnosisOut(
        id=diagnosis.id,
        position_id=position.id,
        position_name=position.name,
        position_code=position.code,
        based_on_sessions=list(diagnosis.based_on_sessions or []),
        weak_skill_nodes=weak_nodes,
        weak_dimensions=weak_dims,
        dimension_averages=dimension_averages,
        generated_at=diagnosis.generated_at,
        note=note,
    )


def _node_sample(node: SkillNodeWeaknessOut) -> tuple[int, int]:
    """节点样本量（轮次, 场次）；旧诊断无 sample_* 字段时按 turn_count/sessions 兜底。"""
    sample_turns = node.sample_turns or node.turn_count
    sample_sessions = node.sample_sessions or len(node.sessions)
    return sample_turns, sample_sessions


def _fill_reason(
    resource: Resource,
    node_name: str,
    sample_sessions: int,
    sample_turns: int,
    loss_rate: float,
) -> str:
    # recent_sessions 占位符填该节点实际出现的场次（而非诊断依据场次总数），
    # 避免节点只出现 1 轮时文案误称"最近 2 场"；末尾再标注完整样本量。
    template = resource.reason_template or (
        "你在「{skill_node}」节点最近 {recent_sessions} 场面试中的失分率为 "
        "{failure_rate}%，建议通过本资源针对性补强。"
    )
    try:
        text = template.format(
            skill_node=node_name,
            recent_sessions=sample_sessions,
            failure_rate=f"{loss_rate:.1f}",
        )
    except (KeyError, IndexError, ValueError):
        text = (
            f"你在「{node_name}」节点最近 {sample_sessions} 场面试中的失分率为 "
            f"{loss_rate:.1f}%，建议通过本资源针对性补强。"
        )
    return f"{text}（该节点样本：{sample_sessions} 场、{sample_turns} 轮已评作答。）"


async def get_recommendations(
    db: AsyncSession, user: User, position_id: int | None
) -> RecommendationsOut:
    _require_student(user)
    position = await _resolve_position(db, user, position_id)
    diagnosis, _dimension_averages, weak_nodes, weak_dims = await _ensure_diagnosis(
        db, user, position
    )
    node_ids = [node.skill_node_id for node in weak_nodes]
    resources_by_node: dict[int, list[Resource]] = defaultdict(list)
    if node_ids:
        rows = list(
            (
                await db.scalars(
                    select(Resource)
                    .where(Resource.skill_node_id.in_(node_ids))
                    .order_by(Resource.skill_node_id, Resource.id)
                )
            ).all()
        )
        for resource in rows:
            resources_by_node[resource.skill_node_id].append(resource)

    recommendations: list[SkillNodeRecommendationOut] = []
    for node in weak_nodes:
        sample_turns, sample_sessions = _node_sample(node)
        items: list[ResourceRecommendationOut] = []
        for resource in resources_by_node.get(node.skill_node_id, []):
            items.append(
                ResourceRecommendationOut(
                    resource_id=resource.id,
                    title=resource.title,
                    type=resource.type,
                    url=resource.url,
                    content=resource.content,
                    reason=_fill_reason(
                        resource,
                        node.skill_node_name,
                        sample_sessions,
                        sample_turns,
                        node.loss_rate,
                    ),
                )
            )
        recommendations.append(
            SkillNodeRecommendationOut(
                skill_node_id=node.skill_node_id,
                skill_node_name=node.skill_node_name,
                avg_score=node.avg_score,
                loss_rate=node.loss_rate,
                turn_count=node.turn_count,
                sessions=node.sessions,
                sample_turns=sample_turns,
                sample_sessions=sample_sessions,
                resources=items,
            )
        )
    return RecommendationsOut(
        position_id=position.id,
        position_name=position.name,
        position_code=position.code,
        based_on_sessions=list(diagnosis.based_on_sessions or []),
        generated_at=diagnosis.generated_at,
        weak_skill_nodes=weak_nodes,
        weak_dimensions=weak_dims,
        recommendations=recommendations,
        note=(
            "资源推荐仅按短板节点从 resources 资源池匹配；推荐理由中的场次与失分率来自"
            "该节点在依据场次中的实际样本（sample_sessions 场、sample_turns 轮）的真实聚合结果，"
            "不使用模板数字或编造数据。"
        ),
    )


async def _load_plan_out(db: AsyncSession, plan: PracticePlan, position: Position) -> PlanOut:
    rows = (
        await db.execute(
            select(PlanTask, SkillNode.name, Resource.title, Resource.type)
            .join(SkillNode, PlanTask.skill_node_id == SkillNode.id)
            .outerjoin(Resource, PlanTask.resource_id == Resource.id)
            .where(PlanTask.plan_id == plan.id)
            .order_by(PlanTask.due_date, PlanTask.id)
        )
    ).all()
    today = _today()
    tasks: list[PlanTaskOut] = []
    done_count = 0
    overdue_count = 0
    for task, node_name, resource_title, resource_type in rows:
        done = task.done_at is not None
        overdue = (not done) and task.due_date < today
        overdue_days = (today - task.due_date).days if overdue else 0
        if done:
            done_count += 1
        if overdue:
            overdue_count += 1
        tasks.append(
            PlanTaskOut(
                id=task.id,
                plan_id=task.plan_id,
                skill_node_id=task.skill_node_id,
                skill_node_name=str(node_name),
                title=task.title,
                resource_id=task.resource_id,
                resource_title=resource_title,
                resource_type=resource_type,
                due_date=task.due_date,
                done_at=task.done_at,
                done=done,
                is_overdue=overdue,
                overdue_days=overdue_days,
            )
        )
    total = len(tasks)
    remaining = total - done_count
    progress = round(done_count / total * 100, 1) if total else 0.0
    return PlanOut(
        id=plan.id,
        user_id=plan.user_id,
        position_id=plan.position_id,
        position_name=position.name,
        position_code=position.code,
        week_start=plan.week_start,
        week_end=plan.week_start + timedelta(days=6),
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        tasks=tasks,
        summary=PlanSummaryOut(
            total=total,
            done_count=done_count,
            remaining_count=remaining,
            overdue_count=overdue_count,
            progress_percent=progress,
        ),
    )


async def get_plan(
    db: AsyncSession, user: User, position_id: int | None
) -> PlanOut:
    _require_student(user)
    position = await _resolve_position(db, user, position_id)
    plan = (
        await db.execute(
            select(PracticePlan)
            .where(
                PracticePlan.user_id == user.id,
                PracticePlan.position_id == position.id,
            )
            .order_by(PracticePlan.week_start.desc(), PracticePlan.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if plan is None:
        raise AppError("PLAN_NOT_FOUND", "尚未生成练习计划，请先生成一周练习计划", 404)
    return await _load_plan_out(db, plan, position)


async def create_plan(
    db: AsyncSession,
    user: User,
    position_id: int | None,
    regenerate: bool = False,
) -> PlanOut:
    _require_student(user)
    position = await _resolve_position(db, user, position_id)
    diagnosis, _dimension_averages, weak_nodes, _weak_dims = await _ensure_diagnosis(
        db, user, position
    )
    # 计划从生成日起排 7 天（生成日 .. 生成日+6），不再对齐到周一~周日；
    # PracticePlan.week_start 存生成日，week_end = week_start + 6。
    today = _today()
    week_start = today
    existing_plans = list(
        (
            await db.scalars(
                select(PracticePlan)
                .where(
                    PracticePlan.user_id == user.id,
                    PracticePlan.position_id == position.id,
                )
                .order_by(PracticePlan.week_start.desc(), PracticePlan.id.desc())
            )
        ).all()
    )
    covering = next(
        (
            plan
            for plan in existing_plans
            if plan.week_start <= today <= plan.week_start + timedelta(days=6)
        ),
        None,
    )
    if covering is not None and not regenerate:
        return await _load_plan_out(db, covering, position)
    if not weak_nodes:
        # 先校验可生成再删旧计划，避免 regenerate 失败时把旧计划也删掉。
        raise AppError("NO_WEAK_NODES", "当前没有可用于生成计划的短板节点", 409)
    deleted_plan_ids: list[int] = []
    if regenerate:
        # 只删覆盖今天的旧计划（即本会被直接返回的那份），过期历史计划保留。
        deleted_plan_ids = [
            plan.id
            for plan in existing_plans
            if plan.week_start <= today <= plan.week_start + timedelta(days=6)
        ]
    if deleted_plan_ids:
        await db.execute(
            delete(PlanTask).where(PlanTask.plan_id.in_(deleted_plan_ids))
        )
        await db.execute(
            delete(PracticePlan).where(PracticePlan.id.in_(deleted_plan_ids))
        )
        await db.flush()

    node_ids = [node.skill_node_id for node in weak_nodes]
    resources = list(
        (
            await db.scalars(
                select(Resource)
                .where(Resource.skill_node_id.in_(node_ids))
                .order_by(Resource.id)
            )
        ).all()
    )
    resource_by_node: dict[int, Resource] = {}
    for resource in resources:
        resource_by_node.setdefault(resource.skill_node_id, resource)

    tasks_spec: list[tuple[int, str, int | None]] = []
    pass_index = 0
    while len(tasks_spec) < 7:
        for node in weak_nodes:
            resource = resource_by_node.get(node.skill_node_id)
            for template_index in range(PLAN_TEMPLATE_COUNT):
                if len(tasks_spec) >= 14:
                    break
                templates = (
                    PLAN_TASK_TEMPLATES
                    if resource is not None
                    else PLAN_TASK_TEMPLATES_NO_RESOURCE
                )
                template = templates[template_index]
                title = template.format(
                    node_name=node.skill_node_name,
                    resource_title=resource.title if resource is not None else "",
                )
                if pass_index > 0:
                    title = f"{title}（第 {pass_index + 1} 轮强化）"
                tasks_spec.append((node.skill_node_id, title, resource.id if resource else None))
        pass_index += 1
        if len(weak_nodes) * PLAN_TEMPLATE_COUNT >= 14:
            break
        if pass_index > 4:
            break
    tasks_spec = tasks_spec[: max(7, min(14, len(tasks_spec)))]
    if len(tasks_spec) < 7:
        # 弱节点不足 3 个时，按模板补足到 7 项，保证一周每天至少 1 项
        counter = 0
        while len(tasks_spec) < 7:
            node = weak_nodes[counter % len(weak_nodes)]
            resource = resource_by_node.get(node.skill_node_id)
            template = (
                PLAN_TASK_TEMPLATES if resource is not None else PLAN_TASK_TEMPLATES_NO_RESOURCE
            )[counter % PLAN_TEMPLATE_COUNT]
            title = template.format(
                node_name=node.skill_node_name,
                resource_title=resource.title if resource is not None else "",
            )
            tasks_spec.append((node.skill_node_id, title, resource.id if resource else None))
            counter += 1

    week_days: list[list[tuple[int, str, int | None]]] = [[] for _ in range(7)]
    for index, spec in enumerate(tasks_spec):
        if index < 7:
            day = index
        else:
            day = (index - 7) % 7
            guard = 0
            while len(week_days[day]) >= 2 and guard < 7:
                day = (day + 1) % 7
                guard += 1
        if len(week_days[day]) < 2:
            week_days[day].append(spec)

    now = _utcnow()
    plan = PracticePlan(
        user_id=user.id,
        position_id=position.id,
        week_start=week_start,
        created_at=now,
        updated_at=now,
    )
    db.add(plan)
    await db.flush()
    for day_index, day_specs in enumerate(week_days):
        due_date = week_start + timedelta(days=day_index)
        for node_id, title, resource_id in day_specs:
            db.add(
                PlanTask(
                    plan_id=plan.id,
                    skill_node_id=node_id,
                    title=title,
                    resource_id=resource_id,
                    due_date=due_date,
                )
            )
    await _audit(
        db,
        user.id,
        "feedback_plan_create",
        {
            "plan_id": plan.id,
            "position_id": position.id,
            "week_start": week_start.isoformat(),
            "week_end": (week_start + timedelta(days=6)).isoformat(),
            "regenerate": regenerate,
            "deleted_plan_ids": deleted_plan_ids,
            "task_count": sum(len(day) for day in week_days),
            "diagnosis_id": diagnosis.id,
            "based_on_sessions": list(diagnosis.based_on_sessions or []),
        },
    )
    await db.commit()
    await db.refresh(plan)
    return await _load_plan_out(db, plan, position)


async def update_plan_task(
    db: AsyncSession, user: User, task_id: int, done: bool
) -> PlanTaskOut:
    _require_student(user)
    row = (
        await db.execute(
            select(PlanTask, PracticePlan, Position)
            .join(PracticePlan, PlanTask.plan_id == PracticePlan.id)
            .join(Position, PracticePlan.position_id == Position.id)
            .where(PlanTask.id == task_id)
        )
    ).first()
    if row is None:
        raise AppError("TASK_NOT_FOUND", "练习任务不存在", 404)
    task, plan, position = row
    if plan.user_id != user.id:
        raise AppError("FORBIDDEN", "无权修改该练习任务", 403)
    now = _utcnow()
    task.done_at = now if done else None
    plan.updated_at = now
    await _audit(
        db,
        user.id,
        "feedback_task_update",
        {"plan_id": plan.id, "task_id": task.id, "done": done},
    )
    await db.commit()
    plan_out = await _load_plan_out(db, plan, position)
    for item in plan_out.tasks:
        if item.id == task.id:
            return item
    raise AppError("TASK_NOT_FOUND", "练习任务不存在", 404)


async def get_growth(
    db: AsyncSession, user: User, position_id: int | None
) -> GrowthOut:
    _require_student(user)
    position = await _resolve_position(db, user, position_id)
    rows = (
        await db.execute(
            select(Report, InterviewSession)
            .join(InterviewSession, Report.session_id == InterviewSession.id)
            .where(
                InterviewSession.user_id == user.id,
                InterviewSession.position_id == position.id,
            )
            .order_by(Report.created_at.asc(), InterviewSession.id.asc())
        )
    ).all()
    series: list[GrowthSessionOut] = []
    for report, session in rows:
        scores = report.dimension_scores or {}
        content = {
            str(key): float(value)
            for key, value in (scores.get("content") or {}).items()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        }
        expression = {
            str(key): float(value)
            for key, value in (scores.get("expression") or {}).items()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        }
        content_score = scores.get("content_score")
        expression_score = scores.get("expression_score")
        series.append(
            GrowthSessionOut(
                session_id=session.id,
                mode=session.mode,
                difficulty=session.difficulty,
                total_score=float(report.total_score),
                grade=report.grade,
                evaluated_at=report.created_at,
                is_retest_of=session.is_retest_of,
                content=content,
                expression=expression,
                content_score=(
                    float(content_score) if isinstance(content_score, (int, float)) else None
                ),
                expression_score=(
                    float(expression_score)
                    if isinstance(expression_score, (int, float))
                    else None
                ),
            )
        )

    labels = list(ALL_DIMENSIONS)
    if not series:
        radar = GrowthRadarOut(labels=labels)
        note = "暂无已评估场次，完成面试并生成评估报告后展示成长曲线与雷达对比。"
    else:
        first = series[0]
        latest = series[-1]

        def values_for(item: GrowthSessionOut) -> dict[str, float | None]:
            values: dict[str, float | None] = {}
            for dimension in CONTENT_DIMENSIONS:
                values[dimension] = item.content.get(dimension)
            for dimension in EXPRESSION_DIMENSIONS:
                values[dimension] = item.expression.get(dimension)
            return values

        first_values = values_for(first)
        latest_values = values_for(latest)
        active = [
            dimension
            for dimension in labels
            if first_values.get(dimension) is not None
            and latest_values.get(dimension) is not None
        ]
        expression_both = all(
            first_values.get(dimension) is not None
            and latest_values.get(dimension) is not None
            for dimension in EXPRESSION_DIMENSIONS
        )
        radar = GrowthRadarOut(
            labels=labels,
            active_dimensions=active,
            first=RadarSnapshotOut(
                session_id=first.session_id,
                label="首场",
                total_score=first.total_score,
                values=first_values,
            ),
            latest=RadarSnapshotOut(
                session_id=latest.session_id,
                label="最近",
                total_score=latest.total_score,
                values=latest_values,
            ),
            expression_available_both=expression_both,
        )
        note = (
            "成长曲线统计本人该岗位全部已评估场次（按评估时间升序），纵轴为综合总分（0–100）；"
            "雷达图叠加首场与最近场各维度得分，仅绘制首场与最近场均存在数值的维度；"
            "文字作答场次无语音数据，表达 3 维为空，不补零。"
        )
    return GrowthOut(
        position_id=position.id,
        position_name=position.name,
        position_code=position.code,
        series=series,
        radar=radar,
        note=note,
    )


async def _load_owned_session(
    db: AsyncSession, session_id: int, user: User
) -> InterviewSession:
    _require_student(user)
    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise AppError("SESSION_NOT_FOUND", "面试记录不存在", 404)
    if session.user_id != user.id:
        raise AppError("FORBIDDEN", "无权访问该面试记录", 403)
    return session


def _match_level(
    candidate: dict, node_id: int | None, category: str | None, difficulty: int | None
) -> tuple[int, str] | None:
    same_node = node_id is not None and candidate["skill_node_id"] == node_id
    same_category = category is not None and candidate["category"] == category
    same_difficulty = difficulty is not None and candidate["difficulty"] == difficulty
    if same_node and same_difficulty:
        return 1, "same_node_difficulty"
    if same_node:
        return 2, "same_node"
    if same_category and same_difficulty:
        return 3, "same_category_difficulty"
    if same_category:
        return 4, "same_category"
    return 5, "any"


async def _build_parallel_plan(
    db: AsyncSession, pre_session: InterviewSession
) -> tuple[list[dict], list[ParallelQuestionOut]]:
    pre_plan = pre_session.question_plan or []
    if not pre_plan:
        raise AppError("EMPTY_PRE_PLAN", "前测没有可用的题目计划，无法创建复测", 409)
    rows = (
        await db.execute(
            select(Question, SkillNode.name)
            .join(SkillNode, Question.skill_node_id == SkillNode.id)
            .where(Question.position_id == pre_session.position_id)
            .order_by(Question.id)
        )
    ).all()
    candidates: list[dict] = []
    by_id: dict[int, dict] = {}
    for question, node_name in rows:
        item = {
            "question_id": question.id,
            "skill_node_id": question.skill_node_id,
            "skill_node_name": str(node_name),
            "category": question.category,
            "difficulty": question.difficulty,
            "stem": question.stem,
            "reference_points": list(question.reference_points or []),
            "followup_hints": list(question.followup_hints or []),
        }
        candidates.append(item)
        by_id[question.id] = item
    pre_question_ids = {
        int(item.get("question_id"))
        for item in pre_plan
        if item.get("question_id") is not None
    }
    # 历史复测已用题：该用户此前所有复测场（is_retest_of 非空）的题目计划，
    # 本次平行题优先排除，避免多次复测反复抽到同一批平行题。
    history_plans = list(
        (
            await db.scalars(
                select(InterviewSession.question_plan).where(
                    InterviewSession.user_id == pre_session.user_id,
                    InterviewSession.position_id == pre_session.position_id,
                    InterviewSession.is_retest_of.is_not(None),
                )
            )
        ).all()
    )
    history_used: Counter[int] = Counter()
    for plan in history_plans:
        for item in plan or []:
            if isinstance(item, dict) and item.get("question_id") is not None:
                history_used[int(item["question_id"])] += 1
    retest_round = len(history_plans)

    def _rotation_key(candidate_id: int, pre_question_id: int) -> int:
        # hash 轮换：同匹配等级/难度差内按种子打散，不再固定取最小 id；
        # 种子含用户、前测场、轮次与前测题，换一场/一轮即换一批平行题，
        # 同一请求内结果确定可复现。
        seed = (
            f"{pre_session.user_id}:{pre_session.id}:{retest_round}:"
            f"{pre_question_id}:{candidate_id}"
        )
        return int(hashlib.sha256(seed.encode()).hexdigest()[:16], 16)

    chosen_ids: set[int] = set()
    post_plan: list[dict] = []
    parallel: list[ParallelQuestionOut] = []

    for pre_item in pre_plan:
        pre_question_id = int(pre_item.get("question_id") or 0)
        pre_meta = by_id.get(pre_question_id)
        pre_node_id = pre_item.get("skill_node_id")
        if pre_node_id is None and pre_meta is not None:
            pre_node_id = pre_meta["skill_node_id"]
        pre_node_name = (
            pre_meta["skill_node_name"]
            if pre_meta is not None
            else pre_item.get("skill_node_name")
        )
        pre_category = pre_item.get("category") or (
            pre_meta["category"] if pre_meta is not None else None
        )
        pre_difficulty = pre_item.get("difficulty") or (
            pre_meta["difficulty"] if pre_meta is not None else None
        )
        pre_stem = pre_item.get("stem") or (pre_meta["stem"] if pre_meta is not None else "")

        best: tuple[tuple[int, int, int, int], dict, str, str] | None = None
        # 两趟：第一趟排除历史复测已用题；仅当可用池耗尽（无任何候选）时
        # 第二趟才允许复用历史题，并按历史使用次数升序轮换，避免复测直接失败。
        for allow_history in (False, True):
            for candidate in candidates:
                candidate_id = candidate["question_id"]
                if candidate_id in chosen_ids or candidate_id in pre_question_ids:
                    continue
                if not allow_history and candidate_id in history_used:
                    continue
                match = _match_level(
                    candidate,
                    int(pre_node_id) if pre_node_id is not None else None,
                    str(pre_category) if pre_category is not None else None,
                    int(pre_difficulty) if pre_difficulty is not None else None,
                )
                if match is None:
                    continue
                level, match_code = match
                diff_gap = (
                    abs(candidate["difficulty"] - int(pre_difficulty))
                    if pre_difficulty is not None
                    else 0
                )
                key = (
                    level,
                    diff_gap,
                    history_used.get(candidate_id, 0),
                    _rotation_key(candidate_id, pre_question_id),
                )
                if best is None or key < best[0]:
                    best = (
                        key,
                        candidate,
                        match_code,
                        RETEST_MATCH_LABELS.get(match_code, match_code),
                    )
            if best is not None:
                break
        if best is None:
            raise AppError(
                "INSUFFICIENT_QUESTIONS",
                "题库中可用于平行复测的题目不足，请减少前测题量或补充题库",
                400,
            )
        _key, candidate, match_code, match_label = best
        chosen_ids.add(candidate["question_id"])
        post_plan.append(
            {
                "question_id": candidate["question_id"],
                "skill_node_id": candidate["skill_node_id"],
                "category": candidate["category"],
                "difficulty": candidate["difficulty"],
                "stem": candidate["stem"],
                "reference_points": candidate["reference_points"],
                "followup_hints": candidate["followup_hints"],
                "pre_question_id": pre_question_id,
                "parallel_match": match_code,
                "parallel_match_label": match_label,
            }
        )
        parallel.append(
            ParallelQuestionOut(
                pre_question_id=pre_question_id,
                pre_stem=str(pre_stem),
                pre_skill_node_id=int(pre_node_id) if pre_node_id is not None else None,
                pre_skill_node_name=str(pre_node_name) if pre_node_name else None,
                pre_category=str(pre_category) if pre_category else None,
                pre_difficulty=int(pre_difficulty) if pre_difficulty is not None else None,
                post_question_id=candidate["question_id"],
                post_stem=candidate["stem"],
                post_skill_node_id=candidate["skill_node_id"],
                post_skill_node_name=candidate["skill_node_name"],
                post_category=candidate["category"],
                post_difficulty=candidate["difficulty"],
                match=match_code,
                match_label=match_label,
            )
        )
    return post_plan, parallel


async def create_retest(
    db: AsyncSession, user: User, pre_session_id: int
) -> RetestCreateOut:
    pre_session = await _load_owned_session(db, pre_session_id, user)
    pre_report = await db.scalar(select(Report).where(Report.session_id == pre_session.id))
    if pre_report is None:
        raise AppError(
            "PRE_NOT_EVALUATED",
            "前测尚未生成评估报告，请先完成前测评估再创建复测",
            409,
        )
    position = await db.get(Position, pre_session.position_id)
    if position is None or not position.is_active:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在或已停用", 404)
    post_plan, parallel = await _build_parallel_plan(db, pre_session)

    now = _utcnow()
    session = InterviewSession(
        user_id=user.id,
        position_id=position.id,
        mode=pre_session.mode,
        difficulty=pre_session.difficulty,
        question_count=len(post_plan),
        duration_limit=pre_session.duration_limit,
        interviewer_style=pre_session.interviewer_style,
        status="in_progress",
        started_at=now,
        is_retest_of=pre_session.id,
        question_plan=post_plan,
        current_question_index=0,
        opening_text=None,
        degraded_events=[],
    )
    db.add(session)
    await db.flush()
    session.opening_text = await interview_service._generate_opening(db, user.id, session, position)
    first_turn = InterviewTurn(
        session_id=session.id,
        question_id=post_plan[0]["question_id"],
        question_index=0,
        turn_index=0,
        is_followup=False,
        question_text=post_plan[0]["stem"],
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
            "difficulty": pre_session.difficulty,
            "question_count": len(post_plan),
            "duration_limit": pre_session.duration_limit,
            "interviewer_style": pre_session.interviewer_style,
            "mode": pre_session.mode,
            "question_ids": [item["question_id"] for item in post_plan],
            "is_retest_of": pre_session.id,
            "degraded_events": list(session.degraded_events or []),
        },
    )
    await _audit(
        db,
        user.id,
        "feedback_retest_create",
        {
            "pre_session_id": pre_session.id,
            "post_session_id": session.id,
            "position_id": position.id,
            "parallel_questions": [item.model_dump() for item in parallel],
        },
    )
    await db.commit()
    detail = await interview_service.get_session_detail(db, session.id, user)
    return RetestCreateOut(
        pre_session_id=pre_session.id,
        session=detail,
        parallel_questions=parallel,
    )


def _comparison(pre: float | None, post: float | None) -> ScoreComparisonOut:
    if pre is None or post is None:
        return ScoreComparisonOut(pre_score=pre, post_score=post, delta=None, improved=None)
    delta = round(float(post) - float(pre), 1)
    return ScoreComparisonOut(
        pre_score=round(float(pre), 1),
        post_score=round(float(post), 1),
        delta=delta,
        improved=delta > 0,
    )


def _dimension_value(scores: dict, dimension: str) -> float | None:
    for group in ("content", "expression"):
        group_scores = scores.get(group) or {}
        if isinstance(group_scores, dict) and dimension in group_scores:
            value = group_scores[dimension]
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return float(value)
    return None


async def compare_retest(
    db: AsyncSession, user: User, pre_session_id: int, post_session_id: int
) -> RetestCompareOut:
    pre_session = await _load_owned_session(db, pre_session_id, user)
    post_session = await _load_owned_session(db, post_session_id, user)
    if post_session.is_retest_of != pre_session.id:
        raise AppError(
            "NOT_A_RETEST_PAIR",
            "所选两场面试不构成复测关系：后测必须由该前测通过复测接口创建",
            400,
        )
    if post_session.position_id != pre_session.position_id:
        raise AppError("NOT_A_RETEST_PAIR", "前测与后测必须属于同一岗位", 400)
    pre_report = await db.scalar(select(Report).where(Report.session_id == pre_session.id))
    post_report = await db.scalar(select(Report).where(Report.session_id == post_session.id))
    if pre_report is None or post_report is None:
        missing = "前测" if pre_report is None else "后测"
        raise AppError(
            "RETEST_NOT_EVALUATED",
            f"{missing}尚未生成评估报告，请先完成前测与后测的评估后再对比",
            409,
        )
    position = await db.get(Position, pre_session.position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)

    pre_scores = pre_report.dimension_scores or {}
    post_scores = post_report.dimension_scores or {}

    def _score_value(scores: dict, key: str) -> float | None:
        value = scores.get(key)
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    dimensions: list[DimensionDeltaOut] = []
    for dimension in ALL_DIMENSIONS:
        group = "content" if dimension in CONTENT_DIMENSIONS else "expression"
        pre_value = _dimension_value(pre_scores, dimension)
        post_value = _dimension_value(post_scores, dimension)
        comp = _comparison(pre_value, post_value)
        dimensions.append(
            DimensionDeltaOut(
                dimension=dimension,
                group=group,
                pre_score=comp.pre_score,
                post_score=comp.post_score,
                delta=comp.delta,
                improved=comp.improved,
            )
        )

    parallel: list[ParallelQuestionOut] = []
    post_plan = post_session.question_plan or []
    pre_plan = pre_session.question_plan or []
    pre_meta = {
        int(item.get("question_id")): item
        for item in pre_plan
        if item.get("question_id") is not None
    }
    missing_ids: set[int] = set()
    for item in post_plan:
        if item.get("pre_question_id") is not None:
            pre_id = int(item["pre_question_id"])
            if pre_id not in pre_meta:
                missing_ids.add(pre_id)
            if item.get("skill_node_id") is not None:
                missing_ids.add(int(item["skill_node_id"]))
    node_names: dict[int, str] = {}
    if missing_ids:
        node_rows = (
            await db.execute(select(SkillNode.id, SkillNode.name).where(SkillNode.id.in_(missing_ids)))
        ).all()
        node_names = {int(row[0]): str(row[1]) for row in node_rows}
    post_nodes: set[int] = {
        int(item["skill_node_id"])
        for item in post_plan
        if item.get("skill_node_id") is not None
    }
    if post_nodes - set(node_names):
        node_rows = (
            await db.execute(
                select(SkillNode.id, SkillNode.name).where(SkillNode.id.in_(post_nodes - set(node_names)))
            )
        ).all()
        node_names.update({int(row[0]): str(row[1]) for row in node_rows})

    for item in post_plan:
        if item.get("pre_question_id") is None:
            continue
        pre_id = int(item["pre_question_id"])
        pre_item = pre_meta.get(pre_id) or {}
        pre_node_id = pre_item.get("skill_node_id")
        post_node_id = item.get("skill_node_id")
        match_code = str(item.get("parallel_match") or "any")
        parallel.append(
            ParallelQuestionOut(
                pre_question_id=pre_id,
                pre_stem=str(pre_item.get("stem") or ""),
                pre_skill_node_id=int(pre_node_id) if pre_node_id is not None else None,
                pre_skill_node_name=node_names.get(int(pre_node_id)) if pre_node_id is not None else None,
                pre_category=pre_item.get("category"),
                pre_difficulty=pre_item.get("difficulty"),
                post_question_id=int(item.get("question_id") or 0),
                post_stem=str(item.get("stem") or ""),
                post_skill_node_id=int(post_node_id) if post_node_id is not None else None,
                post_skill_node_name=node_names.get(int(post_node_id)) if post_node_id is not None else None,
                post_category=item.get("category"),
                post_difficulty=item.get("difficulty"),
                match=match_code,
                match_label=str(
                    item.get("parallel_match_label")
                    or RETEST_MATCH_LABELS.get(match_code, match_code)
                ),
            )
        )

    notes = [
        "复测场与前测场为同岗位、同难度档、同题量、同作答模式；题目按“同节点同难度不同题”优先匹配，"
        "同节点无第二题时依次回退为同节点（难度相近）、同类别同难度、同类别（难度相近）、岗位内其他题目。",
        "提升幅度 = 后测得分 − 前测得分；可能包含练习效应（对题型与评分口径的熟悉、重复作答）与测量误差"
        "（评分模型/规则波动、题目难度差异等），应结合多场表现与逐题评分依据解读，不能视为真实能力变化的唯一证据。",
    ]
    if not (
        pre_scores.get("expression_available") and post_scores.get("expression_available")
    ):
        notes.append("前测或后测为文字作答（标注「无语音数据」），表达 3 维不计算提升幅度，仅比较内容 4 维。")
    return RetestCompareOut(
        pre_session_id=pre_session.id,
        post_session_id=post_session.id,
        position_id=position.id,
        position_name=position.name,
        mode=post_session.mode,
        difficulty=post_session.difficulty,
        question_count=post_session.question_count,
        pre_total_score=float(pre_report.total_score),
        post_total_score=float(post_report.total_score),
        pre_grade=pre_report.grade,
        post_grade=post_report.grade,
        pre_evaluated_at=pre_report.updated_at or pre_report.created_at,
        post_evaluated_at=post_report.updated_at or post_report.created_at,
        total=_comparison(pre_report.total_score, post_report.total_score),
        content=_comparison(
            _score_value(pre_scores, "content_score"),
            _score_value(post_scores, "content_score"),
        ),
        expression=_comparison(
            _score_value(pre_scores, "expression_score"),
            _score_value(post_scores, "expression_score"),
        ),
        dimensions=dimensions,
        parallel_questions=parallel,
        notes=notes,
    )
