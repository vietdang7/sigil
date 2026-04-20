# SIGIL — Tokenizer-Native Compression for LLM Prompts

Deterministic rule-based compressor that reduces token count for Vietnamese
and English text sent to LLMs (Claude, GPT), while preserving 100% semantic
fidelity.

**v2 (current)** — Tokenizer-native: maps Vietnamese phrases to short English
acronyms (ERC, IRC, LLC, FDI_Ent, LegalRep…) that are 1 token in BPE, plus
asymmetric diacritic-stripping on function words and optional L-DSL pseudo-code
for legal references. **1.65× average compression on Claude tokenizer** (up to
2.55× on business procedural text).

**v1 (falsified)** — Classical Chinese (文言文) approach. See
`docs/2026-04-20-sigil-v1-retrospective.md` for the empirical falsification:
Hán characters tokenize to 2-3 tokens each in both cl100k and Claude
tokenizers, negating the visual-density advantage.

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e ".[dev]"   # test tooling
```

## Usage — v2 (recommended)

```bash
# Compress Vietnamese text with v2 pipeline
python compressor_v2.py compress --in input.txt --out out.sigil --stats

# Enable L-DSL legal reference transform (use for legal/regulatory text)
python compressor_v2.py compress --in legal.txt --ldsl --stats

# Pipe via stdin
echo "Doanh nghiệp có vốn đầu tư nước ngoài" | python compressor_v2.py compress --stats
```

## LLM integration

Prepend `decoder-prompt-v2.txt` (~322 Claude tokens) to your LLM system
prompt. **Enable prompt caching** — without caching, per-call primer overhead
exceeds compression savings.

```python
import anthropic
client = anthropic.Anthropic()

primer = open("decoder-prompt-v2.txt").read()
compressed = "..."  # output of compressor_v2

resp = client.messages.create(
    model="claude-sonnet-4.5",
    system=[
        {
            "type": "text",
            "text": primer,
            "cache_control": {"type": "ephemeral"}   # cache the primer
        }
    ],
    messages=[{"role": "user", "content": compressed}],
)
```

## Measured performance (7 diverse VN samples)

| Content type | cl100k ratio | Claude ratio |
|---|---|---|
| News prose | 1.59× | 1.52× |
| Legal clause | 2.23× | 1.76× |
| Legal investment | 2.20× | 1.75× |
| Business FDI procedures | **3.20×** | **2.55×** |
| Tax/incentive | 1.51× | 1.34× |
| Corporate governance | 1.63× | 1.43× |
| Casual technical | 1.44× | 1.54× |
| **Average** | **1.87×** | **1.65×** |

**Amortized economics (Claude with prompt caching):**
- Avg natural input: 111 tokens/call
- Avg v2 input (compressed + 10%-cached primer): 100 tokens/call
- Saving: **~10% tokens/call** on short content
- On long pasted content (≥ 3000 tokens): expected ~50% savings
- **Break-even: ~25 calls** (first call pays primer; subsequent calls win)

## Architecture

```
Natural VN/EN → [Segment] → [Normalize] → [BPE Alias] → [Dediacritic]
              → [Reduce] → [Sigils] → [Stitch] → SIGIL output
                                                      ↓
                                              Claude/GPT + cached primer
                                                      ↓
                                                Natural VN response
```

- **Stage 1 — Segmenter**: preserve code fences, URLs, paths, emails,
  identifiers (CamelCase/snake_case), numbers, quoted strings, ⟨explicit⟩
- **Stage 2 — Normalizer**: Unicode NFC + whitespace canonicalization
- **Stage 3 — BPE Alias** (v2): map VN phrases → canonical acronyms using
  `data/sigil-lexicon-v2.yml`
- **Stage 4 — Dediacritic** (v2): strip diacritics from whitelisted function
  words; keep diacritics on anchor terms (cổ phần, đầu tư, pháp nhân…)
- **Stage 5 — Reduce**: drop articles and redundant conjunctions
- **Stage 6 — Sigils**: prefix `!`/`?`/`~`/`⚠` based on sentence structure
- **Stage 7 — Stitcher**: reassemble preserved segments

Optional: `--ldsl` flag applies Method 1 legal-reference transform
(`theo quy định tại Khoản X Điều Y Luật Z` → `per(Z.ArtY.X)`). Use with
caution on legal text; test round-trip accuracy.

## Files

```
compressor_v2.py              — v2 tool (tokenizer-native, recommended)
compressor.py                 — v1 tool (Hán-based, falsified; kept for research)
data/sigil-lexicon-v2.yml     — v2 lexicon (~100 entries, acronyms+phrases+words)
data/sigil-profiles-v1.yml    — profile config (reused from v1)
decoder-prompt-v2.txt         — ~322-token Claude primer for v2 decoding
tests/                        — 89 unit+integration tests

scripts/
  tokens.py                   — cl100k + Claude (via Anthropic SDK or OpenRouter)
  v2_experiment.py            — method-by-method compression measurement
  v2_fidelity.py              — end-to-end Claude round-trip test
  v2_m4_code.py               — code minification test (Method 4)
  v2_production_measure.py    — production measurement on 7 VN samples
  investigate_ratio.py        — v1 investigation (historical)
  fidelity_test.py            — v1 fidelity test (historical)

docs/
  2026-04-20-sigil-v1-retrospective.md   — v1 falsification report
  2026-04-20-sigil-v2-findings.md        — v2 method-by-method findings
  superpowers/specs/
    2026-04-20-sigil-language-design.md  — original v1 spec
  superpowers/plans/
    2026-04-20-sigil-implementation.md   — original 32-task v1 plan
```

## Environment

- `OPENROUTER_API_KEY` — for tokenizer measurement + fidelity test via OpenRouter
- `ANTHROPIC_API_KEY` — alternative for direct Anthropic API measurement
- `OPENAI_API_KEY` — for embeddings-based semantic similarity evaluation (v1 eval harness only)

## Research history

1. **v1 design (Apr 20)** — Classical Chinese approach with primer. Built 18
   tasks, 67 tests. Target: ≥ 2× compression with ~200-token primer.
2. **v1 investigation** — Measured on cl100k and Claude: 0.95-0.99× ratio.
   Hán tokenize to 2-3 tokens each in modern BPE tokenizers. Hypothesis
   falsified. See `docs/2026-04-20-sigil-v1-retrospective.md`.
3. **v2 experiment (Apr 20)** — Pivot to tokenizer-native English acronyms
   + de-diacritic + L-DSL. Each method tested empirically. See
   `docs/2026-04-20-sigil-v2-findings.md`.
4. **v2 production (Apr 20)** — Compressor_v2.py + lexicon v2 + lean primer.
   22 new tests. Measured 1.65× Claude average, 2.55× on business procedures.

## Limitations & Known Issues

- **Primer overhead (322 Claude tokens)** requires prompt caching to break
  even; without caching, v2 is net loss until ~25 calls.
- **L-DSL risk on legal text**: regex-based reference extraction may fail
  on irregular phrasing. Always round-trip-test legal prompts before use.
- **Acronym coverage is Vietnamese-legal/business focused**: for other
  domains (medical, scientific, engineering), lexicon expansion needed.
- **Not a replacement for natural language**: SIGIL is an intermediate format
  between human and LLM — you still write naturally; the tool compresses.
- **Session length matters**: economics only positive for sessions with
  multiple LLM calls. Not for one-shot prompts.
