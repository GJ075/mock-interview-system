from collections import Counter, defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.errors import AppError
from app.db.models import Diagnosis, InterviewSession, Report, User, UserRole
from app.db.session import get_db
from app.schemas.common import (
    TeacherClassSummary,
    TeacherCommonWeaknessOut,
    TeacherWeakDimensionOut,
)

router = APIRouter(prefix="/teacher", tags=["teacher"])


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


@router.get("/class-summary", response_model=TeacherClassSummary)
async def get_class_summary(
    current_user: User = Depends(require_roles(UserRole.teacher.value)),
    db: AsyncSession = Depends(get_db),
) -> TeacherClassSummary:
    if not current_user.class_name:
        raise AppError("CLASS_NOT_ASSIGNED", "教师账号未绑定班级", 400)

    rows = (
        await db.execute(
            select(User.major, func.count(User.id))
            .where(
                User.role == UserRole.student.value,
                User.class_name == current_user.class_name,
            )
            .group_by(User.major)
        )
    ).all()
    major_breakdown = {(major or "未填写"): int(count) for major, count in rows}

    student_ids = list(
        (
            await db.scalars(
                select(User.id).where(
                    User.role == UserRole.student.value,
                    User.class_name == current_user.class_name,
                )
            )
        ).all()
    )
    if not student_ids:
        # 空班级：平均分为 null、计数为 0、短板为空列表，不报错。
        return TeacherClassSummary(
            class_name=current_user.class_name,
            student_count=0,
            major_breakdown=dict(sorted(major_breakdown.items())),
            average_score=None,
            evaluated_student_count=0,
            evaluated_report_count=0,
            common_weaknesses=[],
            weakest_dimensions=[],
        )

    report_rows = (
        await db.execute(
            select(Report, InterviewSession.user_id)
            .join(InterviewSession, Report.session_id == InterviewSession.id)
            .where(InterviewSession.user_id.in_(student_ids))
            .order_by(Report.created_at.desc(), Report.id.desc())
        )
    ).all()
    reports = [(row[0], int(row[1])) for row in report_rows]

    average_score = (
        round(sum(float(report.total_score) for report, _ in reports) / len(reports), 1)
        if reports
        else None
    )
    evaluated_student_count = len({user_id for _, user_id in reports})

    # 维度均分最低 3 维（全班全部报告的 content/expression 维度聚合）。
    dimension_values: dict[str, list[float]] = defaultdict(list)
    for report, _ in reports:
        scores = report.dimension_scores or {}
        if not isinstance(scores, dict):
            continue
        for group in ("content", "expression"):
            group_scores = scores.get(group) or {}
            if not isinstance(group_scores, dict):
                continue
            for dimension, value in group_scores.items():
                if _is_number(value):
                    dimension_values[str(dimension)].append(float(value))
    weakest_dimensions = [
        TeacherWeakDimensionOut(
            dimension=dimension,
            avg_score=round(sum(values) / len(values), 1),
            sample_count=len(values),
        )
        for dimension, values in dimension_values.items()
        if values
    ]
    weakest_dimensions.sort(key=lambda item: (item.avg_score, item.dimension))
    weakest_dimensions = weakest_dimensions[:3]

    # 常见短板 top5：每名学生只取最新一份诊断的短板节点 + 最新一份报告的
    # weaknesses，避免同一学生多次评估重复计数把榜单刷偏。
    node_counts: Counter[str] = Counter()
    node_loss_rates: dict[str, list[float]] = defaultdict(list)
    diagnosis_rows = (
        await db.execute(
            select(Diagnosis)
            .where(Diagnosis.user_id.in_(student_ids))
            .order_by(Diagnosis.generated_at.desc(), Diagnosis.id.desc())
        )
    ).scalars().all()
    seen_students: set[int] = set()
    for diagnosis in diagnosis_rows:
        if diagnosis.user_id in seen_students:
            continue
        seen_students.add(diagnosis.user_id)
        for node in diagnosis.weak_skill_nodes or []:
            if not isinstance(node, dict):
                continue
            name = node.get("skill_node_name")
            if not name:
                continue
            node_counts[str(name)] += 1
            if _is_number(node.get("loss_rate")):
                node_loss_rates[str(name)].append(float(node["loss_rate"]))

    weakness_counts: Counter[str] = Counter()
    seen_students = set()
    for report, user_id in reports:  # 已按时间倒序，首见即该学生最新报告
        if user_id in seen_students:
            continue
        seen_students.add(user_id)
        for weakness in report.weaknesses or []:
            text = str(weakness).strip()
            if text:
                weakness_counts[text] += 1

    common_weaknesses = [
        TeacherCommonWeaknessOut(
            name=name,
            count=count,
            source="diagnosis_skill_node",
            avg_loss_rate=(
                round(sum(node_loss_rates[name]) / len(node_loss_rates[name]), 1)
                if node_loss_rates.get(name)
                else None
            ),
        )
        for name, count in node_counts.items()
    ] + [
        TeacherCommonWeaknessOut(
            name=name,
            count=count,
            source="report_weakness",
            avg_loss_rate=None,
        )
        for name, count in weakness_counts.items()
    ]
    common_weaknesses.sort(
        key=lambda item: (-item.count, -(item.avg_loss_rate or 0.0), item.name)
    )
    common_weaknesses = common_weaknesses[:5]

    return TeacherClassSummary(
        class_name=current_user.class_name,
        student_count=sum(major_breakdown.values()),
        major_breakdown=dict(sorted(major_breakdown.items())),
        average_score=average_score,
        evaluated_student_count=evaluated_student_count,
        evaluated_report_count=len(reports),
        common_weaknesses=common_weaknesses,
        weakest_dimensions=weakest_dimensions,
    )
