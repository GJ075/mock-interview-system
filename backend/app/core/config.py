from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "大学生模拟面试智能评估与闭环反馈系统"
    app_env: str = "development"
    app_version: str = "0.2.0"
    cors_origins: str = "http://localhost:3000"
    database_url: str = (
        "postgresql+asyncpg://postgres:mock_interview_dev_password@localhost:5433/mock_interview"
    )
    jwt_secret: str = Field(default="replace-with-a-long-random-string", min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=1440, ge=1, le=1440)

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
