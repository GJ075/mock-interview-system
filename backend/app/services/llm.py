import json
import re

import httpx

from app.core.config import settings

_CODE_FENCE_PATTERN = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.DOTALL)


class LLMError(RuntimeError):
    pass


def extract_json_object(text: str) -> dict:
    cleaned = _CODE_FENCE_PATTERN.sub("", text.strip())
    try:
        payload = json.loads(cleaned)
        if isinstance(payload, dict):
            return payload
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            payload = json.loads(cleaned[start:end + 1])
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass
    raise LLMError("LLM 返回内容不是有效 JSON 对象")


class LLMClient:
    def __init__(self) -> None:
        self.api_key = settings.deepseek_api_key.strip()
        self.base_url = settings.deepseek_base_url.strip().rstrip("/")
        self.model = settings.deepseek_model.strip() or "deepseek-chat"
        self.timeout = settings.deepseek_timeout_seconds
        self.temperature = settings.deepseek_temperature

    @property
    def is_configured(self) -> bool:
        key = self.api_key.lower()
        return bool(key) and not key.startswith("replace-with") and "placeholder" not in key

    @property
    def model_name(self) -> str:
        return self.model

    async def _chat(self, messages: list[dict[str, str]], json_mode: bool = False) -> str:
        if not self.is_configured:
            raise LLMError("LLM 未配置")
        if not self.base_url:
            raise LLMError("LLM_BASE_URL 未配置")
        payload: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions", json=payload, headers=headers
                )
        except httpx.HTTPError as exc:
            raise LLMError(f"LLM 请求失败: {exc.__class__.__name__}") from None
        if response.status_code >= 400:
            raise LLMError(f"LLM 返回 HTTP {response.status_code}")
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise LLMError("LLM 响应格式无效") from None
        if not isinstance(content, str) or not content.strip():
            raise LLMError("LLM 返回空内容")
        return content.strip()

    async def chat_text(self, system_prompt: str, user_prompt: str) -> str:
        return await self._chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )

    async def chat_json(self, system_prompt: str, user_prompt: str) -> dict:
        content = await self._chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            json_mode=True,
        )
        return extract_json_object(content)


llm_client = LLMClient()
