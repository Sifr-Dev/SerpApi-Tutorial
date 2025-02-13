# SerpApi-Tutorial prototype entry point (the search demo).
import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(prog="SerpApi-Tutorial")
    parser.add_argument("--version", action="store_true")
    args = parser.parse_args(argv)
    if args.version:
        print("SerpApi-Tutorial 0.1.0-proto")
    else:
        print("SerpApi-Tutorial: prototype ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
