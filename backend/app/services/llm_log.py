from app.db.models import AuditLog


def log_llm_call(
    db,
    user_id: int,
    *,
    purpose: str,
    model_name: str,
    success: bool,
    latency_ms: int,
    error: str | None = None,
    session_id: int | None = None,
    prompt_version: str | None = None,
    temperature: float | None = None,
    extra: dict | None = None,
) -> None:
    detail: dict = {
        "purpose": purpose,
        "model": model_name,
        "success": success,
        "latency_ms": latency_ms,
    }
    if error:
        detail["error"] = error[:300]
    if session_id is not None:
        detail["session_id"] = session_id
    if prompt_version:
        detail["prompt_version"] = prompt_version
    if temperature is not None:
        detail["temperature"] = temperature
    if extra:
        detail.update(extra)
    db.add(AuditLog(user_id=user_id, action="llm_call", detail=detail))
