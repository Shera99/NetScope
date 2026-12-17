"""Источник данных → схема ответа ``SourceInfo`` (07 §11.14)."""

from netscope.app.api.schemas.sources import LicenseOut, SourceAttributionOut, SourceInfo
from netscope.sources.public import SourceState


def source_info(state: SourceState) -> SourceInfo:
    """Источник для API; у ``not_displayed`` — только id и статус (R2-6)."""
    src = state.source
    if state.status == "not_displayed":
        return SourceInfo(
            id=src.id.value,
            status=state.status,
            name=None,
            kind=None,
            used_for=None,
            dataset_version=None,
            data_as_of=None,
            update_cadence=None,
            collectors=[],
            derived_from=[],
            license=None,
            attribution=None,
        )
    return SourceInfo(
        id=src.id.value,
        status=state.status,
        name=src.public_name,
        kind=src.kind,
        used_for=src.used_for,
        dataset_version=state.dataset_version,
        data_as_of=state.data_as_of,
        update_cadence=src.update_cadence,
        collectors=list(state.collectors),
        derived_from=[d.value for d in src.derived_from],
        license=LicenseOut(
            code=src.license_code,
            name=src.license_name,
            url=src.terms_url,
            share_alike=src.share_alike,
            cite_required=src.cite_required,
        ),
        attribution=SourceAttributionOut(
            text=src.attribution_text,
            url=src.home_url,
            notice=src.notice or None,
            logo_url=src.logo_path or None,
        ),
    )
