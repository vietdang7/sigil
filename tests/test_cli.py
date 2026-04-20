# tests/test_cli.py
import subprocess
import sys


def test_cli_shows_help():
    r = subprocess.run(
        [sys.executable, "compressor.py", "--help"],
        cwd="/Users/vietdang/lang-research",
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    assert "compress" in r.stdout


def test_cli_compress_echoes_for_empty_rules(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("hello", encoding="utf-8")
    r = subprocess.run(
        [
            sys.executable, "compressor.py", "compress",
            "--in", str(inp),
        ],
        cwd="/Users/vietdang/lang-research",
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    # Until compression logic lands, we just expect it to echo input.
    assert "hello" in r.stdout


def test_cli_stats_flag(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("please analyze the function", encoding="utf-8")
    out = tmp_path / "out.txt"
    r = subprocess.run(
        [
            sys.executable, "compressor.py", "compress",
            "--in", str(inp), "--out", str(out), "--stats",
        ],
        cwd="/Users/vietdang/lang-research",
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    # Stats go to stderr — check it mentions ratio/tokens.
    assert "tokens" in r.stderr.lower() and "ratio" in r.stderr.lower()


def test_cli_warns_on_legal_density(tmp_path):
    inp = tmp_path / "law.txt"
    inp.write_text(
        "The party shall hereby agree. Pursuant to Section 4, "
        "whereas herein the aforementioned clause notwithstanding.",
        encoding="utf-8",
    )
    r = subprocess.run(
        [sys.executable, "compressor.py", "compress", "--in", str(inp)],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0
    assert "legal" in r.stderr.lower()


def test_cli_does_not_warn_on_non_legal(tmp_path):
    inp = tmp_path / "prose.txt"
    inp.write_text("please analyze the function", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "compressor.py", "compress", "--in", str(inp)],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0
    assert "legal" not in r.stderr.lower()


def test_cli_trace_emits_per_stage_info(tmp_path):
    inp = tmp_path / "in.txt"
    inp.write_text("please analyze the function", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "compressor.py", "compress", "--in", str(inp), "--trace"],
        cwd="/Users/vietdang/lang-research",
        capture_output=True, text=True,
    )
    assert r.returncode == 0
    lower = r.stderr.lower()
    # Each stage name should appear at least once.
    for stage in ("segment", "normalize", "substitute", "reduce", "stitch"):
        assert stage in lower, f"missing stage '{stage}' in trace stderr"
