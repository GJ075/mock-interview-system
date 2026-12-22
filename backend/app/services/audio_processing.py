import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from app.services.speech_features import AudioStats, analyze_wav


class AudioProcessingError(RuntimeError):
    pass


_MIME_SUFFIX = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/mp4": ".m4a",
    "audio/m4a": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/flac": ".flac",
}


def _guess_suffix(filename: str, content_type: str) -> str:
    base_mime = content_type.split(";")[0].strip().lower()
    if base_mime in _MIME_SUFFIX:
        return _MIME_SUFFIX[base_mime]
    suffix = Path(filename or "").suffix.lower()
    if suffix in {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".flac"}:
        return suffix
    return ".audio"


@contextmanager
def decoded_audio(audio_bytes: bytes, filename: str, content_type: str):
    with tempfile.TemporaryDirectory(prefix="interview-audio-") as temp_dir:
        input_path = Path(temp_dir) / f"input{_guess_suffix(filename, content_type)}"
        wav_path = Path(temp_dir) / "audio.wav"
        input_path.write_bytes(audio_bytes)
        try:
            process = subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(input_path),
                    "-vn",
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-f",
                    "wav",
                    str(wav_path),
                ],
                capture_output=True,
                timeout=30,
                check=False,
            )
        except FileNotFoundError:
            raise AudioProcessingError("ffmpeg 未安装，无法解码音频") from None
        except subprocess.TimeoutExpired:
            raise AudioProcessingError("音频解码超时") from None
        if process.returncode != 0 or not wav_path.exists():
            raise AudioProcessingError("音频格式无法解析")
        try:
            stats: AudioStats = analyze_wav(str(wav_path))
        except Exception:
            raise AudioProcessingError("音频特征分析失败") from None
        if stats.duration_sec <= 0:
            raise AudioProcessingError("音频时长无效")
        yield str(wav_path), stats
