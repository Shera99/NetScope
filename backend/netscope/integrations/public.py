"""Публичный интерфейс модуля ``integrations``: исходящие вызовы к сервисам (FF-02).

Шаг 2 (17 §4, D-16): ``send_ping`` — сигнал проверки Healthchecks, ``http_status`` — код
ответа своего ``api`` по внутренней сети, ``fetch_json`` — манифест тайлов на
сайте. Провайдеры измерений появятся на шаге 3.
"""

from netscope.integrations._internal.monitoring import PingKind, fetch_json, http_status, send_ping

__all__ = ["PingKind", "fetch_json", "http_status", "send_ping"]
