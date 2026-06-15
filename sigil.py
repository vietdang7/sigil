#!/usr/bin/env python3
"""SIGIL — CLI thực dụng cho nén token văn bản pháp lý/doanh nghiệp tiếng Việt.

Bốn lệnh:
  analyze  — đo trước: tự nhiên vs nén được bao nhiêu %, KHUYẾN NGHỊ có nên nén không
  encode   — nén văn bản tiếng Việt -> dạng mã (lossless cho số/thực thể)
  decode   — giải mã ngược về tiếng Việt tự nhiên
  verify   — GUARD: kiểm mọi số Điều/Khoản/% trong bản đích có khớp nguồn không

Quy tắc dùng (đã kiểm chứng thực nghiệm 2026-06-13):
  - CHỈ nén khi analyze báo >= 40% VÀ văn bản đủ dài/đáng dùng lại.
  - Nén INPUT (tài liệu dán vào) là chính. Output coding chỉ cho pipeline tự động.
  - LUÔN chạy verify sau khi giải mã/trả lời để chặn sai số điều khoản.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
import codec  # noqa: E402

try:
    import tiktoken
    _ENC = tiktoken.get_encoding("cl100k_base")  # ~ Claude tokenizer cho tiếng Việt (đã đo)

    def ntok(s: str) -> int:
        return len(_ENC.encode(s))
except Exception:  # fallback: đếm thô theo từ nếu thiếu tiktoken
    def ntok(s: str) -> int:
        return max(1, int(len(s) / 3.5))


# --- de-diacritic cho INPUT (an toàn vì không khôi phục input; số không có dấu) ---
def strip_diacritics(t: str) -> str:
    nfd = unicodedata.normalize("NFD", t)
    s = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


# --- trích số / tham chiếu điều khoản để guard ---
_REF_PATTERNS = [
    r"Điều\s+\d+", r"Khoản\s+\d+", r"Điểm\s+[a-zđ]\b",
    r"\d+(?:[.,]\d+)?\s*%", r"\bĐiều\s+\d+", r"\d+\s*năm",
    r"\b\d{2,}\b",  # số nhiều chữ số (mốc, tiền, năm ban hành)
]


def extract_refs(text: str) -> list[str]:
    found = []
    for pat in _REF_PATTERNS:
        found += [m.group(0).strip() for m in re.finditer(pat, text, re.IGNORECASE)]
    # chuẩn hóa khoảng trắng
    return sorted({re.sub(r"\s+", " ", f) for f in found})


def read_input(path: str | None) -> str:
    return Path(path).read_text(encoding="utf-8") if path else sys.stdin.read()


def cmd_analyze(args) -> int:
    text = read_input(args.inp)
    enc = codec.encode(text, use_ldsl=not args.no_ldsl)
    enc_dd = strip_diacritics(enc) if args.dedia else enc
    nt, et = ntok(text), ntok(enc_dd)
    redux = 100 * (1 - et / nt) if nt else 0
    primer_tok = ntok(codec.primer())
    print(f"natural tokens : {nt}", file=sys.stderr)
    print(f"encoded tokens : {et}  (giảm {redux:.0f}%{' + dedia' if args.dedia else ''})", file=sys.stderr)
    print(f"primer (cache 1 lần): {primer_tok} tok (cache-read ~{round(0.1*primer_tok)}/call)", file=sys.stderr)
    # khuyến nghị
    if redux >= 50:
        rec = "NÊN NÉN — tiết kiệm tốt, dùng cho tài liệu dài/dùng lại."
    elif redux >= 40:
        rec = "CÓ THỂ NÉN nếu tài liệu dài và dùng lại nhiều lần (amortize primer)."
    else:
        rec = "KHÔNG NÊN NÉN — mật độ thuật ngữ thấp, không bõ overhead primer."
    print(f"KHUYẾN NGHỊ    : {rec}", file=sys.stderr)
    # round-trip number safety
    dec = codec.decode(enc)
    ok = extract_refs(text) == extract_refs(dec) or set(re.findall(r"\d+", text)) == set(re.findall(r"\d+", dec))
    print(f"số/điều khoản lossless: {'OK' if ok else 'CẢNH BÁO - kiểm tay'}", file=sys.stderr)
    return 0


def cmd_encode(args) -> int:
    text = read_input(args.inp)
    out = codec.encode(text, use_ldsl=not args.no_ldsl)
    if args.dedia:
        out = strip_diacritics(out)
    (Path(args.out).write_text(out, encoding="utf-8") if args.out else sys.stdout.write(out))
    return 0


def cmd_decode(args) -> int:
    text = read_input(args.inp)
    out = codec.decode(text, use_ldsl=not args.no_ldsl)
    (Path(args.out).write_text(out, encoding="utf-8") if args.out else sys.stdout.write(out))
    return 0


def cmd_primer(args) -> int:
    sys.stdout.write(codec.primer())
    return 0


def cmd_verify(args) -> int:
    """GUARD: mọi tham chiếu số trong --target phải tồn tại trong --source."""
    src = Path(args.source).read_text(encoding="utf-8")
    tgt = Path(args.target).read_text(encoding="utf-8") if args.target else sys.stdin.read()
    src_nums = set(re.findall(r"\d+", src))
    tgt_nums = set(re.findall(r"\d+", tgt))
    fabricated = sorted(tgt_nums - src_nums, key=lambda x: (len(x), x))
    if fabricated:
        print("❌ GUARD FAIL — số xuất hiện trong bản đích nhưng KHÔNG có trong nguồn:", file=sys.stderr)
        print("   " + ", ".join(fabricated), file=sys.stderr)
        print("   (có thể model bịa số/điều khoản — kiểm tay trước khi dùng)", file=sys.stderr)
        return 1
    print("✅ GUARD PASS — mọi số trong bản đích đều có trong nguồn.", file=sys.stderr)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="sigil", description="Nén token văn bản pháp lý VN (lossless số/thực thể)")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="Đo trước có nên nén không")
    a.add_argument("--in", dest="inp"); a.add_argument("--dedia", action="store_true")
    a.add_argument("--no-ldsl", action="store_true"); a.set_defaults(func=cmd_analyze)

    e = sub.add_parser("encode", help="Nén VN -> mã")
    e.add_argument("--in", dest="inp"); e.add_argument("--out")
    e.add_argument("--dedia", action="store_true"); e.add_argument("--no-ldsl", action="store_true")
    e.set_defaults(func=cmd_encode)

    d = sub.add_parser("decode", help="Mã -> VN tự nhiên")
    d.add_argument("--in", dest="inp"); d.add_argument("--out")
    d.add_argument("--no-ldsl", action="store_true"); d.set_defaults(func=cmd_decode)

    pr = sub.add_parser("primer", help="In DICT primer (đặt vào system prompt được cache)")
    pr.set_defaults(func=cmd_primer)

    v = sub.add_parser("verify", help="GUARD: kiểm số/điều khoản bản đích khớp nguồn")
    v.add_argument("--source", required=True); v.add_argument("--target")
    v.set_defaults(func=cmd_verify)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
