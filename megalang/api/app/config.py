from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "dev"
    app_debug: bool = True

    database_url: str = "postgresql+asyncpg://megalang:megalang@localhost:5432/megalang"

    jwt_secret: str = "dev-only-do-not-use-in-prod"
    jwt_access_ttl_min: int = 15
    jwt_refresh_ttl_days: int = 30
    jwt_algorithm: str = "HS256"

    cors_origins: str = "http://localhost:3000"

    gemini_api_key: str | None = None
    mymemory_email: str | None = None
    redis_url: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
