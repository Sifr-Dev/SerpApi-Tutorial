"""CLI-level tests: output, exit codes and JSON mode, all offline."""

from __future__ import annotations

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from serpapi_demo.cli import main


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class OfflineCliTest(unittest.TestCase):
    def test_mock_run_succeeds_without_api_key(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            code, out, err = run_cli(["--mock", "coffee", "--pages", "2"])
        self.assertEqual(code, 0, err)
        self.assertIn("Done: 2 page(s), 20 organic result(s)", out)
        self.assertIn("offline mock", out)
        self.assertNotIn("demo-key", out)
        self.assertIn("independent demonstration", out)

    def test_json_mode_returns_parseable_document(self) -> None:
        code, out, err = run_cli(["--mock", "coffee", "--json", "--pages", "1"])
        self.assertEqual(code, 0, err)
        document = json.loads(out)
        self.assertEqual(document["query"], "coffee")
        self.assertEqual(document["mode"], "mock")
        self.assertEqual(len(document["pages"]), 1)
        self.assertEqual(len(document["pages"][0]["response"]["organic_results"]), 10)
        self.assertIn("api_key=REDACTED", document["request_url"])

    def test_arabic_json_mode_keeps_unicode(self) -> None:
        code, out, err = run_cli(["--mock", "قهوة", "--hl", "ar", "--json"])
        self.assertEqual(code, 0, err)
        self.assertIn("قهوة", out)
        document = json.loads(out)
        self.assertEqual(document["pages"][0]["response"]["organic_results"][0]["position"], 1)

    def test_dry_run_makes_no_request_and_redacts_key(self) -> None:
        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": "super-secret"}, clear=True):
            code, out, err = run_cli(["coffee", "--dry-run", "--hl", "en"])
        self.assertEqual(code, 0, err)
        self.assertIn("no HTTP request was made", out)
        self.assertIn("api_key=REDACTED", out)
        self.assertIn("API key source: SERPAPI_API_KEY", out)
        self.assertNotIn("super-secret", out)

    def test_missing_key_outside_mock_exits_1(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            code, _out, err = run_cli(["coffee"])
        self.assertEqual(code, 1)
        self.assertIn("No API key configured", err)
        self.assertIn("--mock", err)

    def test_documented_429_message_and_exit_code(self) -> None:
        code, _out, err = run_cli(["--mock", "demo-error-429"])
        self.assertEqual(code, 1)
        self.assertIn("Your account has run out of searches.", err)
        self.assertIn("HTTP status: 429", err)

    def test_search_status_error_exits_1(self) -> None:
        code, _out, err = run_cli(["--mock", "demo-search-error"])
        self.assertEqual(code, 1)
        self.assertIn("couldn't get valid results", err)

    def test_invalid_start_is_a_configuration_error(self) -> None:
        code, _out, err = run_cli(["--mock", "coffee", "--start", "5"])
        self.assertEqual(code, 2)
        self.assertIn("multiple of 10", err)


if __name__ == "__main__":
    unittest.main()
