from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://worknomad:worknomad_dev_password@localhost:5432/worknomad"
    jwt_secret: str = "change_me"
    jwt_algorithm: str = "HS256"

    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin_dev_password"
    minio_bucket: str = "submissions"
    minio_secure: bool = False

    classification_service_url: str = "http://localhost:8003"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
