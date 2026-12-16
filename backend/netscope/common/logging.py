"""Структурированные логи: одна запись — одна строка JSON в stderr.

Поля записи: ``ts`` (UTC), ``level``, ``logger``, ``msg`` и всё, что передано в
``extra``; так же пишет и procrastinate (``action``, ``job``, ``queue`` …). Личных
данных (IP пользователей, токенов) в логи не передаём (CLAUDE.md).
"""

import json
import logging
import sys
from datetime import UTC, datetime
from typing import override

# Стандартные атрибуты LogRecord: всё остальное в записи — поля из ``extra``.
_STANDARD = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {
    "message",
    "asctime",
    "taskName",
}


class JsonFormatter(logging.Formatter):
    """Запись лога → JSON-объект в одну строку (значения не из JSON — через ``str``)."""

    @override
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key, value in vars(record).items():
            if key not in _STANDARD and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Корневой логгер процесса пишет JSON в stderr (вызывается один раз при старте)."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
