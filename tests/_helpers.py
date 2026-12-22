"""验收测试共享工具（P0-8）。

只依赖标准库。评分引擎 ``app.services.scoring_engine`` 本身只用标准库，
但它 import 了 ``app.core.config``（pydantic-settings）与
``app.services.llm``（httpx）。干净克隆未装后端依赖时，为让评分单元
测试仍能跑，这里仅在真实模块 import 失败时注入最小替身：

- config 替身只提供评分引擎用到的 ``settings.deepseek_temperature``；
- llm 替身的 ``is_configured`` 恒为 False、``chat_json`` 不可用，
  因此口语化评分验收在替身下会如实 skip，绝不冒充真实 LLM 结果。

装了后端依赖的环境走真实 import，不注入任何替身。
"""

from __future__ import annotations

import os
import sys
import types
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"


def ensure_backend_on_path() -> None:
    for path in (str(REPO_ROOT), str(BACKEND_DIR)):
        if path not in sys.path:
            sys.path.insert(0, path)


ensure_backend_on_path()

# 评分引擎是否在替身依赖下加载（True 表示本机缺 pydantic/httpx 等后端依赖）。
SCORING_ENGINE_STUBBED = False
_STUB_REASON = ""


def load_scoring_engine():
    """导入评分引擎；缺后端依赖时注入最小替身后导入。

    返回 (scoring_engine 模块, LLMError 类)。
    """
    global SCORING_ENGINE_STUBBED, _STUB_REASON
    ensure_backend_on_path()
    try:
        from app.services import scoring_engine
        from app.services.llm import LLMError

        return scoring_engine, LLMError
    except ImportError as exc:
        _STUB_REASON = f"{type(exc).__name__}: {exc}"

    # 仅在真实依赖缺失时注入替身；已存在的真实模块不覆盖。
    if "app.core.config" not in sys.modules:
        config_stub = types.ModuleType("app.core.config")
        config_stub.settings = types.SimpleNamespace(
            deepseek_temperature=0.1,
            deepseek_api_key=os.environ.get("DEEPSEEK_API_KEY", ""),
        )
        sys.modules["app.core.config"] = config_stub
    if "app.services.llm" not in sys.modules:
        llm_stub = types.ModuleType("app.services.llm")

        class LLMError(RuntimeError):
            pass

        class _StubLLMClient:
            is_configured = False
            model_name = "stub-no-backend-deps"

            async def chat_json(self, *args, **kwargs):  # pragma: no cover
                raise LLMError("后端依赖未安装，LLM 客户端不可用（测试替身）")

        llm_stub.LLMError = LLMError
        llm_stub.llm_client = _StubLLMClient()
        sys.modules["app.services.llm"] = llm_stub

    # 清掉可能导入失败一半的评分引擎模块，重新导入。
    sys.modules.pop("app.services.scoring_engine", None)
    from app.services import scoring_engine
    from app.services.llm import LLMError

    SCORING_ENGINE_STUBBED = True
    return scoring_engine, LLMError


def stub_reason() -> str:
    return _STUB_REASON


def read_repo_file(relative_path: str) -> str:
    return (REPO_ROOT / relative_path).read_text(encoding="utf-8")
