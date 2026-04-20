# compressor.py
"""SIGIL compressor — single-file deterministic prose-to-SIGIL compressor.

See docs/superpowers/specs/2026-04-20-sigil-language-design.md for the
design. Organized as a series of functions (stages 1-5) plus helper
classes (Lexicon, Profile).
"""

from __future__ import annotations

import yaml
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
# Compress entry point (pass-through stub — stages wired in Task 13)
# ---------------------------------------------------------------------------

def compress(text: str, lexicon: "Lexicon", profile: "Profile") -> str:
    """Top-level compress function — stages wired in later tasks."""
    # v0.0 stub: return input unchanged.
    return text


# ---------------------------------------------------------------------------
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
        result = compress(text, lex, prof)
        if args.out:
            _Path(args.out).write_text(result, encoding="utf-8")
        else:
            _sys.stdout.write(result)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
