from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "langgraph-runtime"
    app_env: str = "dev"
    app_port: int = 8000

    db_host: str
    db_port: int = 3306
    db_name: str
    db_user: str
    db_password: str

    log_level: str = "INFO"

    operator_http_timeout: int = 10
    operator_http_retry: int = 2

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
