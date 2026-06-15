#!/usr/bin/env python3
"""
RTK empirical evaluation harness.

Measures token savings of `rtk`-wrapped commands vs raw commands, using the
cl100k tokenizer (the user's verified Claude proxy). Runs each case N times to
check determinism/variance. Also runs RTK on Vietnamese legal prose to test
whether its technique transfers to the SIGIL use case.

Usage: .venv/bin/python scripts/rtk_eval.py [N_RUNS]
"""
import subprocess
import sys
import json
import tiktoken

ENC = tiktoken.get_encoding("cl100k_base")
REPO = "/Users/vietdang/lang-research"


def ntok(s: str) -> int:
    return len(ENC.encode(s or "", disallowed_special=()))


def run(cmd, shell=True):
    """Run a command, return combined stdout+stderr as text."""
    try:
        p = subprocess.run(
            cmd, shell=shell, cwd=REPO, capture_output=True, text=True, timeout=180
        )
        return (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return "<<TIMEOUT>>"
    except Exception as e:
        return f"<<ERROR: {e}>>"


# (label, raw_command, rtk_command, category)
CASES = [
    # ---- Angle A: dev/agent session — RTK home turf ----
    ("ls dir",          "ls -la",                          "rtk ls .",                       "fs"),
    ("find *.py",       "find . -name '*.py' -not -path './.venv/*' -not -path './.git/*'",
                        "rtk find . -name '*.py'",                                            "fs"),
    ("read py (compressor.py)", "cat compressor.py",       "rtk read compressor.py",         "read-default"),
    ("read py minimal",         "cat compressor.py",       "rtk read compressor.py --level minimal", "read-min"),
    ("read py aggressive",      "cat compressor.py",       "rtk read compressor.py --level aggressive", "read-agg"),
    ("read py ultra",           "cat compressor.py",       "rtk read compressor.py --ultra-compact", "read-ultra"),
    ("git status",      "git status",                      "rtk git status",                 "git"),
    ("git log -20",     "git log -20",                     "rtk git log -20",                "git"),
    ("git show HEAD",   "git show HEAD",                   "rtk git show HEAD",              "git"),
    ("git diff HEAD~3", "git diff HEAD~3 -- .",            "rtk git diff HEAD~3 -- .",       "git"),
    ("grep token",      "grep -rn 'token' --include='*.py' .",
                        "rtk grep token . -t py",                                             "grep"),
    ("json probe_big",  "cat data/probe_big.json",         "rtk json data/probe_big.json",   "json"),
    ("json keys-only",  "cat data/probe_big.json",         "rtk json data/probe_big.json --keys-only", "json"),
    ("pytest",          ".venv/bin/python -m pytest -q",   "rtk test .venv/bin/python -m pytest -q", "test"),

    # ---- Angle B: Vietnamese legal prose — SIGIL's domain ----
    ("VN read default",   "cat data/user_doc_pit.txt",     "rtk read data/user_doc_pit.txt",                "vn-prose"),
    ("VN read minimal",   "cat data/user_doc_pit.txt",     "rtk read data/user_doc_pit.txt --level minimal", "vn-prose"),
    ("VN read aggressive","cat data/user_doc_pit.txt",     "rtk read data/user_doc_pit.txt --level aggressive", "vn-prose"),
    ("VN read ultra",     "cat data/user_doc_pit.txt",     "rtk read data/user_doc_pit.txt --ultra-compact", "vn-prose"),
]


def main():
    n_runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    print(f"# RTK empirical eval — {n_runs} runs/case — tokenizer cl100k (Claude proxy)\n")

    results = []
    for label, raw_cmd, rtk_cmd, cat in CASES:
        raw_tok_runs, rtk_tok_runs = [], []
        raw_out = rtk_out = ""
        for _ in range(n_runs):
            raw_out = run(raw_cmd)
            rtk_out = run(rtk_cmd)
            raw_tok_runs.append(ntok(raw_out))
            rtk_tok_runs.append(ntok(rtk_out))
        raw_t = sum(raw_tok_runs) / len(raw_tok_runs)
        rtk_t = sum(rtk_tok_runs) / len(rtk_tok_runs)
        saving = (1 - rtk_t / raw_t) * 100 if raw_t > 0 else 0.0
        stable_raw = len(set(raw_tok_runs)) == 1
        stable_rtk = len(set(rtk_tok_runs)) == 1
        results.append({
            "label": label, "category": cat,
            "raw_tokens": round(raw_t, 1), "rtk_tokens": round(rtk_t, 1),
            "saving_pct": round(saving, 1),
            "stable": stable_raw and stable_rtk,
            "raw_runs": raw_tok_runs, "rtk_runs": rtk_tok_runs,
            "rtk_sample": rtk_out[:280],
        })
        flag = "" if (stable_raw and stable_rtk) else "  [VARIES]"
        print(f"{label:24s} raw={raw_t:8.0f}  rtk={rtk_t:8.0f}  save={saving:6.1f}%{flag}")

    with open(f"{REPO}/data/rtk_eval_results.json", "w") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nWrote data/rtk_eval_results.json")


if __name__ == "__main__":
    main()
