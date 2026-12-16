"""NetScope — Interactive Internet Infrastructure & Network Route Analysis Platform.

Backend устроен как модульный монолит (ADF D-01). Пакеты модулей соответствуют
BC1–BC11 (05 §4), слой приложения (HTTP API и воркеры) — ``netscope.app``,
точки входа одного образа — CLI ``netscope`` (``netscope.app.cli``).
"""

from importlib.metadata import version

__version__ = version("netscope")
