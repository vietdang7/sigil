# SIGIL — A Token-Efficient Compression Language for LLM Input

**Design spec v1 · 2026-04-20**

## 1. Scope & success contract

### 1.1 What SIGIL is

SIGIL is a deterministic rule-based compression format and accompanying compressor tool. It takes natural language input (Vietnamese, English, or mixed) and emits a dense target format — **SIGIL text** — that modern LLMs (Claude, GPT) can read with near-native understanding while consuming significantly fewer input tokens.

The user writes prompts/documents in natural language. The compressor transforms them into SIGIL text before they reach the LLM. A small `decoder-prompt` (~200 tokens, prepended once per session — typically cached) teaches the LLM SIGIL's sigils and core lexicon.

### 1.2 What SIGIL is not

- **Not a replacement for natural human language.** SIGIL exists only as an intermediate format between human input and LLM consumption.
- **Not a learning burden on the user.** The user continues writing Vietnamese/English naturally; the compressor tool does the transformation.
- **Not a neural / ML compressor.** SIGIL v1 is 100% deterministic: regex + dictionary + YAML rules. No LLM calls, no training.
- **Not optimized for legal / medical / creative / scientific content in v1.** See §4.3 (Profile architecture) and §9 (Roadmap) for v2 plans.

### 1.3 Success contract ("100% fidelity" — operational definition)

Let `P` be an input prompt, `SIGIL(P)` its compressed form, and `LLM(x)` the response of Claude/GPT to prompt `x` (with SIGIL decoder primer prepended to system prompt).

SIGIL v1 is considered successful if across a test corpus of ≥ 30 prompt pairs:

| Metric | Method | Target |
|---|---|---|
| **Compression ratio** | `tokens(P) / tokens(SIGIL(P))` using Claude tokenizer | ≥ 2.0× mean, ≥ 1.5× p10 |
| **Task fidelity** | Judge `LLM(SIGIL(P))` against ground-truth task rubric | ≥ 95% task-correct |
| **Semantic equivalence** | `cosine( embed(LLM(P)), embed(LLM(SIGIL(P))) )` | ≥ 0.90 mean, ≥ 0.80 per pair |

Falling below any threshold on hold-out tests means v1 did not meet contract.

### 1.4 In scope (v1)

- Compression of English and Vietnamese prose
- Code-aware preservation (code blocks pass through verbatim)
- Document structure preservation (headings, paragraphs, lists)
- Prompt/instructional text compression
- Basic long-context document compression

### 1.5 Out of scope (v1 — see §9 Roadmap for v2+)

- Legal/medical/scientific/creative content profiles (detector-only warning in v1)
- Multi-turn conversation history compression
- Fine-tuned LLM for native SIGIL understanding
- Streaming / incremental compression
- Lossy modes with user-configurable fidelity trade-offs

## 2. Target format grammar

### 2.1 Character set and rationale

SIGIL text is Unicode. Four character classes:

| Class | Examples | Reason |
|---|---|---|
| Classical Chinese (文言文) | 析, 釋, 檢, 修 | 1 token in most modern LLM tokenizers; semantically dense |
| Unicode mathematical/logical operators | →, ∧, ∨, ¬, ∀, ∃, ∈ | 1 token typically; unambiguous logic |
| ASCII punctuation / ASCII letters | `!`, `?`, `@`, `§` | Sigils and preserved identifiers |
| Structural brackets | `⟨ ⟩`, `⌊ ⌋`, `⟪ ⟫` | Scope delimiters |

### 2.2 Sentence-level sigils (first non-whitespace character)

| Sigil | Meaning |
|---|---|
| `!` | Imperative / command |
| `?` | Question |
| `.` | Declarative (default, usually omitted) |
| `~` | Hedge / uncertain |
| `⚠` | Warning / critical |
| `∵` | Because / reason-for-prior |
| `∴` | Therefore / conclusion |
| `¶` | Paragraph break |

### 2.3 Logic and relational operators (infix)

| Operator | Meaning |
|---|---|
| `→` | Implies / if-then |
| `↔` | Iff / equivalent |
| `∧` | And |
| `∨` | Or |
| `¬` | Not |
| `∀` | Universal (every / for-all) |
| `∃` | Existential (some / there-exists) |
| `∈` | In / member-of |
| `⊂` | Subset / part-of |
| `=` `≠` `≈` | Is / isn't / like |
| `<` `>` `≤` `≥` | Comparisons |
| `+` `−` | With / without |

### 2.4 Scope and preservation delimiters

| Delimiter | Meaning |
|---|---|
| `⟨ x ⟩` | Literal preserve (proper noun, quoted text, number context) |
| `⌊ x ⌋` | Code block passthrough |
| `⟪ x ⟫` | Section / document block |
| `" x "` | Direct quote |
| `{ x }` | Group / sub-expression |
| `@x` | At reference (e.g., `@L42` = line 42, `@f` = function f) |
| `§N` | Anaphoric reference to Nth entity in scope |

### 2.5 Modal and temporal markers

| Marker | Meaning |
|---|---|
| `需` | Need / require |
| `能` | Can / able |
| `應` | Should / ought |
| `必` | Must |
| `勿` | Must-not / forbidden |
| `⏴` `⏵` | Before / after |
| `◦` | Now |
| `∞` | Always / forever |
| `⊥` | Null / none |

### 2.6 Quantitative markers

| Marker | Meaning |
|---|---|
| `#` | Count / number-of |
| `%` | Percent |
| `×` | Times / multiply |
| `Δ` | Change / delta |

### 2.7 Structural rules

- **Word order**: SVO preserved from source to ease LLM parsing.
- **Topic marker**: `⊣topic` at sentence start for long prose with stable topic.
- **Clause separators**: `;` strong break, `·` weak break.
- **Negation**: prefix `¬` or Classical Chinese `非` depending on context.
- **Mixed script allowed**: Latin identifiers + Hán content + symbols freely combined.

## 3. Lexicon strategy

### 3.1 Three-tier lexicon (~150–250 symbols total)

**Tier 1 — Core verbs (target 50–100):**
Top-frequency action words. Examples:
`析` analyze · `釋` explain · `檢` check · `修` fix · `創` create · `刪` delete · `問` ask · `答` answer · `示` show · `試` test · `讀` read · `寫` write · `尋` find · `列` list · `較` compare · `優` optimize · `善` improve · `編` compile · `運` run · `造` build · `佈` deploy

**Tier 2 — Core nouns (target 50–100):**
`函` function · `碼` code · `文` text · `檔` file · `錯` error · `因` cause · `果` result · `行` line · `列` column · `型` type · `值` value · `者` user · `務` task · `夾` folder · `數` data · `系` system

**Tier 3 — Connectors / modals (target 30–50):**
`∧ ∨ ¬ → ↔ ∀ ∃ ∈ ⊂` (symbols)
`若` if · `則` then · `∵ 因` because · `∴ 故` therefore · `時` when · `處` where · `之` of · `其` its · `此` this · `彼` that · `需` need · `能` can · `應` should · `必` must · `勿` must-not

### 3.2 Preservation (never substituted)

- Proper nouns (names of people, places, companies, products)
- Numbers and dates (exact, including currency and units)
- Technical identifiers (function names, file paths, URLs, API endpoints, CLI flags, env variables)
- Code blocks (fenced or detected by syntax)
- Quoted strings
- [v2] Domain-specific terminology when profile-detected

### 3.3 Lexicon file format (data-driven)

```yaml
# sigil-lexicon-v1.yml
meta:
  version: "1.0"
  tokenizer_reference: "claude-tokenizer"

verbs:
  - sigil: 析
    en: [analyze, examine, study, inspect]
    vi: [phân tích, xem xét, nghiên cứu]
    notes: "general analytic action"
  - sigil: 釋
    en: [explain, describe, clarify, elucidate]
    vi: [giải thích, mô tả, làm rõ]
    notes: "verbal clarification"
  # ... ~50-100 entries

nouns:
  - sigil: 函
    en: [function, method, procedure]
    vi: [hàm, phương thức]

modals:
  - sigil: 必
    en: [must, have to, required to]
    vi: [phải, bắt buộc]

idioms:
  # multi-word phrases (longest-match compressed first)
  - sigil: "!試"
    en: ["write a test", "add a test"]
    vi: ["viết test", "thêm test"]

preserve_patterns:
  - { name: "camelCase",  pattern: '\\b[a-z]+[A-Z][a-zA-Z]+\\b' }
  - { name: "snake_case", pattern: '\\b[a-z]+_[a-z_]+\\b' }
  - { name: "inline_code",pattern: '`[^`]+`' }
  - { name: "number",     pattern: '\\d+(\\.\\d+)?' }
  - { name: "url",        pattern: 'https?://\\S+' }
```

### 3.4 Bilingual canonicalization

Vietnamese and English sources compress to the same SIGIL form.
`phân tích hàm` = `analyze the function` = `析函`.
SIGIL output is canonical — only one form per meaning.

### 3.5 Selection criteria for lexicon entries

A candidate word enters the lexicon only if:

1. **Frequency**: occurs in top 500 content words of the natural prose corpus (English + Vietnamese combined, proper nouns and numbers excluded).
2. **Unambiguity**: Classical Chinese target has a clean dominant meaning — multi-sense candidates are rejected or assigned to disambiguated sub-sigils.
3. **Round-trip test**: Claude and GPT correctly translate `sigil → natural` ≥ 95% of the time on 20 probe prompts.

## 4. Preservation rules + profile architecture

### 4.1 Hard preservation rules (all profiles)

Applied before any substitution. Never overridden:

- Fenced code blocks (` ```...``` `, `~~~...~~~`)
- Inline code (`` `...` ``)
- URLs (`https?://...`)
- File paths (unix `/x/y/z`, windows `C:\x`)
- Email addresses
- Numbers, dates, currency amounts
- Identifiers: CamelCase, snake_case, kebab-case, `dot.path.notation`
- Quoted strings (`"..."`, `'...'`)
- User-explicit preservation `⟨...⟩`

### 4.2 Profile system

`sigil-profiles-v1.yml`:

```yaml
profiles:
  general:
    description: "General-purpose prose + code compression (v1 default)"
    substitute_tier1_verbs: true
    substitute_tier2_nouns: true
    substitute_tier3_modals: true
    aggressive_article_drop: true       # drop a/an/the
    aggressive_conjunction_drop: true   # drop redundant "that", conjunctions
    preserve_capitalized_multiword: false
    warn_on_legal_indicators: true      # v1: detector-only warning
    legal_density_threshold: 2          # warn if ≥2 legal indicators per 100 words
```

Medical / scientific / creative indicator detectors are deferred to v2 along with their profiles (§4.4).

### 4.3 Legal content detector (v1 warning-only)

Triggers a stderr warning when indicator density exceeds **2 matches per 100 words** (configurable via `legal_density_threshold`):

- English indicators: `shall`, `hereby`, `thereof`, `whereas`, `pursuant to`, `notwithstanding`, `herein`, `aforementioned`, `wherein`, `thereunder`
- Vietnamese indicators: `Điều`, `Khoản`, `Điểm`, `Nghị định`, `Luật số`, `theo quy định`, `tại khoản`, `căn cứ`, `quy định tại`

**Warning text:**
> ⚠️ Legal/regulatory content detected. SIGIL v1 General profile may lose legal precision (modal verbs, defined terms, cross-references). Recommend: manual review of output, or wait for v2 Legal profile.

### 4.4 v2 Profiles (not implemented in v1)

| Profile | Purpose | Compression target |
|---|---|---|
| `legal` | Preserve modal verbs, defined terms, cross-refs, enumerations | ≥ 1.3× |
| `scientific` | Preserve formulas, units, citations, symbols | ≥ 1.8× |
| `creative` | Preserve rhetorical devices, tone, style | ≥ 1.5× |
| `medical` | Preserve dosages, drug names, procedures | ≥ 1.3× |

## 5. Compressor architecture

### 5.1 Pipeline (5 stages)

```
Input (Vietnamese / English / mixed + optional code)
  │
  ▼
[1. Segmenter]
    • Split into: code-fence | inline-code | url | path | quoted | prose
    • Preserve non-prose segments verbatim with placeholder tokens
  │
  ▼
[2. Normalizer]
    • Unicode NFC (especially Vietnamese diacritics)
    • Strip redundant whitespace
    • Lowercase content words (proper nouns preserved)
  │
  ▼
[3. Substitutor]
    • Longest-match idioms first (multi-word)
    • Then Tier-1 verbs
    • Then Tier-2 nouns
    • Then Tier-3 connectors/modals
  │
  ▼
[4. Grammatical Reducer]
    • Drop articles (a/an/the)
    • Drop redundant "that" conjunctions
    • Drop redundant subject pronouns (when unambiguous)
    • Apply sentence sigils (!/?/~/⚠) based on structure heuristics
  │
  ▼
[5. Stitcher]
    • Re-insert preserved segments
    • Emit SIGIL output
    • Emit stats (compression ratio, warnings)
```

### 5.2 Implementation constraints

- **Language**: Python 3.11+
- **Size**: target ≤ 1000 LOC, single-file `compressor.py`
- **Dependencies**: `regex`, `PyYAML`, optional `tiktoken` for token counting
- **No ML models, no LLM calls** — 100% deterministic
- **CLI**:
  ```
  sigil compress [--profile general] [--in FILE] [--out FILE] [--stats]
  sigil decode [--in FILE]     # for debugging (approximate reverse)
  sigil eval [--corpus DIR]
  ```

### 5.3 Observability

Every transformation produces a trace record (line number, rule fired, before/after) for audit and debugging. Traces can be emitted with `--trace`.

## 6. Decoder codec (LLM primer)

### 6.1 Purpose

A small primer prepended to the LLM's system prompt (or first user turn), teaching the SIGIL sigils and core lexicon. With prompt caching (Claude) the marginal cost is near zero after first call.

### 6.2 Primer (~200 tokens)

```
SIGIL: compressed text format. Decode semantically, respond normally.

Sigils at sentence start:
! = command/imperative  ? = question  ~ = hedge(may/might)
⚠ = warning  ∵ = because  ∴ = therefore  ¶ = paragraph break

Operators:
→ if-then  ↔ iff  ∧ and  ∨ or  ¬ not
∀ every  ∃ some  ∈ in  ⊂ part-of
= is  ≠ isn't  ≈ like
@X = at/ref X  §N = Nth mentioned entity

Scope:
⟨x⟩ = literal x  ⌊code⌋ = code as-is  ⟪x⟫ = section
"x" = quoted  {x} = group

Classical Chinese chars = compressed content words:
析=analyze 釋=explain 檢=check 修=fix 創=create 刪=delete
問=ask 答=answer 示=show 試=test 讀=read 寫=write
函=function 碼=code 文=text 檔=file 錯=error 因=cause 果=result
行=line 型=type 值=value 者=user 務=task 數=data
需=need 能=can 應=should 必=must 勿=must-not
若=if 則=then 之=of 此=this 彼=that

Code, numbers, proper names, paths, URLs preserved literal.
SVO word order. ; strong break, · weak.
Respond in natural language unless asked in SIGIL.
```

### 6.3 Amortization math

- Primer cost: ~200 tokens, ×1 per session
- Compression savings: ~1.5 tokens per replacement × N replacements per message
- Break-even: ~4–5 messages per session (uncached)
- Prompt-cached: near-zero marginal cost after first request

## 7. Evaluation methodology

### 7.1 Test corpus

Build ≥ 30 prompt pairs (natural ↔ SIGIL ground truth) during Phase 1.

Distribution matches user profile (B+D+F+G):

| Category | Count | Content |
|---|---|---|
| Long-context | 12 | Pasted docs, code, data |
| Code + prose | 12 | Mixed instructions with code blocks |
| Multi-turn conversation | 8 | Dialogue history |
| Long-form documents | 8 | Articles, reports, research |

Hard-case subset (overlapping with above, ≥ 10 total): negation, nested conditionals, enumerations, ambiguous references, mixed Vietnamese/English.

### 7.2 Metrics (mandatory)

#### 7.2.1 Compression ratio
- Method: `len(tokenize(natural)) / len(tokenize(sigil))` using the Claude tokenizer (or `tiktoken` cl100k as fallback)
- Report: mean, median, p10, p90, worst-case per category
- Pass: ≥ 2.0× mean, ≥ 1.5× p10

#### 7.2.2 Task fidelity
- For each pair, query LLM with both versions (natural + SIGIL + decoder primer)
- Judge each response as `{correct, partial, incorrect}` using **dual judgment**:
  - Primary: LLM-as-judge (Claude Opus or GPT-4 Turbo) scoring against a written rubric shipped with each corpus item
  - Spot-check: ≥ 20% of items re-graded by the author (human), discrepancies resolved by discussion and rubric refinement
- Pass: ≥ 95% correct on SIGIL across full corpus; no category drops below 90%

#### 7.2.3 Semantic equivalence
- Embed both responses with a sentence-embedding model (e.g., `text-embedding-3-large` or equivalent)
- Cosine similarity
- Pass: ≥ 0.90 mean, ≥ 0.80 per pair

### 7.3 Stress tests

- **Round-trip**: Ask LLM to re-expand SIGIL back to natural; compare BLEU/ROUGE to original
- **Ambiguity injection**: hand-crafted pairs where SIGIL could be misread; check LLM disambiguates correctly
- **Robustness**: typos in source, mixed Vietnamese/English, non-standard punctuation

### 7.4 Portability check

Run corpus on at least 2 LLMs (Claude + GPT, ideally also an open-weights model). Report per-LLM metrics. If metrics diverge significantly between LLMs, note portability limitations.

### 7.5 Output artifacts

- `results.json` — machine-readable metrics
- `results.md` — human-readable report with examples, failure analysis
- `regressions.md` — items where SIGIL version underperformed natural

## 8. Deliverables

| File | Purpose |
|---|---|
| `docs/superpowers/specs/2026-04-20-sigil-language-design.md` | This spec |
| `sigil-lexicon-v1.yml` | Lexicon data |
| `sigil-profiles-v1.yml` | Profile configs |
| `compressor.py` | Compressor tool |
| `decoder-prompt.txt` | LLM primer |
| `test-corpus/*.json` | 30–50 prompt pairs with ground truth |
| `eval.py` | Evaluation harness |
| `results.md` | Evaluation report |

## 9. Roadmap

### v1 (this spec) — Core research artifact
- General profile only
- Prose + code preservation
- 30–50 test corpus
- Deterministic compressor
- Evaluation on Claude + GPT

### v2 — Domain profiles
- Legal profile (priority — user works with VN investment/business law, tax)
- Scientific profile
- Creative / medical profiles
- Profile auto-detection (not just warning)

### v3 — Advanced (optional, research-dependent)
- Neural compressor baseline for comparison (LLMLingua-style)
- Fine-tuned small LLM for SIGIL-native understanding
- Conversation-history compression with summarization
- Interactive editor with live compression preview

## 10. Open questions (non-blocking for v1)

- Optimal lexicon size: empirical tuning required. Start at 200, grow/shrink based on ratio vs fidelity.
- Tokenizer target: Claude primary, GPT secondary — check if optimal lexicon differs.
- Cache invalidation strategy: how does SIGIL interact with Claude prompt caching? Possibly increases cache hit rate (SIGIL forms more stable than verbose natural). Measure in eval.
- Mixed-language sentences: best-effort segmentation; edge cases may degrade ratio.

## 11. References

- LLMLingua: Jiang et al., "LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models" (2023)
- GistTokens: Mu et al., "Learning to Compress Prompts with Gist Tokens" (Stanford, 2023)
- Classical Chinese literature corpora (for lexicon semantic verification)
- Claude tokenizer reference (Anthropic SDK)
