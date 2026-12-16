"""Курсорная пагинация списков API (07 §3.3).

Курсор непрозрачен для клиента: ``c1.<base64url(offset)>``. Испорченный курсор или смещение
больше ``MAX_OFFSET`` — ``422`` (огромное смещение не доходит до SQL).
"""

import base64
from urllib.parse import urlencode

from fastapi import Request

from netscope.app.api.envelope import Links
from netscope.app.api.errors import ApiError, ProblemError, TransportCode

MAX_OFFSET = 1_000_000  # списки карточек короче; больше — испорченный курсор


def cursor_offset(cursor: str | None) -> int:
    """Смещение из курсора; без курсора — 0.

    Raises:
        ApiError: курсор испорчен (``422 VALIDATION_ERROR``).
    """
    if not cursor:
        return 0
    try:
        prefix, token = cursor.split(".", 1)
        offset = int(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode())
        if prefix != "c1" or not 0 <= offset <= MAX_OFFSET:
            raise ValueError(cursor)
    except ValueError as exc:
        raise ApiError(
            422,
            TransportCode.VALIDATION_ERROR,
            "Invalid request",
            errors=[ProblemError(pointer="cursor", message="Invalid cursor", code="value_error")],
        ) from exc
    return offset


def next_cursor(offset: int, limit: int, has_more: bool) -> str | None:
    """Курсор следующей страницы; на последней — None."""
    if not has_more:
        return None
    token = base64.urlsafe_b64encode(str(offset + limit).encode()).rstrip(b"=").decode()
    return f"c1.{token}"


def page_links(request: Request, offset: int, limit: int, has_more: bool) -> Links:
    """Ссылки страницы: ``self`` — этот запрос, ``next`` — тот же запрос со следующим курсором.

    Остальные параметры запроса переносятся в ``next`` как есть.
    """
    path = request.url.path
    self_ = f"{path}?{request.url.query}" if request.url.query else path
    following = next_cursor(offset, limit, has_more)
    if following is None:
        return Links(self_=self_, next=None)
    params = [(k, v) for k, v in request.query_params.multi_items() if k not in ("limit", "cursor")]
    params += [("limit", str(limit)), ("cursor", following)]
    return Links(self_=self_, next=f"{path}?{urlencode(params)}")
