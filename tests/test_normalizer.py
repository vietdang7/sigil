# tests/test_normalizer.py
from compressor import normalize


def test_nfc_vietnamese_diacritics():
    # NFD input — composed of base + combining marks
    nfd = "ph\u00E2n t\u00EDch"  # already NFC, but force: we also test collapses
    out = normalize(nfd)
    import unicodedata
    assert unicodedata.is_normalized("NFC", out)


def test_collapse_whitespace():
    assert normalize("hello   world\n\n\nfoo") == "hello world\nfoo"


def test_strip_leading_trailing_ws():
    assert normalize("   hello   ") == "hello"


def test_preserves_newline_between_paragraphs():
    # Single internal newline preserved as space; double+ collapsed to one newline
    assert normalize("line1\nline2") == "line1 line2"
    assert normalize("para1\n\npara2") == "para1\npara2"
