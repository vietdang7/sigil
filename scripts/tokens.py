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


def count_tokens_claude_openrouter(text: str, model: str = "anthropic/claude-sonnet-4.5") -> int:
    """Exact Claude token count via OpenRouter (OpenAI-compatible).

    Requires OPENROUTER_API_KEY env. Makes a real API call with max_tokens=1
    and reads response.usage.prompt_tokens to learn input tokenization.
    """
    if not text:
        return 0
    import os
    from openai import OpenAI
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": text}],
        max_tokens=1,
    )
    return r.usage.prompt_tokens
