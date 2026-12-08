"""A small, dependency-free client for the SerpApi Google Search API.

Verified against the official public documentation on 2025-01-06:

* API reference .... https://serpapi.com/search-api
* Errors ........... https://serpapi.com/api-status-and-error-codes
* Pagination ....... https://serpapi.com/pagination

This is an independent demonstration, not an official SerpApi SDK. It
implements only the parameters it documents below and never claims
behaviour that is not in the public docs.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterator, Optional, Tuple

from .errors import (
    MissingApiKeyError,
    SearchFailedError,
    SerpApiError,
    TransportError,
)

#: Documented endpoint for the Google Search API.
DEFAULT_ENDPOINT = "https://serpapi.com/search"

#: Google returns results in pages of 10; the `start` offset is documented
#: as 0, 10, 20, ... for the 1st, 2nd, 3rd page.
PAGE_SIZE = 10

#: Status codes that are worth retrying: the documented throughput/quota
#: response and server-side failures. Everything else is deterministic.
RETRYABLE_STATUS = frozenset({429, 500, 503})

#: Documented `device` values.
SUPPORTED_DEVICES = ("desktop", "tablet", "mobile")

USER_AGENT = "serpapi-independent-demo/1.0"


@dataclass(frozen=True)
class SearchConfig:
    """Configuration for :class:`SerpApiClient`.

    Only documented parameters are exposed. ``hl`` and ``gl`` are Google's
    language and country codes; ``location`` is a canonical location name
    such as ``"Austin,Texas,United States"`` (see the Locations API).
    """

    api_key: str
    endpoint: str = DEFAULT_ENDPOINT
    engine: str = "google"
    hl: Optional[str] = None
    gl: Optional[str] = None
    location: Optional[str] = None
    device: str = "desktop"
    google_domain: Optional[str] = None
    no_cache: bool = False
    timeout: float = 20.0
    retries: int = 0
    retry_base_seconds: float = 1.0
    retry_max_seconds: float = 20.0

    def validate(self) -> None:
        if not self.api_key:
            raise MissingApiKeyError()
        if self.device not in SUPPORTED_DEVICES:
            raise ValueError(
                "device must be one of: " + ", ".join(SUPPORTED_DEVICES)
            )
        if not self.endpoint.startswith(("http://", "https://")):
            raise ValueError("endpoint must be an http:// or https:// URL")
        if self.timeout <= 0:
            raise ValueError("timeout must be greater than 0")
        if self.retries < 0:
            raise ValueError("retries must be 0 or greater")
        if self.retry_base_seconds < 0 or self.retry_max_seconds < 0:
            raise ValueError("retry delay seconds must be 0 or greater")


class SerpApiClient:
    """Thin wrapper around one documented endpoint.

    The client builds query strings with :mod:`urllib.parse`, sends them with
    :mod:`urllib.request`, maps documented HTTP errors to exceptions, checks
    ``search_metadata.status``, and optionally retries documented 429/500/503
    responses and transport failures with exponential backoff.
    """

    def __init__(
        self,
        config: SearchConfig,
        *,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        config.validate()
        self.config = config
        self._sleep = sleep

    # ------------------------------------------------------------------
    # URL construction
    # ------------------------------------------------------------------
    def build_params(self, query: str, start: int = 0) -> Dict[str, str]:
        """Return the documented query parameters for one page.

        ``api_key`` is placed last so redacted URLs stay readable.
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("A non-empty query (`q`) is required.")
        if start < 0:
            raise ValueError("start must be 0 or greater")
        if start % PAGE_SIZE != 0:
            raise ValueError(
                "start must be a multiple of 10; the documented page offsets "
                "are 0, 10, 20, ..."
            )

        params: Dict[str, str] = {"engine": self.config.engine, "q": query}
        if self.config.hl:
            params["hl"] = self.config.hl
        if self.config.gl:
            params["gl"] = self.config.gl
        if self.config.location:
            params["location"] = self.config.location
        if self.config.google_domain:
            params["google_domain"] = self.config.google_domain
        if self.config.device:
            params["device"] = self.config.device
        if self.config.no_cache:
            params["no_cache"] = "true"
        if start:
            params["start"] = str(start)
        params["api_key"] = self.config.api_key
        return params

    def build_url(self, query: str, start: int = 0) -> str:
        """Return the full request URL, including the API key.

        Never log this value; use :meth:`redacted_url` for diagnostics.
        """
        params = self.build_params(query, start)
        return f"{self.config.endpoint}?{urllib.parse.urlencode(params)}"

    def redacted_url(self, query: str, start: int = 0) -> str:
        """Return the request URL with the API key replaced by ``REDACTED``."""
        params = self.build_params(query, start)
        params["api_key"] = "REDACTED"
        return f"{self.config.endpoint}?{urllib.parse.urlencode(params)}"

    # ------------------------------------------------------------------
    # Requests
    # ------------------------------------------------------------------
    def search(self, query: str, start: int = 0) -> Dict[str, Any]:
        """Request one page of results and return the decoded JSON object.

        Raises :class:`SerpApiError` for documented HTTP failures and
        :class:`SearchFailedError` when the response reports
        ``search_metadata.status == "Error"``.

        A ``Success`` response with no organic results is *not* treated as a
        failure: SerpApi documents that an empty result set is still a
        successful search and carries a top-level ``error`` message.
        """
        url = self.build_url(query, start)
        attempt = 0

        while True:
            try:
                status, payload, headers = self._fetch(url)
            except TransportError:
                if attempt < self.config.retries:
                    self._sleep(self._retry_delay(attempt, None))
                    attempt += 1
                    continue
                raise

            if 200 <= status < 300:
                self._raise_for_search_status(payload)
                if not isinstance(payload, dict):
                    raise SerpApiError(
                        "SerpApi returned a JSON value that is not an object.",
                        status=status,
                    )
                return payload

            retryable = status in RETRYABLE_STATUS
            if retryable and attempt < self.config.retries:
                self._sleep(self._retry_delay(attempt, headers))
                attempt += 1
                continue
            raise SerpApiError.from_http(status, payload)

    def paginate(
        self,
        query: str,
        *,
        pages: int = 1,
        start: int = 0,
    ) -> Iterator[Tuple[int, Dict[str, Any]]]:
        """Yield ``(start_offset, response)`` for up to ``pages`` pages.

        Pages advance by 10, matching Google's documented offsets. Iteration
        stops early when a page has no organic results or when SerpApi does
        not return ``serpapi_pagination.next``.
        """
        if pages < 1:
            raise ValueError("pages must be 1 or greater")

        offset = start
        for _ in range(pages):
            payload = self.search(query, start=offset)
            yield offset, payload

            results = payload.get("organic_results") or []
            if not results:
                return
            pagination = payload.get("serpapi_pagination")
            if isinstance(pagination, dict):
                if not pagination.get("next"):
                    return
            elif len(results) < PAGE_SIZE:
                # Defensive fallback: no pagination block at all.
                return
            offset += PAGE_SIZE

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _fetch(self, url: str) -> Tuple[int, Any, Any]:
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout) as response:
                body = response.read()
                return response.status, self._decode(body, response.status), response.headers
        except urllib.error.HTTPError as exc:
            # HTTPError is also a response: read the documented error body.
            try:
                body = exc.read()
                return (
                    exc.code,
                    self._decode(body, exc.code),
                    getattr(exc, "headers", None),
                )
            finally:
                exc.close()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise TransportError(f"Network error while contacting SerpApi: {reason}") from exc

    @staticmethod
    def _decode(body: bytes, status: int) -> Any:
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SerpApiError(
                f"SerpApi returned a response that was not valid JSON (HTTP {status}).",
                status=status,
            ) from exc

    @staticmethod
    def _raise_for_search_status(payload: Any) -> None:
        if not isinstance(payload, dict):
            return
        metadata = payload.get("search_metadata")
        if isinstance(metadata, dict) and metadata.get("status") == "Error":
            message = payload.get("error")
            if not isinstance(message, str) or not message.strip():
                message = "The search failed before it could be completed."
            raise SearchFailedError(message.strip(), payload=payload)

    def _retry_delay(self, attempt: int, headers: Any) -> float:
        if headers is not None:
            retry_after = headers.get("Retry-After")
            if isinstance(retry_after, str) and retry_after.isdigit():
                return min(float(retry_after), self.config.retry_max_seconds)
        delay = self.config.retry_base_seconds * (2 ** attempt)
        return min(delay, self.config.retry_max_seconds)

