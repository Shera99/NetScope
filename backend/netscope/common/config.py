"""Конфигурация приложения из переменных окружения с префиксом ``NETSCOPE_``.

Значения берутся только из окружения: секретов в коде и в репозитории нет.
Пример переменных — ``.env.example`` в корне репозитория.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки процесса NetScope."""

    model_config = SettingsConfigDict(env_prefix="NETSCOPE_", extra="ignore")

    env: Literal["dev", "test", "prod"] = Field(
        default="dev",
        description="Окружение запуска.",
    )
    database_url: PostgresDsn = Field(
        description=(
            "DSN PostgreSQL. Драйвер — psycopg 3 (D-03), "
            "например postgresql+psycopg://user:pass@host:5432/db."
        ),
    )
    db_connect_timeout_s: int = Field(
        default=3,
        ge=1,
        le=60,
        description="Таймаут установления соединения с БД, секунды.",
    )
    data_dir: Path = Field(
        default=Path("data"),
        description=(
            "Каталог данных: MRT-кеш (mrt/), статистика сессий, набор путей. "
            "В Docker Compose — /app/data (папка data/ репозитория, не коммитится)."
        ),
    )

    @property
    def mrt_cache_dir(self) -> Path:
        """Каталог MRT-кеша (сырые дампы хранятся не дольше 72 ч)."""
        return self.data_dir / "mrt"


@lru_cache
def get_settings() -> Settings:
    """Возвращает настройки процесса; окружение читается один раз."""
    return Settings()  # обязательные поля приходят из окружения
