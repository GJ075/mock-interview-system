import json
import time
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.llm import LLMError, llm_client
from app.services.llm_log import log_llm_call

REPORT_FEEDBACK_PROMPT_VERSION = "report-feedback-v1"
REPORT_FEEDBACK_MAX_ATTEMPTS = 2
REPORT_FEEDBACK_MAX_LEN = 260

SYSTEM_PROMPT = """你是大学生模拟面试的评估反馈助手。请只依据用户提供的逐题评分证据、命中要点、未覆盖要点、维度得分与岗位信息，生成报告中的亮点、不足与改进建议。

要求：
1. 只能使用输入中出现的事实、要点、题目和回答片段，不得编造未提供的经历、数据或参考要点。
2. 反馈要具体，尽量引用题目编号或输入中的要点原词，避免空泛套话。
3. highlights 2-4 条，weaknesses 2-4 条，suggestions 3-5 条。
4. 输出必须是 JSON 对象，字段为 highlights、weaknesses、suggestions，均为中文字符串数组，不要输出其他字段或 Markdown 代码块。"""


@dataclass
class FeedbackGeneration:
    highlights: list[str]
    weaknesses: list[str]
    suggestions: list[str]
    method: str
    model: str | None = None
    prompt_version: str | None = None
    degraded_reason: str | None = None
    attempts: int = 0
    latency_ms: int | None = None
    llm_error: str | None = None

    def metadata(self) -> dict:
        return {
            "method": self.method,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "degraded_reason": self.degraded_reason,
            "attempts": self.attempts,
            "latency_ms": self.latency_ms,
        }


def _clean_text_list(
    value: object,
    field_name: str,
    *,
    min_items: int,
    max_items: int,
) -> list[str]:
    if not isinstance(value, list):
        raise LLMError(f"反馈结果 {field_name} 不是数组")
    items: list[str] = []
    for raw in value:
        if not isinstance(raw, str):
            raise LLMError(f"反馈结果 {field_name} 含非字符串项")
        text = raw.strip()
        if not text:
            continue
        if len(text) > REPORT_FEEDBACK_MAX_LEN:
            text = text[:REPORT_FEEDBACK_MAX_LEN] + "…"
        if text not in items:
            items.append(text)
    if len(items) < min_items:
        raise LLMError(f"反馈结果 {field_name} 条数不足 {min_items}")
    return items[:max_items]


def _validate_feedback(data: dict) -> tuple[list[str], list[str], list[str]]:
    if not isinstance(data, dict):
        raise LLMError("反馈结果不是 JSON 对象")
    highlights = _clean_text_list(data.get("highlights"), "highlights", min_items=1, max_items=4)
    weaknesses = _clean_text_list(data.get("weaknesses"), "weaknesses", min_items=1, max_items=4)
    suggestions = _clean_text_list(data.get("suggestions"), "suggestions", min_items=1, max_items=5)
    return highlights, weaknesses, suggestions


def _build_user_prompt(
    *,
    position: dict,
    scores: dict,
    turns_evidence: list[dict],
) -> str:
    payload = {
        "position": position,
        "scores": scores,
        "per_turn_evidence": turns_evidence,
    }
    return (
        "以下是本场模拟面试的逐题评分证据与要点命中数据（JSON），请严格基于这些内容生成报告反馈：\n"
        + json.dumps(payload, ensure_ascii=False)
    )


async def generate_report_feedback(
    db: AsyncSession,
    user_id: int,
    *,
    session_id: int,
    position: dict,
    scores: dict,
    turns_evidence: list[dict],
    template_feedback: tuple[list[str], list[str], list[str]],
) -> FeedbackGeneration:
    template_highlights, template_weaknesses, template_suggestions = template_feedback
    if not llm_client.is_configured:
        return FeedbackGeneration(
            highlights=template_highlights,
            weaknesses=template_weaknesses,
            suggestions=template_suggestions,
            method="template",
            degraded_reason="llm_not_configured",
        )

    user_prompt = _build_user_prompt(
        position=position,
        scores=scores,
        turns_evidence=turns_evidence,
    )
    started = time.perf_counter()
    attempts = 0
    last_error: str | None = None

    for attempt in range(1, REPORT_FEEDBACK_MAX_ATTEMPTS + 1):
        attempts = attempt
        attempt_started = time.perf_counter()
        try:
            data = await llm_client.chat_json(SYSTEM_PROMPT, user_prompt)
            highlights, weaknesses, suggestions = _validate_feedback(data)
        except LLMError as exc:
            last_error = str(exc)
            log_llm_call(
                db,
                user_id,
                purpose="report_feedback",
                model_name=llm_client.model_name,
                success=False,
                latency_ms=int((time.perf_counter() - attempt_started) * 1000),
                error=last_error,
                session_id=session_id,
                prompt_version=REPORT_FEEDBACK_PROMPT_VERSION,
                temperature=settings.deepseek_temperature,
                extra={"attempt": attempt},
            )
            continue

        latency_ms = int((time.perf_counter() - started) * 1000)
        log_llm_call(
            db,
            user_id,
            purpose="report_feedback",
            model_name=llm_client.model_name,
            success=True,
            latency_ms=latency_ms,
            session_id=session_id,
            prompt_version=REPORT_FEEDBACK_PROMPT_VERSION,
            temperature=settings.deepseek_temperature,
            extra={
                "attempt": attempt,
                "highlights": len(highlights),
                "weaknesses": len(weaknesses),
                "suggestions": len(suggestions),
            },
        )
        return FeedbackGeneration(
            highlights=highlights,
            weaknesses=weaknesses,
            suggestions=suggestions,
            method="llm",
            model=llm_client.model_name,
            prompt_version=REPORT_FEEDBACK_PROMPT_VERSION,
            attempts=attempt,
            latency_ms=latency_ms,
        )

    return FeedbackGeneration(
        highlights=template_highlights,
        weaknesses=template_weaknesses,
        suggestions=template_suggestions,
        method="template",
        degraded_reason="llm_request_failed",
        attempts=attempts,
        latency_ms=int((time.perf_counter() - started) * 1000),
        llm_error=last_error,
    )
