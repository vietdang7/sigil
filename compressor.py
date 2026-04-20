# compressor.py
"""SIGIL compressor — single-file deterministic prose-to-SIGIL compressor.

See docs/superpowers/specs/2026-04-20-sigil-language-design.md for the
design. Organized as a series of functions (stages 1-5) plus helper
classes (Lexicon, Profile).
"""

from __future__ import annotations

import yaml
import regex as re2  # `regex` package — richer than stdlib `re`
from dataclasses import dataclass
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
            data = yaml.safe_load(f) or {}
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


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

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
            data = yaml.safe_load(f) or {}
        profiles = data.get("profiles") or {}
        if name not in profiles:
            raise KeyError(f"profile '{name}' not found in {path}")
        cfg = profiles[name]
        return cls(
            name=name,
            description=cfg.get("description", ""),
            **{k: v for k, v in cfg.items() if k != "description"},
        )


# ---------------------------------------------------------------------------
# Segmenter (Stage 1)
# ---------------------------------------------------------------------------


@dataclass
class Segment:
    kind: str   # "prose" | "code_fence" | "inline_code" | "url" | "path" | "email" | "identifier" | "number" | "quoted" | "explicit_preserve"
    text: str


# Order matters: fenced code blocks first (greedy), then inline.
_FENCE_RE = re2.compile(
    r"(```[\s\S]*?```|~~~[\s\S]*?~~~)",
    flags=re2.MULTILINE,
)

_URL_RE = re2.compile(r"https?://\S+")
_PATH_UNIX_RE = re2.compile(r"(?<!\w)/[\w./-]+")
_EMAIL_RE = re2.compile(r"\b[\w.+-]+@[\w.-]+\.\w+\b")
_CAMEL_RE = re2.compile(r"\b[a-z]+[A-Z][a-zA-Z0-9]+\b")
_SNAKE_RE = re2.compile(r"\b[a-z]+_[a-z_0-9]+\b")
_NUMBER_RE = re2.compile(r"\b\d+(?:\.\d+)?\b")
_INLINE_CODE_RE = re2.compile(r"`[^`\n]+`")
_QUOTED_RE = re2.compile(r'"[^"\n]+"|\'[^\'\n]+\'')
_EXPLICIT_RE = re2.compile(r'⟨[^⟩]+⟩')
_BOUNDARY_WS_RE = re2.compile(r"^(\s*)(.*?)(\s*)$", re2.DOTALL)

# Order matters: inline code first (most specific), then explicit/quoted preserves,
# then URLs/emails/paths, then identifiers, then numbers.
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


# ---------------------------------------------------------------------------
# Normalizer (Stage 2)
# ---------------------------------------------------------------------------

import unicodedata as _ud


def normalize(text: str) -> str:
    """Stage 2: Unicode NFC + whitespace canonicalization.

    - Applies NFC (important for Vietnamese diacritics).
    - Collapses runs of horizontal whitespace into a single space.
    - Collapses 2+ newlines into exactly one (paragraph break preserved).
    - Intra-paragraph single newlines become spaces.
    - Trims leading/trailing whitespace.
    """
    if not text:
        return ""
    s = _ud.normalize("NFC", text)
    s = re2.sub(r"[ \t]+", " ", s)
    s = re2.sub(r"\n{2,}", "\x00", s)   # paragraph marker
    s = re2.sub(r" *\n *", " ", s)      # intra-paragraph newline -> space
    s = s.replace("\x00", "\n")         # restore paragraph breaks
    s = re2.sub(r" *\n *", "\n", s)     # trim spaces around paragraph breaks
    return s.strip()


# ---------------------------------------------------------------------------
# Substitutor (Stage 3)
# ---------------------------------------------------------------------------


def substitute(prose: str, lexicon: "Lexicon") -> str:
    """Stage 3: apply lexicon substitution on a prose-only string.

    1) Idioms first (longest phrase first).
    2) Then word-by-word single-token substitution, case-insensitive.

    Preserves original whitespace where possible.
    """
    if not prose:
        return ""

    s = prose

    # 1) Phrases first (longest first): explicit idioms + multi-word lookup
    #    entries (e.g. Vietnamese "phân tích" stored under verbs/nouns/modals).
    multi_word_lookup = sorted(
        ((phrase, sigil) for phrase, sigil in lexicon._lookup.items() if " " in phrase),
        key=lambda pair: -len(pair[0]),
    )
    for phrase, sigil in lexicon.idioms + multi_word_lookup:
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


# ---------------------------------------------------------------------------
# Grammatical Reducer (Stage 4)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Stitcher + sentence sigils (Stage 5)
# ---------------------------------------------------------------------------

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
    1) ⚠ if starts with 'warning:' or 'caution:'
    2) ? if ends with ? or starts with interrogative word
    3) ~ if starts with a hedge ('might', 'may', 'could', 'possibly'...)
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


# ---------------------------------------------------------------------------
# Compress entry point (pass-through stub — stages wired in Task 13)
# ---------------------------------------------------------------------------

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
            m = _BOUNDARY_WS_RE.match(seg.text)
            lead, mid, trail = (m.group(1), m.group(2), m.group(3)) if m else ("", seg.text, "")
            s = normalize(mid)
            s = substitute(s, lexicon)
            s = reduce_grammar(s, profile)
            s = apply_sentence_sigils(s)
            out_segs.append(Segment("prose", lead + s + trail))
        else:
            out_segs.append(seg)

    return stitch(out_segs)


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
        m = _BOUNDARY_WS_RE.match(s0)
        lead, mid, trail = (m.group(1), m.group(2), m.group(3)) if m else ("", s0, "")
        s1 = normalize(mid); log(f"normalize: {len(mid)}→{len(s1)} chars")
        s2 = substitute(s1, lexicon); log(f"substitute: {len(s1)}→{len(s2)} chars")
        s3 = reduce_grammar(s2, profile); log(f"reduce: {len(s2)}→{len(s3)} chars")
        s4 = apply_sentence_sigils(s3); log(f"sigils: '{s3[:20]}...' → '{s4[:20]}...'")
        out.append(Segment("prose", lead + s4 + trail))
    result = stitch(out); log(f"stitch: {len(out)} segments → {len(result)} chars")
    return result


# ---------------------------------------------------------------------------
# Legal content detector
# ---------------------------------------------------------------------------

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


# CLI
# ---------------------------------------------------------------------------

import argparse
import sys as _sys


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
        from pathlib import Path as _Path
        text = (
            _Path(args.inp).read_text(encoding="utf-8")
            if args.inp else _sys.stdin.read()
        )
        lex = Lexicon.from_file(args.lexicon)
        prof = Profile.from_file(args.profile_file, name=args.profile)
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
        if args.trace:
            result = compress_traced(
                text, lex, prof,
                log=lambda msg: print(f"[sigil:trace] {msg}", file=_sys.stderr),
            )
        else:
            result = compress(text, lex, prof)

        if args.out:
            _Path(args.out).write_text(result, encoding="utf-8")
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
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
