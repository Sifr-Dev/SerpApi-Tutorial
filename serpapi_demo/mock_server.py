"""A tiny local HTTP server that replays synthetic, documented-shape responses.

Why it exists: the demonstration must be runnable without a real SerpApi key
and without making live network calls. The fixtures in ``fixtures/`` are
hand-written, synthetic documents that use only fields shown in SerpApi's
public response examples. They are *not* live SerpApi data.

The mock deliberately returns the same documented error bodies and HTTP
status codes for a few reserved queries so error handling can be exercised.
Every mock-only message is prefixed with ``Mock server:``.
"""

from __future__ import annotations

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Tuple

FIXTURES_DIR = Path(__file__).with_name("fixtures")

#: Language -> start offset -> fixture file. Unknown offsets return the
#: documented "success with empty results" shape.
PAGE_FIXTURES: Dict[str, Dict[int, str]] = {
    "en": {
        0: "google_en_page1.json",
        10: "google_en_page2.json",
        20: "google_en_page3.json",
    },
    "ar": {
        0: "google_ar_page1.json",
        10: "google_ar_page2.json",
    },
}

#: Reserved queries used to demonstrate documented error paths offline.
SCENARIO_QUERIES = {
    "demo-error-400": (400, "error_400.json"),
    "demo-error-401": (401, "error_401.json"),
    "demo-error-403": (403, "error_403.json"),
    "demo-error-404": (404, "error_404.json"),
    "demo-error-410": (410, "error_410.json"),
    "demo-error-429": (429, "error_429.json"),
    "demo-error-500": (500, "error_500.json"),
    "demo-search-error": (200, "search_status_error.json"),
    "demo-empty": (200, "google_empty.json"),
}


def load_fixture(name: str) -> Dict[str, Any]:
    """Read a fixture and return an independent copy."""
    with (FIXTURES_DIR / name).open(encoding="utf-8") as handle:
        return json.load(handle)


class MockSerpApiServer:
    """Context-manager wrapper around a threaded local HTTP server."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self.requests: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._flaky_seen = False
        self._httpd = ThreadingHTTPServer((host, port), _Handler)
        self._httpd.mock_state = self  # type: ignore[attr-defined]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="serpapi-mock",
            daemon=True,
        )

    # -- lifecycle ------------------------------------------------------
    def start(self) -> "MockSerpApiServer":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> "MockSerpApiServer":
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    @property
    def endpoint(self) -> str:
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}/search"

    # -- request handling ----------------------------------------------
    def record(self, path: str, params: Dict[str, str]) -> None:
        with self._lock:
            self.requests.append({"path": path, "params": dict(params)})

    def resolve(self, params: Dict[str, str]) -> Tuple[int, Dict[str, Any]]:
        """Map request parameters to ``(http_status, json_body)``."""
        query = (params.get("q") or "").strip()
        api_key = params.get("api_key") or ""

        if not api_key:
            return 401, load_fixture("error_401.json")

        engine = params.get("engine") or "google"
        if engine != "google":
            return 400, {
                "error": "Mock server: only engine=google is implemented by this offline demo."
            }

        if not query:
            return 400, load_fixture("error_400.json")

        if query == "demo-flaky":
            with self._lock:
                first_call = not self._flaky_seen
                self._flaky_seen = True
            if first_call:
                return 500, load_fixture("error_500.json")
            query = "coffee"

        if query in SCENARIO_QUERIES:
            status, fixture = SCENARIO_QUERIES[query]
            return status, load_fixture(fixture)

        start_raw = params.get("start") or "0"
        try:
            start = int(start_raw)
        except ValueError:
            return 400, {"error": "Mock server: `start` must be an integer."}
        if start < 0 or start % 10 != 0:
            return 400, {"error": "Mock server: `start` must be 0 or a multiple of 10."}

        language = "ar" if (params.get("hl") or "").lower().startswith("ar") else "en"
        fixture = PAGE_FIXTURES[language].get(start)
        if fixture is None:
            return 200, load_fixture("google_empty.json")
        return 200, load_fixture(fixture)


class _Handler(BaseHTTPRequestHandler):
    server_version = "SerpApiMock/1.0"

    def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path not in ("/search", "/search.json"):
            self._send(
                404,
                {
                    "error": (
                        "Mock server: unknown path. Use /search or /search.json "
                        "(the documented endpoint is https://serpapi.com/search)."
                    )
                },
            )
            return

        params = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
        state: MockSerpApiServer = self.server.mock_state  # type: ignore[attr-defined]
        state.record(parsed.path, params)
        status, payload = state.resolve(params)
        self._send(status, payload)

    def _send(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        # Keep CLI output clean; tests read the recorded requests instead.
        return


def run_standalone(port: int = 8765) -> None:
    """Serve fixtures until interrupted (``python -m serpapi_demo.mock_server``)."""
    server = MockSerpApiServer(port=port)
    with server:
        print(f"Mock SerpApi listening on {server.endpoint}")
        print("Press Ctrl+C to stop.")
        try:
            while True:
                threading.Event().wait(3600)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":  # pragma: no cover
    run_standalone()
