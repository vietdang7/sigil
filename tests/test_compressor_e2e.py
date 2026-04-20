# tests/test_compressor_e2e.py
from compressor import Lexicon, Profile, compress


LEX_PATH = "data/sigil-lexicon-v1.yml"
PROF_PATH = "data/sigil-profiles-v1.yml"


def _assets():
    return Lexicon.from_file(LEX_PATH), Profile.from_file(PROF_PATH, "general")


def test_e2e_prose_compresses():
    lex, prof = _assets()
    src = "please analyze the function and fix the error"
    out = compress(src, lex, prof)
    assert "析" in out and "函" in out and "修" in out and "錯" in out
    assert out.startswith("!")  # imperative sigil


def test_e2e_preserves_code_fence():
    lex, prof = _assets()
    src = "analyze this:\n```python\ndef f(): return 1\n```\nthen fix it"
    out = compress(src, lex, prof)
    assert "```python\ndef f(): return 1\n```" in out


def test_e2e_preserves_url_and_number():
    lex, prof = _assets()
    src = "analyze https://example.com line 42"
    out = compress(src, lex, prof)
    assert "https://example.com" in out and "42" in out and "析" in out


def test_e2e_vietnamese_source():
    lex, prof = _assets()
    src = "phân tích hàm và sửa lỗi"
    out = compress(src, lex, prof)
    assert "析" in out and "函" in out and "修" in out and "錯" in out


def test_e2e_empty_input():
    lex, prof = _assets()
    assert compress("", lex, prof) == ""


def test_e2e_preserves_whitespace_around_numbers():
    lex, prof = _assets()
    src = "fix line 42 in main.py"
    out = compress(src, lex, prof)
    # Spaces around the number must survive — no fusion like "line42in"
    assert "line 42" in out
    assert "42 in" in out or "42in main.py" not in out
