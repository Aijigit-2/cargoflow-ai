"""Single error format for the whole API.

{"error": {"code": "validation_error", "message": "...", "details": {...}, "request_id": "..."}}

Business-rule violations raised by services as ValidationError(..., code="trip_locked") additionally carry
"reason": "trip_locked", so clients can react without parsing messages.
"""

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .request_context import request_id_var

logger = logging.getLogger(__name__)


# Codes DRF uses for ordinary field validation; anything else is a business rule code set by a service.
GENERIC_CODES = frozenset(
    {
        "invalid",
        "required",
        "null",
        "blank",
        "empty",
        "max_length",
        "min_length",
        "max_value",
        "min_value",
        "max_digits",
        "max_decimal_places",
        "max_whole_digits",
        "does_not_exist",
        "incorrect_type",
        "invalid_choice",
        "not_a_list",
        "unique",
        "date",
        "datetime",
        "no_name",
        "max_string_length",
    }
)


class PlanRestriction(exceptions.APIException):
    """The company's subscription does not allow this (expired, limit reached, feature not in plan). HTTP 402."""

    status_code = status.HTTP_402_PAYMENT_REQUIRED
    default_detail = "Действие недоступно на текущем тарифе."
    default_code = "plan_restriction"


def _leaf_codes(codes) -> set[str]:
    if isinstance(codes, dict):
        return set().union(*(_leaf_codes(v) for v in codes.values())) if codes else set()
    if isinstance(codes, list):
        return set().union(*(_leaf_codes(v) for v in codes)) if codes else set()
    return {str(codes)}


def business_reason(exc: exceptions.ValidationError) -> str | None:
    codes = _leaf_codes(exc.get_codes())
    if len(codes) == 1 and not codes & GENERIC_CODES:
        return codes.pop()
    return None


def error_response(code: str, message: str, http_status: int, details=None, headers=None, reason=None) -> Response:
    body = {"error": {"code": code, "message": message, "details": details or {}, "request_id": request_id_var.get()}}
    if reason:
        body["error"]["reason"] = reason
    return Response(body, status=http_status, headers=headers)


def api_exception_handler(exc, context):
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return error_response("server_error", "Внутренняя ошибка сервера.", status.HTTP_500_INTERNAL_SERVER_ERROR)

    if isinstance(exc, exceptions.ValidationError):
        return error_response(
            "validation_error",
            "Проверьте введённые данные.",
            response.status_code,
            details=response.data,
            reason=business_reason(exc),
        )

    detail = getattr(exc, "detail", "")
    code = getattr(detail, "code", None) or getattr(exc, "default_code", "error")
    headers = {k: v for k, v in response.headers.items() if k in ("Retry-After", "WWW-Authenticate")}
    reason = str(code) if isinstance(exc, PlanRestriction) else None
    return error_response(str(code), str(detail), response.status_code, headers=headers, reason=reason)
