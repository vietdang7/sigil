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
