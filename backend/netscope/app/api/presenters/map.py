"""Манифест слоёв карты (запись модуля ``tiles``) → схема ответа ``MapLayers`` (07 §11.6)."""

from typing import Any

from netscope.app.api.policy import NO_WITHHELD
from netscope.app.api.policy_hits import note_withheld
from netscope.app.api.schemas.map import MapLayers
from netscope.sources.public import SourceId
from netscope.tiles.public import CLASSES, RETAINED_DAYS

_CLASS_SOURCE = {c.class_name: c.source for c in CLASSES}


def map_layers(
    record: dict[str, Any] | None, withheld: frozenset[SourceId] = NO_WITHHELD
) -> MapLayers:
    """Опубликованная запись; манифеста ещё нет — пустой список слоёв.

    Слой источника, отозванного после публикации, — недоступен уже сейчас: файлы снимет
    следующая ``netscope tiles publish``, а политика применяется при каждом чтении (07 §14).
    """
    if record is None:
        return MapLayers(
            manifest_version=None,
            published_at=None,
            layers=[],
            retained_versions_days=RETAINED_DAYS,
        )
    layers = [_displayable(layer, withheld) for layer in record["layers"]]
    return MapLayers.model_validate({**record, "layers": layers})


def _displayable(layer: dict[str, Any], withheld: frozenset[SourceId]) -> dict[str, Any]:
    source = _CLASS_SOURCE.get(layer["class"])
    if source not in withheld or not layer["available"]:
        return layer
    note_withheld("field_hidden", {source})
    return {
        "id": layer["id"],
        "class": layer["class"],
        "available": False,
        "reason_code": "SOURCE_NOT_DISPLAYABLE",
    }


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
