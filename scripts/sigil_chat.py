"""sigil_chat — practical helper cho daily use.

Nhận input (tiếng Việt tự nhiên) → tự động compress qua v2 → gửi Claude với primer cached → trả response.

Hiển thị token stats để bạn thấy rõ compression đang work thế nào.

Usage:
    # One-shot từ stdin
    echo "Giải thích FDI là gì" | python scripts/sigil_chat.py

    # One-shot từ file
    python scripts/sigil_chat.py --in prompt.txt

    # Multi-turn interactive (REPL)
    python scripts/sigil_chat.py --repl

    # Legal mode (enable L-DSL)
    python scripts/sigil_chat.py --ldsl --in legal_question.txt

    # Debug mode — thấy compressed text trước khi gửi
    python scripts/sigil_chat.py --show-compressed --in input.txt

Requires OPENROUTER_API_KEY (hoặc ANTHROPIC_API_KEY nếu đổi client).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compressor import Profile
from compressor_v2 import LexiconV2, compress_v2
from scripts.tokens import count_tokens


# ANSI colors cho dễ đọc
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
GREEN = "\x1b[32m"
YELLOW = "\x1b[33m"
CYAN = "\x1b[36m"
RESET = "\x1b[0m"


def load_assets(lexicon_path: str = "data/sigil-lexicon-v2.yml"):
    """Load lexicon + profile + primer once per session."""
    lex = LexiconV2.from_file(lexicon_path)
    prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")
    primer = Path("decoder-prompt-v2.txt").read_text(encoding="utf-8")
    return lex, prof, primer


def call_claude(
    client,
    model: str,
    primer: str,
    user_text: str,
    max_tokens: int = 1024,
    use_caching: bool = True,
):
    """Call Claude via OpenRouter with prompt caching on primer.

    OpenRouter supports Anthropic's cache_control headers transparently
    when forwarding to Claude. Caching reduces primer cost to ~10% on
    subsequent calls within the 5-minute TTL window.
    """
    messages = [{"role": "user", "content": user_text}]

    if use_caching:
        # Pass primer as system prompt with cache_control
        system_blocks = [
            {"type": "text", "text": primer, "cache_control": {"type": "ephemeral"}}
        ]
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            extra_body={"system": system_blocks},
        )
    else:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": primer}] + messages,
            max_tokens=max_tokens,
        )
    return resp.choices[0].message.content, resp.usage


def chat_once(args, client, model, lex, prof, primer, natural: str) -> int:
    """Compress natural input, call Claude, print response + stats."""
    if not natural.strip():
        print("(empty input)", file=sys.stderr)
        return 1

    # Compress
    compressed = compress_v2(natural, lex, prof, use_ldsl=args.ldsl)

    # Stats
    nat_cl = count_tokens(natural)
    cmp_cl = count_tokens(compressed)
    primer_cl = count_tokens(primer)
    ratio = nat_cl / cmp_cl if cmp_cl else 0

    # Print input + compressed preview
    if args.show_compressed:
        print(f"{DIM}--- NATURAL INPUT ({nat_cl} cl100k tok) ---{RESET}")
        print(natural)
        print()
        print(f"{DIM}--- COMPRESSED ({cmp_cl} cl100k tok · ratio {ratio:.2f}×) ---{RESET}")
        print(f"{CYAN}{compressed}{RESET}")
        print()

    # Call Claude
    print(f"{DIM}{BOLD}Calling Claude (primer {primer_cl} cl100k · compressed {cmp_cl} cl100k)...{RESET}", file=sys.stderr)
    try:
        response, usage = call_claude(client, model, primer, compressed,
                                       max_tokens=args.max_tokens,
                                       use_caching=not args.no_cache)
    except Exception as e:
        print(f"{YELLOW}[error] {e}{RESET}", file=sys.stderr)
        return 1

    # Print response
    print(f"{BOLD}{GREEN}=== Claude response ==={RESET}")
    print(response)
    print()

    # Print stats
    in_tok = getattr(usage, "prompt_tokens", 0)
    out_tok = getattr(usage, "completion_tokens", 0)
    cached = getattr(usage, "prompt_tokens_details", None)
    cache_hit = None
    if cached:
        cache_hit = getattr(cached, "cached_tokens", 0)

    print(f"{DIM}--- stats ---", file=sys.stderr)
    print(f"compression: {nat_cl} → {cmp_cl} cl100k tok (ratio {ratio:.2f}×)", file=sys.stderr)
    print(f"Claude usage: in={in_tok} out={out_tok}"
          + (f" cached={cache_hit}" if cache_hit else ""), file=sys.stderr)
    # What would have cost without compression:
    hypothetical = nat_cl + primer_cl  # assume no cache (worst case)
    baseline_no_v2 = nat_cl  # natural only, no primer
    print(f"natural would have been: ~{baseline_no_v2} cl100k tok (no primer needed)", file=sys.stderr)
    print(f"v2 cost first call: primer + compressed ≈ {primer_cl + cmp_cl} tok", file=sys.stderr)
    print(f"v2 cost subsequent calls (cached primer ~10%): ~{int(0.1 * primer_cl) + cmp_cl} tok", file=sys.stderr)
    print(RESET, file=sys.stderr, end="")

    return 0


def repl(args, client, model, lex, prof, primer):
    """Interactive multi-turn REPL — ideal for showing caching benefit."""
    print(f"{BOLD}sigil-chat REPL{RESET} · gõ prompt tiếng Việt, Enter để gửi. Ctrl-D/Ctrl-C để thoát.")
    print(f"{DIM}Model: {model} · L-DSL: {'ON' if args.ldsl else 'OFF'} · Caching: {'OFF' if args.no_cache else 'ON'}{RESET}\n")
    turn = 0
    while True:
        try:
            print(f"{BOLD}You ({turn+1}):{RESET} ", end="", flush=True)
            line = sys.stdin.readline()
            if not line:
                break  # EOF
            natural = line.strip()
            if not natural:
                continue
            if natural.lower() in (":q", "quit", "exit"):
                break
            print()
            chat_once(args, client, model, lex, prof, primer, natural)
            print()
            turn += 1
        except KeyboardInterrupt:
            print("\n(interrupted)")
            break


def main() -> int:
    parser = argparse.ArgumentParser(prog="sigil-chat")
    parser.add_argument("--in", dest="inp", help="Input file (default: stdin nếu không --repl)")
    parser.add_argument("--repl", action="store_true", help="Interactive multi-turn mode")
    parser.add_argument("--ldsl", action="store_true", help="Enable L-DSL legal transform")
    parser.add_argument("--show-compressed", action="store_true", help="Print compressed form before calling Claude")
    parser.add_argument("--no-cache", action="store_true", help="Disable prompt caching (for testing)")
    parser.add_argument("--model", default="anthropic/claude-sonnet-4.5")
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--lexicon", default="data/sigil-lexicon-v2.yml",
                        help="Lexicon file (default data/sigil-lexicon-v2.yml; use v2-tech for tech content)")
    args = parser.parse_args()

    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        print(f"{YELLOW}ERROR: OPENROUTER_API_KEY not set. Set it with:\n"
              f"    export OPENROUTER_API_KEY=sk-or-v1-...{RESET}", file=sys.stderr)
        return 1

    from openai import OpenAI
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)

    lex, prof, primer = load_assets(args.lexicon)
    print(f"{DIM}Lexicon: {args.lexicon}{RESET}", file=sys.stderr)

    if args.repl:
        repl(args, client, args.model, lex, prof, primer)
        return 0

    natural = (
        Path(args.inp).read_text(encoding="utf-8")
        if args.inp else sys.stdin.read()
    )
    return chat_once(args, client, args.model, lex, prof, primer, natural)


if __name__ == "__main__":
    raise SystemExit(main())
