"""Unit tests for URL construction, validation and retry helpers."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from serpapi_demo.client import PAGE_SIZE, SearchConfig, SerpApiClient
from serpapi_demo.errors import MissingApiKeyError


def make_client(**overrides: object) -> SerpApiClient:
    config = {"api_key": "test-key"}
    config.update(overrides)
    return SerpApiClient(SearchConfig(**config))  # type: ignore[arg-type]


class BuildParamsTest(unittest.TestCase):
    def test_documented_defaults(self) -> None:
        client = make_client()
        params = client.build_params("coffee")
        self.assertEqual(params["engine"], "google")
        self.assertEqual(params["q"], "coffee")
        self.assertEqual(params["device"], "desktop")
        self.assertEqual(params["api_key"], "test-key")
        # start=0 is the documented default and is omitted for a clean URL.
        self.assertNotIn("start", params)
        self.assertNotIn("hl", params)
        self.assertNotIn("gl", params)
        self.assertNotIn("location", params)

    def test_localization_and_pagination_params(self) -> None:
        client = make_client(
            hl="ar",
            gl="sa",
            location="Austin,Texas,United States",
            google_domain="google.com",
            no_cache=True,
        )
        params = client.build_params("قهوة", start=2 * PAGE_SIZE)
        self.assertEqual(params["hl"], "ar")
        self.assertEqual(params["gl"], "sa")
        self.assertEqual(params["location"], "Austin,Texas,United States")
        self.assertEqual(params["google_domain"], "google.com")
        self.assertEqual(params["no_cache"], "true")
        self.assertEqual(params["start"], "20")

    def test_start_must_be_multiple_of_ten(self) -> None:
        client = make_client()
        with self.assertRaisesRegex(ValueError, "multiple of 10"):
            client.build_params("coffee", start=5)
        with self.assertRaisesRegex(ValueError, "0 or greater"):
            client.build_params("coffee", start=-10)

    def test_empty_query_is_rejected(self) -> None:
        client = make_client()
        with self.assertRaisesRegex(ValueError, "non-empty query"):
            client.build_params("   ")

    def test_missing_api_key_is_rejected(self) -> None:
        with self.assertRaises(MissingApiKeyError):
            make_client(api_key="")

    def test_invalid_device_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "desktop, tablet, mobile"):
            make_client(device="watch")


class UrlTest(unittest.TestCase):
    def test_redacted_url_hides_key_and_encodes_unicode(self) -> None:
        client = make_client(hl="ar")
        url = client.redacted_url("قهوة", start=10)
        self.assertNotIn("test-key", url)
        self.assertIn("api_key=REDACTED", url)
        self.assertIn("%D9%82%D9%87%D9%88%D8%A9", url)
        self.assertIn("start=10", url)
        self.assertTrue(url.startswith("https://serpapi.com/search?"))

    def test_build_url_contains_real_key_for_the_request_only(self) -> None:
        client = make_client()
        self.assertIn("api_key=test-key", client.build_url("coffee"))


class RetryDelayTest(unittest.TestCase):
    def test_exponential_backoff_is_capped(self) -> None:
        client = make_client(retry_base_seconds=1.0, retry_max_seconds=3.0)
        self.assertEqual(client._retry_delay(0, None), 1.0)
        self.assertEqual(client._retry_delay(1, None), 2.0)
        self.assertEqual(client._retry_delay(5, None), 3.0)

    def test_retry_after_header_wins_when_numeric(self) -> None:
        client = make_client(retry_base_seconds=1.0, retry_max_seconds=20.0)

        class Headers(dict):
            pass

        self.assertEqual(client._retry_delay(0, Headers({"Retry-After": "7"})), 7.0)
        self.assertEqual(client._retry_delay(0, Headers({"Retry-After": "Wed, 21 Oct"})), 1.0)


if __name__ == "__main__":
    unittest.main()
