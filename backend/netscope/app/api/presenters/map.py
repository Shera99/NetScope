"""Манифест слоёв карты (запись модуля ``tiles``) → схема ответа ``MapLayers`` (07 §11.6)."""

from typing import Any

from netscope.app.api.schemas.map import MapLayers
from netscope.sources.public import SourceId
from netscope.tiles.public import RETAINED_DAYS


def map_layers(record: dict[str, Any] | None) -> MapLayers:
    """Опубликованная запись как есть; манифеста ещё нет — пустой список слоёв."""
    if record is None:
        return MapLayers(
            manifest_version=None,
            published_at=None,
            layers=[],
            retained_versions_days=RETAINED_DAYS,
        )
    return MapLayers.model_validate(record)


def layer_sources(data: MapLayers) -> list[SourceId]:
    """Источники доступных слоёв — для ``meta.sources`` (неизвестные коды пропускаются)."""
    known = {s.value: s for s in SourceId}
    return [
        known[a.source_id]
        for layer in data.layers
        if layer.available
        for a in layer.attribution
        if a.source_id in known
    ]
