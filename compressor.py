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
