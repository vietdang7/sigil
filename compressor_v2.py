"""SIGIL v2 compressor — tokenizer-native Vietnamese compression.

Pipeline:
    1. Segment     (reuse v1: preserve code/URLs/paths/identifiers/numbers/quoted)
    2. Normalize   (reuse v1: NFC + whitespace canonicalization)
    3. BPE Alias   (NEW v2: VN phrases → English acronyms ≤2 tokens)
    4. Dediacritic (NEW v2: strip diacritics on function words; keep anchors)
    5. Reduce      (reuse v1: drop articles + redundant conjunctions)
    6. Sigils      (reuse v1: !/?/~ sentence markers)
    7. Stitch      (reuse v1: reassemble preserved segments)

Key difference from v1: `sigil-lexicon-v2.yml` replaces Hán chars with English acronyms
that tokenize to 1 token in both cl100k and Claude tokenizers.

Usage:
    python compressor_v2.py compress --in input.txt --stats
    python compressor_v2.py compress --in input.txt --ldsl  # enable L-DSL legal transforms
"""

from __future__ import annotations

import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import regex as re2
import yaml

# Reuse segment/normalize/reduce/sigils/stitch from v1
from compressor import (
    Segment,
    Profile,
    segment,
    normalize,
    reduce_grammar,
    apply_sentence_sigils,
    stitch,
)


# ============================================================================
# LexiconV2
# ============================================================================

@dataclass
class LexiconV2:
    """v2 lexicon — phrase-based substitution with dediacritic metadata."""

    version: str
    # (vi_phrase_lower, sigil) sorted by phrase length DESC for longest-match
    phrase_map: list
    # lowercase single-word → sigil (for word-level fallback)
    word_map: dict
    # set of lowercase function words eligible for diacritic-stripping
    dediacritic_function_words: set
    # set of anchor phrases (lowercase) that must keep diacritics
    dediacritic_anchors: set
    # preserve regex patterns as strings
    preserve_patterns: list

    @classmethod
    def from_file(cls, path: str) -> "LexiconV2":
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        version = data.get("meta", {}).get("version", "unknown")

        phrase_map: list = []   # (phrase_lowercase, sigil), multi-word only
        word_map: dict = {}     # word_lowercase → sigil, single-word

        for group_key in ("acronyms", "phrases", "words"):
            for entry in data.get(group_key) or []:
                sigil = entry["sigil"]
                # Both vi and en lists get mapped to the same sigil
                for lang_key in ("vi", "en"):
                    for phrase in entry.get(lang_key) or []:
                        p_lower = phrase.lower()
                        if " " in phrase:
                            phrase_map.append((p_lower, sigil))
                        else:
                            word_map[p_lower] = sigil

        # Longest phrase first (prevents partial capture)
        phrase_map.sort(key=lambda pair: -len(pair[0]))

        dedia_funcs = {
            w.lower() for w in (data.get("dediacritic_function_words") or [])
        }
        dedia_anchors = {
            a.lower() for a in (data.get("dediacritic_anchors") or [])
        }

        preserve = [
            (p["name"], p["pattern"])
            for p in (data.get("preserve_patterns") or [])
        ]

        return cls(
            version=version,
            phrase_map=phrase_map,
            word_map=word_map,
            dediacritic_function_words=dedia_funcs,
            dediacritic_anchors=dedia_anchors,
            preserve_patterns=preserve,
        )


# ============================================================================
# Stage 3: BPE Aliasing (M2)
# ============================================================================

def apply_bpe_aliasing(text: str, lex: LexiconV2) -> str:
    """Replace VN phrases/words with English acronyms from v2 lexicon.

    Longest phrase first (multi-word), then single-word fallback.
    Case-sensitive in the matched string but case-insensitive match key.
    """
    if not text:
        return ""

    out = text

    # 1) Multi-word phrases (longest first)
    for phrase_lower, sigil in lex.phrase_map:
        # Case-insensitive whole-phrase match at word boundaries
        pat = re2.compile(r"(?i)\b" + re2.escape(phrase_lower) + r"\b")
        out = pat.sub(sigil, out)

    # 2) Single words (whole-word match)
    if lex.word_map:
        # Build one big regex for all single-word keys
        word_re = re2.compile(
            r"(?i)\b(" + "|".join(re2.escape(k) for k in lex.word_map.keys()) + r")\b"
        )
        def _sub_word(m):
            w = m.group(0).lower()
            return lex.word_map.get(w, m.group(0))
        out = word_re.sub(_sub_word, out)

    return out


# ============================================================================
# Stage 4: Asymmetric De-diacriticization (M3)
# ============================================================================

def _strip_diacritics(text: str) -> str:
    """NFD decomposition + filter combining marks; replace đ/Đ."""
    nfd = unicodedata.normalize("NFD", text)
    stripped = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return stripped.replace("đ", "d").replace("Đ", "D")


def asymmetric_dediacritic(text: str, lex: LexiconV2) -> str:
    """Strip diacritics from whitelisted VN function words, keep anchors.

    Approach:
      1. Pre-mark anchor multi-word phrases with placeholder tokens (prevents stripping).
      2. Walk word boundaries; if lowercase form ∈ function_words set, strip.
      3. Restore placeholders.
    """
    if not text:
        return ""

    # Step 1: protect anchor phrases
    placeholders: dict = {}
    out = text
    # Sort anchors longest first
    anchors = sorted(lex.dediacritic_anchors, key=len, reverse=True)
    for i, anchor in enumerate(anchors):
        idx = 0
        while True:
            # Case-insensitive search but keep original case in placeholder
            lower = out.lower()
            found = lower.find(anchor, idx)
            if found < 0:
                break
            actual = out[found:found + len(anchor)]
            token = f"\x00A{i}_{found}\x00"
            placeholders[token] = actual
            out = out[:found] + token + out[found + len(anchor):]
            idx = found + len(token)

    # Step 2: per-word decision
    def _process_word(m):
        word = m.group(0)
        if word.startswith("\x00"):
            return word  # placeholder
        lower = word.lower()
        if lower in lex.dediacritic_function_words:
            return _strip_diacritics(word)
        # Conservative default: don't strip unknown words
        return word

    # Word regex: Unicode word characters (letters + marks)
    out = re2.sub(r"\S+", _process_word, out)

    # Step 3: restore anchors
    for token, actual in placeholders.items():
        out = out.replace(token, actual)

    return out


# ============================================================================
# L-DSL (Method 1) — opt-in, for legal text
# ============================================================================

# Canonical law abbreviation map for L-DSL references
_LAW_ABBREV = {
    "luật doanh nghiệp": "LDN",
    "luật đầu tư": "LDT",
    "luật chứng khoán": "LCK",
    "luật lao động": "LLD",
    "luật thương mại": "LTM",
    "luật thuế": "LTC",
    "luật đất đai": "LDD",
    "luật sở hữu trí tuệ": "LSH",
    "nghị định": "ND",
    "thông tư": "TT",
    "quyết định": "QD",
}


def apply_ldsl(text: str) -> str:
    """Transform legal prose into compact pseudo-code references.

    Only safe transformations — preserves article/clause numbers exactly.
    Uses canonical law abbreviations from _LAW_ABBREV.

    Patterns handled:
      - "theo quy định tại Khoản X Điều Y Luật Z" → per(Z_abbrev.ArtY.X)
      - "tại Điều X Luật Y" → per(Y_abbrev.ArtX)
      - "quy định tại Khoản X Điều Y" → per(ArtY.X)   (when law not in same phrase)
    """
    def _law_abbrev_sub(m):
        clause_num = m.group(1)
        article_num = m.group(2)
        law_name_full = m.group(3).lower().strip()
        abbrev = _LAW_ABBREV.get(law_name_full, law_name_full.replace(" ", "_"))
        return f"per({abbrev}.Art{article_num}.{clause_num})"

    # Build a regex that captures "Luật X" where X is one of our known laws
    law_pattern = "|".join(re2.escape(k) for k in _LAW_ABBREV.keys())
    # Match "theo quy định tại Khoản N Điều M <LAW>"
    out = re2.sub(
        r"(?i)theo\s+quy\s+định\s+tại\s+Khoản\s+(\d+)\s+Điều\s+(\d+)\s+(" + law_pattern + r")",
        _law_abbrev_sub,
        text,
    )
    out = re2.sub(
        r"(?i)căn\s+cứ\s+quy\s+định\s+tại\s+Khoản\s+(\d+)\s+Điều\s+(\d+)\s+(" + law_pattern + r")",
        _law_abbrev_sub,
        out,
    )
    # "tại Điều X Luật Z" (no clause)
    def _law_art_only(m):
        art = m.group(1)
        law = m.group(2).lower().strip()
        abbrev = _LAW_ABBREV.get(law, law.replace(" ", "_"))
        return f"per({abbrev}.Art{art})"
    out = re2.sub(
        r"(?i)tại\s+Điều\s+(\d+)\s+(" + law_pattern + r")",
        _law_art_only,
        out,
    )

    return out


# ============================================================================
# Full v2 compress orchestrator
# ============================================================================

_BOUNDARY_WS_RE = re2.compile(r"^(\s*)(.*?)(\s*)$", re2.DOTALL)


def compress_v2(
    text: str,
    lex: LexiconV2,
    profile: Profile,
    use_ldsl: bool = False,
) -> str:
    """v2 compression orchestrator."""
    if not text:
        return ""

    # Pre-pipeline: L-DSL runs BEFORE segmenter since it operates on legal-prose idioms
    source = apply_ldsl(text) if use_ldsl else text

    segs = segment(source)
    out_segs: list = []
    for seg in segs:
        if seg.kind == "prose":
            # Preserve boundary whitespace around this prose segment
            m = _BOUNDARY_WS_RE.match(seg.text)
            lead, mid, trail = (m.group(1), m.group(2), m.group(3)) if m else ("", seg.text, "")

            s = normalize(mid)
            s = apply_bpe_aliasing(s, lex)
            s = asymmetric_dediacritic(s, lex)
            s = reduce_grammar(s, profile)
            s = apply_sentence_sigils(s)

            out_segs.append(Segment("prose", lead + s + trail))
        else:
            out_segs.append(seg)

    return stitch(out_segs)


# ============================================================================
# CLI
# ============================================================================

def main(argv: Optional[list] = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="sigil-v2")
    sub = parser.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compress", help="Compress input with SIGIL v2")
    c.add_argument("--in", dest="inp", help="Input file (default: stdin)")
    c.add_argument("--out", dest="out", help="Output file (default: stdout)")
    c.add_argument("--profile", default="general")
    c.add_argument("--lexicon", default="data/sigil-lexicon-v2.yml")
    c.add_argument("--profile-file", default="data/sigil-profiles-v1.yml",
                   help="Reuse v1 profile file (stage toggles still apply)")
    c.add_argument("--ldsl", action="store_true", help="Enable L-DSL legal reference transform")
    c.add_argument("--stats", action="store_true")

    args = parser.parse_args(argv)

    if args.cmd == "compress":
        text = (
            Path(args.inp).read_text(encoding="utf-8")
            if args.inp else sys.stdin.read()
        )
        lex = LexiconV2.from_file(args.lexicon)
        prof = Profile.from_file(args.profile_file, name=args.profile)
        result = compress_v2(text, lex, prof, use_ldsl=args.ldsl)

        if args.out:
            Path(args.out).write_text(result, encoding="utf-8")
        else:
            sys.stdout.write(result)

        if args.stats:
            from scripts.tokens import count_tokens
            t_in, t_out = count_tokens(text), count_tokens(result)
            ratio = (t_in / t_out) if t_out > 0 else float("inf")
            print(
                f"[sigil-v2] tokens: {t_in} → {t_out} · ratio: {ratio:.2f}x",
                file=sys.stderr,
            )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
