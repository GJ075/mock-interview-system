import asyncio
from collections import Counter

from sqlalchemy import func, select

from app.core.config import settings
from app.db.models import (
    CompetencyModel,
    KnowledgeChunk,
    KnowledgeDoc,
    Position,
    Question,
    Resource,
    SkillNode,
    User,
)
from app.db.session import AsyncSessionLocal
from app.seed_data.frontend_catalog import FRONTEND_CATALOG
from app.seed_data.frontend_knowledge import FRONTEND_KNOWLEDGE_DOCS
from app.seed_data.frontend_questions import FRONTEND_QUESTIONS
from app.seed_data.java_catalog import JAVA_CATALOG
from app.seed_data.java_knowledge import JAVA_KNOWLEDGE_DOCS
from app.seed_data.java_questions import JAVA_QUESTIONS
from app.services.catalog_import import get_skill_path_maps
from app.services.chunking import split_text
from app.services.embedding import embedding_client
from app.services.knowledge import ingest_document

DATASETS = [
    (JAVA_CATALOG, JAVA_QUESTIONS, JAVA_KNOWLEDGE_DOCS),
    (FRONTEND_CATALOG, FRONTEND_QUESTIONS, FRONTEND_KNOWLEDGE_DOCS),
]


async def sync_position(db, catalog: dict) -> tuple[Position, dict[str, int]]:
    data = catalog["position"]
    position = await db.scalar(select(Position).where(Position.code == data["code"]))
    if position is None:
        position = Position(**data)
        db.add(position)
    else:
        for field, value in data.items():
            setattr(position, field, value)
    await db.commit()
    await db.refresh(position)

    path_to_id, _ = await get_skill_path_maps(db, position.id)
    required_paths: list[str] = []

    async def sync_nodes(nodes: list[dict], parent_id: int | None, parent_path: str) -> None:
        for node in nodes:
            path = f"{parent_path}/{node['name']}" if parent_path else node["name"]
            required_paths.append(path)
            node_id = path_to_id.get(path)
            if node_id is None:
                skill_node = SkillNode(
                    position_id=position.id,
                    parent_id=parent_id,
                    name=node["name"],
                    weight=float(node["weight"]),
                )
                db.add(skill_node)
                await db.flush()
                node_id = skill_node.id
                path_to_id[path] = node_id
            else:
                skill_node = await db.get(SkillNode, node_id)
                skill_node.parent_id = parent_id
                skill_node.name = node["name"]
                skill_node.weight = float(node["weight"])
            await sync_nodes(node.get("children", []), node_id, path)

    await sync_nodes(catalog["skill_tree"], None, "")
    await db.commit()

    existing_competencies = {
        item.dimension: item
        for item in (
            await db.scalars(
                select(CompetencyModel).where(CompetencyModel.position_id == position.id)
            )
        ).all()
    }
    for item in catalog["competency_model"]:
        competency = existing_competencies.get(item["dimension"])
        if competency is None:
            db.add(
                CompetencyModel(
                    position_id=position.id,
                    dimension=item["dimension"],
                    weight=float(item["weight"]),
                    anchors=item["anchors"],
                )
            )
        else:
            competency.weight = float(item["weight"])
            competency.anchors = item["anchors"]

    await db.commit()
    return position, path_to_id


async def sync_questions(
    db, position: Position, questions: list[dict], path_to_id: dict[str, int]
) -> dict[str, int]:
    existing = {
        question.stem: question
        for question in (
            await db.scalars(select(Question).where(Question.position_id == position.id))
        ).all()
    }

    for index, item in enumerate(questions, start=1):
        node_id = path_to_id.get(item["skill_node_path"])
        if node_id is None:
            raise ValueError(
                f"{position.code} 第 {index} 题技能节点路径不存在：{item['skill_node_path']}"
            )
        question = existing.get(item["stem"])
        if question is None:
            question = Question(position_id=position.id, skill_node_id=node_id, stem=item["stem"])
            db.add(question)
            existing[item["stem"]] = question
        question.skill_node_id = node_id
        question.category = item["category"]
        question.difficulty = item["difficulty"]
        question.reference_points = item["reference_points"]
        question.followup_hints = item["followup_hints"]

    await db.commit()
    return Counter(item["category"] for item in questions)


async def sync_resources(
    db, catalog: dict, path_to_id: dict[str, int]
) -> int:
    existing = {
        (resource.skill_node_id, resource.title): resource
        for resource in (await db.scalars(select(Resource))).all()
    }
    reason_template = catalog["resource_reason_template"]
    covered_nodes: set[int] = set()

    for item in catalog["resources"]:
        path, title, resource_type, content = item[:4]
        url = item[4] if len(item) > 4 else None
        node_id = path_to_id.get(path)
        if node_id is None:
            raise ValueError(f"资源所属技能节点路径不存在：{path}")
        covered_nodes.add(node_id)
        resource = existing.get((node_id, title))
        if resource is None:
            db.add(
                Resource(
                    skill_node_id=node_id,
                    title=title,
                    type=resource_type,
                    url=url,
                    content=content,
                    reason_template=reason_template,
                )
            )
        else:
            resource.type = resource_type
            resource.url = url
            resource.content = content
            resource.reason_template = reason_template

    required_nodes = {path_to_id[item[0]] for item in catalog["resources"]}
    missing = required_nodes - covered_nodes
    if missing:
        raise ValueError(f"以下技能节点缺少种子资源：{sorted(missing)}")

    await db.commit()
    return len(catalog["resources"])


async def sync_knowledge(
    db, position: Position, docs: list[dict]
) -> tuple[int, int, int]:
    reembedded = 0
    skipped = 0
    total_chunks = 0

    for doc in docs:
        chunks = split_text(
            doc["content"],
            chunk_size=settings.knowledge_chunk_size,
            overlap=settings.knowledge_chunk_overlap,
            min_size=settings.knowledge_chunk_min_size,
            max_size=600,
        )
        existing_doc = await db.scalar(
            select(KnowledgeDoc).where(
                KnowledgeDoc.position_id == position.id,
                KnowledgeDoc.title == doc["title"],
            )
        )
        unchanged = False
        if (
            existing_doc is not None
            and existing_doc.source == doc["source"]
            and existing_doc.embedding_model == embedding_client.model_id
        ):
            existing_chunks = list(
                (
                    await db.scalars(
                        select(KnowledgeChunk)
                        .where(KnowledgeChunk.doc_id == existing_doc.id)
                        .order_by(KnowledgeChunk.chunk_index)
                    )
                ).all()
            )
            unchanged = [chunk.content for chunk in existing_chunks] == chunks

        if unchanged:
            skipped += 1
            total_chunks += len(chunks)
            continue

        result = await ingest_document(
            db,
            position_id=position.id,
            title=doc["title"],
            source=doc["source"],
            content=doc["content"],
            replace=True,
        )
        reembedded += 1
        total_chunks += result["chunk_count"]

    return reembedded, skipped, total_chunks


async def seed_catalog() -> None:
    embedding_label = embedding_client.model_id
    print(f"Catalog seed started: embedding_model={embedding_label}")
    summary_rows = []

    async with AsyncSessionLocal() as db:
        java_position_id: int | None = None

        for catalog, questions, knowledge_docs in DATASETS:
            position, path_to_id = await sync_position(db, catalog)
            if catalog["position"]["code"] == "java_backend":
                java_position_id = position.id

            category_counts = await sync_questions(db, position, questions, path_to_id)
            resource_count = await sync_resources(db, catalog, path_to_id)
            reembedded, skipped, total_chunks = await sync_knowledge(
                db, position, knowledge_docs
            )

            node_count = await db.scalar(
                select(func.count(SkillNode.id)).where(SkillNode.position_id == position.id)
            )
            competency_count = await db.scalar(
                select(func.count(CompetencyModel.id)).where(
                    CompetencyModel.position_id == position.id
                )
            )
            question_count = await db.scalar(
                select(func.count(Question.id)).where(Question.position_id == position.id)
            )
            doc_count = await db.scalar(
                select(func.count(KnowledgeDoc.id)).where(
                    KnowledgeDoc.position_id == position.id
                )
            )
            chunk_count = await db.scalar(
                select(func.count(KnowledgeChunk.id))
                .join(KnowledgeDoc, KnowledgeChunk.doc_id == KnowledgeDoc.id)
                .where(KnowledgeDoc.position_id == position.id)
            )
            resource_rows = list(
                (
                    await db.scalars(
                        select(Resource)
                        .join(SkillNode, Resource.skill_node_id == SkillNode.id)
                        .where(SkillNode.position_id == position.id)
                    )
                ).all()
            )
            resource_types = dict(Counter(item.type for item in resource_rows))
            resource_with_url = sum(1 for item in resource_rows if item.url)

            if node_count < 20:
                raise ValueError(f"{position.code} 技能节点不足 20 个：{node_count}")
            if competency_count != 7:
                raise ValueError(f"{position.code} 能力模型不是 7 维：{competency_count}")
            if category_counts["tech"] < 12 or any(
                category_counts[key] < 6 for key in ("project", "scenario", "behavior")
            ):
                raise ValueError(f"{position.code} 题库四类数量不达标：{dict(category_counts)}")
            if doc_count < 10:
                raise ValueError(f"{position.code} 知识文档不足 10 篇：{doc_count}")
            if chunk_count < 100:
                raise ValueError(f"{position.code} 知识库切片不足 100：{chunk_count}")
            required_resource_types = {"知识点", "面试题", "沟通技巧"}
            missing_resource_types = required_resource_types - set(resource_types)
            if missing_resource_types:
                raise ValueError(
                    f"{position.code} 资源类型不齐全，缺少：{sorted(missing_resource_types)}"
                )
            missing_urls = [
                item.title for item in resource_rows if item.type == "沟通技巧" and not item.url
            ]
            if missing_urls:
                raise ValueError(f"{position.code} 沟通技巧资源缺少外部链接：{missing_urls}")

            summary_rows.append(
                {
                    "code": position.code,
                    "name": position.name,
                    "nodes": int(node_count),
                    "competencies": int(competency_count),
                    "questions": int(question_count),
                    "categories": dict(category_counts),
                    "resources": resource_count,
                    "resource_types": resource_types,
                    "resources_with_url": resource_with_url,
                    "docs": int(doc_count),
                    "chunks": int(chunk_count),
                    "reembedded_docs": reembedded,
                    "skipped_docs": skipped,
                    "expected_chunks": total_chunks,
                }
            )

        if java_position_id is not None:
            demo_student = await db.scalar(
                select(User).where(User.email == "student@example.com")
            )
            if demo_student is not None and demo_student.target_position_id is None:
                demo_student.target_position_id = java_position_id
                await db.commit()

    print("Catalog seed finished")
    for row in summary_rows:
        print(
            f"- {row['code']}: nodes={row['nodes']}, competencies={row['competencies']}, "
            f"questions={row['questions']} {row['categories']}, resources={row['resources']} "
            f"{row['resource_types']} (with_url={row['resources_with_url']}), "
            f"docs={row['docs']}, chunks={row['chunks']} "
            f"(reembedded={row['reembedded_docs']}, skipped={row['skipped_docs']})"
        )


if __name__ == "__main__":
    asyncio.run(seed_catalog())
