# scripts/tokens.py
"""Token counting utilities.

- count_tokens(text): cl100k_base proxy via tiktoken (fast, offline, used for unit tests)
- count_tokens_claude(text, model): exact count via Anthropic API (requires ANTHROPIC_API_KEY)
"""

import tiktoken

_enc = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """cl100k_base token count (proxy for GPT-family; fast, offline)."""
    if not text:
        return 0
    return len(_enc.encode(text))


def count_tokens_claude(text: str, model: str = "claude-sonnet-4-6") -> int:
    """Exact Claude token count via Anthropic API. Requires ANTHROPIC_API_KEY env."""
    if not text:
        return 0
    from anthropic import Anthropic
    client = Anthropic()
    r = client.messages.count_tokens(
        model=model,
        messages=[{"role": "user", "content": text}],
    )
    return r.input_tokens
