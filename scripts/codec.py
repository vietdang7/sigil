"""Bidirectional 1:1 codec for Vietnamese legal/business text (SIGIL v3).

Design goals (informed by the 2026-06-13 real-model audit):
  - LOSSLESS decode: every code maps to exactly ONE canonical Vietnamese
    expansion. No ambiguous many->one (the v2 fidelity killer).
  - Codes are collision-safe in Vietnamese prose (English/acronym tokens that
    never appear in natural VN), so decode is a deterministic find/replace.
  - Numbers, proper names, and anything not in the dictionary pass through
    UNCHANGED — article/clause numbers are never touched.
  - Same dictionary used BOTH directions: we encode the input; the model emits
    codes in its output; we decode the output.
  - Every code is DEFINED in the cached primer (audit lesson: undefined
    acronyms like IRC get mis-expanded by weaker models).

This module is the lossless core. De-diacritic / function-word tricks are
deliberately excluded (lossy on restore).
"""
from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# 1:1 dictionary.  code -> (canonical_vietnamese, [surface variants to also encode])
# Ordered longest-canonical-first at encode time to avoid partial captures.
# ---------------------------------------------------------------------------
DICT: dict[str, tuple[str, list[str]]] = {
    # --- Laws / legal instruments (acronyms model knows once defined) ---
    "LDN":  ("Luật Doanh nghiệp", []),
    "LDT":  ("Luật Đầu tư", []),
    "LCK":  ("Luật Chứng khoán", []),
    "LLD":  ("Bộ luật Lao động", ["Luật Lao động"]),
    "LTM":  ("Luật Thương mại", []),
    "LDD":  ("Luật Đất đai", []),
    "LSHTT":("Luật Sở hữu trí tuệ", []),
    "ND":   ("Nghị định", []),
    "TT":   ("Thông tư", []),
    "QD":   ("Quyết định", []),
    "CV":   ("Công văn", []),

    # --- Certificates / entity types ---
    "IRC":  ("Giấy chứng nhận đăng ký đầu tư", []),
    "ERC":  ("Giấy chứng nhận đăng ký doanh nghiệp", []),
    "BRC":  ("Giấy chứng nhận đăng ký kinh doanh", []),
    "FDIE": ("doanh nghiệp có vốn đầu tư nước ngoài", []),
    "FNI":  ("nhà đầu tư nước ngoài", []),
    "LLC":  ("công ty trách nhiệm hữu hạn", ["công ty TNHH"]),
    "JSC":  ("công ty cổ phần", []),
    "SME":  ("doanh nghiệp nhỏ và vừa", ["doanh nghiệp vừa và nhỏ"]),
    "SOE":  ("doanh nghiệp nhà nước", []),

    # --- Bodies / agencies ---
    "ProvPC": ("Ủy ban nhân dân cấp tỉnh", ["UBND cấp tỉnh"]),
    "DistPC": ("Ủy ban nhân dân cấp huyện", ["UBND cấp huyện"]),
    "BRO":  ("Phòng đăng ký kinh doanh", ["Cơ quan đăng ký kinh doanh"]),
    "MPI":  ("Bộ Kế hoạch và Đầu tư", []),
    "DPI":  ("Sở Kế hoạch và Đầu tư", []),
    "MOF":  ("Bộ Tài chính", []),
    "NA":   ("Quốc hội", []),
    "Gov":  ("Chính phủ", []),

    # --- Roles ---
    "LegalRep":  ("người đại diện theo pháp luật", []),
    "GenDir":    ("Tổng giám đốc", []),
    "Dir":       ("Giám đốc", []),
    "BoChair":   ("Chủ tịch Hội đồng quản trị", ["Chủ tịch HĐQT"]),
    "BoD":       ("Hội đồng quản trị", ["HĐQT"]),
    "BoM":       ("Hội đồng thành viên", ["HĐTV"]),
    "GMS":       ("Đại hội đồng cổ đông", []),
    "SHs":       ("cổ đông", []),
    "Inv":       ("nhà đầu tư", []),

    # --- Capital / shares ---
    "Charter":      ("Điều lệ công ty", ["điều lệ công ty"]),
    "CharCap":      ("vốn điều lệ", []),
    "InvCap":       ("vốn đầu tư", []),
    "OwnCap":       ("vốn chủ sở hữu", []),
    "ComShare":     ("cổ phần phổ thông", []),
    "PrefShare":    ("cổ phần ưu đãi", []),
    "Shares":       ("cổ phần", []),
    "Dividend":     ("cổ tức", []),
    "MktAccess":    ("điều kiện tiếp cận thị trường", []),

    # --- Tax ---
    "CIT":  ("thuế thu nhập doanh nghiệp", []),
    "PIT":  ("thuế thu nhập cá nhân", []),
    "VAT":  ("thuế giá trị gia tăng", []),
    "SCT":  ("thuế tiêu thụ đặc biệt", []),
    "TaxCode": ("mã số thuế", []),
    "TaxExempt": ("miễn thuế", []),
    "TaxRed":    ("giảm thuế", []),
    "TaxRate":   ("thuế suất", []),
    "InvIncent": ("ưu đãi đầu tư", []),
    "TaxIncent": ("ưu đãi thuế", []),

    # --- Procedures / documents ---
    "Dossier":   ("hồ sơ", []),
    "Procedure": ("thủ tục", []),
    "License":   ("giấy phép", []),
    "Resolution":("nghị quyết", []),
    "Contract":  ("hợp đồng", []),

    # --- Canonical legal verbs (1:1, unambiguous expansion) ---
    "Establish": ("thành lập", []),
    "Dissolve":  ("giải thể", []),
    "Merge":     ("sáp nhập", []),
    "TransferSh":("chuyển nhượng cổ phần", []),
    "Contribute":("góp vốn", []),
    "Issue":     ("cấp", []),          # in "xin cấp IRC" context
    "Submit":    ("nộp", []),
    "Comply":    ("tuân thủ", []),
    "Provide":   ("quy định", []),     # luật ~ quy định
    "Apply":     ("áp dụng", []),
    "Meet":      ("đáp ứng", []),
    "Perform":   ("thực hiện", []),

    # --- Legal status ---
    "LegalEntity": ("pháp nhân", []),
    "LtdLiab":     ("trách nhiệm hữu hạn", []),
    "RightsDuties":("quyền và nghĩa vụ", []),

    # --- Expansion batch (2026-06-13): high-token-cost legal/business phrases ---
    # Long noun phrases (biggest lossless wins — many tokens each)
    "SpecHardArea": ("địa bàn có điều kiện kinh tế - xã hội đặc biệt khó khăn", []),
    "HardArea":     ("địa bàn có điều kiện kinh tế - xã hội khó khăn", []),
    "InvProject":   ("dự án đầu tư", []),
    "BizLine":      ("ngành nghề kinh doanh", []),
    "BizLocation":  ("địa điểm kinh doanh", []),
    "RepOffice":    ("văn phòng đại diện", []),
    "Branch":       ("chi nhánh", []),
    "SecLaw":       ("pháp luật về chứng khoán", []),
    "LaborContract":("hợp đồng lao động", []),
    "SocialIns":    ("bảo hiểm xã hội", []),
    "Employee":     ("người lao động", []),
    "BizLicense":   ("giấy phép kinh doanh", []),
    "TaxPayable":   ("số thuế phải nộp", []),
    "TaxFinal":     ("quyết toán thuế", []),
    "FinStatement": ("báo cáo tài chính", []),
    "Revenue":      ("doanh thu", []),
    "Profit":       ("lợi nhuận", []),
    "VoteRight":    ("quyền biểu quyết", []),

    # Mid-cost terms / verbs
    "Vote":      ("biểu quyết", []),
    "Own":       ("sở hữu", []),
    "Register":  ("đăng ký", []),
    "Term":      ("thời hạn", []),
    "Bankrupt":  ("phá sản", []),
    "Consolidate":("hợp nhất", []),
    "Acquire":   ("mua lại", []),
    "Amend":     ("sửa đổi, bổ sung", ["sửa đổi bổ sung"]),
    "Effective": ("có hiệu lực", []),
    "Expire":    ("hết hiệu lực", []),
    "Annul":     ("thu hồi", []),
    "Suspend":   ("tạm ngừng", []),
    "Notify":    ("thông báo", []),
    "Approve":   ("phê duyệt", ["chấp thuận"]),
    "Adopt":     ("thông qua", []),

    # Expensive connectives (multi-token in BPE — worth coding losslessly)
    "exc":   ("trừ trường hợp", []),
    "wrt":   ("đối với", []),
    "othw":  ("quy định khác", []),

    # Ubiquitous high-frequency terms (applied AFTER longer phrases consume theirs)
    "Co":    ("doanh nghiệp", []),
    "Cut":   ("giảm", []),
    "Member":("thành viên", []),
    "State":("Nhà nước", []),
}

# Build encode list: (canonical_or_variant_lower, code), longest first.
_ENCODE_PAIRS: list[tuple[str, str]] = []
for code, (canon, variants) in DICT.items():
    for surface in [canon, *variants]:
        _ENCODE_PAIRS.append((surface, code))
_ENCODE_PAIRS.sort(key=lambda p: -len(p[0]))

# Decode map: code -> canonical
_DECODE = {code: canon for code, (canon, _v) in DICT.items()}


# ---------------------------------------------------------------------------
# L-DSL legal reference transform (lossless, numbers preserved literally)
#   "Khoản 1 Điều 23 Luật Đầu tư" <-> "per(LDT.A23.K1)"
# ---------------------------------------------------------------------------
_LAW_CODE = {
    "luật doanh nghiệp": "LDN", "luật đầu tư": "LDT", "luật chứng khoán": "LCK",
    "bộ luật lao động": "LLD", "luật lao động": "LLD", "luật thương mại": "LTM",
    "luật đất đai": "LDD",
}
_CODE_LAW = {"LDN": "Luật Doanh nghiệp", "LDT": "Luật Đầu tư", "LCK": "Luật Chứng khoán",
             "LLD": "Bộ luật Lao động", "LTM": "Luật Thương mại", "LDD": "Luật Đất đai"}


def _ldsl_encode(text: str) -> str:
    laws = "|".join(re.escape(k) for k in _LAW_CODE)
    # "theo quy định tại / căn cứ ... Khoản K Điều N <Law>"
    def sub_kn(m):
        k, n, law = m.group(1), m.group(2), m.group(3).lower()
        return f"per({_LAW_CODE[law]}.A{n}.K{k})"
    text = re.sub(
        r"(?i)(?:theo\s+quy\s+định\s+tại|căn\s+cứ\s+(?:quy\s+định\s+tại|theo)?|tại)?\s*"
        r"Khoản\s+(\d+)\s+Điều\s+(\d+)\s+(" + laws + r")",
        sub_kn, text)
    # "Điều N <Law>" no clause
    def sub_n(m):
        n, law = m.group(1), m.group(2).lower()
        return f"per({_LAW_CODE[law]}.A{n})"
    text = re.sub(r"(?i)(?:tại\s+)?Điều\s+(\d+)\s+(" + laws + r")", sub_n, text)
    return text


def _ldsl_decode(text: str) -> str:
    def sub(m):
        law, art, clause = m.group(1), m.group(2), m.group(3)
        law_full = _CODE_LAW.get(law, law)
        if clause:
            return f"Khoản {clause} Điều {art} {law_full}"
        return f"Điều {art} {law_full}"
    return re.sub(r"per\((\w+)\.A(\d+)(?:\.K(\d+))?\)", sub, text)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def encode(text: str, use_ldsl: bool = True) -> str:
    """Natural Vietnamese -> coded. Lossless w.r.t. decode() for covered phrases."""
    out = _norm(text)
    if use_ldsl:
        out = _ldsl_encode(out)
    for surface, code in _ENCODE_PAIRS:
        out = re.sub(r"(?i)\b" + re.escape(surface) + r"\b", code, out)
    return out


def decode(text: str, use_ldsl: bool = True) -> str:
    """Coded -> natural Vietnamese. Deterministic 1:1 expansion."""
    out = text
    if use_ldsl:
        out = _ldsl_decode(out)
    # Replace codes at word boundaries, longest code first
    for code in sorted(_DECODE, key=len, reverse=True):
        out = re.sub(r"\b" + re.escape(code) + r"\b", _DECODE[code], out)
    return out


def primer() -> str:
    """The cached dictionary primer that DEFINES every code (both directions)."""
    lines = ["DICT (decode codes both ways; keep numbers/names literal):"]
    parts = [f"{code}={canon}" for code, (canon, _v) in DICT.items()]
    lines.append("; ".join(parts))
    lines.append("Refs: per(LAW.A<art>.K<clause>) = Khoản<clause> Điều<art> <LAW>. "
                 "Laws: LDN=Luật Doanh nghiệp, LDT=Luật Đầu tư, LCK=Luật Chứng khoán, "
                 "LLD=Bộ luật Lao động, LTM=Luật Thương mại, LDD=Luật Đất đai.")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    print(primer())
    print("---")
    samples = [
        "Theo quy định tại Khoản 1 Điều 23 Luật Đầu tư, nhà đầu tư nước ngoài phải đáp ứng "
        "điều kiện tiếp cận thị trường trước khi thực hiện thủ tục xin cấp Giấy chứng nhận "
        "đăng ký đầu tư tại cơ quan đăng ký kinh doanh.",
    ]
    for s in samples:
        enc = encode(s)
        dec = decode(enc)
        print("NAT :", s)
        print("ENC :", enc)
        print("DEC :", dec)
