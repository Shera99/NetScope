"""Конфигурация приложения из переменных окружения с префиксом ``NETSCOPE_``.

Значения берутся только из окружения: секретов в коде и в репозитории нет.
Пример переменных — ``.env.example`` в корне репозитория.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, PostgresDsn, SecretStr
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
    db_statement_timeout_ms: int = Field(
        default=5000,
        ge=100,
        le=60_000,
        description=(
            "Потолок одного запроса к БД в процессе api, мс (11 §8, 10 §4.5); дольше — 503. "
            "Загрузок, миграций и CLI не касается."
        ),
    )
    l1_route_slots: int = Field(
        default=7,
        ge=1,
        le=100,
        description=(
            "Слой лимитов L1: одновременных расчётов маршрутов на процесс api (16 §7); "
            "сравнение из n маршрутов занимает n. Больше — 503 SERVICE_UNAVAILABLE."
        ),
    )
    app_origins: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173",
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
    mrt_cache_max_age_hours: float = Field(
        default=72.0,
        gt=0,
        le=24 * 30,
        description=(
            "Воркер удаляет из MRT-кеша дампы старше этого срока, часы (08 §5.1: ≤ 72 ч). "
            "Набор дампов 11 коллекторов — около 1,6 ГБ, новый — каждые 8 ч."
        ),
    )
    basemap_max_zoom: int = Field(
        default=7,
        ge=0,
        le=12,
        description=(
            "Верхний zoom выборки подложки Protomaps (D-08: в проде z0–10 через Worker). "
            "Скачивается по сборке 2026-12-16: z6 — 45 МБ, z7 — 191 МБ, z8 — 566 МБ, z9 — 1,6 ГБ, "
            "z10 — 3,8 ГБ; хранится примерно впятеро меньше. "
            "Выше верхнего zoom карта показывает подложку с овер-зумом."
        ),
    )
    tiles_url_prefix: str = Field(
        default="/tiles",
        description=(
            "Префикс URL файлов тайлов в манифесте: локально — статический сервер tiles за "
            "прокси Vite, на шаге 2 — домен тайлов (R2 за CDN)."
        ),
    )
    worker_concurrency: int = Field(
        default=2,
        ge=1,
        le=8,
        description=(
            "Сколько задач воркер выполняет одновременно. Тяжёлые загрузки (очередь ingest) "
            "всё равно идут по одной — у них общая блокировка (D-02, 10 §6.1)."
        ),
    )

    healthcheck_server_url: SecretStr = Field(
        default=SecretStr(""),
        description=(
            "Адрес проверки Healthchecks «server» (БД, api, воркер, диск); пусто — только лог. "
            "Секрет: знающий адрес может слать ложные сигналы."
        ),
    )
    healthcheck_data_url: SecretStr = Field(
        default=SecretStr(""),
        description="Адрес проверки Healthchecks «data» (свежесть, RIB-вид, загрузки).",
    )
    monitor_api_url: str = Field(
        default="http://127.0.0.1:8000",
        description="Адрес api для проверок мониторинга; в compose — http://api:8000.",
    )
    monitor_interval_s: int = Field(
        default=300,
        ge=30,
        le=3600,
        description="Как часто мониторинг выполняет проверки, секунды.",
    )
    monitor_min_free_pct: float = Field(
        default=15.0,
        ge=0,
        le=100,
        description="Свободного места на диске меньше, % — проблема (10 §14.2, A9).",
    )

    @property
    def app_origin_set(self) -> frozenset[str]:
        """Origin приложения (``app_origins``) без пробелов и завершающего ``/``."""
        return frozenset(o.strip().rstrip("/") for o in self.app_origins.split(",") if o.strip())

    @property
    def tiles_dir(self) -> Path:
        """Каталог тайлов: входы классов (sources/) и раздаваемые файлы (public/)."""
        return self.data_dir / "tiles"

    @property
    def mrt_cache_dir(self) -> Path:
        """Каталог MRT-кеша (сырые дампы хранятся не дольше 72 ч)."""
        return self.data_dir / "mrt"


@lru_cache
def get_settings() -> Settings:
    """Возвращает настройки процесса; окружение читается один раз."""
    return Settings()  # обязательные поля приходят из окружения
