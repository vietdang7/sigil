# SIGIL — Token-Efficient Compression Language for LLMs

Deterministic rule-based compressor that transforms natural Vietnamese/English
prose into a dense target format (Classical Chinese + logic symbols + preserved
code/identifiers) that LLMs read with near-native understanding.

See `docs/superpowers/specs/2026-04-20-sigil-language-design.md` for the full spec.

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e ".[dev]"  # test tooling (pytest)
```

## Usage

```bash
# Compress input
python compressor.py compress --in input.txt --out out.sigil --stats

# Run evaluation
ANTHROPIC_API_KEY=sk-... OPENAI_API_KEY=sk-... \
  python scripts/eval.py --corpus test-corpus/ --out results/
```

## Environment

- `ANTHROPIC_API_KEY` — for Claude calls in evaluation (task fidelity judge)
- `OPENAI_API_KEY` — for embeddings (semantic equivalence)
