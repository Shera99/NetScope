"""Цикл мониторинга: проверки раз в ``monitor_interval_s`` и сигналы Healthchecks (17 §4).

Схема «мёртвой руки»: всё хорошо — сигнал, проблема — сигнала нет, только запись
``/log`` с причиной. Healthchecks поднимает тревогу, если сигнала нет дольше периода и
допуска проверки. Поэтому она сработает и тогда, когда упал сам мониторинг, Docker или
сервер, а короткий сбой и перезапуск при выкатке её не вызывают.

Отдельный процесс, а не задача воркера: иначе о смерти воркера никто бы не сообщил.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

import psycopg

from netscope.app.monitor import checks
from netscope.common.config import Settings
from netscope.common.db import connect
from netscope.common.logging import configure_logging
from netscope.integrations.public import PingKind, send_ping

logger = logging.getLogger("netscope.monitor")

# Одна группа проверок не должна остановить цикл: зависший запрос к БД — тоже проблема.
CHECK_TIMEOUT_S = 60.0


@dataclass(frozen=True, slots=True)
class Report:
    """Итог группы проверок: имя и найденные проблемы."""

    name: str
    problems: tuple[str, ...]

    @property
    def text(self) -> str:
        """Тело сигнала: ``OK`` или проблемы по строкам."""
        return "\n".join(self.problems) or "OK"


async def _run(name: str, settings: Settings, now: datetime) -> Report:
    api_url = settings.monitor_api_url.rstrip("/")
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_S), await connect(settings) as conn:
            if name == "server":
                problems = await checks.server_problems(
                    conn, api_url, settings.data_dir, settings.monitor_min_free_pct, now
                )
            else:
                problems = await checks.data_problems(conn, api_url, now, settings.tiles_url_prefix)
    except (psycopg.Error, TimeoutError, OSError) as exc:
        # Только вид ошибки: в тексте psycopg бывают адрес и имя пользователя БД.
        problems = [f"проверка не выполнена: {type(exc).__name__}"]
    return Report(name, tuple(problems))


async def check_all(settings: Settings, now: datetime | None = None) -> tuple[Report, Report]:
    """Обе группы проверок: ``server`` и ``data``."""
    moment = now or datetime.now(UTC)
    return await _run("server", settings, moment), await _run("data", settings, moment)


async def report_all(settings: Settings, reports: tuple[Report, Report]) -> None:
    """Пишет итог в лог и шлёт сигналы; группа без адреса — только лог."""
    urls = (settings.healthcheck_server_url, settings.healthcheck_data_url)
    for report, url in zip(reports, urls, strict=True):
        logger.log(
            logging.WARNING if report.problems else logging.INFO,
            "Проверка мониторинга",
            extra={
                "action": "monitor_check",
                "check": report.name,
                "ok": not report.problems,
                "problems": list(report.problems),
            },
        )
        if address := url.get_secret_value():
            kind = PingKind.LOG if report.problems else PingKind.OK
            await send_ping(address, kind, report.text)


async def run_monitor(settings: Settings) -> None:
    """Бесконечный цикл; неожиданная ошибка пишется в лог и цикл не прерывает."""
    configure_logging()
    while True:
        try:
            await report_all(settings, await check_all(settings))
        except Exception:
            logger.exception("Сбой цикла мониторинга", extra={"action": "monitor_failed"})
        await asyncio.sleep(settings.monitor_interval_s)
