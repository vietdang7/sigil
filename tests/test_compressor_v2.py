"""Tests for compressor_v2 — tokenizer-native VN compression."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from compressor import Profile
from compressor_v2 import (
    LexiconV2,
    apply_bpe_aliasing,
    asymmetric_dediacritic,
    apply_ldsl,
    compress_v2,
)


LEX_PATH = "data/sigil-lexicon-v2.yml"
PROF_PATH = "data/sigil-profiles-v1.yml"


def _assets():
    return LexiconV2.from_file(LEX_PATH), Profile.from_file(PROF_PATH, "general")


# ============================================================================
# LexiconV2 loading
# ============================================================================

def test_lexicon_v2_loads():
    lex = LexiconV2.from_file(LEX_PATH)
    assert lex.version == "2.0"
    assert len(lex.phrase_map) > 20, f"expected > 20 phrase entries, got {len(lex.phrase_map)}"
    assert len(lex.word_map) > 20
    assert "của" in lex.dediacritic_function_words
    assert "cổ phần" in lex.dediacritic_anchors


def test_lexicon_v2_longest_first():
    lex = LexiconV2.from_file(LEX_PATH)
    # First phrase should be longer than last
    assert len(lex.phrase_map[0][0]) >= len(lex.phrase_map[-1][0])


# ============================================================================
# BPE Aliasing (M2)
# ============================================================================

def test_bpe_alias_multiword_phrase():
    lex, _ = _assets()
    out = apply_bpe_aliasing("Giấy chứng nhận đăng ký doanh nghiệp", lex)
    assert "ERC" in out


def test_bpe_alias_preserves_unknown():
    lex, _ = _assets()
    out = apply_bpe_aliasing("xyzzy unknown text", lex)
    assert "xyzzy" in out


def test_bpe_alias_case_insensitive():
    lex, _ = _assets()
    out_upper = apply_bpe_aliasing("LUẬT DOANH NGHIỆP", lex)
    assert "LDN" in out_upper


def test_bpe_alias_legal_rep():
    lex, _ = _assets()
    out = apply_bpe_aliasing("người đại diện theo pháp luật", lex)
    assert "LegalRep" in out


def test_bpe_alias_fdi():
    lex, _ = _assets()
    out = apply_bpe_aliasing("doanh nghiệp có vốn đầu tư nước ngoài", lex)
    assert "FDI_Ent" in out


# ============================================================================
# Asymmetric De-diacriticization (M3)
# ============================================================================

def test_dediacritic_function_words():
    lex, _ = _assets()
    out = asymmetric_dediacritic("của tôi đã thấy", lex)
    assert "cua" in out
    assert "toi" in out
    assert "da" in out


def test_dediacritic_preserves_anchors():
    lex, _ = _assets()
    out = asymmetric_dediacritic("cổ phần của tôi", lex)
    assert "cổ phần" in out  # anchor preserved
    assert "cua" in out      # function word stripped


def test_dediacritic_preserves_unknown_words():
    lex, _ = _assets()
    out = asymmetric_dediacritic("Anthropic Belo xyzzy", lex)
    assert "Anthropic" in out  # proper noun untouched
    assert "Belo" in out


def test_dediacritic_empty():
    lex, _ = _assets()
    assert asymmetric_dediacritic("", lex) == ""


# ============================================================================
# L-DSL (Method 1) — legal reference transform
# ============================================================================

def test_ldsl_law_reference():
    out = apply_ldsl("theo quy định tại Khoản 2 Điều 12 Luật Doanh nghiệp")
    assert "per(LDN.Art12.2)" in out


def test_ldsl_ldt_reference():
    out = apply_ldsl("căn cứ quy định tại Khoản 1 Điều 5 Luật Đầu tư")
    assert "per(LDT.Art5.1)" in out


def test_ldsl_article_only():
    out = apply_ldsl("tại Điều 10 Luật Doanh nghiệp")
    assert "per(LDN.Art10)" in out


def test_ldsl_no_match_unchanged():
    text = "doanh nghiệp hoạt động theo quy định"
    assert apply_ldsl(text) == text  # no law reference pattern


# ============================================================================
# Full pipeline (e2e)
# ============================================================================

def test_e2e_business_fdi():
    lex, prof = _assets()
    src = "Doanh nghiệp có vốn đầu tư nước ngoài phải xin cấp Giấy chứng nhận đăng ký đầu tư và Giấy chứng nhận đăng ký doanh nghiệp."
    out = compress_v2(src, lex, prof)
    # Both ERC and IRC should appear
    assert "FDI_Ent" in out or "doanh nghiệp có vốn" in out.lower()
    assert "IRC" in out
    assert "ERC" in out


def test_e2e_preserves_numbers():
    lex, prof = _assets()
    src = "tại Khoản 2 Điều 12"
    out = compress_v2(src, lex, prof)
    assert "2" in out and "12" in out


def test_e2e_preserves_code_fence():
    lex, prof = _assets()
    src = "phân tích này:\n```python\ndef f(): pass\n```\nvà sửa"
    out = compress_v2(src, lex, prof)
    assert "```python\ndef f(): pass\n```" in out


def test_e2e_ldsl_reference():
    lex, prof = _assets()
    src = "theo quy định tại Khoản 2 Điều 12 Luật Doanh nghiệp, nếu công ty có 2 LegalRep"
    out = compress_v2(src, lex, prof, use_ldsl=True)
    assert "per(LDN.Art12.2)" in out


def test_e2e_empty_input():
    lex, prof = _assets()
    assert compress_v2("", lex, prof) == ""


# ============================================================================
# CLI smoke test
# ============================================================================

def test_cli_v2_compress(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("Giấy chứng nhận đăng ký doanh nghiệp", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "compressor_v2.py", "compress", "--in", str(inp), "--stats"],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0, f"CLI failed: {r.stderr}"
    assert "ERC" in r.stdout
    assert "ratio" in r.stderr.lower()


def test_cli_v2_ldsl_flag(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("theo quy định tại Khoản 2 Điều 12 Luật Doanh nghiệp", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "compressor_v2.py", "compress", "--in", str(inp), "--ldsl"],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0, f"CLI failed: {r.stderr}"
    assert "per(LDN.Art12.2)" in r.stdout
