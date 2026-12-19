"""Кеш-заголовки и ETag публичных GET (07 §6.1).

- CDN-срок — только в ``Cloudflare-CDN-Cache-Control``; ``s-maxage`` не используется нигде:
  на Cloudflare он отключает ``stale-while-revalidate`` и ``stale-if-error``.
- Браузеру — ``Cache-Control: public, max-age=0`` и ETag.
- ETag = хеш(отпечаток данных, policy_epoch, отпечаток кода, нормализованный запрос): без
  ``policy_epoch`` после отзыва источника ``304`` оставил бы клиента с отозванным значением,
  без отпечатка кода — со старой схемой ответа после выкладки.
- ``If-None-Match`` сравнивается слабо (RFC 9110 §13.1.2): nginx и CDN при сжатии ответа
  превращают ``"…"`` в ``W/"…"``, и клиент возвращает уже слабый тег.
"""

import hashlib
from urllib.parse import urlencode

from fastapi import Request, Response

from netscope.common.build import code_fingerprint

# stale-if-error = 4 ч — SLA снятия тайлов (07 §6.1).
STALE_WHILE_REVALIDATE_S = 60
STALE_IF_ERROR_S = 14400


def normalized_query(request: Request) -> str:
    """Параметры отсортированы, пустые отброшены: эквивалентные ссылки — один ключ."""
    items = sorted((k, v) for k, v in request.query_params.multi_items() if v != "")
    return urlencode(items)


def content_etag(fingerprint: str, policy_epoch: int | str, request: Request) -> str:
    """ETag по отпечатку данных ответа, политике и версии кода.

    Отпечаток — ``sources.data_version`` (выпуск и версии справочников, которые подменяются
    на месте без нового выпуска) или содержимое ответа («Источники», манифест слоёв).
    """
    key = (
        f"{fingerprint}|{policy_epoch}|{code_fingerprint()}|"
        f"{request.url.path}?{normalized_query(request)}"
    )
    return '"' + hashlib.sha256(key.encode()).hexdigest()[:32] + '"'


def is_not_modified(request: Request, etag: str) -> bool:
    """``If-None-Match`` совпадает с текущим ETag (слабое сравнение) — можно отдать ``304``."""
    header = request.headers.get("if-none-match")
    if not header:
        return False
    return header.strip() == "*" or etag.removeprefix("W/") in {
        tag.strip().removeprefix("W/") for tag in header.split(",")
    }


def apply_public_get(response: Response, etag: str, cdn_max_age: int) -> None:
    """Заголовки класса «Публичные GET» (07 §6.1)."""
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "public, max-age=0"
    response.headers["Cloudflare-CDN-Cache-Control"] = (
        f"max-age={cdn_max_age}, stale-while-revalidate={STALE_WHILE_REVALIDATE_S}, "
        f"stale-if-error={STALE_IF_ERROR_S}"
    )
    response.headers["Vary"] = "Accept-Encoding"


def public_get(
    request: Request, response: Response, etag: str, cdn_max_age: int
) -> Response | None:
    """Ставит заголовки публичного GET; если ``If-None-Match`` совпал — готовый ответ ``304``.

    Роутер: ``if (hit := public_get(...)) is not None: return hit``.
    """
    apply_public_get(response, etag, cdn_max_age)
    return not_modified_response(response) if is_not_modified(request, etag) else None


def not_modified_response(response: Response) -> Response:
    """Ответ ``304`` с кеш-заголовками, уже выставленными на ``response``."""
    out = Response(status_code=304)
    for key in ("ETag", "Cache-Control", "Cloudflare-CDN-Cache-Control", "Vary"):
        if key in response.headers:
            out.headers[key] = response.headers[key]
    return out
