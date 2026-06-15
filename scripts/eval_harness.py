"""Eval harness for SIGIL v2 real-model testing.

Builds diverse VN samples, compresses with both the production lexicon and a
conservative variant, measures tokens (cl100k + o200k as Claude-tokenizer
proxies), and emits a JSON bundle consumed by spawned Haiku/Sonnet agents.

Not an API caller — the actual model runs happen via spawned subagents.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tiktoken
from compressor import Profile
from compressor_v2 import LexiconV2, compress_v2

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------
# Samples — real-style Vietnamese, with EXACT article/clause numbers embedded
# so we can objectively check numeric fidelity in round-trip decode.
# ---------------------------------------------------------------------------
SAMPLES = [
    {
        "id": "legal-numbers",
        "domain": "legal (đầu tư)",
        "use_ldsl": True,
        "natural": (
            "Theo quy định tại Khoản 1 Điều 23 Luật Đầu tư, nhà đầu tư nước ngoài "
            "phải đáp ứng điều kiện tiếp cận thị trường trước khi thực hiện thủ tục "
            "xin cấp Giấy chứng nhận đăng ký đầu tư tại cơ quan đăng ký kinh doanh."
        ),
        "task": "Quy định này yêu cầu nhà đầu tư nước ngoài phải làm gì, và căn cứ pháp lý là điều khoản nào?",
    },
    {
        "id": "business-fdi",
        "domain": "business (FDI)",
        "use_ldsl": False,
        "natural": (
            "Doanh nghiệp có vốn đầu tư nước ngoài khi thành lập tại Việt Nam phải "
            "thực hiện thủ tục xin cấp Giấy chứng nhận đăng ký đầu tư và Giấy chứng "
            "nhận đăng ký doanh nghiệp theo quy định, sau đó nộp hồ sơ tại Phòng đăng "
            "ký kinh doanh thuộc Sở Kế hoạch và Đầu tư."
        ),
        "task": "Liệt kê đầy đủ các thủ tục và giấy tờ được nhắc đến trong đoạn văn.",
    },
    {
        "id": "corp-governance",
        "domain": "corporate governance",
        "use_ldsl": False,
        "natural": (
            "Công ty cổ phần có Hội đồng quản trị và Giám đốc hoặc Tổng giám đốc. "
            "Chủ tịch Hội đồng quản trị có thể kiêm Giám đốc, trừ trường hợp Điều lệ "
            "công ty và pháp luật về chứng khoán có quy định khác. Cổ đông sở hữu cổ "
            "phần phổ thông có quyền biểu quyết tại Đại hội đồng cổ đông."
        ),
        "task": "Ai có thể kiêm nhiệm chức danh nào, và trong điều kiện gì thì không được kiêm nhiệm?",
    },
    {
        "id": "tax-incentive",
        "domain": "tax",
        "use_ldsl": False,
        "natural": (
            "Doanh nghiệp thành lập mới từ dự án đầu tư tại địa bàn có điều kiện kinh "
            "tế - xã hội đặc biệt khó khăn được áp dụng thuế suất thuế thu nhập doanh "
            "nghiệp 10% trong thời hạn 15 năm, được miễn thuế 4 năm và giảm 50% số "
            "thuế phải nộp trong 9 năm tiếp theo."
        ),
        "task": "Tóm tắt chính xác các ưu đãi thuế và các mốc thời gian được nêu.",
    },
    {
        "id": "news-prose",
        "domain": "news",
        "use_ldsl": False,
        "natural": (
            "Lời xin lỗi muộn màng của công ty có thể đã cứu vãn được tài khoản của "
            "khách hàng lúc này, nhưng sự cố trên đã nhắc nhở mọi doanh nghiệp rằng "
            "quyền khai tử hệ thống của họ đôi khi chỉ nằm gọn trong một thuật toán "
            "nhận diện nhầm của một đối tác bên thứ ba."
        ),
        "task": "Tóm tắt tin trên bằng 2 câu tiếng Việt. Cảnh báo cốt lõi cho doanh nghiệp là gì?",
    },
    {
        "id": "casual-tech",
        "domain": "casual technical",
        "use_ldsl": False,
        "natural": (
            "Khi hệ thống báo lỗi, bạn nên kiểm tra lại mã nguồn của hàm xử lý đăng "
            "nhập, vì rất có thể tài khoản người dùng bị khóa do nhập sai mật khẩu "
            "quá nhiều lần. Nếu vẫn không khắc phục được thì hãy đọc kỹ tài liệu."
        ),
        "task": "Theo đoạn văn, nguyên nhân khả dĩ khiến tài khoản bị khóa là gì, và nên làm gì trước?",
    },
]


def build_conservative_lexicon(src: LexiconV2) -> LexiconV2:
    """A conservative variant: keep only high-value, low-ambiguity acronyms
    (legal/business multi-word -> canonical acronym) and DROP the risky
    single-word verb/connector substitutions (do->because, cap->Issue, etc.)
    and the function-word diacritic stripping. Hypothesis: nearly same
    compression on dense legal/business text, materially better fidelity.
    """
    # Keep phrase_map (multi-word acronyms/phrases) but drop single-word map
    # entirely, and drop diacritic stripping.
    return LexiconV2(
        version=src.version + "-conservative",
        phrase_map=src.phrase_map,
        word_map={},                      # no single-word verb/connector swaps
        dediacritic_function_words=set(), # no diacritic stripping
        dediacritic_anchors=src.dediacritic_anchors,
        preserve_patterns=src.preserve_patterns,
    )


# Sigils that are SAFE to keep: standard industry acronyms OR explicitly in the
# decoder primer. Everything else (ad-hoc English-word swaps like Establish,
# Issue, Submit, apol, sv, acct, cust, prt, rcg...) is dropped — empirically
# those are what models hallucinate or invert.
MINIMAL_SAFE_SIGILS = {
    # Laws / documents (in primer or canonical)
    "LDN", "LDT", "LCK", "LLD", "LTM", "LTC", "LDD", "LSH", "ND", "TT", "QD",
    # Entity types (canonical, in primer)
    "ERC", "IRC", "BRC", "LLC", "JSC", "SME", "SOE", "FDI_Ent", "FDI",
    # Roles / concepts that are standard and in primer
    "LegalRep", "BoD", "BoM", "SH", "Charter",
    # Tax (standard acronyms, in primer)
    "CIT", "PIT", "VAT", "SCT",
    # Reference transform
    "per", "RegAt",
}


def build_minimal_lexicon(src: LexiconV2) -> LexiconV2:
    """PROPOSED variant: keep ONLY canonical acronyms + L-DSL references that are
    standard knowledge or documented in the primer. Drop every ad-hoc English
    verb/noun substitution and all diacritic stripping. Maximizes fidelity while
    retaining the high-value long-phrase->acronym compression (where most of the
    token savings actually come from).
    """
    phrase_map = [(p, s) for (p, s) in src.phrase_map if s in MINIMAL_SAFE_SIGILS]
    word_map = {w: s for w, s in src.word_map.items() if s in MINIMAL_SAFE_SIGILS}
    return LexiconV2(
        version=src.version + "-minimal",
        phrase_map=phrase_map,
        word_map=word_map,
        dediacritic_function_words=set(),
        dediacritic_anchors=src.dediacritic_anchors,
        preserve_patterns=src.preserve_patterns,
    )


def main() -> int:
    enc_cl = tiktoken.get_encoding("cl100k_base")
    enc_o2 = tiktoken.get_encoding("o200k_base")

    lex = LexiconV2.from_file(str(ROOT / "data" / "sigil-lexicon-v2.yml"))
    lex_cons = build_conservative_lexicon(lex)
    lex_min = build_minimal_lexicon(lex)
    prof = Profile.from_file(str(ROOT / "data" / "sigil-profiles-v1.yml"), name="general")

    primer = (ROOT / "decoder-prompt-v2.txt").read_text(encoding="utf-8")
    primer_cl = len(enc_cl.encode(primer))
    primer_o2 = len(enc_o2.encode(primer))

    def toks(s):
        return {"cl100k": len(enc_cl.encode(s)), "o200k": len(enc_o2.encode(s))}

    out = {
        "primer": {"text": primer, "tokens": {"cl100k": primer_cl, "o200k": primer_o2}},
        "samples": [],
    }

    print(f"{'id':<18} {'nat_cl':>7} {'agg_cl':>7} {'min_cl':>7} {'agg_ratio':>10} {'min_ratio':>10}", file=sys.stderr)
    print("-" * 70, file=sys.stderr)

    for s in SAMPLES:
        nat = s["natural"]
        agg = compress_v2(nat, lex, prof, use_ldsl=s["use_ldsl"])
        con = compress_v2(nat, lex_cons, prof, use_ldsl=s["use_ldsl"])
        mn = compress_v2(nat, lex_min, prof, use_ldsl=s["use_ldsl"])

        nt, at, ct, mt = toks(nat), toks(agg), toks(con), toks(mn)
        agg_ratio = nt["cl100k"] / at["cl100k"] if at["cl100k"] else 0
        con_ratio = nt["cl100k"] / ct["cl100k"] if ct["cl100k"] else 0
        min_ratio = nt["cl100k"] / mt["cl100k"] if mt["cl100k"] else 0

        print(f"{s['id']:<18} {nt['cl100k']:>7} {at['cl100k']:>7} {mt['cl100k']:>7} "
              f"{agg_ratio:>9.2f}x {min_ratio:>9.2f}x", file=sys.stderr)

        out["samples"].append({
            "id": s["id"], "domain": s["domain"], "use_ldsl": s["use_ldsl"],
            "task": s["task"],
            "natural": nat, "aggressive": agg, "conservative": con, "minimal": mn,
            "tokens": {"natural": nt, "aggressive": at, "conservative": ct, "minimal": mt},
            "ratio_cl100k": {
                "aggressive": round(agg_ratio, 3),
                "conservative": round(con_ratio, 3),
                "minimal": round(min_ratio, 3),
            },
        })

    (ROOT / "data" / "eval_bundle.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nWrote data/eval_bundle.json — primer={primer_cl} cl100k tok", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
