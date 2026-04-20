"""v2 fidelity test — send v2-compressed text to Claude, compare responses."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from openai import OpenAI
from scripts.v2_experiment import compress_v2, apply_bpe_aliasing, asymmetric_dediacritic, apply_ldsl


# Much smaller primer — only 100-150 tokens — because v2 uses constructs Claude already knows natively:
V2_PRIMER = """Input may be compressed with tokenizer-friendly shortcuts — decode semantically and respond normally:

ACRONYMS (Vietnamese legal/business): LDN=Luật Doanh nghiệp, LDT=Luật Đầu tư, ND=Nghị định, TT=Thông tư, ERC=Giấy chứng nhận đăng ký doanh nghiệp, IRC=Giấy chứng nhận đăng ký đầu tư, FDI=nhà đầu tư nước ngoài, FDI_Ent=doanh nghiệp có vốn đầu tư nước ngoài, LegalRep=người đại diện theo pháp luật, Charter=Điều lệ, ProvPC=UBND cấp tỉnh.

SHORT VERBS: anl=analyze, exp=explain, chk=check, rcg=recognize, rem=remind, sv=save. MODALS: must, can, should, is_allowed/not_allowed, => (implies/requires), req(). LOGIC: if/then, &, |, ==, >=, len().

REFERENCES: Ref(Law.ArtN.K) = theo quy định tại Khoản K Điều N Law.

TEXT may also have partial diacritic-stripping on function words (cua=của, tai=tại, tren=trên, moi=mỗi, da=đã, co=có, tu=từ) — interpret as normal Vietnamese. Core legal/technical terms keep diacritics.

Respond in natural Vietnamese unless asked otherwise."""


SAMPLES = [
    {
        "id": "vn-news",
        "task": "Tóm tắt tin sau bằng 2 câu tiếng Việt. Cảnh báo cốt lõi là gì?",
        "natural": 'Lời xin lỗi muộn màng của Anthropic có thể đã cứu vãn được tài khoản của Belo lúc này, nhưng sự cố trên đã nhắc nhở mọi doanh nghiệp rằng: Quyền "khai tử" hệ thống của họ đôi khi chỉ nằm gọn trong một thuật toán nhận diện nhầm của một đối tác bên thứ ba.',
        "use_ldsl": False,
    },
    {
        "id": "vn-legal",
        "task": "Diễn giải quy định này ra tiếng Việt dễ hiểu. Quy định nói gì?",
        "natural": "Theo quy định tại Khoản 1 Điều 3 Luật Doanh nghiệp, nếu công ty có từ 2 người đại diện theo pháp luật trở lên, thì quyền và nghĩa vụ của từng người phải được quy định trong Điều lệ.",
        "use_ldsl": True,
    },
    {
        "id": "vn-business",
        "task": "Liệt kê các thủ tục được nhắc đến trong đoạn văn.",
        "natural": "Doanh nghiệp có vốn đầu tư nước ngoài khi thành lập tại Việt Nam phải thực hiện thủ tục xin cấp Giấy chứng nhận đăng ký đầu tư và Giấy chứng nhận đăng ký doanh nghiệp theo quy định.",
        "use_ldsl": False,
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

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)
    model = "anthropic/claude-sonnet-4.5"

    total_nat_in = 0
    total_v2_in = 0
    correct_count = 0

    for s in SAMPLES:
        natural = s["natural"]
        task = s["task"]
        v2 = compress_v2(natural, use_ldsl=s["use_ldsl"])

        print("=" * 80)
        print(f"CASE: {s['id']}")
        print("=" * 80)
        print(f"TASK: {task}\n")
        print(f"NATURAL ({len(natural)} chars):\n  {natural}\n")
        print(f"V2 ({len(v2)} chars):\n  {v2}\n")

        nat_prompt = f"{task}\n\n{natural}"
        nat_resp, nat_in, nat_out = chat(client, model, None, nat_prompt)
        print(f"--- NATURAL → Claude (in={nat_in} tok, out={nat_out} tok) ---")
        print(nat_resp)
        print()

        v2_prompt = f"{task}\n\n{v2}"
        v2_resp, v2_in, v2_out = chat(client, model, V2_PRIMER, v2_prompt)
        print(f"--- V2+primer → Claude (in={v2_in} tok, out={v2_out} tok) ---")
        print(v2_resp)
        print()

        delta = nat_in - v2_in
        tag = "SAVE" if delta > 0 else "LOSS" if delta < 0 else "EVEN"
        print(f">>> Token delta: {tag} {abs(delta)} tokens (natural: {nat_in}, v2+primer: {v2_in})\n")

        total_nat_in += nat_in
        total_v2_in += v2_in

    # Amortized analysis — if primer is cached
    print("=" * 80)
    print("AMORTIZED ECONOMIC ANALYSIS")
    print("=" * 80)
    # Count primer tokens via a minimal call
    primer_tokens_resp = client.chat.completions.create(
        model=model, max_tokens=1,
        messages=[{"role": "system", "content": V2_PRIMER},
                  {"role": "user", "content": ""}],
    )
    # primer-only token estimate from difference between systemprompt call and empty call
    # simpler: report raw totals
    primer_size = primer_tokens_resp.usage.prompt_tokens
    print(f"v2 primer size (Claude tokens): ~{primer_size}")
    print(f"Total natural input over {len(SAMPLES)} samples: {total_nat_in}")
    print(f"Total v2+primer input over {len(SAMPLES)} samples: {total_v2_in}")
    print(f"Difference (higher = v2 costs more): {total_v2_in - total_nat_in}")
    # If primer is cached after call 1 at 10% cost:
    # v2 cached total = primer + 9*primer*0.1 (for N=10 calls) + v2_msgs
    # Roughly: each subsequent call pays ~0.1*primer for cache, plus v2 message tokens
    print(f"\nPer-call amortized (assuming Claude prompt caching, primer cached at 10%):")
    # approximate v2 message tokens (without primer)
    avg_v2_msg = (total_v2_in - 3 * primer_size) / 3 if primer_size else 0
    avg_nat = total_nat_in / 3
    amortized_v2 = 0.1 * primer_size + avg_v2_msg
    print(f"  avg natural: {avg_nat:.0f} tok")
    print(f"  avg v2 message (primer cached at 10%): {avg_v2_msg:.0f} msg + {0.1*primer_size:.0f} cached primer = {amortized_v2:.0f} tok")
    if amortized_v2 < avg_nat:
        print(f"  >>> v2 WINS by {avg_nat - amortized_v2:.0f} tokens/call (cached)")
    else:
        print(f"  >>> v2 LOSES by {amortized_v2 - avg_nat:.0f} tokens/call (cached)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
