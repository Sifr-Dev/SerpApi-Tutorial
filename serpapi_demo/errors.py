"""Errors raised by the demonstration client.

The HTTP status semantics below are taken from SerpApi's public
"Status and Error Codes" page:

    https://serpapi.com/api-status-and-error-codes

This module is part of an independent demonstration project. It is not
an official SerpApi SDK.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

#: Status codes documented by SerpApi, with their documented meaning.
DOCUMENTED_STATUS_LABELS: Dict[int, str] = {
    200: "OK",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    410: "Gone",
    429: "Too Many Requests",
    500: "Server Error",
    503: "Service Unavailable",
}

#: Actionable hints. Each one paraphrases the official documentation and
#: does not add behaviour that the documentation does not describe.
HTTP_HINTS: Dict[int, str] = {
    400: (
        "The request was rejected. Check that `q` is present and that the "
        "parameters are valid (for example, `location` cannot be combined "
        "with `uule`, `lat` or `lon`)."
    ),
    401: (
        "No valid API key was provided. Set `SERPAPI_API_KEY` to the private "
        "key from https://serpapi.com/manage-api-key."
    ),
    403: (
        "The account for this API key does not have permission for this "
        "request; this usually means the account has been deleted."
    ),
    404: "The requested resource does not exist.",
    410: "The search expired and has been deleted from the archive.",
    429: (
        "The hourly throughput limit for this key was exceeded, or the "
        "account has run out of searches. Retrying only helps in the "
        "throughput case; check your plan at https://serpapi.com/plan."
    ),
    500: "Something went wrong on SerpApi's end. Retry with backoff.",
    503: (
        "Something went wrong on SerpApi's end. Retry with backoff; contact "
        "support@serpapi.com if it persists."
    ),
}


class SerpApiError(Exception):
    """Base class for every failure raised by this demo.

    ``message`` is either the human-readable ``error`` string returned by
    SerpApi or a description generated locally. ``status`` is the HTTP
    status code when one was received. The API key is never part of any
    message.
    """

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        payload: Optional[Any] = None,
        hint: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.payload = payload
        self.hint = hint

    @classmethod
    def from_http(cls, status: int, payload: Any) -> "SerpApiError":
        """Build an error from a non-2xx response.

        SerpApi documents a single ``{"error": "..."}`` field for failures.
        """
        message = None
        if isinstance(payload, dict):
            candidate = payload.get("error")
            if isinstance(candidate, str) and candidate.strip():
                message = candidate.strip()
        if message is None:
            label = DOCUMENTED_STATUS_LABELS.get(status, "Unexpected status")
            message = f"HTTP {status} ({label})"
        return cls(message, status=status, payload=payload, hint=HTTP_HINTS.get(status))


class MissingApiKeyError(SerpApiError):
    """No API key was configured and no offline mock was requested."""

    def __init__(self) -> None:
        super().__init__(
            "No API key configured.",
            hint=(
                "Set the SERPAPI_API_KEY environment variable, pass --api-key, "
                "or run the offline demo with --mock."
            ),
        )


class TransportError(SerpApiError):
    """The request never produced an HTTP response (DNS, TLS, timeout...)."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            hint=(
                "Check network connectivity and the endpoint. Transport errors "
                "are retried when --retries is greater than 0."
            ),
        )


class SearchFailedError(SerpApiError):
    """HTTP 200 whose ``search_metadata.status`` is ``Error``.

    SerpApi documents that a search starts as ``Processing`` and resolves to
    ``Success`` or ``Error``; an ``Error`` status can accompany a 200 or 503
    response and carries a top-level ``error`` message.
    """

    def __init__(self, message: str, *, payload: Optional[Any] = None) -> None:
        super().__init__(
            message,
            payload=payload,
            hint=(
                "The search encountered an error before it completed (for "
                "example a proxy timeout or an internal error). Retry later."
            ),
        )
