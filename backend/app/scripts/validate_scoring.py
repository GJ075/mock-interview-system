"""评分合理性验证脚本（设计书 §11）。

在真实题库与岗位能力模型上构造高/中/低三档样例回答，验证：
1. 高 > 中 > 低得分排序（>=5 题）；
2. 同一回答重复评分 3 次的评分者内差异；
3. 两个维度故意拉开的回答在维度得分上的区分情况。

运行：docker compose exec -T api python -m app.scripts.validate_scoring
说明：未配置 DEEPSEEK_API_KEY 时，内容评分走显式规则降级（rule-fallback-v1 / temperature=0.0），
结果按实际模型与规则输出如实记录，不冒充 LLM 评分。
"""

import asyncio
import json

from sqlalchemy import select

from app.db.models import CompetencyModel, Question
from app.db.session import AsyncSessionLocal
from app.services.knowledge import search_knowledge
from app.services.llm import llm_client
from app.services.scoring_engine import (
    CONTENT_DIMENSIONS,
    DEFAULT_WEIGHTS,
    score_content_dimension,
)

POSITION_ID = 1
QUESTION_LIMIT = 5


def _weighted_content(scores: dict[str, float]) -> float:
    numerator = 0.0
    denominator = 0.0
    for dimension in CONTENT_DIMENSIONS:
        weight = float(DEFAULT_WEIGHTS.get(dimension, 0.1))
        numerator += float(scores.get(dimension, 0.0)) * weight
        denominator += weight
    return round(numerator / denominator, 1) if denominator else 0.0


def _build_answers(points: list[str]) -> dict[str, str]:
    points = [str(point).strip() for point in points if str(point).strip()]
    low = "我不太清楚这个问题，只记得一些基本概念，具体细节说不清楚。"
    medium = (
        "我了解一些基本思路："
        + "；".join(points[:2])
        + "。不过底层原理和实际场景中的取舍还需要继续学习。"
    )
    high = (
        "首先，结合问题给出结论："
        + "；".join(points)
        + "。其次，从底层原理和实现机制来看，需要说明适用边界条件与工程权衡，"
        "例如在项目中我负责过线上性能排查与监控优化，通过压测指标复盘并量化结果。"
        "最后总结：核心概念、边界条件与项目案例相互印证，因此可以系统回答并持续优化。"
    )
    return {"low": low, "medium": medium, "high": high}


async def _score_answer(
    *,
    answer: str,
    stem: str,
    question_text: str,
    points: list[str],
    chunks: list[dict],
    anchors_by_dim: dict[str, dict],
    is_followup: bool = False,
) -> dict:
    scores: dict[str, float] = {}
    meta: dict[str, str] = {}
    for dimension in CONTENT_DIMENSIONS:
        result = await score_content_dimension(
            dimension=dimension,
            anchors=anchors_by_dim.get(dimension, {}),
            question_stem=stem,
            question_text=question_text,
            answer_text=answer,
            reference_points=points,
            retrieved_chunks=chunks,
            is_followup=is_followup,
        )
        scores[dimension] = float(result.score)
        meta[dimension] = f"{result.model_name}/{result.prompt_version}/T={result.temperature}"
    return {
        "dimensions": scores,
        "content_score": _weighted_content(scores),
        "meta": meta,
    }


async def main() -> None:
    async with AsyncSessionLocal() as db:
        questions = list(
            (
                await db.scalars(
                    select(Question)
                    .where(Question.position_id == POSITION_ID, Question.category == "tech")
                    .order_by(Question.id)
                    .limit(QUESTION_LIMIT)
                )
            ).all()
        )
        competency = list(
            (
                await db.scalars(
                    select(CompetencyModel).where(CompetencyModel.position_id == POSITION_ID)
                )
            ).all()
        )
        anchors_by_dim = {model.dimension: model.anchors or {} for model in competency}

        tier_rows = []
        ordering_pass = 0
        for question in questions:
            points = [str(point) for point in (question.reference_points or [])]
            answers = _build_answers(points)
            try:
                search = await search_knowledge(
                    db,
                    position_id=POSITION_ID,
                    query=f"{question.stem}\n{answers['high']}",
                    top_k=3,
                )
                chunks = search["results"]
            except Exception:
                chunks = []
            tier_scores = {}
            for level in ("low", "medium", "high"):
                result = await _score_answer(
                    answer=answers[level],
                    stem=question.stem,
                    question_text=question.stem,
                    points=points,
                    chunks=chunks,
                    anchors_by_dim=anchors_by_dim,
                )
                tier_scores[level] = result
            ordered = (
                tier_scores["high"]["content_score"]
                > tier_scores["medium"]["content_score"]
                > tier_scores["low"]["content_score"]
            )
            if ordered:
                ordering_pass += 1
            tier_rows.append(
                {
                    "question_id": question.id,
                    "stem": question.stem[:60],
                    "difficulty": question.difficulty,
                    "reference_point_count": len(points),
                    "low": tier_scores["low"],
                    "medium": tier_scores["medium"],
                    "high": tier_scores["high"],
                    "high_gt_medium_gt_low": ordered,
                }
            )

        averages = {}
        for level in ("low", "medium", "high"):
            averages[level] = {
                "content_score": round(
                    sum(row[level]["content_score"] for row in tier_rows) / max(1, len(tier_rows)), 1
                ),
                "dimensions": {
                    dimension: round(
                        sum(row[level]["dimensions"][dimension] for row in tier_rows)
                        / max(1, len(tier_rows)),
                        1,
                    )
                    for dimension in CONTENT_DIMENSIONS
                },
            }

        # 重复评分 3 次（同一题同一回答）
        repeat_question = questions[0]
        repeat_points = [str(point) for point in (repeat_question.reference_points or [])]
        repeat_answers = _build_answers(repeat_points)
        try:
            repeat_search = await search_knowledge(
                db,
                position_id=POSITION_ID,
                query=f"{repeat_question.stem}\n{repeat_answers['high']}",
                top_k=3,
            )
            repeat_chunks = repeat_search["results"]
        except Exception:
            repeat_chunks = []
        repeat_runs = []
        for _ in range(3):
            repeat_runs.append(
                await _score_answer(
                    answer=repeat_answers["high"],
                    stem=repeat_question.stem,
                    question_text=repeat_question.stem,
                    points=repeat_points,
                    chunks=repeat_chunks,
                    anchors_by_dim=anchors_by_dim,
                )
            )
        repeat_diff = {
            dimension: round(
                max(run["dimensions"][dimension] for run in repeat_runs)
                - min(run["dimensions"][dimension] for run in repeat_runs),
                1,
            )
            for dimension in CONTENT_DIMENSIONS
        }
        repeat_diff["content_score"] = round(
            max(run["content_score"] for run in repeat_runs)
            - min(run["content_score"] for run in repeat_runs),
            1,
        )

        # 两维故意拉开：技术要点型回答 vs 结构/深度词堆砌但未覆盖要点型回答
        sep_question = questions[0]
        sep_points = [str(point) for point in (sep_question.reference_points or [])]
        technical_answer = "；".join(sep_points) + "。"
        structure_depth_answer = (
            "首先，因为底层原理与实现机制需要关注适用边界条件和工程权衡，所以在真实项目场景中"
            "结合监控指标排查性能问题并做压测优化；其次，例如线上案例说明不同方案存在取舍；"
            "但是每个方案都有前提条件与适用边界；然而不能只看表面现象；因此需要结合源码机制分析；"
            "另一方面还要复盘量化结果；最后总结结论：先明确问题前提，再分析原因与代价，"
            "给出可验证的案例与改进方案，从而形成完整的逻辑闭环并持续推进优化改进。"
        )
        try:
            sep_search = await search_knowledge(
                db,
                position_id=POSITION_ID,
                query=f"{sep_question.stem}\n{technical_answer}",
                top_k=3,
            )
            sep_chunks = sep_search["results"]
        except Exception:
            sep_chunks = []
        separation = {}
        for name, answer in (
            ("technical_points_answer", technical_answer),
            ("structure_depth_answer", structure_depth_answer),
        ):
            separation[name] = await _score_answer(
                answer=answer,
                stem=sep_question.stem,
                question_text=sep_question.stem,
                points=sep_points,
                chunks=sep_chunks,
                anchors_by_dim=anchors_by_dim,
            )

        output = {
            "position_id": POSITION_ID,
            "llm_configured": llm_client.is_configured,
            "scoring_mode": "llm" if llm_client.is_configured else "rule_fallback",
            "question_count": len(tier_rows),
            "tier_ordering_pass": ordering_pass,
            "tier_averages": averages,
            "tier_rows": tier_rows,
            "repeatability": {
                "question_id": repeat_question.id,
                "runs": 3,
                "dimension_max_diff": repeat_diff,
                "note": (
                    "当前未配置 DEEPSEEK_API_KEY，评分由确定性规则降级（rule-fallback-v1，temperature=0.0）产生，"
                    "重复评分差异应为 0；该结果不代表 LLM 路径的评分者内一致性。"
                    if not llm_client.is_configured
                    else "当前配置了 DeepSeek，重复评分差异反映 LLM 低温度（0.1）下实际波动。"
                ),
            },
            "dimension_separation": {
                "question_id": sep_question.id,
                "answers": separation,
                "deltas": {
                    "technical_answer_tech_minus_logic": round(
                        separation["technical_points_answer"]["dimensions"]["技术正确性"]
                        - separation["technical_points_answer"]["dimensions"]["逻辑严谨性"],
                        1,
                    ),
                    "structure_answer_logic_minus_tech": round(
                        separation["structure_depth_answer"]["dimensions"]["逻辑严谨性"]
                        - separation["structure_depth_answer"]["dimensions"]["技术正确性"],
                        1,
                    ),
                    "structure_answer_depth_minus_tech": round(
                        separation["structure_depth_answer"]["dimensions"]["知识深度"]
                        - separation["structure_depth_answer"]["dimensions"]["技术正确性"],
                        1,
                    ),
                },
                "note": "两回答故意在“覆盖参考要点”与“结构/深度信号词”上拉开，用于检验维度得分是否可区分。",
            },
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
