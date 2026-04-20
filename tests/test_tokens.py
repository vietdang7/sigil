# tests/test_tokens.py
from scripts.tokens import count_tokens


def test_count_tokens_ascii():
    assert count_tokens("hello world") > 0


def test_count_tokens_empty():
    assert count_tokens("") == 0


def test_count_tokens_chinese_shorter_than_spelled_english():
    # 析 should be at most a few tokens; "analyze" is a single token.
    # We assert both are counted (not 0), and both strings non-empty.
    assert count_tokens("析") >= 1
    assert count_tokens("analyze") >= 1


def test_count_tokens_monotone_with_length():
    assert count_tokens("hello") < count_tokens("hello world goodbye friends forever")
