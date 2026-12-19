"""ETag и ``If-None-Match`` (07 §6.1): слабое сравнение и версия кода в теге."""

import pytest
from starlette.requests import Request

from netscope.app.api import caching


def _request(if_none_match: str | None = None) -> Request:
    headers = [(b"if-none-match", if_none_match.encode())] if if_none_match else []
    return Request(
        {"type": "http", "path": "/v1/routes", "query_string": b"a=1", "headers": headers}
    )


@pytest.mark.parametrize(
    ("header", "matches"),
    [
        ('"x"', True),
        ('W/"x"', True),  # так тег возвращается из-за gzip в nginx и на CDN
        ('"y", W/"x"', True),
        ("*", True),
        ('W/"y"', False),
        (None, False),
    ],
)
def test_if_none_match_is_weak(header: str | None, matches: bool) -> None:
    assert caching.is_not_modified(_request(header), '"x"') is matches


def test_etag_depends_on_code(monkeypatch: pytest.MonkeyPatch) -> None:
    """После выкладки новой схемы ответа прежний тег не подтверждается."""
    before = caching.content_etag("r1", 0, _request())
    assert caching.content_etag("r1", 0, _request()) == before
    monkeypatch.setattr(caching, "code_fingerprint", lambda: "other")
    assert caching.content_etag("r1", 0, _request()) != before
