import logging
import secrets
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# 占位符/弱口令特征：命中即视为未配置，绝不允许以已知值启动。
_PLACEHOLDER_MARKERS = ("replace-with", "change-me", "changeme", "placeholder", "example")
_DEV_ENVS = {"development", "dev", "local", "test", "testing"}


def _is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    return not lowered or any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "大学生模拟面试智能评估与闭环反馈系统"
    app_env: str = "development"
    app_version: str = "0.9.0"
    cors_origins: str = "http://localhost:3000"
    # 无默认口令：未配置时仅指向本机无口令连接（trust 认证的本地库）；
    # 正式部署必须通过 DATABASE_URL 注入含强口令的连接串（docker-compose 由 POSTGRES_PASSWORD 组装）。
    database_url: str = "postgresql+asyncpg://postgres@localhost:5433/mock_interview"
    # 无已知默认值：为空/占位符时，开发环境自动生成随机密钥并警告（重启后旧 token 失效），
    # 非开发环境直接启动报错。生成固定密钥：openssl rand -hex 32
    jwt_secret: str = ""
    seed_demo_accounts: bool = False
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=1440, ge=1, le=1440)

    embedding_mode: str = "hash"
    embedding_model: str = "BAAI/bge-m3"
    embedding_base_url: str = ""
    embedding_api_key: str = ""
    embedding_dim: int = Field(default=1024, ge=128, le=4096)
    embedding_timeout_seconds: int = Field(default=180, ge=5, le=600)
    knowledge_chunk_size: int = Field(default=450, ge=300, le=600)
    knowledge_chunk_overlap: int = Field(default=50, ge=0, le=200)
    knowledge_chunk_min_size: int = Field(default=310, ge=100, le=600)
    knowledge_min_similarity: float = Field(default=0.35, ge=0.0, le=1.0)

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    deepseek_timeout_seconds: int = Field(default=30, ge=5, le=120)
    deepseek_temperature: float = Field(default=0.1, ge=0, le=1)

    asr_mode: str = "disabled"
    asr_model: str = "small"
    asr_base_url: str = ""
    asr_api_key: str = ""
    asr_language: str = "zh"
    asr_timeout_seconds: int = Field(default=180, ge=10, le=600)
    asr_device: str = "cpu"
    asr_compute_type: str = "int8"
    asr_model_dir: str = "/models/whisper"
    audio_storage_dir: str = "/data/audio"
    audio_encryption_key: str = ""
    audio_max_bytes: int = Field(default=20 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)

    @model_validator(mode="after")
    def _validate_secrets(self) -> "Settings":
        if _is_placeholder(self.database_url):
            raise ValueError(
                "DATABASE_URL 未配置或仍为占位符，请在 .env 中填写真实连接串"
            )
        if _is_placeholder(self.jwt_secret) or len(self.jwt_secret.strip()) < 32:
            if self.app_env.strip().lower() in _DEV_ENVS:
                self.jwt_secret = secrets.token_urlsafe(48)
                logger.warning(
                    "JWT_SECRET 未配置或过短，开发环境已自动生成随机密钥；"
                    "重启后已签发 token 将失效。固定密钥请执行 openssl rand -hex 32 后写入 .env"
                )
            else:
                raise ValueError(
                    "JWT_SECRET 未配置、为占位符或长度不足 32，拒绝启动；"
                    "请执行 openssl rand -hex 32 生成后写入环境变量"
                )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
