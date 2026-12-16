"""Границы модулей в SQL (05 §4.2): модуль читает и пишет только свою схему PostgreSQL.

import-linter проверяет импорты (FF-01), но не текст SQL: запрос ``FROM sources.…`` из
кода ``routing`` он пропустит. Этот тест ищет в коде каждого модуля обращения к таблицам
чужих схем. Чужие данные — только через ``<модуль>.public`` (или опубликованный VIEW).
"""

import re
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "netscope"
# Схемы PostgreSQL модулей (06 §2): имя схемы совпадает с именем модуля.
SCHEMAS = frozenset(
    {"sources", "catalog", "routing", "geo", "search", "tiles", "history"}
    | {"measurements", "identity", "edge"}
)
_TABLE_REF = re.compile(
    r"\b(?:FROM|JOIN|INTO|UPDATE|TABLE|TRUNCATE)\s+(?P<schema>[a-z_]+)\.[a-z_]", re.IGNORECASE
)
MODULES = sorted(p.parent.name for p in PACKAGE.glob("*/public.py"))


def _foreign_refs(module: str) -> list[str]:
    """Строки кода модуля, где SQL обращается к таблице чужой схемы."""
    found = []
    for path in sorted((PACKAGE / module).rglob("*.py")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in _TABLE_REF.finditer(line):
                schema = match["schema"]
                if schema in SCHEMAS and schema != module:
                    found.append(f"{path.relative_to(PACKAGE)}:{number}: {line.strip()}")
    return found


def test_every_module_is_checked() -> None:
    """Список модулей берётся из пакета: новый модуль попадает под проверку сам."""
    assert {"sources", "routing", "geo", "search", "routes"} <= set(MODULES)


@pytest.mark.parametrize("module", MODULES)
def test_module_sql_touches_only_its_schema(module: str) -> None:
    """SQL модуля не обращается к таблицам чужих схем (05 §4.2, п. 1–2)."""
    assert _foreign_refs(module) == []


def test_detector_finds_foreign_reference() -> None:
    """Самопроверка регулярного выражения на типичных формах запроса."""
    samples = [
        "SELECT max(release_id) FROM sources.data_release",
        "JOIN routing.current_rib_version c ON true",
        "INSERT INTO geo.ip_geo_dbip_load VALUES (1)",
        "TRUNCATE routing.autonomous_system",
    ]
    assert [m["schema"] for s in samples for m in _TABLE_REF.finditer(s)] == [
        "sources",
        "routing",
        "geo",
        "routing",
    ]
    python_import = "from netscope.sources.public import SOURCES"
    assert all(m["schema"] not in SCHEMAS for m in _TABLE_REF.finditer(python_import))
