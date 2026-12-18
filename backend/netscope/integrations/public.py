"""Публичный интерфейс модуля ``integrations``: исходящие вызовы к сервисам (FF-02).

Шаг 2 (17 §4, D-16): ``send_ping`` — сигнал проверки Healthchecks, ``http_status`` — код
ответа своего ``api`` по внутренней сети. Провайдеры измерений появятся на шаге 3.
"""

from netscope.integrations._internal.monitoring import PingKind, http_status, send_ping

__all__ = ["PingKind", "http_status", "send_ping"]
