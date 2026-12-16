"""Кеш-заголовки и ETag публичных GET (07 §6.1).

- CDN-срок — только в ``Cloudflare-CDN-Cache-Control``; ``s-maxage`` не используется нигде:
  на Cloudflare он отключает ``stale-while-revalidate`` и ``stale-if-error``.
- Браузеру — ``Cache-Control: public, max-age=0`` и сильный ETag.
- ETag = хеш(release_id, policy_epoch, нормализованный запрос): без ``policy_epoch``
  после отзыва источника ``304`` оставил бы клиента с отозванным значением.
"""

import hashlib
from urllib.parse import urlencode

from fastapi import Request, Response

# stale-if-error = 4 ч — SLA снятия тайлов (07 §6.1).
STALE_WHILE_REVALIDATE_S = 60
STALE_IF_ERROR_S = 14400


def normalized_query(request: Request) -> str:
    """Параметры отсортированы, пустые отброшены: эквивалентные ссылки — один ключ."""
    items = sorted((k, v) for k, v in request.query_params.multi_items() if v != "")
    return urlencode(items)


def strong_etag(release_id: int | None, policy_epoch: int | str, request: Request) -> str:
    """Сильный ETag ответа на этот запрос в этой версии данных и политики."""
    key = f"{release_id}|{policy_epoch}|{request.url.path}?{normalized_query(request)}"
    return '"' + hashlib.sha256(key.encode()).hexdigest()[:32] + '"'


def content_etag(fingerprint: str, policy_epoch: int | str, request: Request) -> str:
    """Сильный ETag по отпечатку содержимого, а не по выпуску данных.

    Для ответов, которые меняются без нового выпуска: «Источники» зависят от версий
    справочников, подменяемых на месте, и от времени (статус свежести).
    """
    key = f"{fingerprint}|{policy_epoch}|{request.url.path}?{normalized_query(request)}"
    return '"' + hashlib.sha256(key.encode()).hexdigest()[:32] + '"'


def is_not_modified(request: Request, etag: str) -> bool:
    """``If-None-Match`` совпадает с текущим ETag — можно отдать ``304``."""
    header = request.headers.get("if-none-match")
    if not header:
        return False
    return header.strip() == "*" or etag in {tag.strip() for tag in header.split(",")}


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
