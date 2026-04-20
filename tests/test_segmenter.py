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
