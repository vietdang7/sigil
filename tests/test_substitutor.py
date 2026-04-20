# tests/test_substitutor.py
from compressor import Lexicon, substitute


def _make_lex(tmp_path):
    f = tmp_path / "lex.yml"
    f.write_text("""
meta: {version: "1.0"}
verbs:
  - {sigil: 析, en: [analyze], vi: [phân tích]}
  - {sigil: 檢, en: [check], vi: [kiểm tra]}
nouns:
  - {sigil: 函, en: [function], vi: [hàm]}
modals:
  - {sigil: 必, en: [must], vi: [phải]}
idioms:
  - {sigil: "!試", en: ["write a test"], vi: ["viết test"]}
preserve_patterns: []
""", encoding="utf-8")
    return Lexicon.from_file(str(f))


def test_substitute_single_verb(tmp_path):
    lex = _make_lex(tmp_path)
    assert substitute("analyze", lex) == "析"


def test_substitute_case_insensitive(tmp_path):
    lex = _make_lex(tmp_path)
    assert substitute("Analyze", lex) == "析"


def test_substitute_vietnamese(tmp_path):
    lex = _make_lex(tmp_path)
    assert substitute("phân tích", lex) == "析"


def test_substitute_idiom_longest_match(tmp_path):
    lex = _make_lex(tmp_path)
    # "write a test" should compress to !試 as a single unit,
    # not "write" + "a" + "test".
    assert "!試" in substitute("please write a test today", lex)


def test_substitute_preserves_unknown(tmp_path):
    lex = _make_lex(tmp_path)
    out = substitute("please analyze the function", lex)
    assert "析" in out and "函" in out


def test_substitute_empty(tmp_path):
    lex = _make_lex(tmp_path)
    assert substitute("", lex) == ""
