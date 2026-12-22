import hashlib
import math
import re
from collections.abc import Iterable

import httpx

from app.core.config import settings

_TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9_+#.-]*|[一-鿿]+")
_ASCII_PATTERN = re.compile(r"^[a-z0-9]")


class EmbeddingError(RuntimeError):
    pass


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def _hash_tokens(text: str) -> Iterable[tuple[str, float]]:
    for match in _TOKEN_PATTERN.finditer(text.lower()):
        token = match.group(0)
        if _ASCII_PATTERN.match(token):
            yield f"w:{token}", 1.5
            continue
        for char in token:
            yield f"c:{char}", 0.4
        for index in range(len(token) - 1):
            yield f"b:{token[index:index + 2]}", 1.0
        for index in range(len(token) - 2):
            yield f"t:{token[index:index + 3]}", 1.0


def hash_embed_text(text: str, dim: int) -> list[float]:
    vector = [0.0] * dim
    for token, weight in _hash_tokens(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        index = value % dim
        sign = 1.0 if (value >> 63) & 1 else -1.0
        vector[index] += sign * weight
    return _normalize(vector)


class EmbeddingClient:
    def __init__(self) -> None:
        self.mode = settings.embedding_mode.strip().lower()
        self.model_name = settings.embedding_model.strip() or "BAAI/bge-m3"
        self.dim = settings.embedding_dim
        self.base_url = settings.embedding_base_url.strip().rstrip("/")
        self.api_key = settings.embedding_api_key.strip()
        self.timeout = settings.embedding_timeout_seconds
        self.batch_size = 16

    @property
    def model_id(self) -> str:
        if self.mode == "hash":
            return f"dev-hash-{self.dim}"
        return self.model_name

    async def embed_texts(self, texts: list[str], normalize: bool = True) -> list[list[float]]:
        if not texts:
            return []

        if self.mode == "hash":
            vectors = [hash_embed_text(text, self.dim) for text in texts]
        elif self.mode in {"bge_http", "openai"}:
            vectors = []
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start:start + self.batch_size]
                if self.mode == "bge_http":
                    vectors.extend(await self._embed_bge_http(batch))
                else:
                    vectors.extend(await self._embed_openai(batch))
        else:
            raise EmbeddingError(f"不支持的 EMBEDDING_MODE: {self.mode}")

        if len(vectors) != len(texts):
            raise EmbeddingError("Embedding 服务返回的向量数量与输入文本数量不一致")
        if any(len(vector) != self.dim for vector in vectors):
            raise EmbeddingError(f"Embedding 向量维度与配置的 {self.dim} 不一致")
        if normalize:
            vectors = [_normalize([float(value) for value in vector]) for vector in vectors]
        return vectors

    async def _embed_bge_http(self, texts: list[str]) -> list[list[float]]:
        if not self.base_url:
            raise EmbeddingError("EMBEDDING_BASE_URL 未配置")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-Internal-Token"] = self.api_key
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/embed",
                    json={"texts": texts, "normalize": True},
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"无法连接 BGE-M3 服务: {exc.__class__.__name__}") from None
        if response.status_code >= 400:
            raise EmbeddingError(f"BGE-M3 服务返回 HTTP {response.status_code}")
        try:
            payload = response.json()
            vectors = payload["vectors"]
        except (ValueError, KeyError, TypeError):
            raise EmbeddingError("BGE-M3 服务响应格式无效") from None
        return [[float(value) for value in vector] for vector in vectors]

    async def _embed_openai(self, texts: list[str]) -> list[list[float]]:
        if not self.base_url:
            raise EmbeddingError("EMBEDDING_BASE_URL 未配置")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/embeddings",
                    json={
                        "model": self.model_name,
                        "input": texts,
                        "encoding_format": "float",
                    },
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"无法连接 Embedding API: {exc.__class__.__name__}") from None
        if response.status_code >= 400:
            raise EmbeddingError(f"Embedding API 返回 HTTP {response.status_code}")
        try:
            payload = response.json()
            items = sorted(payload["data"], key=lambda item: item.get("index", 0))
            vectors = [item["embedding"] for item in items]
        except (ValueError, KeyError, TypeError):
            raise EmbeddingError("Embedding API 响应格式无效") from None
        return [[float(value) for value in vector] for vector in vectors]


embedding_client = EmbeddingClient()
