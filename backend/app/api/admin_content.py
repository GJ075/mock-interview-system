from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.errors import AppError
from app.db.models import (
    KnowledgeChunk,
    KnowledgeDoc,
    Position,
    Question,
    Resource,
    SkillNode,
    User,
    UserRole,
)
from app.db.session import get_db
from app.schemas.catalog import (
    KnowledgeDocAdminOut,
    KnowledgeImportOut,
    KnowledgeImportRequest,
    QuestionCategory,
    QuestionCreate,
    QuestionImportItem,
    QuestionImportOut,
    QuestionImportRequest,
    QuestionOut,
    QuestionUpdate,
    ResourceCreate,
    ResourceOut,
    ResourceUpdate,
)
from app.services.catalog_import import get_skill_path_maps, parse_csv_questions
from app.services.knowledge import ingest_document

router = APIRouter(prefix="/admin", tags=["admin-content"])
admin_user = require_roles(UserRole.admin.value)


def _format_validation_error(prefix: str, exc: ValidationError) -> str:
    first = exc.errors()[0]
    location = ".".join(str(part) for part in first.get("loc", []))
    message = first.get("msg", "数据格式错误")
    return f"{prefix}：{location} {message}" if location else f"{prefix}：{message}"


async def _get_question(db: AsyncSession, question_id: int) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise AppError("QUESTION_NOT_FOUND", "题目不存在", 404)
    return question


async def _validate_question_refs(
    db: AsyncSession, position_id: int, skill_node_id: int
) -> None:
    if await db.get(Position, position_id) is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    node = await db.get(SkillNode, skill_node_id)
    if node is None or node.position_id != position_id:
        raise AppError("SKILL_NODE_MISMATCH", "技能节点不存在或不属于该岗位", 422)


@router.get("/questions", response_model=list[QuestionOut])
async def list_questions(
    position_id: int | None = Query(default=None, ge=1),
    skill_node_id: int | None = Query(default=None, ge=1),
    category: QuestionCategory | None = Query(default=None),
    difficulty: int | None = Query(default=None, ge=1, le=5),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> list[Question]:
    statement = select(Question).order_by(Question.id)
    if position_id is not None:
        statement = statement.where(Question.position_id == position_id)
    if skill_node_id is not None:
        statement = statement.where(Question.skill_node_id == skill_node_id)
    if category is not None:
        statement = statement.where(Question.category == category)
    if difficulty is not None:
        statement = statement.where(Question.difficulty == difficulty)
    return list((await db.scalars(statement.offset(offset).limit(limit))).all())


@router.post("/questions", response_model=QuestionOut, status_code=201)
async def create_question(
    payload: QuestionCreate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Question:
    await _validate_question_refs(db, payload.position_id, payload.skill_node_id)
    question = Question(**payload.model_dump())
    db.add(question)
    await db.commit()
    await db.refresh(question)
    return question


@router.put("/questions/{question_id}", response_model=QuestionOut)
async def update_question(
    question_id: int,
    payload: QuestionUpdate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Question:
    question = await _get_question(db, question_id)
    updates = payload.model_dump(exclude_unset=True)
    final_position_id = updates.get("position_id", question.position_id)
    final_skill_node_id = updates.get("skill_node_id", question.skill_node_id)
    await _validate_question_refs(db, final_position_id, final_skill_node_id)
    for field, value in updates.items():
        if value is not None:
            setattr(question, field, value)
    await db.commit()
    await db.refresh(question)
    return question


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: int,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    question = await _get_question(db, question_id)
    await db.delete(question)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _create_imported_questions(
    db: AsyncSession,
    grouped: dict[int, list[tuple[int, QuestionImportItem]]],
) -> list[int]:
    created: list[Question] = []
    for position_id, entries in grouped.items():
        if await db.get(Position, position_id) is None:
            raise AppError("POSITION_NOT_FOUND", f"岗位 {position_id} 不存在", 404)
        path_to_id, _ = await get_skill_path_maps(db, position_id)
        for item_no, item in entries:
            node_id = path_to_id.get(item.skill_node_path)
            if node_id is None:
                raise AppError(
                    "SKILL_NODE_NOT_FOUND",
                    f"第 {item_no} 题技能节点路径不存在：{item.skill_node_path}",
                    422,
                )
            created.append(
                Question(
                    position_id=position_id,
                    skill_node_id=node_id,
                    category=item.category,
                    difficulty=item.difficulty,
                    stem=item.stem,
                    reference_points=item.reference_points,
                    followup_hints=item.followup_hints,
                )
            )

    db.add_all(created)
    await db.commit()
    for question in created:
        await db.refresh(question)
    return [question.id for question in created]


@router.post("/questions/import", response_model=QuestionImportOut, status_code=201)
async def import_questions(
    request: Request,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> QuestionImportOut:
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()

    if content_type == "application/json":
        try:
            raw = await request.json()
        except Exception:
            raise AppError("IMPORT_VALIDATION_ERROR", "JSON 解析失败", 422) from None
        try:
            payload = QuestionImportRequest.model_validate(raw)
        except ValidationError as exc:
            raise AppError(
                "IMPORT_VALIDATION_ERROR",
                _format_validation_error("JSON 校验失败", exc),
                422,
            ) from None

        if payload.position_id is not None:
            position = await db.get(Position, payload.position_id)
        else:
            position = await db.scalar(
                select(Position).where(
                    func.lower(Position.code) == (payload.position_code or "").strip().lower()
                )
            )
        if position is None:
            raise AppError("POSITION_NOT_FOUND", "岗位不存在或岗位编码无效", 404)

        grouped = {
            position.id: list(enumerate(payload.questions, start=1)),
        }
        question_ids = await _create_imported_questions(db, grouped)
        return QuestionImportOut(created=len(question_ids), question_ids=question_ids)

    if content_type in {"text/csv", "application/csv"}:
        try:
            csv_text = (await request.body()).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise AppError("IMPORT_VALIDATION_ERROR", "CSV 文件必须使用 UTF-8 编码", 422) from None
        try:
            rows = parse_csv_questions(csv_text)
        except ValueError as exc:
            raise AppError("IMPORT_VALIDATION_ERROR", str(exc), 422) from None

        grouped: dict[int, list[tuple[int, QuestionImportItem]]] = {}
        position_cache: dict[str, Position] = {}
        for row_no, row in enumerate(rows, start=2):
            code = row["position_code"]
            if not code:
                raise AppError("IMPORT_VALIDATION_ERROR", f"第 {row_no} 行缺少 position_code", 422)
            if code not in position_cache:
                position = await db.scalar(
                    select(Position).where(func.lower(Position.code) == code)
                )
                if position is None:
                    raise AppError(
                        "POSITION_NOT_FOUND",
                        f"第 {row_no} 行岗位编码不存在：{code}",
                        422,
                    )
                position_cache[code] = position
            try:
                item = QuestionImportItem.model_validate(
                    {
                        "skill_node_path": row["skill_node_path"],
                        "category": row["category"],
                        "difficulty": row["difficulty"],
                        "stem": row["stem"],
                        "reference_points": row["reference_points"],
                        "followup_hints": row["followup_hints"],
                    }
                )
            except ValidationError as exc:
                raise AppError(
                    "IMPORT_VALIDATION_ERROR",
                    _format_validation_error(f"第 {row_no} 行校验失败", exc),
                    422,
                ) from None
            grouped.setdefault(position_cache[code].id, []).append((row_no, item))

        question_ids = await _create_imported_questions(db, grouped)
        return QuestionImportOut(created=len(question_ids), question_ids=question_ids)

    raise AppError(
        "UNSUPPORTED_MEDIA_TYPE",
        "题目导入仅支持 application/json 或 text/csv 请求体",
        415,
    )


@router.get("/resources", response_model=list[ResourceOut])
async def list_resources(
    skill_node_id: int | None = Query(default=None, ge=1),
    position_id: int | None = Query(default=None, ge=1),
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> list[Resource]:
    statement = select(Resource).order_by(Resource.id)
    if skill_node_id is not None:
        statement = statement.where(Resource.skill_node_id == skill_node_id)
    if position_id is not None:
        statement = statement.join(
            SkillNode, Resource.skill_node_id == SkillNode.id
        ).where(SkillNode.position_id == position_id)
    return list((await db.scalars(statement)).all())


@router.post("/resources", response_model=ResourceOut, status_code=201)
async def create_resource(
    payload: ResourceCreate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Resource:
    if await db.get(SkillNode, payload.skill_node_id) is None:
        raise AppError("SKILL_NODE_NOT_FOUND", "技能节点不存在", 404)
    resource = Resource(**payload.model_dump())
    db.add(resource)
    await db.commit()
    await db.refresh(resource)
    return resource


@router.put("/resources/{resource_id}", response_model=ResourceOut)
async def update_resource(
    resource_id: int,
    payload: ResourceUpdate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Resource:
    resource = await db.get(Resource, resource_id)
    if resource is None:
        raise AppError("RESOURCE_NOT_FOUND", "资源不存在", 404)
    updates = payload.model_dump(exclude_unset=True)
    if "skill_node_id" in updates and updates["skill_node_id"] is not None:
        if await db.get(SkillNode, updates["skill_node_id"]) is None:
            raise AppError("SKILL_NODE_NOT_FOUND", "技能节点不存在", 404)
    final_url = updates.get("url", resource.url)
    final_content = updates.get("content", resource.content)
    if not final_url and not final_content:
        raise AppError("VALIDATION_ERROR", "url 与 content 至少保留一个", 422)
    for field, value in updates.items():
        if field in {"url", "content", "skill_node_id"} or value is not None:
            setattr(resource, field, value)
    await db.commit()
    await db.refresh(resource)
    return resource


@router.delete("/resources/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(
    resource_id: int,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    resource = await db.get(Resource, resource_id)
    if resource is None:
        raise AppError("RESOURCE_NOT_FOUND", "资源不存在", 404)
    await db.delete(resource)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/knowledge/import", response_model=KnowledgeImportOut, status_code=201)
async def import_knowledge(
    payload: KnowledgeImportRequest,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeImportOut:
    result = await ingest_document(
        db,
        position_id=payload.position_id,
        title=payload.title,
        source=payload.source,
        content=payload.content,
        replace=payload.replace,
    )
    return KnowledgeImportOut(**result)


@router.get("/knowledge", response_model=list[KnowledgeDocAdminOut])
async def list_knowledge_docs(
    position_id: int | None = Query(default=None, ge=1),
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> list[KnowledgeDocAdminOut]:
    statement = select(KnowledgeDoc).order_by(KnowledgeDoc.id.desc())
    if position_id is not None:
        statement = statement.where(KnowledgeDoc.position_id == position_id)
    docs = list((await db.scalars(statement)).all())
    if not docs:
        return []
    doc_ids = [doc.id for doc in docs]
    chunk_counts = dict(
        (
            await db.execute(
                select(KnowledgeChunk.doc_id, func.count(KnowledgeChunk.id))
                .where(KnowledgeChunk.doc_id.in_(doc_ids))
                .group_by(KnowledgeChunk.doc_id)
            )
        ).all()
    )
    return [
        KnowledgeDocAdminOut(
            id=doc.id,
            position_id=doc.position_id,
            title=doc.title,
            source=doc.source,
            embedding_model=doc.embedding_model,
            chunk_count=int(chunk_counts.get(doc.id, 0)),
            created_at=doc.created_at,
        )
        for doc in docs
    ]


@router.delete("/knowledge/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_doc(
    doc_id: int,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    doc = await db.get(KnowledgeDoc, doc_id)
    if doc is None:
        raise AppError("KNOWLEDGE_DOC_NOT_FOUND", "知识文档不存在", 404)
    await db.delete(doc)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
