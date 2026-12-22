"""演示数据预置脚本（设计书 §10 阶段 8）。

为演示学生预置 3 场已评估面试（含一前一后平行复测）并生成短板诊断与一周练习计划：
- 前测（文字、适中、2 题，弱回答）
- 后测（复测：同岗位/同难度/同题量/同作答模式，强回答）
- 第三场（文字、适中、2 题，中等回答）
可重复执行（通过 audit_logs.action=seed_demo 判断幂等）。

运行：docker compose exec -T api python -m app.scripts.seed_demo
可选环境变量：SEED_DEMO_EMAIL（默认 student@example.com）
"""

import asyncio
import json
import os

from sqlalchemy import func, select

from app.db.models import AuditLog, InterviewSession, Position, User
from app.db.session import AsyncSessionLocal
from app.schemas.interview import AnswerRequest, SessionCreateRequest
from app.services import evaluation as evaluation_service
from app.services import feedback as feedback_service
from app.services import interview as interview_service

DEMO_EMAIL = os.environ.get("SEED_DEMO_EMAIL", "student@example.com").strip().lower()
POSITION_CODE = "java_backend"
QUESTION_COUNT = 2


def _answer_for(level: str, points: list[str]) -> str:
    points = [str(point).strip() for point in points if str(point).strip()]
    if level == "weak":
        return "这个问题我了解一些，主要思路是围绕基本概念展开，具体细节和项目经验还需要再学习。"
    if level == "medium":
        return (
            "首先，"
            + "；".join(points[:2])
            + "。其次，结合实际使用场景说明基本思路，但是底层原理、适用边界和工程权衡还需要进一步梳理。"
        )
    return (
        "首先，结合问题给出结论："
        + "；".join(points)
        + "。其次，从底层原理和实现机制来看，需要分析适用边界条件与工程权衡，"
        "例如在项目中我负责过线上性能排查与监控优化，通过压测和指标复盘量化结果。"
        "最后总结：核心概念、边界条件与项目案例相互印证，因此能够系统回答并持续优化。"
    )


async def _complete_and_evaluate(db, user, session_id: int, level: str):
    for _ in range(16):
        detail = await interview_service.get_session_detail(db, session_id, user)
        if detail.status in {"completed", "evaluated"}:
            break
        turn = detail.current_turn
        if turn is None:
            break
        session_row = await db.get(InterviewSession, session_id)
        plan = session_row.question_plan or []
        plan_item = plan[turn.question_index] if 0 <= turn.question_index < len(plan) else {}
        answer = _answer_for(level, list(plan_item.get("reference_points") or []))
        await interview_service.submit_answer(
            db, session_id, user, AnswerRequest(answer_text=answer)
        )
        next_result = await interview_service.process_next(db, session_id, user)
        if next_result.session.status in {"completed", "evaluated"}:
            break
    detail = await interview_service.get_session_detail(db, session_id, user)
    if detail.status == "in_progress":
        await interview_service.finish_session(db, session_id, user)
    return await evaluation_service.evaluate_session(db, session_id, user)


async def main() -> None:
    async with AsyncSessionLocal() as db:
        user = (
            await db.execute(select(User).where(func.lower(User.email) == DEMO_EMAIL))
        ).scalar_one_or_none()
        if user is None:
            raise SystemExit(
                f"未找到演示学生 {DEMO_EMAIL}，请先执行 python -m app.scripts.seed_users"
            )
        position = (
            await db.execute(select(Position).where(Position.code == POSITION_CODE))
        ).scalar_one_or_none()
        if position is None:
            raise SystemExit("未找到 java_backend 岗位，请先执行 python -m app.scripts.seed_catalog")

        existing_log = (
            await db.execute(
                select(AuditLog)
                .where(AuditLog.user_id == user.id, AuditLog.action == "seed_demo")
                .order_by(AuditLog.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing_log is not None:
            detail = existing_log.detail or {}
            session_ids = [int(item) for item in (detail.get("session_ids") or [])]
            if session_ids:
                alive = int(
                    await db.scalar(
                        select(func.count(InterviewSession.id)).where(
                            InterviewSession.id.in_(session_ids)
                        )
                    )
                    or 0
                )
                if alive > 0:
                    print(
                        json.dumps(
                            {
                                **detail,
                                "skipped": True,
                                "reason": "演示数据已存在（audit_logs.action=seed_demo）",
                            },
                            ensure_ascii=False,
                            indent=2,
                        )
                    )
                    return

        payload = SessionCreateRequest(
            position_id=position.id,
            difficulty="medium",
            question_count=QUESTION_COUNT,
            duration_limit=1200,
            interviewer_style="专业",
            mode="text",
        )
        pre_session = await interview_service.create_session(db, user, payload)
        pre_report = await _complete_and_evaluate(db, user, pre_session.id, "weak")

        retest = await feedback_service.create_retest(db, user, pre_session.id)
        post_id = retest.session.id
        post_report = await _complete_and_evaluate(db, user, post_id, "strong")

        third_session = await interview_service.create_session(db, user, payload)
        third_report = await _complete_and_evaluate(db, user, third_session.id, "medium")

        diagnosis = await feedback_service.get_diagnosis(db, user, position.id)
        plan = await feedback_service.create_plan(db, user, position.id)

        summary = {
            "skipped": False,
            "user_id": user.id,
            "email": user.email,
            "position_id": position.id,
            "position_name": position.name,
            "pre_session_id": pre_session.id,
            "post_session_id": post_id,
            "post_is_retest_of": pre_session.id,
            "third_session_id": third_session.id,
            "session_ids": [pre_session.id, post_id, third_session.id],
            "scores": {
                "pre": {"total": pre_report.total_score, "grade": pre_report.grade},
                "post": {"total": post_report.total_score, "grade": post_report.grade},
                "third": {"total": third_report.total_score, "grade": third_report.grade},
                "retest_delta": round(post_report.total_score - pre_report.total_score, 1),
            },
            "parallel_questions": [
                {
                    "pre_question_id": pair.pre_question_id,
                    "post_question_id": pair.post_question_id,
                    "match_label": pair.match_label,
                }
                for pair in retest.parallel_questions
            ],
            "diagnosis_id": diagnosis.id,
            "diagnosis_based_on_sessions": diagnosis.based_on_sessions,
            "weak_skill_nodes": [
                {"skill_node_name": node.skill_node_name, "loss_rate": node.loss_rate}
                for node in diagnosis.weak_skill_nodes
            ],
            "weak_dimensions": [dim.dimension for dim in diagnosis.weak_dimensions],
            "plan_id": plan.id,
            "plan_week_start": plan.week_start.isoformat(),
            "plan_task_count": len(plan.tasks),
        }
        db.add(
            AuditLog(
                user_id=user.id,
                action="seed_demo",
                detail=summary,
            )
        )
        await db.commit()
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
