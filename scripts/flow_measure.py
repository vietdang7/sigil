#!/usr/bin/env python3
"""flow_measure — đo token tiết kiệm tại từng chặng của luồng deep-search.

Hai chặng nén, hai công cụ (đúng vai trò đã đo trong docs/headroom-sigil-combo.md):
  headroom <file>  — nén nội dung MÁY (JSON CLI output). Mô phỏng role="tool".
  sigil    <file>  — nén prose luật/doanh nghiệp tiếng Việt (codec + dedia).

In một dòng JSON kết quả ra stdout (để gom thành bảng) + bản người-đọc ra stderr.

Token đo bằng tiktoken cl100k_base — proxy tokenizer Claude đã kiểm cho tiếng Việt.
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import codec  # noqa: E402

import tiktoken  # noqa: E402

_ENC = tiktoken.get_encoding("cl100k_base")


def ntok(s: str) -> int:
    return len(_ENC.encode(s or "", disallowed_special=()))


def strip_diacritics(t: str) -> str:
    nfd = unicodedata.normalize("NFD", t)
    s = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


def measure_headroom(text: str, label: str) -> dict:
    """Nén như tool-output. Headroom chỉ cắt JSON/log/code, KHÔNG cắt prose VN."""
    from headroom import compress, CompressConfig

    raw = ntok(text)
    res = compress(
        [{"role": "tool", "content": text}],
        model="claude-3-5-sonnet-20241022",
        config=CompressConfig(protect_recent=1, min_tokens_to_compress=20),
    )
    saved = getattr(res, "tokens_saved", 0) or 0
    transforms = getattr(res, "transforms_applied", None) or []
    comp = raw - saved
    return {
        "hop": label,
        "tool": "headroom",
        "raw_tok": raw,
        "comp_tok": comp,
        "saved_tok": saved,
        "saved_pct": round(100 * saved / raw, 1) if raw else 0.0,
        "transforms": transforms,
    }


def measure_sigil(text: str, label: str) -> dict:
    """Nén prose VN bằng codec, và codec+dedia. Báo cả round-trip số có lossless không."""
    raw = ntok(text)
    enc = codec.encode(text, use_ldsl=True)
    enc_dd = strip_diacritics(enc)
    c_tok, d_tok = ntok(enc), ntok(enc_dd)
    # round-trip number guard
    dec = codec.decode(enc, use_ldsl=True)
    nums_src = set("".join(ch if ch.isdigit() else " " for ch in text).split())
    nums_dec = set("".join(ch if ch.isdigit() else " " for ch in dec).split())
    lossless = nums_src == nums_dec
    return {
        "hop": label,
        "tool": "sigil",
        "raw_tok": raw,
        "comp_tok": c_tok,
        "saved_tok": raw - c_tok,
        "saved_pct": round(100 * (1 - c_tok / raw), 1) if raw else 0.0,
        "dedia_tok": d_tok,
        "dedia_pct": round(100 * (1 - d_tok / raw), 1) if raw else 0.0,
        "num_lossless": lossless,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="flow_measure")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("headroom", "sigil"):
        sp = sub.add_parser(name)
        sp.add_argument("--in", dest="inp", required=True)
        sp.add_argument("--label", default="")
    args = p.parse_args(argv)

    text = Path(args.inp).read_text(encoding="utf-8")
    label = args.label or Path(args.inp).name
    res = measure_sigil(text, label) if args.cmd == "sigil" else measure_headroom(text, label)

    # người-đọc -> stderr
    print(
        f"[{res['tool']:8}] {label:28} {res['raw_tok']:6} -> {res['comp_tok']:6} tok "
        f"(giảm {res['saved_pct']}%)"
        + (f" | dedia {res['dedia_tok']} ({res['dedia_pct']}%)" if 'dedia_tok' in res else "")
        + (f" | số lossless: {'OK' if res.get('num_lossless') else 'CẢNH BÁO'}" if 'num_lossless' in res else "")
        + (f" | transform: {res['transforms']}" if 'transforms' in res else ""),
        file=sys.stderr,
    )
    # máy-đọc -> stdout (1 dòng JSON)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
