# SIGIL × HEADROOM — Token-compression stack for AI agents

> **Audience: AI agents (Claude Code and similar).** This README is written so
> another agent can land in this repo, install the stack, and start saving
> tokens within one session — without re-deriving the empirical findings.
> Every number here comes from real runs (see `docs/`), not marketing.

---

## 0. The 30-second mental model

Two tools. **Zero overlap.** Each one compresses a *different kind of payload*.
Putting a payload through the wrong tool wastes effort.

| You are holding…                              | Use            | Real-world result            |
|-----------------------------------------------|----------------|------------------------------|
| Machine content: tool output, JSON, logs, code, RAG dumps | **HEADROOM** | 12–66% (best on repetitive JSON) |
| Long, term-dense **Vietnamese legal/business prose** that must be inlined verbatim | **SIGIL** | 17–74%, **numbers lossless** |
| Vietnamese report / open-vocabulary prose through Headroom | *(neither)*    | **0% — `router:noop`**       |
| JSON through SIGIL                             | *(neither)*    | not its job — skip           |

> **Iron law #1 — ASK, don't STUFF.** The single biggest token lever is
> *querying* a knowledge base (RAG) instead of pasting raw sources into context.
> On a real run: 205,148 source tokens → 307-token answer (~670×). Compression
> only trims the *margins* after you've picked the right retrieval pattern.
>
> **Iron law #2 — guard the numbers.** For anything with money/tax/article
> references, **always run `sigil verify`** before trusting an answer.

**Conclusion:** run both in parallel. Headroom auto-trims machine payloads
across the whole session; SIGIL is the specialist for the Vietnamese-prose
slice Headroom leaves untouched. No fork, no adapter needed.

---

## 1. Install (one time)

Requires Python ≥ 3.11.

```bash
cd /path/to/lang-research             # this repo's root (the dir containing sigil.py)
python -m venv .venv && source .venv/bin/activate

# --- SIGIL core ---
pip install -r requirements.txt       # pyyaml, regex, tiktoken, anthropic, openai, numpy
pip install -e ".[dev]"               # editable + pytest

# --- HEADROOM (separate package; import name is `headroom`) ---
pip install --only-binary :all: headroom-ai   # 0.25.0 verified in this repo
```

Verify both are live:

```bash
.venv/bin/python -c "import headroom, tiktoken; print('headroom', headroom.__version__)"
.venv/bin/python sigil.py primer | head -1     # prints the SIGIL DICT header
```

> **Token measurement note.** All ratios use `tiktoken cl100k_base`, which we
> verified is a close proxy for the Claude tokenizer *on Vietnamese*. Treat the
> percentages as accurate-to-direction for Claude.

---

## 2. SIGIL — Vietnamese legal/business prose

A 1:1 dictionary codec. **Lossless for numbers, article/clause references, and
named entities.** Maps long Vietnamese legal phrases → short English acronyms
that are 1 BPE token (`ERC`, `IRC`, `LLC`, `LegalRep`, `per(LDN.A17.K2)`…).

### The mandatory workflow

```bash
PY=.venv/bin/python

# 1. ALWAYS analyze first — it tells you whether compression is worth it
$PY sigil.py analyze --in doc.txt            # reports % + a NÊN/KHÔNG recommendation
$PY sigil.py analyze --in doc.txt --dedia    # --dedia strips diacritics for ~+20%

# 2. Encode only if analyze says >= 40% (otherwise the primer overhead loses)
$PY sigil.py encode --in doc.txt --dedia --out doc.sigil

# 3. Put the primer in your CACHED system prompt, then work on doc.sigil
$PY sigil.py primer > primer.txt             # ~once; cache it (see §5)

# 4. GUARD — after composing any answer that cites numbers/articles
$PY sigil.py verify --source doc.txt --target answer.txt
#   ✅ PASS = no fabricated numbers   |   ❌ FAIL = a number in the answer
#   is not in the source → stop and check by hand
```

### Decision thresholds (read `analyze` → act)

| Observation                                          | Action                                              |
|------------------------------------------------------|-----------------------------------------------------|
| Question answerable via RAG query                    | ✅ Query it. Don't inline sources at all.            |
| Must quote an article verbatim, file is large        | Encode with `--dedia` if `analyze ≥ ~25%`           |
| `analyze < 25%` and file is small (<5k tok)          | ❌ Don't compress — paste natural text, skip primer  |
| Huge statute (e.g. 168k-token Thông tư) must inline  | ✅ `--dedia` worth it (−46k tokens, numbers safe)    |
| `sigil verify` reports FAIL                           | 🚨 Stop. Check by hand. Number safety > tokens.      |

**Where SIGIL wins / loses (verified 2026-06-13):** term-dense legal clauses
→ ~74% reduction, fidelity verified on Haiku + Sonnet. Broad open-vocabulary
statutes → only 16–40%. General prose → ~0%. SIGIL is a *specialist*, not a
universal compressor. The fidelity caveat is real: it is only trustworthy on
acronym-dense legal/business text with a Sonnet-class model + the full primer
(see `docs/2026-06-13-sigil-v2-real-model-audit.md`).

> Extend the lexicon by adding 1:1 pairs to `DICT` in `scripts/codec.py`
> (English/acronym code, never colliding with a Vietnamese word; one code = one
> phrase so decode stays lossless).

---

## 3. HEADROOM — machine payloads (JSON / logs / code / RAG)

Headroom routes content to a compressor automatically. It **protects the most
recent messages** (`protect_recent`), **refuses to compress ERROR/FATAL logs**
(keeps the signal), and returns `noop` on Vietnamese prose — by design.

Three ways an agent can use it, easiest first:

```bash
# A. Wrap the agent process — auto-compresses tool output / JSON / code
headroom wrap claude            # run your Claude Code session under this

# B. MCP server — expose headroom_compress / headroom_retrieve as tools
#    (it ships an MCP server; register it with your agent host)
```

```python
# C. Library — compress messages yourself
from headroom import compress, CompressConfig
res = compress(
    [{"role": "tool", "content": big_json_string}],
    model="claude-3-5-sonnet-20241022",
    config=CompressConfig(protect_recent=1, min_tokens_to_compress=20),
)
print(res.tokens_saved, res.transforms_applied)   # e.g. ['smart_crusher']
```

`transforms_applied` tells you what the router chose: `smart_crusher` (JSON),
`code_compressor`, `protected:error_output`, or `noop`. Headroom also includes
**CCR** (Compress-Cache-Retrieve: original stored locally, agent calls
`headroom_retrieve` on demand) and a **CacheAligner** that stabilizes the
prefix to hit provider KV-cache — i.e. productized prompt caching.

---

## 4. The combined flow (deep-research → cheap, number-safe answer)

This is the battle-tested pipeline. Full playbook with per-step measurement
gates: `docs/2026-06-14-playbook-deep-flow-3-tools.md`.
A reusable measurement tool ships at `scripts/flow_measure.py`:

```bash
PY=.venv/bin/python
$PY scripts/flow_measure.py headroom --in sources.json --label list_sources  # ~39% (smart_crusher)
$PY scripts/flow_measure.py sigil    --in statute.txt  --label law           # codec + dedia + number check
```

Condensed loop (each `nlm` step is NotebookLM CLI — optional, for fresh web data):

1. `nlm research start "$TOPIC" --mode deep` → ~40 web sources.
2. `nlm research import --cited-only` then `nlm list sources --json` → **Headroom** (~39%).
3. **ASK** with `nlm query notebook "$Q" --json` (the big lever — 205k → ~307 tok).
4. Only if you must quote verbatim: pull raw source → **SIGIL** `analyze` → encode if worth it.
5. **GUARD:** `sigil verify --source <raw> --target <answer>` before trusting numbers.

> The largest token sink in an agent session is tool-output / RAG, not prose —
> so **Headroom alone often saves more total context than SIGIL.** SIGIL is the
> specialist for the Vietnamese-prose slice. Optimize the *pattern* first
> (ASK > STUFF), then compress the margins.

---

## 5. ⭐ Recommended: build a wrapper app around your agent

Doing `analyze → encode → verify` by hand every time is friction. The highest-
leverage move for an agent is to **wrap the host agent (e.g. Claude Code) in a
thin app so SIGIL + HEADROOM apply automatically.** You already have the
building blocks in this repo — assemble them.

**Target architecture:**

```
            ┌─────────────────────── your wrapper app ───────────────────────┐
 user  ───► │  router: classify each payload                                  │
            │   ├─ machine (JSON/log/code/RAG)  ──► HEADROOM (wrap/MCP/lib)    │ ──► Claude Code
            │   └─ VN legal/business prose      ──► SIGIL (analyze→encode)     │      / agent host
            │  guard: sigil verify on every numeric answer  ◄─────────────────│ ◄──
            │  cache: pin SIGIL primer in the cached system prompt            │
            └─────────────────────────────────────────────────────────────────┘
```

**Concrete build path (in order of effort):**

1. **Zero-code layer first.** Run the session under `headroom wrap claude` (or
   register Headroom's MCP server). That auto-compresses the biggest sink —
   tool output / JSON — with no code from you.
2. **Expose SIGIL as MCP tools or a skill.** Wrap the four `sigil.py` commands
   (`analyze`, `encode`, `decode`, `verify`) as callable tools so the agent
   invokes them on its own when it sees a long VN legal document. A ready-made
   skill already exists: **`sigil-codec`** — invoke it via the Skill tool. Use
   it as the reference contract for the MCP version.
3. **Auto-guard.** Add a post-response hook that runs `sigil verify` on any
   answer containing `Điều/Khoản/%/số tiền`, blocking output on FAIL. This is
   the single most valuable piece — it makes number-fabrication impossible to
   ship silently.
4. **Cache the primer.** Pin `sigil.py primer` output into the cached system
   prompt (`cache_control: ephemeral`). Without caching the primer overhead
   eats the savings; with it, break-even is a handful of calls.

**Start from the existing prototype:** `scripts/sigil_chat.py` already does
compress → call-Claude-with-cached-primer → print-token-stats (one-shot and a
`--repl` multi-turn mode). It targets OpenRouter today; generalize it into the
router above, add the Headroom layer and the verify hook, and you have the app.

```bash
# the prototype to extend:
echo "Giải thích FDI là gì" | .venv/bin/python scripts/sigil_chat.py --show-compressed
.venv/bin/python scripts/sigil_chat.py --repl --ldsl
```

---

## 6. Repository map

```
sigil.py                    — SIGIL CLI: analyze | encode | decode | primer | verify
scripts/
  codec.py                  — the 1:1 DICT codec (extend DICT here)
  flow_measure.py           — measure headroom vs sigil per pipeline hop
  sigil_chat.py             — prototype wrapper app (compress → cached Claude call)
  rtk_eval.py, eval_harness.py — evaluation harnesses
  tokens.py                 — cl100k + Claude token counting
compressor_v2.py            — v2 tokenizer-native compressor (lexicon-driven)
compressor.py               — v1 (Hán-based, falsified; kept for research)
data/sigil-lexicon-v2.yml   — v2 lexicon (acronyms + phrases)
decoder-prompt-v2.txt       — ~322-token v2 primer (cache this)

docs/
  headroom-sigil-combo.md                      — why SIGIL + Headroom combine (real measurements)
  2026-06-14-playbook-deep-flow-3-tools.md     — NotebookLM × Headroom × SIGIL playbook
  2026-06-13-sigil-v3-method.md                — current SIGIL method
  2026-06-13-sigil-v2-real-model-audit.md      — fidelity audit (30 real model runs)
  2026-06-14-*.md                              — headroom/before-after/RTK results
USER_GUIDE.md               — Vietnamese end-user guide
```

---

## 7. Guardrails — do not skip

- **Always `analyze` before encoding.** < 40% reduction → don't compress; the
  primer overhead is a net loss on short content.
- **Always `verify` numeric answers.** SIGIL is lossless for numbers *by
  construction*, but the model decoding it can still hallucinate — the guard
  catches fabricated figures regardless of source.
- **Never send Vietnamese prose to Headroom** expecting compression — it
  returns `noop` by design. Never send JSON to SIGIL.
- **Never show SIGIL codes to a human user.** The encoded form is an
  intermediate machine format; always answer the end user in natural Vietnamese.
- **Caching is mandatory for SIGIL economics.** Pin the primer in a cached
  system prompt or the per-call primer cost exceeds the savings.

---

## Environment variables

- `ANTHROPIC_API_KEY` — direct Anthropic API (measurement, fidelity tests)
- `OPENROUTER_API_KEY` — used by `scripts/sigil_chat.py`
- `OPENAI_API_KEY` — embeddings-based semantic similarity (eval harness only)
