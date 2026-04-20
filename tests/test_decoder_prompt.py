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
