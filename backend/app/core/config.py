from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "EpiTrace GIS"
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str = "postgresql+psycopg2://epitrace:epitrace_change_me_in_prod@localhost:5432/epitrace_gis"
    JWT_SECRET: str = "dev-only-jwt-secret-change-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    FIELD_ENCRYPTION_KEY: str = "change-this-32-byte-encryption-key-prod"
    CORS_ORIGINS: str = "http://localhost:8080,http://localhost:5173"
    DEMO_MODE: bool = True
    SEED_DEMO_DATA: bool = True
    APP_TIMEZONE: str = "Asia/Ho_Chi_Minh"
    DATA_RETENTION_DAYS: int = 3650

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
