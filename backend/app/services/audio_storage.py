import os
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class AudioStorageError(RuntimeError):
    pass


def _fernet() -> Fernet:
    configured = settings.audio_encryption_key.strip()
    # 不再由 JWT_SECRET 派生：两把密钥职责分离，JWT 泄露不应连带录音可解密。
    # 未配置独立密钥时明确报错，由调用方降级（保留转写文本、不落盘录音）并标注。
    if not configured or configured.lower().startswith("replace-with"):
        raise AudioStorageError(
            "AUDIO_ENCRYPTION_KEY 未配置，语音加密存储已禁用；"
            "请生成独立 Fernet 密钥后写入 .env"
            "（python -c \"from cryptography.fernet import Fernet; "
            "print(Fernet.generate_key().decode())\"）"
        )
    try:
        return Fernet(configured.encode("utf-8"))
    except (ValueError, TypeError):
        raise AudioStorageError("AUDIO_ENCRYPTION_KEY 不是有效的 Fernet 密钥") from None


def _storage_dir() -> Path:
    directory = Path(settings.audio_storage_dir)
    directory.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError:
        pass
    return directory


def save_encrypted_audio(audio_bytes: bytes) -> str:
    filename = f"{uuid4().hex}.enc"
    token = _fernet().encrypt(audio_bytes)
    (_storage_dir() / filename).write_bytes(token)
    return filename


def load_decrypted_audio(filename: str) -> bytes:
    safe_name = Path(filename).name
    if safe_name != filename:
        raise AudioStorageError("非法音频文件名")
    path = _storage_dir() / safe_name
    if not path.is_file():
        raise AudioStorageError("音频文件不存在")
    try:
        return _fernet().decrypt(path.read_bytes())
    except InvalidToken:
        raise AudioStorageError("音频解密失败") from None


def delete_audio(filename: str | None) -> None:
    if not filename:
        return
    safe_name = Path(filename).name
    if safe_name != filename:
        return
    try:
        (_storage_dir() / safe_name).unlink(missing_ok=True)
    except OSError:
        pass
