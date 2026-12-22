import csv
import io

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SkillNode

CSV_REQUIRED_COLUMNS = {
    "position_code",
    "skill_node_path",
    "category",
    "difficulty",
    "stem",
    "reference_points",
    "followup_hints",
}


def build_skill_path_maps(
    rows: list[tuple[int, int | None, str]],
) -> tuple[dict[str, int], dict[int, str]]:
    node_by_id = {node_id: (parent_id, name) for node_id, parent_id, name in rows}
    id_to_path: dict[int, str] = {}

    def resolve(node_id: int, trail: set[int]) -> str:
        if node_id in id_to_path:
            return id_to_path[node_id]
        if node_id in trail:
            raise ValueError("技能树存在循环引用")
        parent_id, name = node_by_id[node_id]
        if parent_id is None:
            path = name
        else:
            if parent_id not in node_by_id:
                raise ValueError("技能树父节点不存在")
            path = f"{resolve(parent_id, trail | {node_id})}/{name}"
        id_to_path[node_id] = path
        return path

    for node_id in node_by_id:
        resolve(node_id, set())

    return {path: node_id for node_id, path in id_to_path.items()}, id_to_path


async def get_skill_path_maps(
    db: AsyncSession, position_id: int
) -> tuple[dict[str, int], dict[int, str]]:
    rows = (
        await db.execute(
            select(SkillNode.id, SkillNode.parent_id, SkillNode.name).where(
                SkillNode.position_id == position_id
            )
        )
    ).all()
    return build_skill_path_maps([(row[0], row[1], row[2]) for row in rows])


def split_multi_value(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.replace("｜", "|").split("|") if item.strip()]


def parse_csv_questions(raw_text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(raw_text.lstrip("﻿")))
    if not reader.fieldnames:
        raise ValueError("CSV 缺少表头")
    missing = CSV_REQUIRED_COLUMNS - {name.strip() for name in reader.fieldnames if name}
    if missing:
        raise ValueError(f"CSV 缺少列：{', '.join(sorted(missing))}")

    questions: list[dict] = []
    for line_no, row in enumerate(reader, start=2):
        normalized = {key.strip(): (value or "").strip() for key, value in row.items() if key}
        if not any(normalized.values()):
            continue
        try:
            difficulty = int(normalized.get("difficulty", ""))
        except ValueError:
            raise ValueError(f"第 {line_no} 行 difficulty 必须为 1-5 的整数") from None

        questions.append(
            {
                "position_code": normalized.get("position_code", "").lower(),
                "skill_node_path": normalized.get("skill_node_path", ""),
                "category": normalized.get("category", ""),
                "difficulty": difficulty,
                "stem": normalized.get("stem", ""),
                "reference_points": split_multi_value(normalized.get("reference_points")),
                "followup_hints": split_multi_value(normalized.get("followup_hints")),
            }
        )

    if not questions:
        raise ValueError("CSV 中没有题目数据")
    return questions
