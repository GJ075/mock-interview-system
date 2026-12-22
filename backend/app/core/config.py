from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "大学生模拟面试智能评估与闭环反馈系统"
    app_env: str = "development"
    app_version: str = "0.9.0"
    cors_origins: str = "http://localhost:3000"
    database_url: str = (
        "postgresql+asyncpg://postgres:mock_interview_dev_password@localhost:5433/mock_interview"
    )
    jwt_secret: str = Field(default="replace-with-a-long-random-string", min_length=32)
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

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
