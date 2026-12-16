"""Приложение procrastinate и очереди воркера (D-04, 10 §6.1).

Очередь — таблицы procrastinate в схеме ``procrastinate`` той же БД (миграция 0007).
Функции и триггеры библиотеки ссылаются на свои таблицы без схемы, поэтому соединения
воркера открываются с ``search_path=procrastinate``. Подключение прямое, без пулера
транзакций: воркер слушает ``LISTEN/NOTIFY`` (10 §6.1).

Соединение создаётся лениво, при ``app.open_async()``: импорт модуля к БД не ходит.
"""

from procrastinate import App, PsycopgConnector

from netscope.common.config import get_settings
from netscope.common.db import psycopg_conninfo

QUEUE_INGEST = "ingest"
"""Тяжёлые загрузки: RIB-вид, топология, справочники. Идут по одной (``HEAVY_LOCK``)."""

QUEUE_DEFAULT = "default"
"""Обслуживание: сверка версий, зависшие и старые задачи, MRT-кеш."""

INGEST_QUEUES = (QUEUE_INGEST, QUEUE_DEFAULT)
"""Очереди роли ``ingest``: тяжёлые и обслуживание в одном процессе (локально, шаг 1)."""

HEAVY_LOCK = "ingest-heavy"
"""Блокировка procrastinate тяжёлых задач: одновременно выполняется одна (D-02, 10 §6.1)."""

_SEARCH_PATH = "-c search_path=procrastinate"


def make_connector(conninfo: str) -> PsycopgConnector:
    """Коннектор очереди: пул psycopg с ``search_path=procrastinate``.

    Пул небольшой: задачи, LISTEN, периодика и heartbeat воркера (бюджет — 16 §4.1).
    """
    return PsycopgConnector(
        conninfo=conninfo,
        kwargs={"options": _SEARCH_PATH},
        min_size=1,
        max_size=6,
    )


app = App(connector=make_connector(psycopg_conninfo(get_settings())))
