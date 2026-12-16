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
            "например postgresql+psycopg://user:pass@host:5432/db (префикс драйвера нужен Alembic)."
        ),
    )
    db_connect_timeout_s: int = Field(
        default=3,
        ge=1,
        le=60,
        description="Таймаут установления соединения с БД, секунды.",
    )
    db_pool_min_size: int = Field(
        default=2,
        ge=0,
        le=20,
        description="Пул соединений процесса api: сколько соединений держать открытыми.",
    )
    db_pool_max_size: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Пул соединений процесса api: потолок (ADF §1 — не больше 20 на процесс).",
    )
    db_pool_timeout_s: float = Field(
        default=5.0,
        gt=0,
        le=60,
        description="Сколько ждать свободное соединение пула, секунды; дольше — 503.",
    )
    app_origins: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173",
        description=(
            "Origin приложения через запятую. Анонимный POST (compare) с заголовком Origin "
            "не из списка отклоняется — 403 CSRF_FAILED (07 §5.3). В dev — адрес Vite."
        ),
    )
    data_dir: Path = Field(
        default=Path("data"),
        description=(
            "Каталог данных: MRT-кеш (mrt/), статистика сессий, набор путей. "
            "В Docker Compose — /app/data (папка data/ репозитория, не коммитится)."
        ),
    )

    @property
    def app_origin_set(self) -> frozenset[str]:
        """Origin приложения (``app_origins``) без пробелов и завершающего ``/``."""
        return frozenset(o.strip().rstrip("/") for o in self.app_origins.split(",") if o.strip())

    @property
    def mrt_cache_dir(self) -> Path:
        """Каталог MRT-кеша (сырые дампы хранятся не дольше 72 ч)."""
        return self.data_dir / "mrt"


@lru_cache
def get_settings() -> Settings:
    """Возвращает настройки процесса; окружение читается один раз."""
    return Settings()  # обязательные поля приходят из окружения
