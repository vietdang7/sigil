# scripts/investigate_ratio.py
"""One-off: compute SIGIL compression ratio with both cl100k and Claude tokenizers.

Usage:
    export ANTHROPIC_API_KEY=...
    python scripts/investigate_ratio.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compressor import Lexicon, Profile, compress
from scripts.tokens import count_tokens, count_tokens_claude, count_tokens_claude_openrouter


SAMPLES = [
    "please analyze the function and fix the error on line 42 in main.py",
    "phân tích hàm và sửa lỗi",
    "please explain why the parseInput function crashes on empty strings",
    "fix the error in the user authentication function and add a test",
    "can you check the logs at /var/log/app.log and tell me what went wrong",
    "giải thích tại sao hàm getUserData trả về null khi input rỗng",
    'Lời xin lỗi muộn màng của Anthropic có thể đã cứu vãn được tài khoản của Belo lúc này, nhưng sự cố trên đã nhắc nhở mọi doanh nghiệp rằng: Quyền "khai tử" hệ thống của họ đôi khi chỉ nằm gọn trong một thuật toán nhận diện nhầm của một đối tác bên thứ ba.',
]


def _get_claude_token_fn():
    """Return the best available Claude token counting function and a label."""
    if os.environ.get("OPENROUTER_API_KEY"):
        # Try claude-sonnet-4.5 first, fall back to claude-3.5-sonnet
        or_key = os.environ["OPENROUTER_API_KEY"]

        def fn(text):
            try:
                return count_tokens_claude_openrouter(text, model="anthropic/claude-sonnet-4.5")
            except Exception as e:
                if "404" in str(e) or "not found" in str(e).lower():
                    return count_tokens_claude_openrouter(text, model="anthropic/claude-3.5-sonnet")
                raise

        return fn, "openrouter"
    elif os.environ.get("ANTHROPIC_API_KEY"):
        return count_tokens_claude, "anthropic"
    else:
        return None, None


def main() -> int:
    lex = Lexicon.from_file("data/sigil-lexicon-v1.yml")
    prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")

    claude_fn, claude_source = _get_claude_token_fn()
    use_claude = claude_fn is not None

    if use_claude:
        print(f"Claude tokenizer source: {claude_source}")
    else:
        print("No Claude API key set — Claude columns will be zeros")
    print()

    print(f"{'#':<3} {'cl100k in':>10} {'cl100k out':>11} {'cl100k ratio':>13} "
          f"{'claude in':>10} {'claude out':>11} {'claude ratio':>13}")
    print("-" * 80)

    totals = {"cl_in": 0, "cl_out": 0, "c_in": 0, "c_out": 0}
    for i, src in enumerate(SAMPLES, 1):
        out = compress(src, lex, prof)
        cl_in, cl_out = count_tokens(src), count_tokens(out)
        cl_ratio = cl_in / cl_out if cl_out else 0.0
        if use_claude:
            try:
                c_in = claude_fn(src)
                c_out = claude_fn(out)
                c_ratio = c_in / c_out if c_out else 0.0
            except Exception as e:
                c_in = c_out = 0; c_ratio = 0.0
                print(f"[warn] claude tokens failed: {e}", file=sys.stderr)
        else:
            c_in = c_out = 0; c_ratio = 0.0

        print(f"{i:<3} {cl_in:>10} {cl_out:>11} {cl_ratio:>13.2f} "
              f"{c_in:>10} {c_out:>11} {c_ratio:>13.2f}")
        totals["cl_in"] += cl_in; totals["cl_out"] += cl_out
        totals["c_in"] += c_in;  totals["c_out"] += c_out
        print(f"     NATURAL: {src}")
        print(f"     SIGIL:   {out}")
        print()

    print("-" * 80)
    cl_total_ratio = totals["cl_in"] / totals["cl_out"] if totals["cl_out"] else 0.0
    c_total_ratio = totals["c_in"] / totals["c_out"] if totals["c_out"] else 0.0
    print(f"TOTAL cl100k: {totals['cl_in']} → {totals['cl_out']} · {cl_total_ratio:.2f}x")
    if use_claude:
        print(f"TOTAL claude: {totals['c_in']} → {totals['c_out']} · {c_total_ratio:.2f}x")
    else:
        print("(set ANTHROPIC_API_KEY or OPENROUTER_API_KEY to also measure Claude tokenizer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
