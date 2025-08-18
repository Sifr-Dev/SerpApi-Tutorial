"""Independent demonstration of the SerpApi Google Search API.

This package is not affiliated with, endorsed by, or published by SerpApi.
It implements only behaviour described in the public documentation:

* https://serpapi.com/search-api
* https://serpapi.com/api-status-and-error-codes
* https://serpapi.com/pagination
"""

from .client import DEFAULT_ENDPOINT, PAGE_SIZE, SearchConfig, SerpApiClient
from .errors import (
    MissingApiKeyError,
    SearchFailedError,
    SerpApiError,
    TransportError,
)

__all__ = [
    "DEFAULT_ENDPOINT",
    "PAGE_SIZE",
    "MissingApiKeyError",
    "SearchConfig",
    "SearchFailedError",
    "SerpApiClient",
    "SerpApiError",
    "TransportError",
]

__version__ = "1.0.0"
