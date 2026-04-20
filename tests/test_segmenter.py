# tests/test_segmenter.py
from compressor import Segment, segment


def test_fenced_code_preserved():
    src = "before\n```python\ndef f(): pass\n```\nafter"
    segs = segment(src)
    assert any(s.kind == "code_fence" and "def f()" in s.text for s in segs)
    assert any(s.kind == "prose" and "before" in s.text for s in segs)
    assert any(s.kind == "prose" and "after" in s.text for s in segs)


def test_inline_code_preserved():
    src = "use `foo()` to start"
    segs = segment(src)
    assert any(s.kind == "inline_code" and s.text == "`foo()`" for s in segs)


def test_empty_input():
    assert segment("") == []


def test_pure_prose():
    segs = segment("plain text only")
    assert len(segs) == 1 and segs[0].kind == "prose"


def test_tilde_fence_supported():
    src = "~~~\ncode\n~~~"
    segs = segment(src)
    assert any(s.kind == "code_fence" and "code" in s.text for s in segs)


def test_url_preserved():
    segs = segment("see https://example.com/path for details")
    assert any(s.kind == "url" and s.text == "https://example.com/path" for s in segs)


def test_unix_path_preserved():
    segs = segment("edit /Users/me/project/file.py please")
    assert any(s.kind == "path" and "/Users/me" in s.text for s in segs)


def test_email_preserved():
    segs = segment("email me at test.user+tag@example.co")
    assert any(s.kind == "email" and s.text == "test.user+tag@example.co" for s in segs)


def test_camelcase_identifier_preserved():
    segs = segment("call parseInput on data")
    assert any(s.kind == "identifier" and s.text == "parseInput" for s in segs)


def test_snake_case_identifier_preserved():
    segs = segment("use get_user_name helper")
    assert any(s.kind == "identifier" and s.text == "get_user_name" for s in segs)


def test_number_preserved():
    segs = segment("there are 42 records")
    assert any(s.kind == "number" and s.text == "42" for s in segs)


def test_decimal_preserved():
    segs = segment("pi is 3.14 approximately")
    assert any(s.kind == "number" and s.text == "3.14" for s in segs)


def test_prose_between_preserves_retained():
    segs = segment("click https://x.y then read /tmp/log for 5 minutes")
    prose_texts = [s.text for s in segs if s.kind == "prose"]
    joined = " ".join(prose_texts)
    assert "click" in joined and "then read" in joined and "for" in joined and "minutes" in joined


def test_double_quoted_preserved():
    segs = segment('say "hello world" loudly')
    assert any(s.kind == "quoted" and s.text == '"hello world"' for s in segs)


def test_single_quoted_preserved():
    segs = segment("say 'hi' briefly")
    assert any(s.kind == "quoted" and s.text == "'hi'" for s in segs)


def test_explicit_angle_preserve():
    segs = segment("keep ⟨this literal⟩ unchanged")
    assert any(s.kind == "explicit_preserve" and s.text == "⟨this literal⟩" for s in segs)
