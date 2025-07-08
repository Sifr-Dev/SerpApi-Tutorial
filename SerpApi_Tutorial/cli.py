# SerpApi-Tutorial prototype entry point (the search demo).
# prototype entry point for SerpApi-Tutorial
import argparse
import sys

from .words import count_words


def greet(name):
    return f"hello, {name}"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="SerpApi-Tutorial")
    parser.add_argument("--version", action="store_true")