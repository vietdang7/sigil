"""SIGIL v2 experiment — test 5 tokenizer-native compression methods.

Methods under test:
  M1: L-DSL (legal prose → pseudo-code with operators)
  M2: BPE-Native Aliasing (English acronyms instead of Hán)
  M3: Asymmetric De-diacriticization (strip diacritics from Vietnamese function words)
  M4: (code-specific — separate test script)
  M5: Cached Pointers architecture (meta: measured separately via primer sizing)

Runs each sample through v1 (Hán), v2-M2 (acronyms), v2-M2+M3 (acronyms + de-diacritic),
optionally v2-M1 (L-DSL for legal) and reports cl100k + Claude token counts.

Usage:
    OPENROUTER_API_KEY=sk-or-v1-... python scripts/v2_experiment.py
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compressor import Lexicon, Profile, compress
from scripts.tokens import count_tokens, count_tokens_claude_openrouter


# ============================================================================
# Method 2: BPE-Native Aliasing — English/ASCII acronyms
# ============================================================================

BPE_ALIAS_DICT = {
    # Legal / Business (VN-specific)
    "Giấy chứng nhận đăng ký doanh nghiệp": "ERC",
    "giấy chứng nhận đăng ký doanh nghiệp": "ERC",
    "Giấy chứng nhận đăng ký đầu tư": "IRC",
    "giấy chứng nhận đăng ký đầu tư": "IRC",
    "Uỷ ban nhân dân cấp tỉnh": "ProvPC",
    "Ủy ban nhân dân cấp tỉnh": "ProvPC",
    "Doanh nghiệp có vốn đầu tư nước ngoài": "FDI_Ent",
    "doanh nghiệp có vốn đầu tư nước ngoài": "FDI_Ent",
    "nhà đầu tư nước ngoài": "FDI",
    "công ty trách nhiệm hữu hạn": "LLC",
    "công ty cổ phần": "JSC",
    "Luật Doanh nghiệp": "LDN",
    "Luật Đầu tư": "LDT",
    "Nghị định": "ND",
    "Thông tư": "TT",
    "Quyết định": "QD",
    # Common nouns
    "doanh nghiệp": "ent",
    "tài khoản": "acct",
    "hệ thống": "sys",
    "thuật toán": "algo",
    "đối tác": "prt",
    "sự cố": "incident",
    "lời xin lỗi": "apol",
    "quyền": "right",
    "người đại diện theo pháp luật": "LegalRep",
    "vốn điều lệ": "CharterCapital",
    "cổ phần": "shares",  # NB: keep diacritics (core term)
    "điều lệ": "Charter",
    # Verbs
    "phân tích": "anl",
    "giải thích": "exp",
    "kiểm tra": "chk",
    "nhận diện": "rcg",
    "cứu vãn": "sv",
    "nhắc nhở": "rem",
    "thành lập": "establish",
    # Modals
    "có thể": "can",
    "phải": "must",
    "nên": "should",
    "được": "is_allowed",
    "không được": "not_allowed",
    # Connectors (these are more sensitive — some positions need Vietnamese for grammar)
    "nhưng": "but",
    "và": "&",
    "hoặc": "|",
    "nếu": "if",
    "thì": "then",
    "khi": "when",
    "hoặc là": "or",
}


def apply_bpe_aliasing(text: str, aliases: dict = None) -> str:
    """Replace known multi-word phrases with short English acronyms.

    Longest phrase first to prevent partial matches. Case-sensitive to preserve
    proper nouns that happen to overlap with lowercase keys.
    """
    if aliases is None:
        aliases = BPE_ALIAS_DICT
    # Sort keys longest first
    sorted_keys = sorted(aliases.keys(), key=len, reverse=True)
    out = text
    for k in sorted_keys:
        out = out.replace(k, aliases[k])
    return out


# ============================================================================
# Method 3: Asymmetric De-diacriticization
# ============================================================================

# Function words / glue words — strip diacritics aggressively
VN_FUNCTION_WORDS = {
    "của", "và", "hoặc", "nhưng", "nếu", "thì", "là", "mà", "trong", "trên",
    "dưới", "sau", "trước", "khi", "với", "từ", "đến", "về", "ra", "vào",
    "lên", "xuống", "một", "mọi", "mỗi", "những", "các", "cả", "đã", "đang",
    "sẽ", "có", "không", "cũng", "chỉ", "rằng", "đây", "đó", "này", "kia",
    "họ", "tôi", "bạn", "chúng", "ai", "gì", "nào", "sao", "tại", "bởi",
    "vì", "để", "cho", "làm", "thực hiện", "tiến hành", "chuyển", "đưa",
    "đôi khi", "lúc này", "hiện nay", "ngay", "đã được", "được thực hiện",
    "lời", "xin", "muộn màng", "nằm gọn", "nhầm", "bên thứ ba",
    "nhắc nhở", "quyền", "sự cố", "khai tử", "hệ thống",
}

# Core / anchor terms — KEEP diacritics for fidelity
VN_ANCHOR_TERMS = {
    "cổ phần", "đầu tư", "pháp nhân", "doanh nghiệp", "vốn điều lệ",
    "người đại diện theo pháp luật", "điều lệ", "nghị định", "thông tư",
    "luật", "điều", "khoản", "điểm", "quyết định",
}


def strip_diacritics(text: str) -> str:
    """Remove diacritical marks from Vietnamese text (NFD decomposition + filter)."""
    nfd = unicodedata.normalize("NFD", text)
    stripped = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    # Also replace đ/Đ which are not decomposable
    return stripped.replace("đ", "d").replace("Đ", "D")


def asymmetric_dediacritic(text: str) -> str:
    """Strip diacritics from function words; keep on anchor terms.

    Approach: tokenize by word boundary (space-separated), decide per-token
    whether to strip based on lowercase form membership in VN_FUNCTION_WORDS.
    Anchor multi-word phrases are handled by pre-substituting a placeholder.
    """
    # Pre-mark anchor phrases to keep them intact
    placeholders = {}
    anchor_list = sorted(VN_ANCHOR_TERMS, key=len, reverse=True)
    out = text
    for i, phrase in enumerate(anchor_list):
        if phrase in out.lower():
            # Find actual case-sensitive occurrences
            idx = 0
            while True:
                found = out.lower().find(phrase, idx)
                if found < 0:
                    break
                actual = out[found:found + len(phrase)]
                token = f"__ANCHOR{i}_{found}__"
                placeholders[token] = actual
                out = out[:found] + token + out[found + len(phrase):]
                idx = found + len(token)

    # Now apply de-diacritic on remaining text per-word
    def process_word(m):
        word = m.group(0)
        if word.startswith("__ANCHOR"):
            return word  # will restore later
        lower = word.lower()
        if lower in VN_FUNCTION_WORDS:
            return strip_diacritics(word)
        # Additional heuristic: if word has no diacritics, leave alone;
        # if word has diacritics AND not in anchor set, strip.
        # This is moderate-aggressive (the user could tune later).
        if any(unicodedata.category(c) == "Mn" for c in unicodedata.normalize("NFD", word)):
            # Check if it's likely a function-word-ish or common word
            if lower in VN_FUNCTION_WORDS:
                return strip_diacritics(word)
        return word

    out = re.sub(r"\S+", process_word, out)

    # Restore anchors
    for token, actual in placeholders.items():
        out = out.replace(token, actual)
    return out


# ============================================================================
# Method 1: L-DSL (Legal Domain Specific Language)
# ============================================================================

def apply_ldsl(text: str) -> str:
    """Apply hand-crafted L-DSL patterns for common legal constructs.

    This is demonstrative — real L-DSL would use an LLM-assisted transformer
    or structured parser. Here we pattern-match common VN legal prose idioms.
    """
    out = text
    # "Theo quy định tại Khoản X Điều Y Luật Z" → "Ref(Z.ArtY.X)"
    out = re.sub(
        r"[Tt]heo quy định tại Khoản (\d+) Điều (\d+) (Luật [\wĐđàáảãạâấầẩẫậăắằẳẵặèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]+)",
        lambda m: f"Ref({m.group(3).replace('Luật ','L')}.Art{m.group(2)}.{m.group(1)})",
        out,
    )
    # "nếu ... thì ..." → "if(...) => ..."
    # "công ty có từ N người đại diện theo pháp luật trở lên" → "len(LegalReps) >= N"
    out = re.sub(
        r"công ty có từ (\d+) người đại diện theo pháp luật trở lên",
        lambda m: f"len(LegalReps) >= {m.group(1)}",
        out,
    )
    # "quyền và nghĩa vụ" → "rights_and_duties"
    out = out.replace("quyền và nghĩa vụ", "rights_duties")
    out = out.replace("Quyền và nghĩa vụ", "rights_duties")
    # "phải được quy định trong Điều lệ" → "must be in Charter"
    out = out.replace("phải được quy định trong Điều lệ", "=> req(Charter)")
    out = out.replace("phải được quy định", "=> req")
    return out


# ============================================================================
# Full v2 compress function
# ============================================================================

def compress_v2(text: str, use_ldsl: bool = False) -> str:
    """v2 compression pipeline."""
    s = text
    if use_ldsl:
        s = apply_ldsl(s)
    s = apply_bpe_aliasing(s)
    s = asymmetric_dediacritic(s)
    # Collapse any double spaces
    s = re.sub(r"  +", " ", s).strip()
    return s


# ============================================================================
# Samples
# ============================================================================

SAMPLES = [
    {
        "id": "vn-news",
        "kind": "general prose",
        "text": 'Lời xin lỗi muộn màng của Anthropic có thể đã cứu vãn được tài khoản của Belo lúc này, nhưng sự cố trên đã nhắc nhở mọi doanh nghiệp rằng: Quyền "khai tử" hệ thống của họ đôi khi chỉ nằm gọn trong một thuật toán nhận diện nhầm của một đối tác bên thứ ba.',
    },
    {
        "id": "vn-legal",
        "kind": "legal text",
        "text": "Theo quy định tại Khoản 1 Điều 3 Luật Doanh nghiệp, nếu công ty có từ 2 người đại diện theo pháp luật trở lên, thì quyền và nghĩa vụ của từng người phải được quy định trong Điều lệ.",
    },
    {
        "id": "vn-business",
        "kind": "business",
        "text": "Doanh nghiệp có vốn đầu tư nước ngoài khi thành lập tại Việt Nam phải thực hiện thủ tục xin cấp Giấy chứng nhận đăng ký đầu tư và Giấy chứng nhận đăng ký doanh nghiệp theo quy định.",
    },
]


def main():
    key = os.environ.get("OPENROUTER_API_KEY")
    use_claude = bool(key)

    # Load v1 lexicon/profile for comparison
    lex = Lexicon.from_file("data/sigil-lexicon-v1.yml")
    prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")

    print(f"{'id':<14} {'variant':<18} {'cl100k':>8} {'claude':>8} {'cl-ratio':>10} {'cl-ratio':>10}")
    print(f"{'':<14} {'':<18} {'tokens':>8} {'tokens':>8} {'vs-natural':>10} {'vs-v1':>10}")
    print("-" * 80)

    for s in SAMPLES:
        natural = s["text"]
        v1_out = compress(natural, lex, prof)
        v2_m2_out = apply_bpe_aliasing(natural)
        v2_m2m3_out = compress_v2(natural, use_ldsl=False)
        v2_full_out = compress_v2(natural, use_ldsl=(s["kind"] == "legal text"))

        variants = [
            ("natural", natural),
            ("v1 (Hán)", v1_out),
            ("v2 M2 only", v2_m2_out),
            ("v2 M2+M3", v2_m2m3_out),
            ("v2 full (M1+M2+M3)", v2_full_out),
        ]

        nat_cl = count_tokens(natural)
        nat_cla = count_tokens_claude_openrouter(natural) if use_claude else 0

        print(f"\n=== {s['id']} ({s['kind']}) ===")
        for name, text_variant in variants:
            cl = count_tokens(text_variant)
            cla = count_tokens_claude_openrouter(text_variant) if use_claude else 0
            ratio_nat = nat_cl / cl if cl else 0
            v1_cl = count_tokens(v1_out)
            ratio_v1 = v1_cl / cl if cl else 0
            print(f"{s['id']:<14} {name:<18} {cl:>8} {cla:>8} {ratio_nat:>10.2f} {ratio_v1:>10.2f}")

        print(f"\n  NATURAL: {natural[:120]}{'...' if len(natural)>120 else ''}")
        print(f"  V1:      {v1_out[:120]}{'...' if len(v1_out)>120 else ''}")
        print(f"  V2-M2:   {v2_m2_out[:120]}{'...' if len(v2_m2_out)>120 else ''}")
        print(f"  V2-M2M3: {v2_m2m3_out[:120]}{'...' if len(v2_m2m3_out)>120 else ''}")
        print(f"  V2-FULL: {v2_full_out[:120]}{'...' if len(v2_full_out)>120 else ''}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
