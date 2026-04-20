# tests/test_lexicon.py
import pytest
from compressor import Lexicon


def test_lexicon_loads_from_yaml(tmp_path):
    f = tmp_path / "lex.yml"
    f.write_text(
        """
meta: {version: "1.0"}
verbs:
  - {sigil: 析, en: [analyze, examine], vi: [phân tích]}
  - {sigil: 釋, en: [explain], vi: [giải thích]}
nouns:
  - {sigil: 函, en: [function], vi: [hàm]}
modals:
  - {sigil: 必, en: [must], vi: [phải]}
idioms: []
preserve_patterns: []
""",
        encoding="utf-8",
    )
    lex = Lexicon.from_file(str(f))
    assert lex.version == "1.0"


def test_lexicon_lookup_case_insensitive_bilingual(tmp_path):
    f = tmp_path / "lex.yml"
    f.write_text(
        """
meta: {version: "1.0"}
verbs:
  - {sigil: 析, en: [analyze, examine], vi: [phân tích]}
""",
        encoding="utf-8",
    )
    lex = Lexicon.from_file(str(f))
    assert lex.lookup("analyze") == "析"
    assert lex.lookup("Analyze") == "析"
    assert lex.lookup("examine") == "析"
    assert lex.lookup("phân tích") == "析"


def test_lexicon_lookup_unknown_returns_none(tmp_path):
    f = tmp_path / "lex.yml"
    f.write_text(
        """
meta: {version: "1.0"}
verbs:
  - {sigil: 析, en: [analyze], vi: []}
""",
        encoding="utf-8",
    )
    lex = Lexicon.from_file(str(f))
    assert lex.lookup("xyzzyfrobnicate") is None


def test_lexicon_idioms_sorted_longest_first(tmp_path):
    f = tmp_path / "lex.yml"
    f.write_text(
        """
meta: {version: "1.0"}
verbs: []
idioms:
  - {sigil: "!試", en: ["write a test"], vi: []}
  - {sigil: "Z", en: ["a"], vi: []}
""",
        encoding="utf-8",
    )
    lex = Lexicon.from_file(str(f))
    # Longest phrase first
    assert lex.idioms[0][0] == "write a test"
    assert lex.idioms[-1][0] == "a"


def test_lexicon_loader_safe_on_empty_file(tmp_path):
    f = tmp_path / "empty.yml"
    f.write_text("", encoding="utf-8")
    lex = Lexicon.from_file(str(f))
    assert lex.version == "unknown"
    assert lex.lookup("anything") is None


def test_lexicon_missing_sections_ok(tmp_path):
    f = tmp_path / "minimal.yml"
    f.write_text(
        """
meta: {version: "0.1"}
verbs:
  - {sigil: X, en: [foo], vi: []}
""",
        encoding="utf-8",
    )
    lex = Lexicon.from_file(str(f))
    assert lex.lookup("foo") == "X"
    assert lex.idioms == []
    assert lex.preserve_patterns == []
