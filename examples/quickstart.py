"""Minimal library usage.

Runs against the offline mock when SERPAPI_API_KEY is absent, and against the
live API when it is present. This is an independent demonstration, not an
official SerpApi SDK.

    python3 examples/quickstart.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from serpapi_demo.client import SearchConfig, SerpApiClient
from serpapi_demo.mock_server import MockSerpApiServer

QUERY = "coffee"


def main() -> int:
    api_key = os.environ.get("SERPAPI_API_KEY")
    server = None

    if api_key:
        print("Mode: live SerpApi request")
        config = SearchConfig(api_key=api_key, hl="en", gl="us")
    else:
        print("Mode: offline mock (set SERPAPI_API_KEY to run live)")
        server = MockSerpApiServer().start()
        config = SearchConfig(
            api_key="demo-key", endpoint=server.endpoint, hl="en", gl="us"
        )

    try:
        client = SerpApiClient(config)
        for start, payload in client.paginate(QUERY, pages=2):
            status = payload["search_metadata"]["status"]
            print(f"\nstart={start} status={status}")
            for result in payload["organic_results"][:3]:
                print(f"  {result['position']}. {result['title']}")
                print(f"     {result['link']}")
    finally:
        if server is not None:
            server.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
