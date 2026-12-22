from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import KnowledgeChunk, KnowledgeDoc, Position
from app.services.chunking import split_text
from app.services.embedding import EmbeddingError, embedding_client


async def ingest_document(
    db: AsyncSession,
    *,
    position_id: int,
    title: str,
    source: str,
    content: str,
    replace: bool = True,
) -> dict:
    position = await db.get(Position, position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)

    chunks = split_text(
        content,
        chunk_size=settings.knowledge_chunk_size,
        overlap=settings.knowledge_chunk_overlap,
        min_size=settings.knowledge_chunk_min_size,
        max_size=600,
    )
    if not chunks:
        raise AppError("EMPTY_DOCUMENT", "知识文档内容不能为空", 400)

    try:
        vectors = await embedding_client.embed_texts(chunks)
    except EmbeddingError as exc:
        raise AppError("EMBEDDING_UNAVAILABLE", str(exc), 503) from None

    if replace:
        existing_docs = (
            await db.scalars(
                select(KnowledgeDoc).where(
                    KnowledgeDoc.position_id == position_id,
                    KnowledgeDoc.title == title.strip(),
                )
            )
        ).all()
        for doc in existing_docs:
            await db.delete(doc)
        await db.flush()

    doc = KnowledgeDoc(
        position_id=position_id,
        title=title.strip(),
        source=source.strip(),
        embedding_model=embedding_client.model_id,
    )
    db.add(doc)
    await db.flush()

    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(
            KnowledgeChunk(
                doc_id=doc.id,
                content=chunk,
                embedding=vector,
                chunk_index=index,
                embedding_model=embedding_client.model_id,
            )
        )

    await db.commit()
    await db.refresh(doc)
    return {
        "doc_id": doc.id,
        "position_id": position_id,
        "title": doc.title,
        "source": doc.source,
        "chunk_count": len(chunks),
        "embedding_model": doc.embedding_model,
    }


def rag_mode_info() -> dict:
    mode = embedding_client.mode
    model_id = embedding_client.model_id
    if mode == "hash":
        return {
            "embedding_mode": "hash",
            "embedding_model": model_id,
            "rag_semantic": False,
            "rag_mode_label": "降级：哈希检索（非语义，仅开发兜底）",
        }
    if mode == "bge_http":
        return {
            "embedding_mode": mode,
            "embedding_model": model_id,
            "rag_semantic": True,
            "rag_mode_label": f"语义检索（{model_id}）",
        }
    return {
        "embedding_mode": mode,
        "embedding_model": model_id,
        "rag_semantic": True,
        "rag_mode_label": f"语义检索（{model_id}）",
    }


async def search_knowledge(
    db: AsyncSession,
    *,
    position_id: int,
    query: str,
    top_k: int = 5,
) -> dict:
    position = await db.get(Position, position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    if not position.is_active:
        raise AppError("POSITION_INACTIVE", "岗位已停用", 400)

    try:
        vectors = await embedding_client.embed_texts([query])
    except EmbeddingError as exc:
        raise AppError("EMBEDDING_UNAVAILABLE", str(exc), 503) from None

    threshold = settings.knowledge_min_similarity
    distance = KnowledgeChunk.embedding.cosine_distance(vectors[0]).label("distance")
    fetch_limit = max(top_k * 4, 10)
    rows = (
        await db.execute(
            select(KnowledgeChunk, KnowledgeDoc, distance)
            .join(KnowledgeDoc, KnowledgeChunk.doc_id == KnowledgeDoc.id)
            .where(
                KnowledgeDoc.position_id == position_id,
                KnowledgeChunk.embedding_model == embedding_client.model_id,
            )
            .order_by(distance)
            .limit(fetch_limit)
        )
    ).all()

    candidates = [
        {
            "chunk_id": chunk.id,
            "doc_id": doc.id,
            "doc_title": doc.title,
            "source": doc.source,
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
            "similarity": round(1.0 - float(dist), 4),
            "embedding_model": chunk.embedding_model,
        }
        for chunk, doc, dist in rows
    ]
    above = [item for item in candidates if item["similarity"] >= threshold]
    results = above[:top_k]
    mode_info = rag_mode_info()
    return {
        "query": query,
        "position_id": position_id,
        "embedding_model": embedding_client.model_id,
        "embedding_mode": mode_info["embedding_mode"],
        "rag_semantic": mode_info["rag_semantic"],
        "rag_mode_label": mode_info["rag_mode_label"],
        "min_similarity": threshold,
        "filtered_below_threshold": len(candidates) - len(above),
        "results": results,
    }
