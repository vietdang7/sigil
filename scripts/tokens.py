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
