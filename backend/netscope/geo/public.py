"""Публичный интерфейс ``netscope.geo`` (BC5): DB-IP Lite — загрузка и страна по IP."""

from netscope.geo._internal.dbip import DbipRow, GeoReader, replace_dbip

__all__ = ["DbipRow", "GeoReader", "replace_dbip"]
