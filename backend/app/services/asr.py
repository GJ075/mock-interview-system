import asyncio
import math
import threading
import wave
from dataclasses import dataclass, field

import httpx

from app.core.config import settings


class ASRError(RuntimeError):
    pass


@dataclass
class ASRResult:
    text: str
    confidence: float | None
    segments: list[dict] = field(default_factory=list)
    provider: str = "unknown"
    model: str = ""


class ASRClient:
    def __init__(self) -> None:
        self.mode = settings.asr_mode.strip().lower()
        self.model = settings.asr_model.strip() or "small"
        self.base_url = settings.asr_base_url.strip().rstrip("/")
        self.api_key = settings.asr_api_key.strip()
        self.language = settings.asr_language.strip() or "zh"
        self.timeout = settings.asr_timeout_seconds
        self._local_model = None
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()

    @property
    def provider_name(self) -> str:
        if self.mode == "whisper_local":
            return "faster_whisper"
        if self.mode == "openai":
            return "openai_compatible"
        return self.mode or "disabled"

    @property
    def is_enabled(self) -> bool:
        return self.mode not in {"", "disabled", "off", "none"}

    async def transcribe(
        self,
        audio_bytes: bytes,
        wav_path: str,
        filename: str,
        content_type: str,
    ) -> ASRResult:
        if not self.is_enabled:
            raise ASRError("ASR 已关闭")
        if self.mode == "openai":
            return await self._transcribe_openai(audio_bytes, filename, content_type)
        if self.mode == "whisper_local":
            return await asyncio.to_thread(self._transcribe_local, wav_path)
        raise ASRError(f"不支持的 ASR_MODE: {self.mode}")

    async def _transcribe_openai(
        self, audio_bytes: bytes, filename: str, content_type: str
    ) -> ASRResult:
        if not self.base_url:
            raise ASRError("ASR_BASE_URL 未配置")
        headers: dict[str, str] = {}
        if self.api_key and not self.api_key.lower().startswith("replace-with"):
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/audio/transcriptions",
                    headers=headers,
                    files={
                        "file": (
                            filename,
                            audio_bytes,
                            content_type or "application/octet-stream",
                        )
                    },
                    data={
                        "model": self.model,
                        "language": self.language,
                        "response_format": "verbose_json",
                    },
                )
        except httpx.HTTPError as exc:
            raise ASRError(f"无法连接 ASR 服务: {exc.__class__.__name__}") from None
        if response.status_code >= 400:
            raise ASRError(f"ASR 服务返回 HTTP {response.status_code}")
        try:
            payload = response.json()
        except ValueError:
            raise ASRError("ASR 服务响应格式无效") from None

        text = str(payload.get("text") or "").strip()
        if not text:
            raise ASRError("未识别到有效语音")

        segments: list[dict] = []
        logprobs: list[float] = []
        raw_segments = payload.get("segments") or []
        if isinstance(raw_segments, list):
            for item in raw_segments:
                if not isinstance(item, dict):
                    continue
                segment_text = str(item.get("text") or "").strip()
                avg_logprob = item.get("avg_logprob")
                if isinstance(avg_logprob, (int, float)):
                    logprobs.append(float(avg_logprob))
                def _seg_float(value: object) -> float:
                    try:
                        return float(value or 0.0)  # type: ignore[arg-type]
                    except (TypeError, ValueError):
                        return 0.0

                segments.append(
                    {
                        "start": _seg_float(item.get("start")),
                        "end": _seg_float(item.get("end")),
                        "text": segment_text,
                    }
                )

        confidence: float | None = None
        raw_confidence = payload.get("confidence")
        if isinstance(raw_confidence, (int, float)) and not isinstance(raw_confidence, bool):
            confidence = max(0.0, min(1.0, float(raw_confidence)))
        elif logprobs:
            confidence = max(0.0, min(1.0, math.exp(sum(logprobs) / len(logprobs))))

        return ASRResult(
            text=text,
            confidence=confidence,
            segments=segments,
            provider="openai_compatible",
            model=self.model,
        )

    def _get_local_model(self):
        if self._local_model is not None:
            return self._local_model
        with self._load_lock:
            if self._local_model is not None:
                return self._local_model
            try:
                from faster_whisper import WhisperModel
            except ImportError:
                raise ASRError("未安装 faster-whisper") from None
            try:
                self._local_model = WhisperModel(
                    self.model,
                    device=settings.asr_device,
                    compute_type=settings.asr_compute_type,
                    download_root=settings.asr_model_dir,
                )
            except Exception as exc:
                raise ASRError(f"加载本地 ASR 模型失败: {exc.__class__.__name__}") from None
        return self._local_model

    def _transcribe_local(self, wav_path: str) -> ASRResult:
        model = self._get_local_model()
        try:
            import numpy as np

            with wave.open(wav_path, "rb") as wav:
                if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 16000:
                    raise ASRError("本地 ASR 仅支持 16kHz 单声道 16-bit PCM")
                raw = wav.readframes(wav.getnframes())
            audio_array = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            if audio_array.size == 0:
                raise ASRError("未识别到有效语音")
        except ASRError:
            raise
        except Exception as exc:
            raise ASRError(f"读取音频失败: {exc.__class__.__name__}") from None

        try:
            with self._infer_lock:
                segment_iter, _ = model.transcribe(
                    audio_array,
                    language=self.language or None,
                    beam_size=5,
                    vad_filter=True,
                )
                segments: list[dict] = []
                texts: list[str] = []
                logprobs: list[float] = []
                for segment in segment_iter:
                    segment_text = (getattr(segment, "text", "") or "").strip()
                    if segment_text:
                        texts.append(segment_text)
                    avg_logprob = getattr(segment, "avg_logprob", None)
                    if isinstance(avg_logprob, (int, float)):
                        logprobs.append(float(avg_logprob))
                    segments.append(
                        {
                            "start": float(getattr(segment, "start", 0.0) or 0.0),
                            "end": float(getattr(segment, "end", 0.0) or 0.0),
                            "text": segment_text,
                        }
                    )
        except ASRError:
            raise
        except Exception as exc:
            raise ASRError(f"本地 ASR 识别失败: {exc.__class__.__name__}") from None

        text = " ".join(texts).strip()
        if not text:
            raise ASRError("未识别到有效语音")

        confidence = None
        if logprobs:
            confidence = max(0.0, min(1.0, math.exp(sum(logprobs) / len(logprobs))))
        return ASRResult(
            text=text,
            confidence=confidence,
            segments=segments,
            provider="faster_whisper",
            model=self.model,
        )


asr_client = ASRClient()
