"""Allow ``python3 -m serpapi_demo``."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
