"""Сигналы Healthchecks и проверка кода ответа (10 §13.1, 17 §4).

Адрес проверки — секрет: кто его знает, может слать ложные сигналы. Поэтому в лог он не
попадает: сообщаем только вид сбоя, а лог запросов httpx (там URL целиком) выключен.
"""

import json
import logging
from enum import StrEnum
from typing import Any

import httpx

logger = logging.getLogger("netscope.integrations")
logging.getLogger("httpx").setLevel(logging.WARNING)

_TIMEOUT_S = 10.0
_ATTEMPTS = 3


class PingKind(StrEnum):
    """Вид сигнала — суффикс адреса проверки (https://healthchecks.io/docs/http_api/)."""

    OK = ""  # проверка прошла
    LOG = "/log"  # запись в журнал проверки, её состояние не меняется


async def send_ping(
    url: str, kind: PingKind, text: str, transport: httpx.AsyncBaseTransport | None = None
) -> bool:
    """Отправляет сигнал с текстом в теле; ``False`` — не доставлен за три попытки.

    Исключений не бросает: мониторинг не должен падать из-за сети.
    """
    async with httpx.AsyncClient(timeout=_TIMEOUT_S, transport=transport) as client:
        error = ""
        for _ in range(_ATTEMPTS):
            try:
                response = await client.post(url.rstrip("/") + kind, content=text.encode())
            except (httpx.HTTPError, httpx.InvalidURL) as exc:
                error = type(exc).__name__
                continue
            if response.is_success:
                return True
            error = f"HTTP {response.status_code}"
    logger.warning("Сигнал не доставлен", extra={"action": "ping_failed", "error": error})
    return False


async def http_status(url: str, transport: httpx.AsyncBaseTransport | None = None) -> int | None:
    """Код ответа ``GET url``; ``None`` — ответа нет (соединение, таймаут)."""
    async with httpx.AsyncClient(timeout=_TIMEOUT_S, transport=transport) as client:
        try:
            return (await client.get(url)).status_code
        except (httpx.HTTPError, httpx.InvalidURL):
            return None


async def fetch_json(
    url: str, transport: httpx.AsyncBaseTransport | None = None
) -> dict[str, Any] | None:
    """Объект JSON по адресу; ``None`` — ответа нет, код не 2xx или это не объект JSON."""
    async with httpx.AsyncClient(timeout=_TIMEOUT_S, transport=transport) as client:
        try:
            response = (await client.get(url)).raise_for_status()
            body = json.loads(response.content)
        except (httpx.HTTPError, httpx.InvalidURL, ValueError):
            return None
    return body if isinstance(body, dict) else None
