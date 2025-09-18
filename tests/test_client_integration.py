"""End-to-end tests against the bundled offline mock server.

No real SerpApi key and no internet access are required.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from serpapi_demo.client import SearchConfig, SerpApiClient
from serpapi_demo.errors import SearchFailedError, SerpApiError, TransportError
from serpapi_demo.mock_server import MockSerpApiServer


class MockBackedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = MockSerpApiServer().start()
        self.addCleanup(self.server.stop)

    def make_client(self, **overrides: object) -> SerpApiClient:
        config = {
            "api_key": "demo-key",
            "endpoint": self.server.endpoint,
            "retry_base_seconds": 0.0,
            "timeout": 5.0,
        }
        config.update(overrides)
        return SerpApiClient(SearchConfig(**config))  # type: ignore[arg-type]

    # -- happy path ----------------------------------------------------
    def test_single_page_uses_documented_parameters(self) -> None:
        client = self.make_client(hl="en", gl="us")
        payload = client.search("coffee")

        self.assertEqual(payload["search_metadata"]["status"], "Success")
        self.assertEqual(len(payload["organic_results"]), 10)
        self.assertEqual(payload["organic_results"][0]["position"], 1)

        sent = self.server.requests[0]["params"]
        self.assertEqual(sent["engine"], "google")
        self.assertEqual(sent["q"], "coffee")
        self.assertEqual(sent["hl"], "en")
        self.assertEqual(sent["gl"], "us")
        self.assertEqual(sent["api_key"], "demo-key")
        self.assertEqual(sent["device"], "desktop")
        self.assertNotIn("start", sent)

    def test_pagination_stops_when_no_next_page(self) -> None:
        client = self.make_client(hl="en", gl="us")
        pages = list(client.paginate("coffee", pages=10))
        offsets = [offset for offset, _ in pages]

        self.assertEqual(offsets, [0, 10, 20])
        self.assertEqual(
            sum(len(payload["organic_results"]) for _, payload in pages), 23
        )
        requested_starts = [
            request["params"].get("start") for request in self.server.requests
        ]
        self.assertEqual(requested_starts, [None, "10", "20"])
        # A page without `serpapi_pagination.next` ends the loop.
        self.assertNotIn("next", pages[-1][1]["serpapi_pagination"])

    def test_arabic_results_and_language_parameter(self) -> None:
        client = self.make_client(hl="ar", gl="sa")
        pages = list(client.paginate("قهوة", pages=5))

        self.assertEqual(len(pages), 2)
        first = pages[0][1]["organic_results"][0]
        self.assertIn("القهوة", first["title"])
        self.assertEqual(pages[0][1]["search_information"]["query_displayed"], "قهوة")
        self.assertEqual(self.server.requests[0]["params"]["hl"], "ar")
        self.assertEqual(self.server.requests[0]["params"]["gl"], "sa")

    # -- documented error bodies --------------------------------------
    def test_invalid_key_maps_to_401(self) -> None:
        client = self.make_client()
        with self.assertRaises(SerpApiError) as raised:
            client.search("demo-error-401")
        self.assertEqual(raised.exception.status, 401)
        self.assertIn("Invalid API key", raised.exception.message)

    def test_bad_request_maps_to_400(self) -> None:
        client = self.make_client()
        with self.assertRaises(SerpApiError) as raised:
            client.search("demo-error-400")
        self.assertEqual(raised.exception.status, 400)
        self.assertEqual(raised.exception.message, "Missing query `q` parameter.")

    def test_other_documented_client_errors_map_to_status(self) -> None:
        for status in (403, 404, 410):
            with self.subTest(status=status):
                client = self.make_client()
                with self.assertRaises(SerpApiError) as raised:
                    client.search(f"demo-error-{status}")
                self.assertEqual(raised.exception.status, status)
                self.assertTrue(raised.exception.hint)

    def test_out_of_searches_maps_to_429_without_retry(self) -> None:
        client = self.make_client(retries=0)
        with self.assertRaises(SerpApiError) as raised:
            client.search("demo-error-429")
        self.assertEqual(raised.exception.status, 429)
        self.assertEqual(raised.exception.message, "Your account has run out of searches.")
        self.assertEqual(len(self.server.requests), 1)

    def test_retries_are_exhausted_for_server_errors(self) -> None:
        client = self.make_client(retries=2)
        with self.assertRaises(SerpApiError) as raised:
            client.search("demo-error-500")
        self.assertEqual(raised.exception.status, 500)
        self.assertEqual(len(self.server.requests), 3)

    def test_transient_server_error_recovers_on_retry(self) -> None:
        client = self.make_client(retries=2)
        payload = client.search("demo-flaky")
        self.assertEqual(payload["organic_results"][0]["title"], "Coffee — Wikipedia")
        self.assertEqual(len(self.server.requests), 2)

    def test_transport_error_is_retried_then_succeeds(self) -> None:
        client = self.make_client(retries=1)
        real_fetch = client._fetch
        calls = {"count": 0}

        def flaky_fetch(url: str):
            calls["count"] += 1
            if calls["count"] == 1:
                raise TransportError("temporary failure")
            return real_fetch(url)

        client._fetch = flaky_fetch  # type: ignore[method-assign]
        payload = client.search("coffee")
        self.assertEqual(calls["count"], 2)
        self.assertEqual(payload["search_metadata"]["status"], "Success")

    def test_search_status_error_raises_even_with_http_200(self) -> None:
        client = self.make_client()
        with self.assertRaises(SearchFailedError) as raised:
            client.search("demo-search-error")
        self.assertIn("couldn't get valid results", raised.exception.message)
        self.assertIsNone(raised.exception.status)

    def test_success_with_empty_results_is_not_an_error(self) -> None:
        client = self.make_client()
        pages = list(client.paginate("demo-empty", pages=3))
        self.assertEqual(len(pages), 1)
        payload = pages[0][1]
        self.assertEqual(payload["search_metadata"]["status"], "Success")
        self.assertEqual(payload["organic_results"], [])
        self.assertIn("hasn't returned any results", payload["error"])

    def test_transport_failure_is_reported(self) -> None:
        client = self.make_client(endpoint="http://127.0.0.1:1/search", timeout=2.0)
        with self.assertRaises(TransportError):
            client.search("coffee")

    # -- safety --------------------------------------------------------
    def test_fixtures_never_echo_the_api_key(self) -> None:
        client = self.make_client()
        pages = list(client.paginate("coffee", pages=3))
        serialized = json.dumps(pages, ensure_ascii=False)
        self.assertNotIn("demo-key", serialized)


if __name__ == "__main__":
    unittest.main()
