"""Command-line entry point for the independent SerpApi Google Search demo."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .client import DEFAULT_ENDPOINT, SUPPORTED_DEVICES, SearchConfig, SerpApiClient
from .errors import SerpApiError
from .mock_server import MockSerpApiServer

DOCS_URL = "https://serpapi.com/search-api"
ERROR_DOCS_URL = "https://serpapi.com/api-status-and-error-codes"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m serpapi_demo",
        description=(
            "Independent demonstration of the SerpApi Google Search API. "
            "Uses the documented /search endpoint; not an official SerpApi SDK."
        ),
        epilog=f"Official docs: {DOCS_URL}",
    )
    parser.add_argument("query", help="search query, sent as the `q` parameter")
    parser.add_argument("--api-key", help="SerpApi private key (default: $SERPAPI_API_KEY)")
    parser.add_argument("--hl", help="Google language code, e.g. en or ar")
    parser.add_argument("--gl", help="Google country code, e.g. us or sa")
    parser.add_argument(
        "--location",
        help='canonical location, e.g. "Austin,Texas,United States"',
    )
    parser.add_argument(
        "--start",
        type=int,
        default=0,
        help="result offset; must be a multiple of 10 (default: 0)",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=1,
        help="maximum number of result pages to request (default: 1)",
    )
    parser.add_argument(
        "--device",
        choices=SUPPORTED_DEVICES,
        default="desktop",
        help="documented device value (default: desktop)",
    )
    parser.add_argument(
        "--google-domain",
        help="google_domain parameter, e.g. google.com (omitted by default)",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="send no_cache=true to bypass SerpApi's one-hour cache",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="HTTP timeout in seconds (default: 20)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=0,
        help="retries for 429/5xx and transport errors (default: 0)",
    )
    parser.add_argument(
        "--endpoint",
        default=DEFAULT_ENDPOINT,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the redacted request URL and exit without any HTTP call",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="run against the bundled offline mock server (no API key or network)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the collected responses as one JSON document",
    )
    return parser


def _resolve_api_key(args: argparse.Namespace) -> Tuple[str, str]:
    if args.api_key:
        return args.api_key, "--api-key"
    env_key = os.environ.get("SERPAPI_API_KEY")
    if env_key:
        return env_key, "SERPAPI_API_KEY"
    if args.mock:
        return "demo-key", "offline demo"
    if args.dry_run:
        return "demo-key", "placeholder (dry run)"
    return "", "missing"


def _one_line(text: Any, width: int = 120) -> str:
    value = " ".join(str(text).split())
    if len(value) <= width:
        return value
    return value[: width - 1] + "…"


def _print_dry_run(client: SerpApiClient, args: argparse.Namespace, key_source: str) -> None:
    print("Dry run · no HTTP request was made.")
    print(f"GET {client.redacted_url(args.query, start=args.start)}")
    print("")
    print("Parameters that would be sent:")
    params = client.build_params(args.query, start=args.start)
    for name, value in params.items():
        shown = "REDACTED" if name == "api_key" else value
        print(f"  {name}={shown}")
    print("")
    print(f"API key source: {key_source}")
    print(f"Official parameter reference: {DOCS_URL}")


def _print_page(offset: int, payload: Dict[str, Any]) -> None:
    metadata = payload.get("search_metadata") or {}
    results = payload.get("organic_results") or []
    status = metadata.get("status", "unknown")
    print("")
    print(
        f"Page {offset // 10 + 1} · start={offset} · status={status} · "
        f"{len(results)} organic result(s)"
    )
    for result in results:
        position = result.get("position", "?")
        print(f"  {position}. {_one_line(result.get('title', '(untitled)'), 90)}")
        link = result.get("link")
        if link:
            print(f"     {link}")
        snippet = result.get("snippet")
        if snippet:
            print(f"     {_one_line(snippet)}")

    notice = payload.get("error")
    if isinstance(notice, str) and notice:
        print(f"  Note: {notice}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.pages < 1:
        parser.error("--pages must be 1 or greater")

    server: Optional[MockSerpApiServer] = None
    try:
        if args.mock:
            server = MockSerpApiServer().start()
            endpoint = (
                args.endpoint if args.endpoint != DEFAULT_ENDPOINT else server.endpoint
            )
        else:
            endpoint = args.endpoint

        key, key_source = _resolve_api_key(args)
        config = SearchConfig(
            api_key=key,
            endpoint=endpoint,
            hl=args.hl,
            gl=args.gl,
            location=args.location,
            device=args.device,
            google_domain=args.google_domain,
            no_cache=args.no_cache,
            timeout=args.timeout,
            retries=args.retries,
        )
        client = SerpApiClient(config)

        if args.dry_run:
            _print_dry_run(client, args, key_source)
            return 0

        if not args.json:
            print("SerpApi Google Search · independent demonstration")
            print("Not an official SerpApi SDK. Official docs: " + DOCS_URL)
            if args.mock:
                print("Mode: offline mock with synthetic fixtures (no network calls)")
            else:
                print("Mode: live request to " + endpoint)
            sys.stdout.flush()

        collected: List[Dict[str, Any]] = []
        for offset, payload in client.paginate(
            args.query, pages=args.pages, start=args.start
        ):
            collected.append({"start": offset, "response": payload})
            if not args.json:
                _print_page(offset, payload)

        total_results = sum(
            len(page["response"].get("organic_results") or []) for page in collected
        )
        unique_links = {
            result.get("link")
            for page in collected
            for result in (page["response"].get("organic_results") or [])
            if result.get("link")
        }

        if args.json:
            document = {
                "query": args.query,
                "request_url": client.redacted_url(args.query, start=args.start),
                "mode": "mock" if args.mock else "live",
                "pages": collected,
            }
            print(json.dumps(document, ensure_ascii=False, indent=2))
        else:
            print("")
            print(
                f"Done: {len(collected)} page(s), {total_results} organic result(s), "
                f"{len(unique_links)} unique link(s)."
            )
        return 0

    except SerpApiError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        if exc.status is not None:
            print(f"HTTP status: {exc.status}", file=sys.stderr)
        if exc.hint:
            print(f"Hint: {exc.hint}", file=sys.stderr)
        print(f"Error reference: {ERROR_DOCS_URL}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    finally:
        if server is not None:
            server.stop()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
