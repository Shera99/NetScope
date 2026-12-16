"""Слой OSM: ЦОД и станции высадки кабелей в ``catalog.osm_telecom_object`` (06 §7.1).

Отдельная таблица: объекты OSM не сливаются с IX-F, PeeringDB и другими источниками ни в
таблицах, ни в тайлах (Collective Database ODbL). Новая выборка подменяет таблицу целиком.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import psycopg
from psycopg import Connection

from netscope.sources.public import (
    SourceId,
    set_dataset_status,
    sync_registry,
    upsert_dataset_version,
)

OsmType = Literal["node", "way", "relation"]
TelecomKind = Literal["data_center", "cable_landing_station"]
_TYPE_CODE: dict[str, int] = {"node": 0, "way": 1, "relation": 2}


@dataclass(frozen=True, slots=True)
class OsmTelecomObject:
    """ЦОД или станция высадки из OSM: точка — узел или центр way/relation."""

    osm_type: OsmType
    osm_id: int
    kind: TelecomKind
    name: str | None
    operator: str | None
    lon: float
    lat: float

    @property
    def feature_id(self) -> int:
        """Целый id для тайлов: osm_id·10 + тип (узел, way и relation с одним id различаются)."""
        return self.osm_id * 10 + _TYPE_CODE[self.osm_type]


def replace_osm_telecom(
    conninfo: str, objects: Iterable[OsmTelecomObject], version_label: str, data_as_of: datetime
) -> dict[str, int]:
    """Подменяет слой OSM новой выборкой; возвращает число объектов по видам."""
    counts = {"data_center": 0, "cable_landing_station": 0}
    with psycopg.connect(conninfo, autocommit=True) as conn, conn.transaction():
        sync_registry(conn)
        dv_id = upsert_dataset_version(
            conn, SourceId.OSM_TELECOM.value, version_label, data_as_of, "building"
        )
        conn.execute("TRUNCATE catalog.osm_telecom_object")
        conn.execute(
            "CREATE TEMP TABLE osm_stage (osm_type text, osm_id bigint, kind text, name text, "
            "operator text, lon float8, lat float8) ON COMMIT DROP"
        )
        seen: set[tuple[str, int]] = set()
        with conn.cursor().copy("COPY osm_stage FROM STDIN") as copy:
            for o in objects:
                if (o.osm_type, o.osm_id) in seen:
                    continue
                seen.add((o.osm_type, o.osm_id))
                copy.write_row((o.osm_type, o.osm_id, o.kind, o.name, o.operator, o.lon, o.lat))
                counts[o.kind] += 1
        conn.execute(
            """
            INSERT INTO catalog.osm_telecom_object (osm_type, osm_id, kind, name, operator, geom,
              dataset_version_id)
            SELECT osm_type, osm_id, kind, name, operator,
              ST_SetSRID(ST_MakePoint(lon, lat), 4326), %s
            FROM osm_stage
            """,
            (dv_id,),
        )
        set_dataset_status(conn, [dv_id], "published", counts)
    return counts


def iter_osm_telecom(conn: Connection[Any]) -> Iterator[OsmTelecomObject]:
    """Объекты слоя OSM для тайлов."""
    rows = conn.execute(
        "SELECT osm_type, osm_id, kind, name, operator, ST_X(geom), ST_Y(geom) "
        "FROM catalog.osm_telecom_object ORDER BY kind DESC, osm_type, osm_id"
    ).fetchall()
    for t, i, k, n, op, lon, lat in rows:
        yield OsmTelecomObject(t, int(i), k, n, op, float(lon), float(lat))
