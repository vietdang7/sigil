# scripts/fidelity_test.py
"""End-to-end SIGIL fidelity test via OpenRouter/Claude.

For each test prompt:
  1. Send NATURAL version to Claude → baseline response
  2. Send SIGIL-compressed version + decoder primer → sigil response
  3. Print both side-by-side for human comparison

This is how we learn whether Claude decodes SIGIL correctly with just
the ~350-token primer + its native Classical Chinese knowledge.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compressor import Lexicon, Profile, compress
from openai import OpenAI


# Using an expanded lexicon tuned for Vietnamese news/business prose.
EXPANDED_LEXICON = """
meta: {version: "1.0-vn-expanded", tokenizer_reference: "cl100k_base"}
verbs:
  - {sigil: 析, en: [analyze], vi: [phân tích, xem xét]}
  - {sigil: 釋, en: [explain], vi: [giải thích, mô tả]}
  - {sigil: 修, en: [fix], vi: [sửa]}
  - {sigil: 創, en: [create], vi: [tạo, xây dựng]}
  - {sigil: 救, en: [save, rescue], vi: [cứu, cứu vãn]}
  - {sigil: 憶, en: [remind], vi: [nhắc nhở, nhắc]}
  - {sigil: 識, en: [recognize], vi: [nhận diện, nhận ra]}
nouns:
  - {sigil: 函, en: [function], vi: [hàm]}
  - {sigil: 錯, en: [error, bug], vi: [lỗi]}
  - {sigil: 系, en: [system], vi: [hệ thống]}
  - {sigil: 戶, en: [account], vi: [tài khoản]}
  - {sigil: 權, en: [right, authority], vi: [quyền]}
  - {sigil: 企, en: [enterprise, business], vi: [doanh nghiệp]}
  - {sigil: 算, en: [algorithm], vi: [thuật toán]}
  - {sigil: 夥, en: [partner], vi: [đối tác]}
  - {sigil: 事, en: [incident, matter], vi: [sự cố, sự việc]}
  - {sigil: 歉, en: [apology], vi: [lời xin lỗi]}
modals:
  - {sigil: 必, en: [must], vi: [phải]}
  - {sigil: 應, en: [should], vi: [nên]}
  - {sigil: 能, en: [can], vi: [có thể]}
  - {sigil: 勿, en: ["do not"], vi: [không được]}
  - {sigil: 得, en: [obtain], vi: [được]}
idioms:
  - {sigil: "晚", en: [], vi: ["muộn màng", "muộn"]}
  - {sigil: "此刻", en: [now], vi: ["lúc này"]}
  - {sigil: "有時", en: [sometimes], vi: ["đôi khi"]}
  - {sigil: "第三方", en: ["third party"], vi: ["bên thứ ba"]}
preserve_patterns:
  - {name: camelCase,  pattern: '\\\\b[a-z]+[A-Z][a-zA-Z]+\\\\b'}
  - {name: number,     pattern: '\\\\b\\\\d+(\\\\.\\\\d+)?\\\\b'}
  - {name: url,        pattern: 'https?://\\\\S+'}
  - {name: email,      pattern: '\\\\b[\\\\w.+-]+@[\\\\w.-]+\\\\.\\\\w+\\\\b'}
  - {name: path_unix,  pattern: '(?<!\\\\w)/[\\\\w./-]+'}
"""


SAMPLES = [
    {
        "id": "vn-news",
        "task": 'Summarize this Vietnamese news excerpt in English in 2 sentences. What is the core warning being made?',
        "natural": 'Lời xin lỗi muộn màng của Anthropic có thể đã cứu vãn được tài khoản của Belo lúc này, nhưng sự cố trên đã nhắc nhở mọi doanh nghiệp rằng: Quyền "khai tử" hệ thống của họ đôi khi chỉ nằm gọn trong một thuật toán nhận diện nhầm của một đối tác bên thứ ba.',
    },
    {
        "id": "vn-short-instruction",
        "task": "Respond in Vietnamese.",
        "natural": "Phân tích hàm parseUser và giải thích tại sao nó có thể gây lỗi khi email bị thiếu.",
    },
]


def chat(client, model, system, user, max_tokens=400):
    msgs = [{"role": "system", "content": system}] if system else []
    msgs.append({"role": "user", "content": user})
    r = client.chat.completions.create(model=model, messages=msgs, max_tokens=max_tokens)
    return r.choices[0].message.content, r.usage.prompt_tokens, r.usage.completion_tokens


def main():
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        print("ERROR: OPENROUTER_API_KEY not set", file=sys.stderr)
        return 1

    # Write expanded lexicon to /tmp for this test
    lex_path = "/tmp/fidelity-lexicon.yml"
    with open(lex_path, "w", encoding="utf-8") as f:
        f.write(EXPANDED_LEXICON)
    lex = Lexicon.from_file(lex_path)
    prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")
    primer = Path("decoder-prompt.txt").read_text(encoding="utf-8")

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)

    # Try modern model first, fall back
    for candidate in ("anthropic/claude-sonnet-4.5", "anthropic/claude-3.5-sonnet"):
        try:
            test_resp = client.chat.completions.create(
                model=candidate, max_tokens=1,
                messages=[{"role": "user", "content": "hi"}],
            )
            model = candidate
            break
        except Exception as e:
            print(f"[warn] {candidate} failed: {e}", file=sys.stderr)
            model = None
    if model is None:
        print("ERROR: no Claude model accessible via OpenRouter", file=sys.stderr)
        return 1
    print(f"Using model: {model}\n")

    for s in SAMPLES:
        natural = s["natural"]
        task = s["task"]
        sigil = compress(natural, lex, prof)

        print("=" * 80)
        print(f"CASE: {s['id']}")
        print("-" * 80)
        print(f"TASK: {task}\n")
        print(f"NATURAL INPUT ({len(natural)} chars):\n{natural}\n")
        print(f"SIGIL INPUT ({len(sigil)} chars):\n{sigil}\n")

        # Baseline: natural + task → response
        baseline_prompt = f"{task}\n\n{natural}"
        nat_resp, nat_tokens_in, nat_tokens_out = chat(client, model, None, baseline_prompt)
        print(f"--- Response to NATURAL (prompt={nat_tokens_in} tok, out={nat_tokens_out} tok) ---")
        print(nat_resp)
        print()

        # SIGIL: primer + task + sigil → response
        sigil_prompt = f"{task}\n\n{sigil}"
        sig_resp, sig_tokens_in, sig_tokens_out = chat(client, model, primer, sigil_prompt)
        print(f"--- Response to SIGIL (primer+prompt={sig_tokens_in} tok, out={sig_tokens_out} tok) ---")
        print(sig_resp)
        print()

        print(f"Token delta: natural input = {nat_tokens_in} tok, SIGIL input (with primer) = {sig_tokens_in} tok")
        print(f"  {'SAVE' if sig_tokens_in < nat_tokens_in else 'LOSS'}: {abs(nat_tokens_in - sig_tokens_in)} tokens\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
