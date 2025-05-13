import sys
sys.path.insert(0, ".")

from SerpApi_Tutorial.words import count_words


def test_count_words():
    assert count_words("a b  c") == 3
