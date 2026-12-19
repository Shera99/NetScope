"""Ошибки API по RFC 9457 (``application/problem+json``) — 07 §4.

Два словаря кодов (07 §4.2): доменный ``ReasonCode`` (22 кода, нормативно 07 §4.3) и
транспортный ``TransportCode`` (07 §4.4). ``Problem.code`` — значение из их
объединения. Все ошибки, включая валидацию FastAPI, отдаются в этом формате;
сырой ``detail: [...]`` FastAPI наружу не уходит.

Доменные исключения модулей (``routing``, ``routes``) переводятся в коды HTTP здесь, в
одном месте: роутеры их не ловят. Пересборка данных — ``503 DATA_REBUILDING``, неизвестный
``route_id`` — ``404``, неразрешимая точка — ``422`` с кандидатами, маршрута нет или он
повторяется — ``422`` с указателем на элемент запроса, ``m.``-идентификатор — ``401``.
"""

import logging
from enum import StrEnum
from typing import Any, Literal

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from netscope.app.api.policy_hits import ROUTING_SOURCES, note_withheld
from netscope.routes.public import (
    DuplicateRouteError,
    EndpointUnresolvedError,
    MeasuredRouteError,
    NoRouteError,
    RouteNotFoundError,
    RouteResult,
)
from netscope.routing.public import DataRebuildingError
from netscope.sources.public import SourceId

logger = logging.getLogger(__name__)

# Базовый URI типов ошибок; домен — после выбора оператора и домена (07 §4.1, `[U]`).
PROBLEM_TYPE_BASE = "https://netscope.example/problems/"
# Retry-After при недоступной БД или исчерпанном пуле, секунды.
DB_UNAVAILABLE_RETRY_S = 5
# Retry-After при пересборке RIB-вида, секунды.
DATA_REBUILDING_RETRY_S = 30


class ReasonCode(StrEnum):
    """Доменный каталог ``reason_code`` (07 §4.3): и в ошибках, и в элементах ``unavailable``."""

    TARGET_NOT_IN_RIB = "TARGET_NOT_IN_RIB"
    NO_PROBE_WITHIN_LEVEL = "NO_PROBE_WITHIN_LEVEL"
    LEVEL_REQUIRES_EXPLICIT_CHOICE = "LEVEL_REQUIRES_EXPLICIT_CHOICE"
    QUOTA_EXHAUSTED = "QUOTA_EXHAUSTED"
    PROVIDER_BUDGET_EXHAUSTED = "PROVIDER_BUDGET_EXHAUSTED"
    POLICY_DENIED = "POLICY_DENIED"
    TARGET_OPTED_OUT = "TARGET_OPTED_OUT"
    SOURCE_NOT_DISPLAYABLE = "SOURCE_NOT_DISPLAYABLE"
    KIND_NOT_APPLICABLE = "KIND_NOT_APPLICABLE"
    ENDPOINT_AMBIGUOUS = "ENDPOINT_AMBIGUOUS"
    ENDPOINT_NEEDS_NETWORK_CHOICE = "ENDPOINT_NEEDS_NETWORK_CHOICE"
    GEO_RADIUS_TOO_LARGE = "GEO_RADIUS_TOO_LARGE"
    TIME_WINDOW_MISMATCH = "TIME_WINDOW_MISMATCH"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    DATA_REBUILDING = "DATA_REBUILDING"
    GEO_PROBE_POSITION_UNVERIFIED = "GEO_PROBE_POSITION_UNVERIFIED"
    GEO_METHOD_NOT_VALIDATED = "GEO_METHOD_NOT_VALIDATED"
    ENDPOINT_NOT_POSITIONED = "ENDPOINT_NOT_POSITIONED"
    NO_VANTAGE_FOR_SUBSTITUTION = "NO_VANTAGE_FOR_SUBSTITUTION"
    MEASUREMENT_NOT_REQUESTED = "MEASUREMENT_NOT_REQUESTED"
    ENDPOINT_UNRESOLVABLE = "ENDPOINT_UNRESOLVABLE"
    TARGET_RATE_LIMITED = "TARGET_RATE_LIMITED"


class TransportCode(StrEnum):
    """Транспортные коды протокольного уровня (07 §4.4); в полях ``reason_code`` не встречаются."""

    BAD_REQUEST = "BAD_REQUEST"
    IDEMPOTENCY_KEY_REQUIRED = "IDEMPOTENCY_KEY_REQUIRED"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    FORBIDDEN = "FORBIDDEN"
    REAUTH_REQUIRED = "REAUTH_REQUIRED"
    CSRF_FAILED = "CSRF_FAILED"
    TURNSTILE_FAILED = "TURNSTILE_FAILED"
    NOT_FOUND = "NOT_FOUND"
    IDEMPOTENCY_IN_PROGRESS = "IDEMPOTENCY_IN_PROGRESS"
    STATE_CONFLICT = "STATE_CONFLICT"
    ROUTE_VERSION_RETIRED = "ROUTE_VERSION_RETIRED"
    CURSOR_EXPIRED = "CURSOR_EXPIRED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    URI_TOO_LONG = "URI_TOO_LONG"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    IDEMPOTENCY_KEY_REUSED = "IDEMPOTENCY_KEY_REUSED"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    SERVICE_READ_ONLY = "SERVICE_READ_ONLY"


class ProblemError(BaseModel):
    """Ошибка валидации одного параметра или поля."""

    pointer: str = Field(
        description="Имя query-параметра или JSON Pointer поля тела.", examples=["at"]
    )
    message: str = Field(
        description="Что не так (английский).", examples=["Only 'latest' is supported"]
    )
    code: str = Field(description="Машинный код проверки.", examples=["value_error"])


class Candidate(BaseModel):
    """Вариант разрешения неоднозначной конечной точки."""

    type: Literal["asn"] = Field(description="Тип кандидата.", examples=["asn"])
    asn: int = Field(description="ASN кандидата.", examples=[13238])


class Problem(BaseModel):
    """Ошибка по RFC 9457 с расширениями NetScope (07 §4.1)."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "type": f"{PROBLEM_TYPE_BASE}data-rebuilding",
                    "title": "Routing data is being rebuilt",
                    "status": 503,
                    "detail": "No published RIB view version; retry shortly.",
                    "instance": "/v1/routes",
                    "code": "DATA_REBUILDING",
                    "request_id": "req_01JF3Q8Z7M2K9T4VXW6N5B0C1D",
                    "retry_after": 30,
                }
            ]
        }
    )

    type: str = Field(
        description="URI типа ошибки: базовый адрес + code в kebab-case.",
        examples=[f"{PROBLEM_TYPE_BASE}validation-error"],
    )
    title: str = Field(
        description="Краткое описание (английский, стабильный).", examples=["Invalid request"]
    )
    status: int = Field(description="HTTP-статус.", examples=[422])
    detail: str | None = Field(
        default=None,
        description="Подробности (английский).",
        examples=["Parameter 'b' is required"],
    )
    instance: str | None = Field(default=None, description="Путь запроса.", examples=["/v1/routes"])
    code: ReasonCode | TransportCode = Field(
        description="Код из объединения ReasonCode (07 §4.3) и TransportCode (07 §4.4).",
        examples=["VALIDATION_ERROR"],
    )
    request_id: str = Field(
        description="Идентификатор запроса, дублирует заголовок X-Request-ID.",
        examples=["req_01JF3Q8Z7M2K9T4VXW6N5B0C1D"],
    )
    retry_after: int | None = Field(
        default=None,
        description="Через сколько секунд повторить (дублирует Retry-After).",
        examples=[30],
    )
    errors: list[ProblemError] | None = Field(
        default=None, description="Ошибки валидации по параметрам.", examples=[None]
    )
    candidates: list[Candidate] | None = Field(
        default=None,
        description="Варианты для ENDPOINT_AMBIGUOUS и ENDPOINT_NEEDS_NETWORK_CHOICE.",
        examples=[[{"type": "asn", "asn": 13238}, {"type": "asn", "asn": 208398}]],
    )


class ApiError(Exception):
    """Ошибка, которую обработчик превращает в Problem."""

    def __init__(
        self,
        status: int,
        code: ReasonCode | TransportCode,
        title: str,
        detail: str | None = None,
        *,
        retry_after: int | None = None,
        errors: list[ProblemError] | None = None,
        candidates: list[Candidate] | None = None,
    ) -> None:
        super().__init__(detail or title)
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail
        self.retry_after = retry_after
        self.errors = errors
        self.candidates = candidates


def route_template(request: Request) -> str:
    """Шаблон пути (``/v1/ips/{ip}``) для логов: в самом пути бывает IP пользователя."""
    return str(getattr(request.scope.get("route"), "path", "unmatched"))


def problem_response(request: Request, err: ApiError) -> JSONResponse:
    """Тело Problem, ``no-store`` и ``Retry-After`` (07 §4.1, §6.1: ошибки не кешируются)."""
    request_id = str(getattr(request.state, "request_id", ""))
    body = Problem(
        type=PROBLEM_TYPE_BASE + err.code.value.lower().replace("_", "-"),
        title=err.title,
        status=err.status,
        detail=err.detail,
        instance=request.url.path,
        code=err.code,
        request_id=request_id,
        retry_after=err.retry_after,
        errors=err.errors,
        candidates=err.candidates,
    )
    headers = {"Cache-Control": "no-store", "X-Request-ID": request_id}
    if err.retry_after is not None:
        headers["Retry-After"] = str(err.retry_after)
    return JSONResponse(
        body.model_dump(mode="json", exclude_none=True),
        status_code=err.status,
        media_type="application/problem+json",
        headers=headers,
    )


def install_problem_handlers(app: FastAPI) -> None:
    """Регистрирует обработчики: ApiError, валидация FastAPI, HTTP-исключения, прочие ошибки."""

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        return problem_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            ProblemError(
                pointer=".".join(
                    str(p) for p in e.get("loc", ()) if p not in ("query", "path", "body")
                ),
                message=str(e.get("msg", "")),
                code=str(e.get("type", "invalid")),
            )
            for e in exc.errors()
        ]
        err = ApiError(422, TransportCode.VALIDATION_ERROR, "Invalid request", errors=errors)
        return problem_response(request, err)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = TransportCode.NOT_FOUND if exc.status_code == 404 else TransportCode.BAD_REQUEST
        return problem_response(request, ApiError(exc.status_code, code, str(exc.detail)))

    @app.exception_handler(PoolTimeout)
    @app.exception_handler(psycopg.OperationalError)
    async def _database_unavailable(request: Request, exc: Exception) -> JSONResponse:
        # Нет свободного соединения пула или БД недоступна: временно, клиент повторит.
        logger.warning("БД недоступна: %s (%s)", route_template(request), type(exc).__name__)
        err = ApiError(
            503,
            TransportCode.SERVICE_UNAVAILABLE,
            "Service temporarily unavailable",
            retry_after=DB_UNAVAILABLE_RETRY_S,
        )
        return problem_response(request, err)

    @app.exception_handler(DataRebuildingError)
    async def _rebuilding(request: Request, exc: DataRebuildingError) -> JSONResponse:
        err = ApiError(
            503,
            ReasonCode.DATA_REBUILDING,
            "Routing data is being rebuilt",
            "No published RIB view version; retry shortly.",
            retry_after=DATA_REBUILDING_RETRY_S,
        )
        return problem_response(request, err)

    @app.exception_handler(RouteNotFoundError)
    async def _route_not_found(request: Request, exc: RouteNotFoundError) -> JSONResponse:
        return problem_response(request, route_not_found())

    @app.exception_handler(EndpointUnresolvedError)
    async def _endpoint(request: Request, exc: EndpointUnresolvedError) -> JSONResponse:
        withheld: frozenset[SourceId] = getattr(request.state, "withheld", frozenset())
        return problem_response(request, endpoint_error(exc.result, withheld))

    @app.exception_handler(MeasuredRouteError)
    async def _measured(request: Request, exc: MeasuredRouteError) -> JSONResponse:
        err = ApiError(
            401,
            TransportCode.AUTH_REQUIRED,
            "Authentication required",
            "Measured routes are available to signed-in users.",
        )
        return problem_response(request, err)

    @app.exception_handler(NoRouteError)
    async def _no_route(request: Request, exc: NoRouteError) -> JSONResponse:
        message = f"No route between A and B: {exc.reason_code}"
        return problem_response(request, invalid(exc.pointer, message, code=exc.reason_code))

    @app.exception_handler(DuplicateRouteError)
    async def _duplicate(request: Request, exc: DuplicateRouteError) -> JSONResponse:
        return problem_response(request, invalid(exc.pointer, "The same route is listed twice"))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Необработанная ошибка: %s", route_template(request))
        err = ApiError(500, TransportCode.INTERNAL_ERROR, "Internal server error")
        return problem_response(request, err)


def problem_examples(
    *items: tuple[int, ReasonCode | TransportCode, str],
) -> dict[int | str, dict[str, Any]]:
    """Блок ``responses`` для OpenAPI: модель Problem и пример на каждый код (07 §13.3, п. 4)."""
    by_status: dict[int, dict[str, Any]] = {}
    for status, code, title in items:
        entry = by_status.setdefault(
            status,
            {
                "model": Problem,
                "description": title,
                "content": {"application/problem+json": {"examples": {}}},
            },
        )
        entry["content"]["application/problem+json"]["examples"][code.value] = {
            "summary": title,
            "value": {
                "type": PROBLEM_TYPE_BASE + code.value.lower().replace("_", "-"),
                "title": title,
                "status": status,
                "code": code.value,
                "request_id": "req_01JF3Q8Z7M2K9T4VXW6N5B0C1D",
                "instance": "/v1/routes",
            },
        }
    return {status: entry for status, entry in by_status.items()}


def invalid(pointer: str, message: str, *, code: str = "value_error") -> ApiError:
    """``422 VALIDATION_ERROR`` с указателем на поле или элемент запроса."""
    return ApiError(
        422,
        TransportCode.VALIDATION_ERROR,
        "Invalid request",
        errors=[ProblemError(pointer=pointer, message=message, code=code)],
    )


def route_not_found() -> ApiError:
    """``404``: неизвестный или испорченный ``route_id`` или вариант больше не наблюдается."""
    return ApiError(
        404,
        TransportCode.NOT_FOUND,
        "Route not found",
        "Unknown route id, or the route is no longer observed in the current data.",
    )


def endpoint_error(result: RouteResult, withheld: frozenset[SourceId] = frozenset()) -> ApiError:
    """``422`` по неразрешимой точке; detail — по-английски (07 §4.1), кандидаты — при MOAS.

    Кандидаты — origin AS из RIB-вида: при отозванном RIS или RouteViews не выдаются (D-29).
    """
    code = result.reason_code or "VALIDATION_ERROR"
    titles = {
        "ENDPOINT_AMBIGUOUS": "Endpoint is ambiguous",
        "ENDPOINT_NEEDS_NETWORK_CHOICE": "Endpoint needs a network choice",
        "VALIDATION_ERROR": "Invalid request",
    }
    details = {
        "ENDPOINT_AMBIGUOUS": "The endpoint prefix has several origin ASes (MOAS); "
        "repeat the request with one of the candidates.",
        "ENDPOINT_NEEDS_NETWORK_CHOICE": "A place is not a network; choose an AS or a prefix.",
        "VALIDATION_ERROR": "Endpoint is not an IP address, a prefix or an AS number.",
    }
    candidates = [Candidate(type="asn", asn=asn) for asn in result.candidates] or None
    if candidates and (blocked := withheld & ROUTING_SOURCES):
        note_withheld("field_hidden", blocked)
        candidates = None
    enum_code: ReasonCode | TransportCode = (
        TransportCode.VALIDATION_ERROR if code == "VALIDATION_ERROR" else ReasonCode(code)
    )
    return ApiError(422, enum_code, titles[code], details[code], candidates=candidates)
