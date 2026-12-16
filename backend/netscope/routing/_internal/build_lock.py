"""Блокировки сборок: одна сборка RIB-вида и одна публикация топологии за раз.

Сборку запускают и воркер по расписанию, и CLI вручную (10 §6.1: идемпотентные задачи,
состояние — ``pg_advisory_lock``). Две одновременные сборки RIB-вида пишут интервалы
origin одного момента и чистят версии друг друга, поэтому вторая не ждёт, а сразу
отказывает: данные первой будут свежими. Блокировка сеансовая и снимается при закрытии
соединения, в том числе при падении процесса.
"""

from typing import Any

from psycopg import Connection

# Ключи pg_advisory_lock: «NS» и номер блокировки; общие для всех процессов БД.
RIB_BUILD_LOCK = 0x4E53_0001
TOPOLOGY_BUILD_LOCK = 0x4E53_0002


class BuildInProgressError(RuntimeError):
    """Такая же сборка уже идёт в другом процессе (воркер или CLI)."""


def acquire_build_lock(conn: Connection[Any], key: int, what: str) -> None:
    """Берёт сеансовую блокировку сборки, не дожидаясь чужой.

    Соединение — в autocommit: блокировка живёт до его закрытия, а не до конца транзакции.

    Raises:
        BuildInProgressError: блокировку держит другой процесс.
    """
    row = conn.execute("SELECT pg_try_advisory_lock(%s)", (key,)).fetchone()
    if row is None or not row[0]:
        raise BuildInProgressError(f"{what}: сборка уже идёт в другом процессе")
