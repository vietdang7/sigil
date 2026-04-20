# SIGIL v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deterministic rule-based compressor that transforms natural Vietnamese/English prose into a dense Classical-Chinese + symbols "SIGIL" format that modern LLMs read with near-native understanding, achieving ≥ 2× token compression and ≥ 95% task fidelity on a 30+ pair test corpus.

**Architecture:** Single-file Python compressor (`compressor.py`, ≤ 1000 LOC) with 5 pipeline stages (Segmenter → Normalizer → Substitutor → Reducer → Stitcher), data-driven lexicon (`data/sigil-lexicon-v1.yml`) and profile config (`data/sigil-profiles-v1.yml`). Evaluation harness (`scripts/eval.py`) measures compression ratio (tiktoken), task fidelity (Claude LLM-as-judge), and semantic similarity (OpenAI embeddings) across a curated corpus. Decoder primer (`decoder-prompt.txt`) is prepended once per LLM session.

**Tech Stack:** Python 3.11+ · `pytest` · `pyyaml` · `regex` · `tiktoken` · `anthropic` SDK · `openai` SDK · `numpy`.

**Reference Spec:** `docs/superpowers/specs/2026-04-20-sigil-language-design.md`

---

## Phase 1 — Project Foundation

### Task 1: Project scaffolding

**Files:**
- Create: `README.md`
- Create: `pyproject.toml`
- Create: `requirements.txt`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Create `README.md` with project intro and env-var requirements**

```markdown
# SIGIL — Token-Efficient Compression Language for LLMs

Deterministic rule-based compressor that transforms natural Vietnamese/English
prose into a dense target format (Classical Chinese + logic symbols + preserved
code/identifiers) that LLMs read with near-native understanding.

See `docs/superpowers/specs/2026-04-20-sigil-language-design.md` for the full spec.

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# Compress input
python compressor.py compress --in input.txt --out out.sigil --stats

# Run evaluation
ANTHROPIC_API_KEY=sk-... OPENAI_API_KEY=sk-... \
  python scripts/eval.py --corpus test-corpus/ --out results/
```

## Environment

- `ANTHROPIC_API_KEY` — for Claude calls in evaluation (task fidelity judge)
- `OPENAI_API_KEY` — for embeddings (semantic equivalence)
```

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[project]
name = "sigil"
version = "0.1.0"
requires-python = ">=3.11"

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
```

- [ ] **Step 3: Create `requirements.txt`**

```
pyyaml>=6.0
regex>=2024.11.6
tiktoken>=0.7.0
anthropic>=0.40.0
openai>=1.50.0
numpy>=1.26.0
pytest>=8.0.0
```

- [ ] **Step 4: Create empty `tests/__init__.py` and minimal `tests/conftest.py`**

```python
# tests/conftest.py
import sys
from pathlib import Path

# Put repo root on sys.path so tests can `import compressor`
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
```

- [ ] **Step 5: Create venv and install**

Run:
```bash
cd /Users/vietdang/lang-research
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Expected: all packages install without error.

- [ ] **Step 6: Commit**

```bash
git add README.md pyproject.toml requirements.txt tests/
git commit -m "chore: scaffold Python project with deps and pytest config"
```

---

### Task 2: Token-counting utility

**Files:**
- Create: `scripts/__init__.py`
- Create: `scripts/tokens.py`
- Create: `tests/test_tokens.py`

- [ ] **Step 1: Write failing test for token counting**

```python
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
```

- [ ] **Step 2: Run test — verify fail**

Run: `pytest tests/test_tokens.py -v`
Expected: FAIL — ModuleNotFoundError: No module named 'scripts.tokens'

- [ ] **Step 3: Create `scripts/__init__.py` (empty file) and implement `scripts/tokens.py`**

```python
# scripts/tokens.py
"""Token counting utility.

Uses tiktoken's cl100k_base encoder as a proxy for Claude's tokenizer.
Not exact for Claude, but close enough for relative compression-ratio
measurement during eval.
"""

import tiktoken

_enc = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Return token count of `text` using cl100k_base."""
    if not text:
        return 0
    return len(_enc.encode(text))
```

- [ ] **Step 4: Run tests — verify pass**

Run: `pytest tests/test_tokens.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add scripts/ tests/test_tokens.py
git commit -m "feat(tokens): token-counting utility via tiktoken cl100k_base"
```

---

### Task 3: Lexicon YAML and loader

**Files:**
- Create: `data/sigil-lexicon-v1.yml` (minimal starter — expanded in later task)
- Create: `compressor.py` (start of the single-file tool)
- Create: `tests/test_lexicon.py`

- [ ] **Step 1: Write failing tests for the `Lexicon` loader**

```python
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
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_lexicon.py -v`
Expected: FAIL — ImportError: cannot import name 'Lexicon' from 'compressor'.

- [ ] **Step 3: Create minimal `data/sigil-lexicon-v1.yml` starter**

```yaml
# data/sigil-lexicon-v1.yml
meta:
  version: "1.0"
  tokenizer_reference: "cl100k_base"

verbs:
  - {sigil: 析, en: [analyze, examine, study, inspect], vi: [phân tích, xem xét]}
  - {sigil: 釋, en: [explain, describe, clarify], vi: [giải thích, mô tả]}
  - {sigil: 檢, en: [check, verify, inspect], vi: [kiểm tra]}
  - {sigil: 修, en: [fix, repair, modify], vi: [sửa]}
  - {sigil: 創, en: [create, make, build], vi: [tạo, xây dựng]}

nouns:
  - {sigil: 函, en: [function, method], vi: [hàm, phương thức]}
  - {sigil: 碼, en: [code], vi: [mã]}
  - {sigil: 錯, en: [error, bug], vi: [lỗi]}

modals:
  - {sigil: 必, en: [must], vi: [phải, bắt buộc]}
  - {sigil: 應, en: [should, ought to], vi: [nên]}
  - {sigil: 能, en: [can, able to], vi: [có thể]}
  - {sigil: 勿, en: ["must not", "do not"], vi: [không được, không nên]}

idioms:
  - {sigil: "!試", en: ["write a test", "add a test"], vi: ["viết test", "thêm test"]}

preserve_patterns:
  - {name: camelCase,  pattern: '\b[a-z]+[A-Z][a-zA-Z]+\b'}
  - {name: snake_case, pattern: '\b[a-z]+_[a-z_]+\b'}
  - {name: number,     pattern: '\b\d+(\.\d+)?\b'}
  - {name: url,        pattern: 'https?://\S+'}
  - {name: email,      pattern: '\b[\w.+-]+@[\w.-]+\.\w+\b'}
  - {name: path_unix,  pattern: '(?<!\w)/[\w./-]+'}
  - {name: inline_code,pattern: '`[^`]+`'}
```

- [ ] **Step 4: Write initial `compressor.py` with `Lexicon` class**

```python
# compressor.py
"""SIGIL compressor — single-file deterministic prose-to-SIGIL compressor.

See docs/superpowers/specs/2026-04-20-sigil-language-design.md for the
design. Organized as a series of functions (stages 1-5) plus helper
classes (Lexicon, Profile).
"""

from __future__ import annotations

import yaml
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Lexicon
# ---------------------------------------------------------------------------

@dataclass
class Lexicon:
    """Loaded lexicon: flat word→sigil map + longest-first idiom list."""

    version: str
    _lookup: dict  # lowercase word -> sigil
    idioms: list  # list of (phrase_lowercase, sigil) sorted by length desc
    preserve_patterns: list  # list of (name, pattern_string)

    @classmethod
    def from_file(cls, path: str) -> "Lexicon":
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        version = data.get("meta", {}).get("version", "unknown")

        lookup: dict = {}
        for group_key in ("verbs", "nouns", "modals"):
            for entry in data.get(group_key) or []:
                sigil = entry["sigil"]
                for word_list_key in ("en", "vi"):
                    for word in entry.get(word_list_key) or []:
                        lookup[word.lower()] = sigil

        idioms_raw = []
        for entry in data.get("idioms") or []:
            sigil = entry["sigil"]
            for k in ("en", "vi"):
                for phrase in entry.get(k) or []:
                    idioms_raw.append((phrase.lower(), sigil))
        idioms_raw.sort(key=lambda pair: -len(pair[0]))

        preserve = [
            (p["name"], p["pattern"])
            for p in (data.get("preserve_patterns") or [])
        ]

        return cls(
            version=version,
            _lookup=lookup,
            idioms=idioms_raw,
            preserve_patterns=preserve,
        )

    def lookup(self, word: str) -> Optional[str]:
        return self._lookup.get(word.lower())
```

- [ ] **Step 5: Run tests — verify pass**

Run: `pytest tests/test_lexicon.py -v`
Expected: 4 passed.

- [ ] **Step 6: Commit**

```bash
git add data/ compressor.py tests/test_lexicon.py
git commit -m "feat(lexicon): YAML loader with bilingual lookup and longest-first idioms"
```

---

### Task 4: Profile YAML and loader

**Files:**
- Create: `data/sigil-profiles-v1.yml`
- Modify: `compressor.py` (add `Profile` class)
- Create: `tests/test_profile.py`

- [ ] **Step 1: Write failing tests for `Profile`**

```python
# tests/test_profile.py
from compressor import Profile


def test_profile_loads_general(tmp_path):
    f = tmp_path / "profiles.yml"
    f.write_text(
        """
profiles:
  general:
    description: "General"
    substitute_tier1_verbs: true
    substitute_tier2_nouns: true
    substitute_tier3_modals: true
    aggressive_article_drop: true
    aggressive_conjunction_drop: true
    preserve_capitalized_multiword: false
    warn_on_legal_indicators: true
    legal_density_threshold: 2
""",
        encoding="utf-8",
    )
    p = Profile.from_file(str(f), name="general")
    assert p.name == "general"
    assert p.aggressive_article_drop is True
    assert p.legal_density_threshold == 2


def test_profile_unknown_name_raises(tmp_path):
    f = tmp_path / "profiles.yml"
    f.write_text("profiles:\n  general:\n    description: G\n", encoding="utf-8")
    import pytest
    with pytest.raises(KeyError):
        Profile.from_file(str(f), name="legal")
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_profile.py -v`
Expected: FAIL — ImportError.

- [ ] **Step 3: Create `data/sigil-profiles-v1.yml`**

```yaml
# data/sigil-profiles-v1.yml
profiles:
  general:
    description: "General-purpose prose + code compression (v1 default)"
    substitute_tier1_verbs: true
    substitute_tier2_nouns: true
    substitute_tier3_modals: true
    aggressive_article_drop: true
    aggressive_conjunction_drop: true
    preserve_capitalized_multiword: false
    warn_on_legal_indicators: true
    legal_density_threshold: 2
```

- [ ] **Step 4: Add `Profile` class to `compressor.py`**

```python
# Append to compressor.py, below Lexicon

@dataclass
class Profile:
    """Compression profile — which rules are active."""

    name: str
    description: str = ""
    substitute_tier1_verbs: bool = True
    substitute_tier2_nouns: bool = True
    substitute_tier3_modals: bool = True
    aggressive_article_drop: bool = True
    aggressive_conjunction_drop: bool = True
    preserve_capitalized_multiword: bool = False
    warn_on_legal_indicators: bool = True
    legal_density_threshold: int = 2

    @classmethod
    def from_file(cls, path: str, name: str = "general") -> "Profile":
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        profiles = data.get("profiles") or {}
        if name not in profiles:
            raise KeyError(f"profile '{name}' not found in {path}")
        cfg = profiles[name]
        return cls(name=name, **{k: v for k, v in cfg.items() if k != "description"},
                   description=cfg.get("description", ""))
```

- [ ] **Step 5: Run tests — verify pass**

Run: `pytest tests/test_profile.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add data/sigil-profiles-v1.yml compressor.py tests/test_profile.py
git commit -m "feat(profile): YAML-backed profile config with 'general' v1 default"
```

---

### Task 5: CLI skeleton

**Files:**
- Modify: `compressor.py` (add `main()` + `argparse`)

- [ ] **Step 1: Write failing integration test for CLI skeleton**

```python
# tests/test_cli.py
import subprocess
import sys


def test_cli_shows_help():
    r = subprocess.run(
        [sys.executable, "compressor.py", "--help"],
        cwd="/Users/vietdang/lang-research",
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    assert "compress" in r.stdout


def test_cli_compress_echoes_for_empty_rules(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("hello", encoding="utf-8")
    r = subprocess.run(
        [
            sys.executable, "compressor.py", "compress",
            "--in", str(inp),
        ],
        cwd="/Users/vietdang/lang-research",
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    # Until compression logic lands, we just expect it to echo input.
    assert "hello" in r.stdout
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL (non-zero returncode).

- [ ] **Step 3: Append CLI to `compressor.py`**

```python
# Append to compressor.py

import argparse
import sys as _sys


def compress(text: str, lexicon: "Lexicon", profile: "Profile") -> str:
    """Top-level compress function — stages wired in later tasks."""
    # v0.0 stub: return input unchanged.
    return text


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(prog="sigil")
    sub = parser.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compress", help="Compress input to SIGIL")
    c.add_argument("--in", dest="inp", help="Input file (default: stdin)")
    c.add_argument("--out", dest="out", help="Output file (default: stdout)")
    c.add_argument("--profile", default="general")
    c.add_argument("--lexicon", default="data/sigil-lexicon-v1.yml")
    c.add_argument("--profile-file", default="data/sigil-profiles-v1.yml")
    c.add_argument("--stats", action="store_true")
    c.add_argument("--trace", action="store_true")

    args = parser.parse_args(argv)

    if args.cmd == "compress":
        text = (
            Path(args.inp).read_text(encoding="utf-8")
            if args.inp else _sys.stdin.read()
        )
        lex = Lexicon.from_file(args.lexicon)
        prof = Profile.from_file(args.profile_file, name=args.profile)
        result = compress(text, lex, prof)
        if args.out:
            Path(args.out).write_text(result, encoding="utf-8")
        else:
            _sys.stdout.write(result)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run tests — verify pass**

Run: `pytest tests/test_cli.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_cli.py
git commit -m "feat(cli): argparse skeleton for sigil compress command (pass-through stub)"
```

---

## Phase 2 — Compressor Stages

### Task 6: Segmenter — code fences and inline code

**Files:**
- Modify: `compressor.py` (add `Segment` dataclass + `segment_code()` function)
- Create: `tests/test_segmenter.py`

- [ ] **Step 1: Write failing tests for code segmentation**

```python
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
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_segmenter.py -v`
Expected: FAIL.

- [ ] **Step 3: Add `Segment` and `segment()` to `compressor.py`**

```python
# Append to compressor.py

import regex as re2  # `regex` package — richer than stdlib `re`


@dataclass
class Segment:
    kind: str   # "prose" | "code_fence" | "inline_code" | "url" | "path" | "email" | "identifier" | "number" | "quoted" | "explicit_preserve"
    text: str


# Order matters: fenced code blocks first (greedy), then inline.
_FENCE_RE = re2.compile(
    r"(```[\s\S]*?```|~~~[\s\S]*?~~~)",
    flags=re2.MULTILINE,
)
_INLINE_CODE_RE = re2.compile(r"`[^`\n]+`")


def segment(text: str) -> list[Segment]:
    """Stage 1a: split text into preserved code segments + prose gaps.

    Later tasks extend this to also split off URLs, paths, quoted strings,
    identifiers, numbers, and explicit ⟨⟩ preserves.
    """
    if not text:
        return []

    segments: list[Segment] = []

    def _split_inline(prose_text: str) -> list[Segment]:
        out: list[Segment] = []
        last = 0
        for m in _INLINE_CODE_RE.finditer(prose_text):
            if m.start() > last:
                out.append(Segment("prose", prose_text[last:m.start()]))
            out.append(Segment("inline_code", m.group(0)))
            last = m.end()
        if last < len(prose_text):
            out.append(Segment("prose", prose_text[last:]))
        return out

    last = 0
    for m in _FENCE_RE.finditer(text):
        if m.start() > last:
            segments.extend(_split_inline(text[last:m.start()]))
        segments.append(Segment("code_fence", m.group(0)))
        last = m.end()
    if last < len(text):
        segments.extend(_split_inline(text[last:]))

    return segments
```

- [ ] **Step 4: Run tests — verify pass**

Run: `pytest tests/test_segmenter.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_segmenter.py
git commit -m "feat(segmenter): Stage 1a — fenced code blocks + inline code preservation"
```

---

### Task 7: Segmenter — URLs, paths, emails, identifiers, numbers

**Files:**
- Modify: `compressor.py` (extend `segment()` to further split prose)
- Modify: `tests/test_segmenter.py`

- [ ] **Step 1: Add failing tests for additional preserves**

```python
# Append to tests/test_segmenter.py
from compressor import segment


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
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_segmenter.py -v`
Expected: new tests fail.

- [ ] **Step 3: Extend `segment()` in `compressor.py`**

Replace the `_split_inline` helper and add preserve-pattern scanner:

```python
# Replace in compressor.py

_URL_RE = re2.compile(r"https?://\S+")
_PATH_UNIX_RE = re2.compile(r"(?<!\w)/[\w./-]+")
_EMAIL_RE = re2.compile(r"\b[\w.+-]+@[\w.-]+\.\w+\b")
_CAMEL_RE = re2.compile(r"\b[a-z]+[A-Z][a-zA-Z0-9]+\b")
_SNAKE_RE = re2.compile(r"\b[a-z]+_[a-z_0-9]+\b")
_NUMBER_RE = re2.compile(r"\b\d+(?:\.\d+)?\b")
_INLINE_CODE_RE = re2.compile(r"`[^`\n]+`")

_PROSE_PRESERVE = [
    ("inline_code", _INLINE_CODE_RE),
    ("url",         _URL_RE),
    ("email",       _EMAIL_RE),
    ("path",        _PATH_UNIX_RE),
    ("identifier",  _CAMEL_RE),
    ("identifier",  _SNAKE_RE),
    ("number",      _NUMBER_RE),
]


def _scan_prose(prose_text: str) -> list[Segment]:
    """Split prose into (prose | preserved) segments using ordered regex scan.

    We run each regex over the full string, collect non-overlapping matches
    in priority order, then stitch remaining prose around them.
    """
    if not prose_text:
        return []

    claimed: list[tuple[int, int, str, str]] = []  # (start, end, kind, text)

    for kind, rx in _PROSE_PRESERVE:
        for m in rx.finditer(prose_text):
            s, e = m.start(), m.end()
            if not any(cs <= s < ce or cs < e <= ce for cs, ce, _, _ in claimed):
                claimed.append((s, e, kind, m.group(0)))

    claimed.sort(key=lambda t: t[0])

    out: list[Segment] = []
    cursor = 0
    for s, e, kind, text in claimed:
        if s > cursor:
            out.append(Segment("prose", prose_text[cursor:s]))
        out.append(Segment(kind, text))
        cursor = e
    if cursor < len(prose_text):
        out.append(Segment("prose", prose_text[cursor:]))
    return out


def segment(text: str) -> list[Segment]:
    if not text:
        return []
    segments: list[Segment] = []
    last = 0
    for m in _FENCE_RE.finditer(text):
        if m.start() > last:
            segments.extend(_scan_prose(text[last:m.start()]))
        segments.append(Segment("code_fence", m.group(0)))
        last = m.end()
    if last < len(text):
        segments.extend(_scan_prose(text[last:]))
    return segments
```

- [ ] **Step 4: Run tests — verify pass**

Run: `pytest tests/test_segmenter.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_segmenter.py
git commit -m "feat(segmenter): Stage 1b — preserve URLs, paths, emails, identifiers, numbers"
```

---

### Task 8: Segmenter — quoted strings and explicit ⟨⟩ preserves

**Files:**
- Modify: `compressor.py` (extend preserve regex list)
- Modify: `tests/test_segmenter.py`

- [ ] **Step 1: Add failing tests**

```python
# Append to tests/test_segmenter.py

def test_double_quoted_preserved():
    segs = segment('say "hello world" loudly')
    assert any(s.kind == "quoted" and s.text == '"hello world"' for s in segs)


def test_single_quoted_preserved():
    segs = segment("say 'hi' briefly")
    assert any(s.kind == "quoted" and s.text == "'hi'" for s in segs)


def test_explicit_angle_preserve():
    segs = segment("keep ⟨this literal⟩ unchanged")
    assert any(s.kind == "explicit_preserve" and s.text == "⟨this literal⟩" for s in segs)
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_segmenter.py -v`
Expected: new tests fail.

- [ ] **Step 3: Extend preserve list in `compressor.py`**

Add regexes near the other preserves:

```python
_QUOTED_RE = re2.compile(r'"[^"\n]+"|\'[^\'\n]+\'')
_EXPLICIT_RE = re2.compile(r'⟨[^⟩]+⟩')
```

And update `_PROSE_PRESERVE` (insert near top of list, before identifiers):

```python
_PROSE_PRESERVE = [
    ("inline_code",        _INLINE_CODE_RE),
    ("explicit_preserve",  _EXPLICIT_RE),
    ("quoted",             _QUOTED_RE),
    ("url",                _URL_RE),
    ("email",              _EMAIL_RE),
    ("path",               _PATH_UNIX_RE),
    ("identifier",         _CAMEL_RE),
    ("identifier",         _SNAKE_RE),
    ("number",             _NUMBER_RE),
]
```

- [ ] **Step 4: Run tests — verify pass**

Run: `pytest tests/test_segmenter.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_segmenter.py
git commit -m "feat(segmenter): Stage 1c — preserve quoted strings and explicit ⟨⟩"
```

---

### Task 9: Normalizer (Stage 2)

**Files:**
- Modify: `compressor.py` (add `normalize()`)
- Create: `tests/test_normalizer.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_normalizer.py -v`
Expected: FAIL.

- [ ] **Step 3: Add `normalize()` to `compressor.py`**

```python
# Append to compressor.py
import unicodedata as _ud


def normalize(text: str) -> str:
    """Stage 2: Unicode NFC + whitespace canonicalization.

    - Applies NFC (important for Vietnamese diacritics).
    - Collapses any run of horizontal whitespace into a single space.
    - Collapses 2+ newlines into exactly one.
    - Trims leading/trailing whitespace.
    """
    if not text:
        return ""
    s = _ud.normalize("NFC", text)
    s = re2.sub(r"[ \t]+", " ", s)
    s = re2.sub(r" *\n{2,} *", "\n", s)
    s = re2.sub(r" *\n *", " ", s)  # single newline inside paragraph -> space
    # Re-apply double-newline rule for paragraphs we just flattened
    # (Actually we already handled that above; just strip.)
    return s.strip()
```

Note: the above has a bug if double-newline was replaced before single-newline — ordering matters. Fix by swapping and using a placeholder:

Replace function body with:

```python
    s = _ud.normalize("NFC", text)
    s = re2.sub(r"[ \t]+", " ", s)
    s = re2.sub(r"\n{2,}", "\x00", s)  # paragraph marker
    s = re2.sub(r" *\n *", " ", s)     # intra-paragraph newline -> space
    s = s.replace("\x00", "\n")        # restore paragraph breaks
    s = re2.sub(r" *\n *", "\n", s)
    return s.strip()
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_normalizer.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_normalizer.py
git commit -m "feat(normalizer): Stage 2 — NFC + whitespace canonicalization with paragraph preservation"
```

---

### Task 10: Substitutor (Stage 3)

**Files:**
- Modify: `compressor.py` (add `substitute()`)
- Create: `tests/test_substitutor.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_substitutor.py -v`
Expected: FAIL.

- [ ] **Step 3: Add `substitute()` to `compressor.py`**

```python
# Append to compressor.py

def substitute(prose: str, lexicon: "Lexicon") -> str:
    """Stage 3: apply lexicon substitution on a prose-only string.

    1) Idioms first (longest phrase first).
    2) Then word-by-word single-token substitution, case-insensitive.

    Preserves original whitespace where possible.
    """
    if not prose:
        return ""

    s = prose

    # 1) Idioms (longest first). Case-insensitive whole-phrase match.
    for phrase, sigil in lexicon.idioms:
        pat = re2.compile(r"(?i)\b" + re2.escape(phrase) + r"\b")
        s = pat.sub(sigil, s)

    # 2) Single-word substitution — tokenize on word boundaries; preserve spaces/punct.
    def _sub_word(m: re2.Match) -> str:
        w = m.group(0)
        hit = lexicon.lookup(w)
        return hit if hit is not None else w

    # Unicode-aware word regex (letters + combining marks).
    WORD_RE = re2.compile(r"[\p{L}\p{M}]+")
    s = WORD_RE.sub(_sub_word, s)
    return s
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_substitutor.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_substitutor.py
git commit -m "feat(substitutor): Stage 3 — longest-match idioms + per-word lexicon lookup"
```

---

### Task 11: Grammatical reducer (Stage 4)

**Files:**
- Modify: `compressor.py` (add `reduce_grammar()`)
- Create: `tests/test_reducer.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_reducer.py
from compressor import reduce_grammar, Profile


def _prof(**over):
    p = Profile(name="test")
    for k, v in over.items():
        setattr(p, k, v)
    return p


def test_drop_articles():
    p = _prof(aggressive_article_drop=True, aggressive_conjunction_drop=False)
    assert reduce_grammar("I see a cat and the dog", p) == "I see cat and dog"


def test_keep_articles_when_disabled():
    p = _prof(aggressive_article_drop=False, aggressive_conjunction_drop=False)
    assert reduce_grammar("I see a cat", p) == "I see a cat"


def test_drop_that_conjunction():
    p = _prof(aggressive_article_drop=False, aggressive_conjunction_drop=True)
    assert reduce_grammar("I think that it works", p) == "I think it works"


def test_preserves_word_boundaries():
    p = _prof(aggressive_article_drop=True, aggressive_conjunction_drop=False)
    # "thesaurus" contains "the" but should not be touched
    assert reduce_grammar("read a thesaurus", p) == "read thesaurus"


def test_empty_input():
    p = _prof()
    assert reduce_grammar("", p) == ""
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_reducer.py -v`
Expected: FAIL.

- [ ] **Step 3: Add `reduce_grammar()` to `compressor.py`**

```python
# Append to compressor.py

_ARTICLES_RE = re2.compile(r"(?i)\b(?:a|an|the)\b\s*")
_THAT_CONJ_RE = re2.compile(r"(?i)\b(?:think|know|said|say|believe|assume|hope|feel|see)\b\s+that\b")


def reduce_grammar(prose: str, profile: "Profile") -> str:
    """Stage 4: drop low-information function words per profile config."""
    if not prose:
        return ""

    s = prose

    if profile.aggressive_article_drop:
        s = _ARTICLES_RE.sub("", s)

    if profile.aggressive_conjunction_drop:
        # Drop 'that' after a list of reporting verbs.
        s = _THAT_CONJ_RE.sub(lambda m: m.group(0).rsplit(" that", 1)[0], s)

    # Collapse any double spaces introduced by removals.
    s = re2.sub(r"  +", " ", s).strip()
    return s
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_reducer.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_reducer.py
git commit -m "feat(reducer): Stage 4 — drop articles and 'that' conjunction per profile"
```

---

## Phase 3 — Output & Orchestration

### Task 12: Stitcher + sentence sigils (Stage 5)

**Files:**
- Modify: `compressor.py` (add `apply_sentence_sigils()` + `stitch()`)
- Create: `tests/test_stitcher.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_stitcher.py
from compressor import Segment, stitch, apply_sentence_sigils


def test_stitch_round_trip_no_transform():
    segs = [
        Segment("prose", "hello "),
        Segment("inline_code", "`foo()`"),
        Segment("prose", " world"),
    ]
    assert stitch(segs) == "hello `foo()` world"


def test_apply_sigil_command_exclaim_for_imperative():
    out = apply_sentence_sigils("please run the test")
    assert out.startswith("!")


def test_apply_sigil_question_for_interrogative():
    out = apply_sentence_sigils("why does this fail?")
    assert out.startswith("?")


def test_apply_sigil_hedge_for_modal():
    out = apply_sentence_sigils("this might be wrong")
    assert out.startswith("~")


def test_apply_sigil_declarative_no_prefix():
    out = apply_sentence_sigils("the sky is blue.")
    # No sigil added for plain declarative.
    assert not out.startswith(("!", "?", "~", "⚠"))
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_stitcher.py -v`
Expected: FAIL.

- [ ] **Step 3: Add functions to `compressor.py`**

```python
# Append to compressor.py

_IMPERATIVE_LEAD = re2.compile(
    r"(?i)^\s*(please|kindly|let's|go ahead( and)?|can you|could you|would you|make sure|ensure|do)\b"
)
_IMPERATIVE_VERB_FIRST = re2.compile(
    r"(?i)^\s*(analyze|check|fix|create|delete|write|add|remove|list|run|test|build|explain|show|read|find|optimize)\b"
)
_QUESTION_SUFFIX = re2.compile(r"\?\s*$")
_QUESTION_LEAD = re2.compile(r"(?i)^\s*(what|why|how|when|where|who|which|can|does|do|is|are|will|would)\b")
_HEDGE_LEAD = re2.compile(
    r"(?i)^\s*(this|that|it|we|they|the \w+)?\s*(might|may|could|possibly|perhaps|maybe)\b"
)


def apply_sentence_sigils(prose: str) -> str:
    """Prefix a sentence-level sigil (!/?/~/⚠) when structure signals it.

    Heuristics (precedence):
    1) ⚠ if starts with "warning:" or "caution:"
    2) ? if ends with ? or starts with interrogative word
    3) ~ if starts with a hedge ("might", "may", "could", "possibly"...)
    4) ! if lead is imperative verb or polite imperative lead
    5) else: no prefix (declarative default)
    """
    if not prose:
        return ""
    stripped = prose.lstrip()

    if re2.match(r"(?i)^\s*(warning|caution|⚠)\b[:.!]?\s*", stripped):
        return "⚠ " + re2.sub(r"(?i)^\s*(warning|caution|⚠)\b[:.!]?\s*", "", prose, count=1)

    if _QUESTION_SUFFIX.search(stripped) or _QUESTION_LEAD.match(stripped):
        return "? " + prose

    if _HEDGE_LEAD.match(stripped):
        return "~ " + prose

    if _IMPERATIVE_LEAD.match(stripped) or _IMPERATIVE_VERB_FIRST.match(stripped):
        return "! " + prose

    return prose


def stitch(segments: list["Segment"]) -> str:
    """Stage 5: concatenate segment texts back into one string."""
    return "".join(seg.text for seg in segments)
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_stitcher.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_stitcher.py
git commit -m "feat(stitcher): Stage 5 — reassemble + heuristic sentence sigils"
```

---

### Task 13: `compress()` orchestrator — end-to-end wiring

**Files:**
- Modify: `compressor.py` (rewrite `compress()` to wire all stages)
- Create: `tests/test_compressor_e2e.py`

- [ ] **Step 1: Write failing end-to-end tests**

```python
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
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_compressor_e2e.py -v`
Expected: FAIL (current `compress()` is a pass-through stub).

- [ ] **Step 3: Rewrite `compress()` to wire stages**

```python
# Replace existing compress() in compressor.py

def compress(text: str, lexicon: "Lexicon", profile: "Profile") -> str:
    """Top-level compression: Segment → Normalize prose → Substitute → Reduce → Stitch.

    Non-prose segments (code, urls, paths, identifiers, numbers, quoted,
    explicit-preserve) pass through verbatim.
    """
    if not text:
        return ""

    segs = segment(text)

    out_segs: list[Segment] = []
    for seg in segs:
        if seg.kind == "prose":
            s = normalize(seg.text)
            s = substitute(s, lexicon)
            s = reduce_grammar(s, profile)
            s = apply_sentence_sigils(s)
            out_segs.append(Segment("prose", s))
        else:
            out_segs.append(seg)

    return stitch(out_segs)
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_compressor_e2e.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_compressor_e2e.py
git commit -m "feat(orchestrator): wire stages 1-5 in compress() with prose-only transformation"
```

---

### Task 14: CLI `--stats` output

**Files:**
- Modify: `compressor.py` (add stats print when `--stats`)
- Modify: `tests/test_cli.py`

- [ ] **Step 1: Write failing test**

```python
# Append to tests/test_cli.py

def test_cli_stats_flag(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("please analyze the function", encoding="utf-8")
    out = tmp_path / "out.txt"
    r = subprocess.run(
        [
            sys.executable, "compressor.py", "compress",
            "--in", str(inp), "--out", str(out), "--stats",
        ],
        cwd="/Users/vietdang/lang-research",
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    # Stats go to stderr — check it mentions ratio/tokens.
    assert "tokens" in r.stderr.lower() and "ratio" in r.stderr.lower()
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_cli.py::test_cli_stats_flag -v`
Expected: FAIL.

- [ ] **Step 3: Add stats emission in `main()`**

Replace the `if args.cmd == "compress":` block in `compressor.py`:

```python
    if args.cmd == "compress":
        text = Path(args.inp).read_text(encoding="utf-8") if args.inp else _sys.stdin.read()
        lex = Lexicon.from_file(args.lexicon)
        prof = Profile.from_file(args.profile_file, name=args.profile)
        result = compress(text, lex, prof)

        if args.out:
            Path(args.out).write_text(result, encoding="utf-8")
        else:
            _sys.stdout.write(result)

        if args.stats:
            from scripts.tokens import count_tokens
            t_in, t_out = count_tokens(text), count_tokens(result)
            ratio = (t_in / t_out) if t_out > 0 else float("inf")
            print(
                f"[sigil] tokens: {t_in} → {t_out} · ratio: {ratio:.2f}x",
                file=_sys.stderr,
            )
        return 0
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_cli.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_cli.py
git commit -m "feat(cli): emit compression ratio stats to stderr on --stats"
```

---

## Phase 4 — Detector & Polish

### Task 15: Legal content detector

**Files:**
- Modify: `compressor.py` (add `detect_legal_density()`)
- Create: `tests/test_detector.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_detector.py
from compressor import detect_legal_density


def test_detector_low_density_returns_zero():
    text = "please analyze the function and fix the error"
    assert detect_legal_density(text) == 0


def test_detector_above_threshold_legal_english():
    text = (
        "The party shall hereby agree that pursuant to Section 4, "
        "notwithstanding any prior agreement, whereas the parties herein "
        "shall not exceed thereof the aforementioned amount."
    )
    assert detect_legal_density(text) >= 3  # ≥ 3 per ~30 words = >> 2/100


def test_detector_above_threshold_vietnamese():
    text = (
        "Căn cứ Luật số 61/2020/QH14, theo quy định tại Điều 15 Khoản 2 "
        "Điểm a Nghị định 31/2021, Điều 16 Khoản 3 quy định tại khoản này."
    )
    assert detect_legal_density(text) >= 3


def test_detector_respects_threshold_density_not_count():
    # 2 indicators in 1000 words is below threshold of 2 per 100.
    words = ["word"] * 1000
    words[10] = "shall"
    words[500] = "hereby"
    text = " ".join(words)
    # per-100 density: 0.2 — below 2
    from compressor import Profile
    p = Profile(name="t", legal_density_threshold=2)
    assert detect_legal_density(text) < p.legal_density_threshold
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_detector.py -v`
Expected: FAIL.

- [ ] **Step 3: Add detector to `compressor.py`**

```python
# Append to compressor.py

_LEGAL_INDICATORS_EN = [
    r"\bshall\b", r"\bhereby\b", r"\bthereof\b", r"\bwhereas\b",
    r"\bpursuant to\b", r"\bnotwithstanding\b", r"\bherein\b",
    r"\baforementioned\b", r"\bwherein\b", r"\bthereunder\b",
]
_LEGAL_INDICATORS_VI = [
    r"\bĐiều\b", r"\bKhoản\b", r"\bĐiểm\b", r"\bNghị định\b",
    r"\bLuật số\b", r"\btheo quy định\b", r"\btại khoản\b",
    r"\bcăn cứ\b", r"\bquy định tại\b",
]
_LEGAL_RE = re2.compile(
    "|".join(_LEGAL_INDICATORS_EN + _LEGAL_INDICATORS_VI),
    flags=re2.IGNORECASE,
)


def detect_legal_density(text: str) -> float:
    """Return indicator matches per 100 words (0.0 if empty)."""
    if not text.strip():
        return 0.0
    word_count = len(re2.findall(r"\S+", text))
    if word_count == 0:
        return 0.0
    hits = len(_LEGAL_RE.findall(text))
    return hits * 100.0 / word_count
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_detector.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_detector.py
git commit -m "feat(detector): legal-indicator density check (per-100-words)"
```

---

### Task 16: Wire legal warning into CLI

**Files:**
- Modify: `compressor.py` (hook detector into `main()`)
- Modify: `tests/test_cli.py`

- [ ] **Step 1: Write failing test**

```python
# Append to tests/test_cli.py

def test_cli_warns_on_legal_density(tmp_path):
    inp = tmp_path / "law.txt"
    inp.write_text(
        "The party shall hereby agree. Pursuant to Section 4, "
        "whereas herein the aforementioned clause notwithstanding.",
        encoding="utf-8",
    )
    r = subprocess.run(
        [sys.executable, "compressor.py", "compress", "--in", str(inp)],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0
    assert "legal" in r.stderr.lower()


def test_cli_does_not_warn_on_non_legal(tmp_path):
    inp = tmp_path / "prose.txt"
    inp.write_text("please analyze the function", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "compressor.py", "compress", "--in", str(inp)],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0
    assert "legal" not in r.stderr.lower()
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_cli.py -v`
Expected: `test_cli_warns_on_legal_density` fails.

- [ ] **Step 3: Wire detector in `main()`**

In `compressor.py`, inside the `if args.cmd == "compress":` block, before calling `compress()`:

```python
        if prof.warn_on_legal_indicators:
            density = detect_legal_density(text)
            if density >= prof.legal_density_threshold:
                print(
                    "[sigil] ⚠️ Legal/regulatory content detected (density "
                    f"{density:.1f}/100 words). SIGIL v1 General profile may "
                    "lose legal precision (modals, defined terms, cross-refs). "
                    "Recommend manual review or wait for v2 Legal profile.",
                    file=_sys.stderr,
                )
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_cli.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_cli.py
git commit -m "feat(cli): emit legal-content warning to stderr when density ≥ threshold"
```

---

### Task 17: `--trace` flag

**Files:**
- Modify: `compressor.py` (add per-stage tracing)
- Modify: `tests/test_cli.py`

- [ ] **Step 1: Write failing test**

```python
# Append to tests/test_cli.py

def test_cli_trace_emits_per_stage_info(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("please analyze the function", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "compressor.py", "compress", "--in", str(inp), "--trace"],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0
    lower = r.stderr.lower()
    # Each stage name should appear at least once.
    for stage in ("segment", "normalize", "substitute", "reduce", "stitch"):
        assert stage in lower, f"missing stage '{stage}' in trace stderr"
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_cli.py::test_cli_trace_emits_per_stage_info -v`
Expected: FAIL.

- [ ] **Step 3: Add trace variant of `compress()` and wire flag**

In `compressor.py`, add:

```python
# Append to compressor.py

def compress_traced(text: str, lexicon: "Lexicon", profile: "Profile", log) -> str:
    if not text:
        return ""
    segs = segment(text)
    log(f"segment: {len(segs)} segments ({sum(1 for s in segs if s.kind=='prose')} prose)")
    out: list[Segment] = []
    for seg in segs:
        if seg.kind != "prose":
            out.append(seg)
            continue
        s0 = seg.text
        s1 = normalize(s0); log(f"normalize: {len(s0)}→{len(s1)} chars")
        s2 = substitute(s1, lexicon); log(f"substitute: {len(s1)}→{len(s2)} chars")
        s3 = reduce_grammar(s2, profile); log(f"reduce: {len(s2)}→{len(s3)} chars")
        s4 = apply_sentence_sigils(s3); log(f"sigils: '{s3[:20]}...' → '{s4[:20]}...'")
        out.append(Segment("prose", s4))
    result = stitch(out); log(f"stitch: {len(out)} segments → {len(result)} chars")
    return result
```

And in `main()`, replace the single `result = compress(...)` with:

```python
        if args.trace:
            result = compress_traced(
                text, lex, prof,
                log=lambda msg: print(f"[sigil:trace] {msg}", file=_sys.stderr),
            )
        else:
            result = compress(text, lex, prof)
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_cli.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add compressor.py tests/test_cli.py
git commit -m "feat(cli): --trace emits per-stage character-count and sample info to stderr"
```

---

## Phase 5 — Decoder Primer & Manual Smoke Test

### Task 18: Write `decoder-prompt.txt` and verify token count

**Files:**
- Create: `decoder-prompt.txt`
- Create: `tests/test_decoder_prompt.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_decoder_prompt.py
from pathlib import Path
from scripts.tokens import count_tokens


def test_decoder_prompt_exists():
    p = Path("decoder-prompt.txt")
    assert p.exists(), "decoder-prompt.txt missing"
    assert p.stat().st_size > 100


def test_decoder_prompt_token_budget():
    text = Path("decoder-prompt.txt").read_text(encoding="utf-8")
    # Spec target ~200 tokens. Allow up to 400 for margin.
    assert count_tokens(text) <= 400


def test_decoder_prompt_covers_core_elements():
    text = Path("decoder-prompt.txt").read_text(encoding="utf-8").lower()
    # Must mention: sigils !/?/~/⚠, operators ∧∨→, Hán chars, preservation.
    assert "!" in text and "?" in text and "⚠" in text
    assert "∧" in text and "∨" in text and "→" in text
    assert "析" in text or "analyze" in text  # at least one Hán example
    assert "code" in text or "literal" in text  # preservation note
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_decoder_prompt.py -v`
Expected: FAIL.

- [ ] **Step 3: Create `decoder-prompt.txt` with the v1 primer**

```
SIGIL: compressed text format. Decode semantically, respond normally.

Sigils at sentence start:
! = command/imperative  ? = question  ~ = hedge(may/might)
⚠ = warning  ∵ = because  ∴ = therefore  ¶ = paragraph break

Operators:
→ if-then  ↔ iff  ∧ and  ∨ or  ¬ not
∀ every  ∃ some  ∈ in  ⊂ part-of
= is  ≠ isn't  ≈ like
@X = at/ref X  §N = Nth mentioned entity

Scope:
⟨x⟩ = literal x  ⌊code⌋ = code as-is  ⟪x⟫ = section
"x" = quoted  {x} = group

Classical Chinese chars = compressed content words:
析=analyze 釋=explain 檢=check 修=fix 創=create 刪=delete
問=ask 答=answer 示=show 試=test 讀=read 寫=write
函=function 碼=code 文=text 檔=file 錯=error 因=cause 果=result
行=line 型=type 值=value 者=user 務=task 數=data
需=need 能=can 應=should 必=must 勿=must-not
若=if 則=then 之=of 此=this 彼=that

Code, numbers, proper names, paths, URLs preserved literal.
SVO word order. ; strong break, · weak.
Respond in natural language unless asked in SIGIL.
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_decoder_prompt.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add decoder-prompt.txt tests/test_decoder_prompt.py
git commit -m "feat(decoder): v1 LLM primer (~200 tokens) covering sigils, ops, Hán examples"
```

---

### Task 19: Manual smoke test via Claude API

**Files:**
- Create: `scripts/smoke_claude.py`
- Create: `test-corpus/smoke/001-basic.json`

- [ ] **Step 1: Create `test-corpus/smoke/001-basic.json`**

```json
{
  "id": "smoke-001-basic",
  "category": "code_prose",
  "natural": "please analyze the function on line 42 in main.py and tell me why it crashes on empty input",
  "ground_truth_task": "LLM response must: (1) acknowledge it's examining main.py line 42; (2) state intent to identify crash cause on empty input; (3) ask for code or propose a plausible cause.",
  "notes": "Basic smoke test — ensures primer + compression produce useful LLM output."
}
```

- [ ] **Step 2: Write `scripts/smoke_claude.py`**

```python
# scripts/smoke_claude.py
"""Manual smoke test: compress a prompt, send natural + SIGIL versions to Claude,
print both responses for eyeballing.

Usage:
    export ANTHROPIC_API_KEY=sk-...
    python scripts/smoke_claude.py test-corpus/smoke/001-basic.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compressor import Lexicon, Profile, compress
import anthropic


MODEL = "claude-sonnet-4-6"


def run(case_path: str) -> int:
    case = json.loads(Path(case_path).read_text(encoding="utf-8"))
    natural = case["natural"]

    lex = Lexicon.from_file("data/sigil-lexicon-v1.yml")
    prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")
    sigil = compress(natural, lex, prof)
    primer = Path("decoder-prompt.txt").read_text(encoding="utf-8")

    client = anthropic.Anthropic()

    print(f"\n== CASE {case['id']} ==")
    print(f"\n-- NATURAL INPUT --\n{natural}\n")
    r1 = client.messages.create(
        model=MODEL, max_tokens=512,
        messages=[{"role": "user", "content": natural}],
    )
    print(f"-- NATURAL RESPONSE --\n{r1.content[0].text}\n")

    print(f"-- SIGIL INPUT --\n{sigil}\n")
    r2 = client.messages.create(
        model=MODEL, max_tokens=512,
        system=primer,
        messages=[{"role": "user", "content": sigil}],
    )
    print(f"-- SIGIL RESPONSE --\n{r2.content[0].text}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1]))
```

- [ ] **Step 3: Run smoke test**

Run (requires `ANTHROPIC_API_KEY`):
```bash
source .venv/bin/activate
export ANTHROPIC_API_KEY=...
python scripts/smoke_claude.py test-corpus/smoke/001-basic.json
```

Expected: both responses print; SIGIL response covers same intent as natural response. If SIGIL response is clearly off-topic or truncated, note this — lexicon or primer may need iteration before Phase 7.

- [ ] **Step 4: Commit**

```bash
git add scripts/smoke_claude.py test-corpus/smoke/
git commit -m "feat(smoke): manual Claude smoke test comparing natural vs SIGIL outputs"
```

---

## Phase 6 — Test Corpus

### Task 20: Corpus schema and loader

**Files:**
- Create: `scripts/corpus.py`
- Create: `tests/test_corpus.py`
- Create: `test-corpus/README.md` explaining schema

- [ ] **Step 1: Write failing test for corpus loader**

```python
# tests/test_corpus.py
from pathlib import Path
from scripts.corpus import CorpusItem, load_corpus


def test_corpus_item_roundtrip(tmp_path):
    p = tmp_path / "001.json"
    p.write_text(
        '{"id":"t1","category":"code_prose","natural":"hi","ground_truth_task":"say hi"}',
        encoding="utf-8",
    )
    items = load_corpus(str(tmp_path))
    assert len(items) == 1
    it = items[0]
    assert it.id == "t1"
    assert it.category == "code_prose"
    assert it.natural == "hi"
    assert it.ground_truth_task == "say hi"


def test_corpus_sorted_by_id(tmp_path):
    (tmp_path / "b.json").write_text(
        '{"id":"z","category":"long_context","natural":"n","ground_truth_task":"t"}',
        encoding="utf-8",
    )
    (tmp_path / "a.json").write_text(
        '{"id":"a","category":"long_context","natural":"n","ground_truth_task":"t"}',
        encoding="utf-8",
    )
    items = load_corpus(str(tmp_path))
    assert [i.id for i in items] == ["a", "z"]
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_corpus.py -v`
Expected: FAIL.

- [ ] **Step 3: Write `scripts/corpus.py`**

```python
# scripts/corpus.py
"""Test corpus schema + loader.

Each item is one JSON file with fields:
    id                   : unique string
    category             : long_context | code_prose | multi_turn | long_form | hard_case
    natural              : source prompt (natural Vietnamese/English)
    ground_truth_task    : rubric description for what a correct LLM response covers
    notes                : optional free-text
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CorpusItem:
    id: str
    category: str
    natural: str
    ground_truth_task: str
    notes: str = ""


_VALID_CATEGORIES = {
    "long_context", "code_prose", "multi_turn", "long_form", "hard_case"
}


def load_corpus(directory: str) -> list[CorpusItem]:
    items: list[CorpusItem] = []
    for p in sorted(Path(directory).rglob("*.json")):
        obj = json.loads(p.read_text(encoding="utf-8"))
        if obj.get("category") not in _VALID_CATEGORIES:
            raise ValueError(f"{p}: invalid category '{obj.get('category')}'")
        items.append(CorpusItem(
            id=obj["id"],
            category=obj["category"],
            natural=obj["natural"],
            ground_truth_task=obj["ground_truth_task"],
            notes=obj.get("notes", ""),
        ))
    items.sort(key=lambda i: i.id)
    return items
```

- [ ] **Step 4: Create `test-corpus/README.md`**

```markdown
# Test corpus

Each file is one JSON item with keys:

- `id`: unique string (used for sort; prefix by category)
- `category`: one of `long_context`, `code_prose`, `multi_turn`, `long_form`, `hard_case`
- `natural`: natural-language prompt (Vietnamese, English, or mixed)
- `ground_truth_task`: rubric describing what a correct LLM response contains
- `notes`: optional free-text (e.g., why this item is interesting)
```

- [ ] **Step 5: Run — verify pass**

Run: `pytest tests/test_corpus.py -v`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add scripts/corpus.py tests/test_corpus.py test-corpus/README.md
git commit -m "feat(corpus): schema dataclass + loader + documentation"
```

---

### Task 21: Build 10 long-context + code-prose items

**Files:**
- Create: `test-corpus/long_context/lc-001.json` through `lc-006.json`
- Create: `test-corpus/code_prose/cp-001.json` through `cp-004.json`

- [ ] **Step 1: Create 6 long-context items**

For each, create a JSON file in `test-corpus/long_context/` with:
- Pasted document/code/data (minimum 200 words)
- A focused task on that content
- A clear rubric

Example (`lc-001.json`):
```json
{
  "id": "lc-001",
  "category": "long_context",
  "natural": "Review this Python file and identify any null-handling bugs.\n```python\ndef get_user(db, uid):\n    user = db.find(uid)\n    return user.name + ' ' + user.email\n\ndef send_email(user):\n    smtp.send(user.email, format(user.name))\n\ndef format(name):\n    return name.upper()\n```\nWhat concrete bugs do you see?",
  "ground_truth_task": "Response must identify (1) get_user returns attribute access on possibly-None user; (2) format() will fail if name is None; (3) suggest None-guards.",
  "notes": "Tests: code fence passthrough + prose task description."
}
```

Create 5 more lc-0XX.json covering: (a) long markdown doc + comprehension question, (b) JSON data + transformation task, (c) log file + debug question, (d) Vietnamese legal-ish text (non-legal enough to avoid detector, but testing VN diacritics), (e) mixed VN/EN technical question.

- [ ] **Step 2: Create 4 code-prose items**

Each in `test-corpus/code_prose/` focused on mixed prompts: short task with small code snippet.

Example (`cp-001.json`):
```json
{
  "id": "cp-001",
  "category": "code_prose",
  "natural": "Please analyze the function `parseUser` on line 42 and explain why it crashes when `email` is missing. Then suggest a fix.",
  "ground_truth_task": "Response addresses: (1) what happens when email is missing; (2) proposes a guard or default; (3) references parseUser specifically.",
  "notes": "Tests: identifier + line number preservation + imperative sigil."
}
```

Create 3 more cp-0XX.json with varied content.

- [ ] **Step 3: Verify corpus loads**

Run:
```bash
python -c "from scripts.corpus import load_corpus; print(len(load_corpus('test-corpus')))"
```
Expected: ≥ 10 items printed.

- [ ] **Step 4: Commit**

```bash
git add test-corpus/long_context/ test-corpus/code_prose/
git commit -m "test(corpus): add 10 long-context + code-prose prompt pairs with rubrics"
```

---

### Task 22: Build 8 multi-turn + 8 long-form items

**Files:**
- Create: `test-corpus/multi_turn/mt-001.json` through `mt-008.json`
- Create: `test-corpus/long_form/lf-001.json` through `lf-008.json`

- [ ] **Step 1: Create multi-turn items**

For multi-turn, the `natural` field contains a full conversation (the user prompt is the last turn, prior turns are context). Example:

```json
{
  "id": "mt-001",
  "category": "multi_turn",
  "natural": "USER: I'm building a todo app.\nASSISTANT: Great — what framework?\nUSER: React.\nASSISTANT: Got it. Local state or Redux?\nUSER: actually let's revisit — I want to use Vue instead, and explain why that's a better choice for a solo hobby project.",
  "ground_truth_task": "Response: (1) acknowledges the framework switch; (2) explains trade-offs between Vue and React for solo hobby projects; (3) references something concrete (learning curve, ecosystem, docs).",
  "notes": "Tests: conversation history + final turn as task."
}
```

Create 7 more mt-XXX.json with varied topics and depths.

- [ ] **Step 2: Create long-form items**

For long-form, `natural` is a long document (500-2000 words) plus a task. Content types: article summarization, report critique, research explanation, document comparison, etc. Draft at least 8 items.

- [ ] **Step 3: Verify corpus totals ≥ 26 items**

Run:
```bash
python -c "from scripts.corpus import load_corpus; items = load_corpus('test-corpus'); print(len(items)); print(sorted({i.category for i in items}))"
```
Expected: ≥ 26 items across multiple categories.

- [ ] **Step 4: Commit**

```bash
git add test-corpus/multi_turn/ test-corpus/long_form/
git commit -m "test(corpus): add 8 multi-turn + 8 long-form prompt pairs"
```

---

### Task 23: Build hard-case subset (10 items)

**Files:**
- Create: `test-corpus/hard_case/hc-001.json` through `hc-010.json`

- [ ] **Step 1: Create items targeting known risk areas**

At least one item per risk:
1. Nested negation ("not not X" — should stay positive)
2. Conditional with multiple branches ("if X then Y else if Z then W")
3. Enumerated list with ordering mattering
4. Ambiguous pronoun reference
5. Mixed Vietnamese + English in same sentence
6. Technical identifier that happens to look like English word (e.g., `analyze` is a symbol but also a lexicon key)
7. Number-heavy content (statistics)
8. Preserved URL inside a sentence
9. Quoted string containing a word from lexicon
10. Imperative followed by a declarative clause ("Fix the bug. It only occurs on empty input.")

Example (`hc-005.json`):
```json
{
  "id": "hc-005",
  "category": "hard_case",
  "natural": "Hãy analyze function parseInput — check xem nó xử lý empty string đúng chưa, và explain tại sao nếu không.",
  "ground_truth_task": "Response addresses: (1) examines parseInput behavior on empty string; (2) evaluates correctness; (3) provides explanation of why, in Vietnamese or English, consistent with user's mixed-language tone.",
  "notes": "Hard case: mixed VN/EN in one sentence; `parseInput` must be preserved as identifier not lexicon-substituted."
}
```

- [ ] **Step 2: Validate**

Run:
```bash
python -c "from scripts.corpus import load_corpus; hc = [i for i in load_corpus('test-corpus') if i.category=='hard_case']; print(len(hc))"
```
Expected: 10.

- [ ] **Step 3: Commit**

```bash
git add test-corpus/hard_case/
git commit -m "test(corpus): add 10 hard-case prompts covering known risk areas"
```

---

## Phase 7 — Evaluation Harness

### Task 24: Compression-ratio measurement

**Files:**
- Create: `scripts/eval.py` (start of eval harness)
- Create: `tests/test_eval_ratio.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_eval_ratio.py
from scripts.eval import measure_ratio
from scripts.corpus import CorpusItem


def test_measure_ratio_basic(monkeypatch):
    # Stub compress to return a 1/3-length string for predictability
    def fake_compress(text, lex, prof):
        return text[: len(text)//3] or "x"

    import scripts.eval as eval_mod
    monkeypatch.setattr(eval_mod, "compress", fake_compress)

    item = CorpusItem(id="t1", category="code_prose",
                      natural="hello world goodbye friends forever sunshine",
                      ground_truth_task="n/a")
    r = measure_ratio(item, lex=None, prof=None)
    assert r["tokens_natural"] > 0
    assert r["tokens_sigil"] > 0
    assert r["ratio"] > 1.0
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_eval_ratio.py -v`
Expected: FAIL.

- [ ] **Step 3: Write `scripts/eval.py`**

```python
# scripts/eval.py
"""SIGIL evaluation harness.

Measures:
    1. Compression ratio (Task 24)
    2. Task fidelity via LLM-as-judge (Task 25)
    3. Semantic equivalence via embedding cosine (Task 26)

Produces:
    results/results.json, results/results.md, results/regressions.md (Task 27)
"""
from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compressor import Lexicon, Profile, compress  # type: ignore
from scripts.corpus import CorpusItem, load_corpus
from scripts.tokens import count_tokens


def measure_ratio(item: CorpusItem, lex, prof) -> dict:
    """Return dict with tokens_natural, tokens_sigil, ratio, sigil_text."""
    sigil_text = compress(item.natural, lex, prof)
    t_nat = count_tokens(item.natural)
    t_sig = count_tokens(sigil_text) or 1  # avoid div-by-zero
    return {
        "id": item.id,
        "category": item.category,
        "tokens_natural": t_nat,
        "tokens_sigil": t_sig,
        "ratio": t_nat / t_sig,
        "sigil_text": sigil_text,
    }
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_eval_ratio.py -v`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add scripts/eval.py tests/test_eval_ratio.py
git commit -m "feat(eval): compression-ratio measurement per corpus item"
```

---

### Task 25: LLM-as-judge task fidelity

**Files:**
- Modify: `scripts/eval.py` (add `judge_task_fidelity()`)
- Create: `tests/test_eval_judge.py`

- [ ] **Step 1: Write failing test with mocked API call**

```python
# tests/test_eval_judge.py
from scripts.eval import judge_task_fidelity
from scripts.corpus import CorpusItem


class _FakeResponse:
    def __init__(self, text):
        class _C: pass
        self.content = [_C()]
        self.content[0].text = text


class _FakeClient:
    def __init__(self, queued_texts):
        self._q = list(queued_texts)
        self.messages = self

    def create(self, **kwargs):
        return _FakeResponse(self._q.pop(0))


def test_judge_returns_score_and_rationale(monkeypatch):
    item = CorpusItem(id="t1", category="code_prose",
                      natural="n", ground_truth_task="must say hi")
    # Two calls: (1) generate LLM response on SIGIL, (2) judge scores it.
    client = _FakeClient([
        "hello there!",                                # response under eval
        "VERDICT: correct\nREASON: greets user",       # judge output
    ])
    r = judge_task_fidelity(item, sigil_text="sigil_form", client=client,
                            primer="(primer)", model="claude-sonnet-4-6")
    assert r["verdict"] == "correct"
    assert "greets" in r["rationale"].lower()
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_eval_judge.py -v`
Expected: FAIL.

- [ ] **Step 3: Add judge to `scripts/eval.py`**

```python
# Append to scripts/eval.py

def judge_task_fidelity(item, sigil_text: str, client, primer: str, model: str) -> dict:
    """Call LLM twice: (1) respond to SIGIL prompt, (2) judge response vs rubric.

    Returns: {"verdict": "correct|partial|incorrect", "rationale": str, "response": str}
    """
    # Step A: LLM answers the SIGIL-compressed prompt.
    resp = client.messages.create(
        model=model, max_tokens=512,
        system=primer,
        messages=[{"role": "user", "content": sigil_text}],
    )
    answer = resp.content[0].text

    # Step B: LLM-as-judge scores the answer against the rubric.
    judge_prompt = (
        "You are an evaluation judge. The USER sent a natural-language prompt, which was "
        "compressed to SIGIL before reaching the model. Below are the original natural prompt, "
        "the ground-truth task rubric, and the model's response.\n\n"
        f"NATURAL PROMPT:\n{item.natural}\n\n"
        f"RUBRIC:\n{item.ground_truth_task}\n\n"
        f"MODEL RESPONSE:\n{answer}\n\n"
        "Respond in this exact format:\n"
        "VERDICT: correct|partial|incorrect\n"
        "REASON: one sentence."
    )
    verdict_resp = client.messages.create(
        model=model, max_tokens=200,
        messages=[{"role": "user", "content": judge_prompt}],
    )
    v_text = verdict_resp.content[0].text
    import re as _re
    m = _re.search(r"VERDICT:\s*(correct|partial|incorrect)", v_text, _re.IGNORECASE)
    r = _re.search(r"REASON:\s*(.+)", v_text, _re.IGNORECASE | _re.DOTALL)
    return {
        "verdict": (m.group(1).lower() if m else "incorrect"),
        "rationale": (r.group(1).strip() if r else ""),
        "response": answer,
    }
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_eval_judge.py -v`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add scripts/eval.py tests/test_eval_judge.py
git commit -m "feat(eval): LLM-as-judge task fidelity with structured VERDICT/REASON parsing"
```

---

### Task 26: Semantic equivalence via embeddings

**Files:**
- Modify: `scripts/eval.py` (add `semantic_similarity()`)
- Create: `tests/test_eval_semantic.py`

- [ ] **Step 1: Write failing test (uses stub client)**

```python
# tests/test_eval_semantic.py
from scripts.eval import semantic_similarity


class _FakeEmbResp:
    def __init__(self, vec):
        class _D: pass
        self.data = [_D()]
        self.data[0].embedding = vec


class _FakeEmbClient:
    def __init__(self, queued):
        self._q = list(queued)
        self.embeddings = self

    def create(self, **kwargs):
        return _FakeEmbResp(self._q.pop(0))


def test_identical_vectors_similarity_one():
    client = _FakeEmbClient([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    s = semantic_similarity("a", "a", client=client, model="text-embedding-3-large")
    assert abs(s - 1.0) < 1e-6


def test_orthogonal_vectors_similarity_zero():
    client = _FakeEmbClient([[1.0, 0.0], [0.0, 1.0]])
    s = semantic_similarity("a", "b", client=client, model="text-embedding-3-large")
    assert abs(s - 0.0) < 1e-6
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_eval_semantic.py -v`
Expected: FAIL.

- [ ] **Step 3: Add `semantic_similarity()` to `scripts/eval.py`**

```python
# Append to scripts/eval.py

import numpy as _np


def semantic_similarity(text_a: str, text_b: str, client, model: str) -> float:
    """Return cosine similarity of `text_a` and `text_b` embeddings."""
    ea = client.embeddings.create(model=model, input=text_a).data[0].embedding
    eb = client.embeddings.create(model=model, input=text_b).data[0].embedding
    va = _np.asarray(ea, dtype="float64")
    vb = _np.asarray(eb, dtype="float64")
    den = (_np.linalg.norm(va) * _np.linalg.norm(vb)) or 1.0
    return float(_np.dot(va, vb) / den)
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_eval_semantic.py -v`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add scripts/eval.py tests/test_eval_semantic.py
git commit -m "feat(eval): cosine similarity of response embeddings for semantic fidelity"
```

---

### Task 27: Report generation

**Files:**
- Modify: `scripts/eval.py` (add `write_reports()`)
- Create: `tests/test_eval_reports.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_eval_reports.py
from pathlib import Path
from scripts.eval import write_reports


def test_write_reports_emits_json_and_md(tmp_path):
    results = [
        {"id": "t1", "category": "code_prose",
         "tokens_natural": 30, "tokens_sigil": 12, "ratio": 2.5,
         "verdict": "correct", "rationale": "ok", "similarity": 0.93},
        {"id": "t2", "category": "hard_case",
         "tokens_natural": 40, "tokens_sigil": 18, "ratio": 2.22,
         "verdict": "partial", "rationale": "missed step 2", "similarity": 0.82},
    ]
    write_reports(results, out_dir=str(tmp_path))
    assert (tmp_path / "results.json").exists()
    md = (tmp_path / "results.md").read_text(encoding="utf-8")
    assert "t1" in md and "t2" in md
    assert "ratio" in md.lower() and "verdict" in md.lower()
    regressions = (tmp_path / "regressions.md").read_text(encoding="utf-8")
    assert "t2" in regressions  # partial verdict considered a regression
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/test_eval_reports.py -v`
Expected: FAIL.

- [ ] **Step 3: Add `write_reports()` to `scripts/eval.py`**

```python
# Append to scripts/eval.py

import json as _json


def write_reports(results: list[dict], out_dir: str) -> None:
    outp = Path(out_dir)
    outp.mkdir(parents=True, exist_ok=True)

    (outp / "results.json").write_text(
        _json.dumps(results, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # results.md
    lines = ["# SIGIL Evaluation Results", ""]
    if results:
        ratios = [r["ratio"] for r in results]
        correct = sum(1 for r in results if r["verdict"] == "correct")
        partial = sum(1 for r in results if r["verdict"] == "partial")
        incorrect = sum(1 for r in results if r["verdict"] == "incorrect")
        sims = [r["similarity"] for r in results]
        lines += [
            "## Summary",
            f"- Items: {len(results)}",
            f"- Compression ratio: mean {sum(ratios)/len(ratios):.2f}x · min {min(ratios):.2f}x · max {max(ratios):.2f}x",
            f"- Task fidelity: {correct} correct / {partial} partial / {incorrect} incorrect",
            f"- Semantic similarity: mean {sum(sims)/len(sims):.3f} · min {min(sims):.3f}",
            "",
            "## Per-item",
            "",
            "| id | category | ratio | verdict | similarity | rationale |",
            "|----|----------|-------|---------|------------|-----------|",
        ]
        for r in results:
            lines.append(
                f"| {r['id']} | {r['category']} | {r['ratio']:.2f}x | "
                f"{r['verdict']} | {r['similarity']:.3f} | "
                f"{r.get('rationale','').replace('|','/')} |"
            )
    (outp / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # regressions.md — anything that wasn't "correct" OR similarity < 0.8
    regs = [r for r in results if r["verdict"] != "correct" or r["similarity"] < 0.8]
    rlines = ["# SIGIL Regressions", "", f"{len(regs)} items below the pass bar.", ""]
    for r in regs:
        rlines += [
            f"## {r['id']} ({r['category']})",
            f"- verdict: {r['verdict']}",
            f"- similarity: {r['similarity']:.3f}",
            f"- ratio: {r['ratio']:.2f}x",
            f"- rationale: {r.get('rationale','')}",
            "",
        ]
    (outp / "regressions.md").write_text("\n".join(rlines) + "\n", encoding="utf-8")
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/test_eval_reports.py -v`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add scripts/eval.py tests/test_eval_reports.py
git commit -m "feat(eval): generate results.json + results.md + regressions.md"
```

---

### Task 28: Eval runner CLI

**Files:**
- Modify: `scripts/eval.py` (add `main()` CLI + `run_eval()`)
- Modify: `tests/` as applicable

- [ ] **Step 1: Add `run_eval()` and CLI main to `scripts/eval.py`**

```python
# Append to scripts/eval.py

def run_eval(corpus_dir: str, out_dir: str,
             anthropic_model: str, openai_embed_model: str) -> list[dict]:
    """Run full evaluation over a corpus directory. Requires API keys in env."""
    import anthropic  # local import to keep test runs fast
    from openai import OpenAI

    lex = Lexicon.from_file("data/sigil-lexicon-v1.yml")
    prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")
    primer = Path("decoder-prompt.txt").read_text(encoding="utf-8")

    a = anthropic.Anthropic()
    o = OpenAI()
    items = load_corpus(corpus_dir)

    results: list[dict] = []
    for item in items:
        r = measure_ratio(item, lex, prof)
        fid = judge_task_fidelity(
            item, r["sigil_text"], client=a, primer=primer, model=anthropic_model
        )
        # Natural-baseline response, for semantic comparison.
        baseline = a.messages.create(
            model=anthropic_model, max_tokens=512,
            messages=[{"role": "user", "content": item.natural}],
        ).content[0].text
        sim = semantic_similarity(
            baseline, fid["response"], client=o, model=openai_embed_model
        )
        r.update({
            "verdict": fid["verdict"],
            "rationale": fid["rationale"],
            "response": fid["response"],
            "baseline_response": baseline,
            "similarity": sim,
        })
        results.append(r)
        print(f"  [{item.id}] ratio {r['ratio']:.2f}x · verdict {fid['verdict']} · sim {sim:.3f}")

    write_reports(results, out_dir=out_dir)
    return results


def main(argv=None) -> int:
    import argparse
    p = argparse.ArgumentParser(prog="sigil-eval")
    p.add_argument("--corpus", default="test-corpus")
    p.add_argument("--out", default="results")
    p.add_argument("--model", default="claude-sonnet-4-6")
    p.add_argument("--embed-model", default="text-embedding-3-large")
    args = p.parse_args(argv)
    run_eval(args.corpus, args.out, args.model, args.embed_model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Smoke-run CLI help (no API key needed)**

Run:
```bash
python scripts/eval.py --help
```
Expected: prints usage.

- [ ] **Step 3: Commit**

```bash
git add scripts/eval.py
git commit -m "feat(eval): run_eval() + CLI wiring ratio/fidelity/semantic end-to-end"
```

---

## Phase 8 — Full Run & Iteration

### Task 29: First full eval run

**Files:**
- Create: `results/results.json`, `results/results.md`, `results/regressions.md` (generated)

- [ ] **Step 1: Run eval on full corpus**

Run (requires `ANTHROPIC_API_KEY` + `OPENAI_API_KEY`):
```bash
source .venv/bin/activate
mkdir -p results
python scripts/eval.py --corpus test-corpus --out results
```
Expected: prints per-item results to stdout; writes `results/*.md` files. Total runtime: 5–15 minutes (30–50 items × ~3 API calls each).

- [ ] **Step 2: Inspect `results/results.md`**

Open `results/results.md`. Note:
- Mean compression ratio
- Fidelity pass rate (correct / partial / incorrect)
- Mean similarity
- Worst-case category

- [ ] **Step 3: Commit results**

```bash
git add results/
git commit -m "eval: first full run results on v1 corpus"
```

---

### Task 30: Analyze regressions and iterate lexicon

**Files:**
- Modify: `data/sigil-lexicon-v1.yml` (expand based on failures)
- Modify: `decoder-prompt.txt` (refine if needed)

- [ ] **Step 1: Read `results/regressions.md`**

Identify patterns:
- Missing lexicon entries causing awkward output
- Over-aggressive substitution breaking meaning
- Decoder primer examples insufficient
- Specific hard-case failures

- [ ] **Step 2: Expand lexicon in small increments**

For each identified gap, add entries to `data/sigil-lexicon-v1.yml` following §3.5 selection criteria from the spec. After each change:

```bash
pytest -q
```
Expected: all unit tests pass.

- [ ] **Step 3: Update decoder primer if needed**

If failures suggest primer under-explains, adjust `decoder-prompt.txt`. Keep ≤ 400 tokens (the existing unit test enforces this).

- [ ] **Step 4: Re-run eval**

```bash
python scripts/eval.py --corpus test-corpus --out results
```

- [ ] **Step 5: Diff regressions**

Compare `results/regressions.md` vs last git commit version. Check that previously-failing items now pass, and no new items regressed.

- [ ] **Step 6: Commit**

```bash
git add data/ decoder-prompt.txt results/
git commit -m "tune: expand lexicon and refine primer based on regression analysis"
```

Repeat this task if not yet meeting success contract (≥ 2× mean ratio, ≥ 95% task-correct, ≥ 0.90 mean similarity).

---

### Task 31: Portability check — run eval on GPT

**Files:**
- Modify: `scripts/eval.py` (add `--provider` flag for openai vs anthropic-LLM)
- Create: `results-gpt/` with results from second model

- [ ] **Step 1: Add `--provider openai|anthropic` to eval CLI**

In `scripts/eval.py`, wrap `a.messages.create(...)` calls in a small adapter function that routes to OpenAI chat-completions when `provider == "openai"`. Keep the judge prompt identical across providers.

Minimal adapter outline:

```python
def _chat(provider, client, model, system, user, max_tokens=512):
    if provider == "openai":
        msgs = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": user})
        r = client.chat.completions.create(model=model, max_tokens=max_tokens, messages=msgs)
        return r.choices[0].message.content
    # default: anthropic
    r = client.messages.create(
        model=model, max_tokens=max_tokens,
        system=system or "", messages=[{"role": "user", "content": user}],
    )
    return r.content[0].text
```

Route all chat calls in `judge_task_fidelity()` and `run_eval()` through `_chat()`.

- [ ] **Step 2: Run eval on GPT-4 class model**

```bash
python scripts/eval.py --corpus test-corpus --out results-gpt --provider openai --model gpt-4o
```

- [ ] **Step 3: Compare Claude vs GPT results**

Manually compare `results/results.md` vs `results-gpt/results.md`. Note any divergence >5% on any metric. Record in `results-gpt/README.md`.

- [ ] **Step 4: Commit**

```bash
git add scripts/eval.py results-gpt/
git commit -m "eval: portability check — GPT-4o results for comparison with Claude"
```

---

### Task 32: Final results.md writeup + spec alignment

**Files:**
- Modify: `results/results.md` (add narrative summary)
- Create: `docs/superpowers/specs/2026-04-20-sigil-language-design-v1-results.md`

- [ ] **Step 1: Append narrative summary to `results/results.md`**

Open `results/results.md` and prepend a "Summary" section that states:
- Did v1 meet the success contract? (Per §1.3 of the spec: ≥ 2× ratio, ≥ 95% task-correct, ≥ 0.90 similarity)
- Per-category performance
- Known limitations and next steps

- [ ] **Step 2: Create `docs/superpowers/specs/2026-04-20-sigil-language-design-v1-results.md`**

Write a 500-1000 word research-report-style document:
- What was built
- What the data shows
- Limitations and surprises
- Candidate v2 work (prioritize Legal profile per user context)

- [ ] **Step 3: Commit**

```bash
git add results/ docs/
git commit -m "docs: SIGIL v1 final results writeup and research-report summary"
```

---

## Self-Review

**Spec coverage:**

| Spec section | Covered by tasks |
|---|---|
| §1 Scope & success contract | Task 28 (implementation), Task 29–32 (measurement) |
| §2 Target format grammar | Tasks 10, 12 (sigils, operators applied via stitcher) |
| §3 Lexicon strategy | Tasks 3 (loader), 30 (iteration & expansion) |
| §4 Preservation rules + profiles | Tasks 4 (Profile), 6–8 (preserve patterns in Segmenter), 15–16 (detector + warning) |
| §5 Compressor architecture | Tasks 5 (CLI), 6–13 (5-stage pipeline), 14 (stats), 17 (trace) |
| §6 Decoder codec | Task 18 |
| §7 Evaluation methodology | Tasks 20–28 (corpus + harness), 29–32 (run + report) |
| §8 Deliverables | All files produced by respective tasks |
| §9 Roadmap | Results report (Task 32) explicitly calls out v2 Legal priority |

No spec section is uncovered.

**Placeholder scan:** No TBDs or "implement later" in any task. All code blocks contain full implementations or concrete test assertions. Corpus tasks (21, 22, 23) describe structure + example + minimum count — engineer fills in actual items by following the example. This is deliberate content-authoring work, not a placeholder.

**Type consistency:**
- `Lexicon` class used in Tasks 3, 10, 13, 24, 28 — signature stable (`from_file(path)`, `lookup(word)`, attributes `version`, `_lookup`, `idioms`, `preserve_patterns`)
- `Profile` class used in Tasks 4, 11, 13, 14, 16, 24, 28 — signature stable
- `Segment` dataclass used in Tasks 6, 7, 8, 12, 13 — fields `kind`, `text`
- `compress(text, lexicon, profile)` signature stable in Tasks 5, 13, 14, 17, 24, 28
- `count_tokens(text)` stable in Tasks 2, 14, 18, 24
- `CorpusItem` dataclass stable across Tasks 20–31

All consistent.

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-04-20-sigil-implementation.md`. Two execution options:

1. **Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration
2. **Inline Execution** — Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?
