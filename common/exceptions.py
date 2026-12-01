from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class DomainError(APIException):
    """A business-rule violation. Subclasses set status_code and default_code."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "domain_error"


class InsufficientFunds(DomainError):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Insufficient funds."
    default_code = "insufficient_funds"


class InvalidTransition(DomainError):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This action is not allowed in the current state."
    default_code = "invalid_transition"


class CurrencyMismatch(DomainError):
    default_detail = "Wallet currencies do not match."
    default_code = "currency_mismatch"


class IdempotencyConflict(DomainError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_detail = "Idempotency-Key was already used with a different request."
    default_code = "idempotency_conflict"


def api_exception_handler(exc, context):
    """Adds a stable machine-readable `code` next to DRF's `detail`."""
    response = exception_handler(exc, context)
    if response is not None and isinstance(exc, APIException) and isinstance(response.data, dict):
        if "detail" in response.data:
            codes = exc.get_codes()
            response.data["code"] = codes if isinstance(codes, str) else "invalid"
    return response
