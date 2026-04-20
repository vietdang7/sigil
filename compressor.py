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
