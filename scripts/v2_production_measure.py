"""End-to-end measurement: compressor_v2 on diverse VN samples with Claude tokenizer."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compressor import Profile
from compressor_v2 import LexiconV2, compress_v2
from scripts.tokens import count_tokens, count_tokens_claude_openrouter


SAMPLES = [
    {
        "id": "vn-news",
        "kind": "news prose",
        "text": 'Lời xin lỗi muộn màng của Anthropic có thể đã cứu vãn được tài khoản của Belo lúc này, nhưng sự cố trên đã nhắc nhở mọi doanh nghiệp rằng: Quyền "khai tử" hệ thống của họ đôi khi chỉ nằm gọn trong một thuật toán nhận diện nhầm của một đối tác bên thứ ba.',
    },
    {
        "id": "vn-legal-1",
        "kind": "legal clause",
        "text": "Theo quy định tại Khoản 2 Điều 12 Luật Doanh nghiệp, nếu công ty có từ 2 người đại diện theo pháp luật trở lên, thì quyền và nghĩa vụ của từng người phải được quy định trong Điều lệ.",
        "use_ldsl": True,
    },
    {
        "id": "vn-legal-2",
        "kind": "legal investment",
        "text": "Căn cứ quy định tại Khoản 1 Điều 15 Luật Đầu tư và Nghị định 31/2021/NĐ-CP, nhà đầu tư nước ngoài có thể thực hiện hoạt động đầu tư theo các hình thức thành lập doanh nghiệp có vốn đầu tư nước ngoài, góp vốn, mua cổ phần, hoặc mua phần vốn góp.",
        "use_ldsl": True,
    },
    {
        "id": "vn-business-proc",
        "kind": "business procedure",
        "text": "Doanh nghiệp có vốn đầu tư nước ngoài khi thành lập tại Việt Nam phải thực hiện thủ tục xin cấp Giấy chứng nhận đăng ký đầu tư và Giấy chứng nhận đăng ký doanh nghiệp theo quy định pháp luật hiện hành.",
    },
    {
        "id": "vn-tax",
        "kind": "tax/incentive",
        "text": "Nhà đầu tư thực hiện dự án đầu tư tại địa bàn ưu đãi đầu tư được hưởng ưu đãi thuế thu nhập doanh nghiệp và được miễn thuế trong thời gian do pháp luật quy định.",
    },
    {
        "id": "vn-governance",
        "kind": "corporate governance",
        "text": "Hội đồng quản trị của công ty cổ phần có trách nhiệm quyết định chiến lược kinh doanh, kế hoạch phát triển trung hạn và kế hoạch kinh doanh hàng năm của công ty. Chủ tịch Hội đồng quản trị do Hội đồng quản trị bầu ra từ các thành viên.",
    },
    {
        "id": "vn-conversational",
        "kind": "casual technical",
        "text": "Bạn có thể phân tích hàm parseUser và giải thích tại sao nó có thể gây lỗi khi email bị thiếu không? Nếu có thể, hãy đề xuất cách sửa.",
    },
]


def main():
    key = os.environ.get("OPENROUTER_API_KEY")
    use_claude = bool(key)

    lex = LexiconV2.from_file("data/sigil-lexicon-v2.yml")
    prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")

    print(f"{'id':<22} {'kind':<20} {'nat-cl':>6} {'v2-cl':>6} {'cl-ratio':>9} "
          f"{'nat-claude':>10} {'v2-claude':>10} {'cla-ratio':>10}")
    print("-" * 110)

    total_nat_cl = 0; total_v2_cl = 0
    total_nat_cla = 0; total_v2_cla = 0

    for s in SAMPLES:
        natural = s["text"]
        use_ldsl = s.get("use_ldsl", False)
        v2_out = compress_v2(natural, lex, prof, use_ldsl=use_ldsl)

        nat_cl = count_tokens(natural)
        v2_cl = count_tokens(v2_out)
        cl_ratio = nat_cl / v2_cl if v2_cl else 0

        nat_cla = count_tokens_claude_openrouter(natural) if use_claude else 0
        v2_cla = count_tokens_claude_openrouter(v2_out) if use_claude else 0
        cla_ratio = nat_cla / v2_cla if (use_claude and v2_cla) else 0

        print(f"{s['id']:<22} {s['kind']:<20} {nat_cl:>6} {v2_cl:>6} {cl_ratio:>9.2f} "
              f"{nat_cla:>10} {v2_cla:>10} {cla_ratio:>10.2f}")

        total_nat_cl += nat_cl; total_v2_cl += v2_cl
        total_nat_cla += nat_cla; total_v2_cla += v2_cla

        print(f"  NAT: {natural}")
        print(f"  V2:  {v2_out}")
        print()

    print("-" * 110)
    cl_total = total_nat_cl / total_v2_cl if total_v2_cl else 0
    cla_total = total_nat_cla / total_v2_cla if total_v2_cla else 0
    print(f"{'TOTAL':<22} {'':<20} {total_nat_cl:>6} {total_v2_cl:>6} {cl_total:>9.2f} "
          f"{total_nat_cla:>10} {total_v2_cla:>10} {cla_total:>10.2f}")

    # Amortized economics with caching
    print()
    print("=" * 80)
    print("ECONOMIC ANALYSIS")
    print("=" * 80)
    if use_claude:
        primer = Path("decoder-prompt-v2.txt").read_text(encoding="utf-8")
        primer_cla = count_tokens_claude_openrouter(primer)
        print(f"v2 primer size (Claude tokens): {primer_cla}")
        avg_nat = total_nat_cla / len(SAMPLES)
        avg_v2 = total_v2_cla / len(SAMPLES)
        # cache read = 0.1x of primer cost
        amortized = 0.1 * primer_cla + avg_v2
        print(f"Avg natural input per call: {avg_nat:.0f} tokens")
        print(f"Avg v2-compressed input per call: {avg_v2:.0f} tokens")
        print(f"Avg v2+cached-primer per call: {0.1 * primer_cla:.0f} (cached) + {avg_v2:.0f} = {amortized:.0f} tokens")
        if amortized < avg_nat:
            save = avg_nat - amortized
            pct = 100 * save / avg_nat
            print(f">>> v2 WINS by {save:.0f} tokens/call ({pct:.0f}% savings)")
        else:
            print(f">>> v2 LOSES by {amortized - avg_nat:.0f} tokens/call")
        # Break-even (first call cost vs natural)
        first_call_v2 = primer_cla + avg_v2
        break_even = (first_call_v2 - avg_nat) / (avg_nat - amortized) if amortized < avg_nat else float('inf')
        print(f"Break-even after ~{break_even:.1f} calls (first call: {first_call_v2:.0f} tokens vs {avg_nat:.0f} natural)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
