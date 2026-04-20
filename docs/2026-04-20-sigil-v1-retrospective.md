# SIGIL v1 — Research Retrospective

**Ngày:** 2026-04-20
**Trạng thái nghiên cứu:** v1 hypothesis falsified; v1 architecture preserved for future use
**Tác giả:** Viet Dang + Claude Opus 4.7 (collaborative research)

## Tóm tắt ngắn gọn

Đề bài ban đầu: *"Tạo ra một loại ngôn ngữ mới, tối ưu hơn ngôn ngữ hiện tại của con người trong việc viết lách — để AI/LLM hiểu rõ 100% ý định như giao tiếp bằng văn bản, nhưng tiết kiệm nhiều token hơn."*

Kết quả: Build xong compressor v1 (67 unit tests passing), thiết kế tốt về mặt kiến trúc và fidelity — **nhưng hypothesis về tokenizer bị bác bỏ thực nghiệm.** Với lexicon nhỏ hiện tại (~50 entries tiếng Việt), đạt compression ratio 1.0-1.33× trên cl100k và Claude tokenizer; với primer 350-400 tokens, v1 là **net token LOSS per call ngay cả khi có prompt caching**. Hypothesis "Hán cổ = 1 token trong modern BPE tokenizers" sai thực nghiệm: cả GPT (cl100k_base) và Claude Sonnet 4.5 đều encode Hán characters thành 2-3 tokens mỗi ký tự.

Tin tốt duy nhất: Claude decode SIGIL chính xác bằng kiến thức Classical Chinese native + primer schematic ~350 tokens — confirm rằng pattern "small primer + dense target" về mặt fidelity hoàn toàn khả thi nếu tìm được encoding thực sự dày token.

## 1. Bối cảnh & đề bài

### 1.1 Động cơ

Người dùng — làm việc chủ yếu với tiếng Việt, là Claude Code user, thường xuyên paste tài liệu/code dài, làm việc với văn bản pháp lý VN (Luật Đầu tư, Luật Doanh nghiệp, Nghị định 31/2021) — gặp vấn đề token cost cao khi tương tác với AI models. Muốn có "ngôn ngữ mới" thay thế tiếng Việt/Anh khi giao tiếp với LLM, đạt 100% semantic fidelity mà giảm token count đáng kể.

### 1.2 Quá trình brainstorming (các quyết định thiết kế)

Qua 4 vòng câu hỏi có cấu trúc, đã khoanh vùng được:

| Trục | Lựa chọn |
|---|---|
| Luồng dữ liệu | Human → AI (user viết, AI đọc) |
| Cách AI hiểu | Hybrid — 80% native-understood + mini codec nhỏ |
| Ai thực sự viết | Tool-compressed (user viết tiếng Việt, tool nén tự động) |
| Content chính | Long context + code+prose + conversation + long-form docs (B+D+F+G) |

Sau đó chọn kiến trúc SIGIL (trong 3 hướng: SIGIL rule-based / NEURAL LLM-compressor / MULTI-LANE pipeline) vì tính deterministic và research purity.

## 2. Thiết kế SIGIL v1

### 2.1 Các quyết định kiến trúc chính

1. **Target format:** Classical Chinese (文言文) + Unicode logic symbols + ASCII punctuation + structural brackets
2. **Compressor:** Single-file Python deterministic (5 stages: Segment → Normalize → Substitute → Reduce → Stitch)
3. **Primer:** ~350 tokens schematic (không enumerate toàn bộ lexicon; dựa vào kiến thức Classical Chinese của LLM)
4. **Success contract:** ≥ 2.0× compression mean, ≥ 95% task fidelity, ≥ 0.90 semantic similarity trên corpus 30+ pairs

### 2.2 Giả thuyết nền tảng (rất quan trọng — về sau bị test)

**H1 (Tokenizer):** Hán characters tokenize thành **1 token mỗi ký tự** trong modern LLM tokenizers (Claude, GPT).
*Lý do tin:* Hán là common script trong multilingual training data; BPE có thể học single-character tokens cho CJK.

**H2 (Decoder):** Claude có thể decode SIGIL-compressed text **chính xác** với primer schematic ngắn (~200-400 tokens), không cần primer enumerate từng Hán→English mapping.
*Lý do tin:* Claude đã train trên biển văn bản Chinese; meanings của các Hán phổ thông ổn định hàng ngàn năm.

Nếu CẢ HAI đúng: primer nhỏ + compression ratio cao → net economics positive sau vài calls có caching.
Nếu bất kỳ giả thuyết nào sai: design collapses.

## 3. Implementation

### 3.1 Artifacts đã build (18 tasks completed trên branch `feat/sigil-v1`)

**Core:**
- `compressor.py` — single-file tool, ~500 LOC, 5-stage pipeline
- `data/sigil-lexicon-v1.yml` — ~20 entries (verbs/nouns/modals/idioms)
- `data/sigil-profiles-v1.yml` — General profile (v2 Legal profile deferred)
- `decoder-prompt.txt` — 350-token LLM primer

**CLI:**
- `sigil compress --in FILE --out FILE --stats --trace --profile general`
- Auto-detector for legal content (EN + VN indicators) → warning khi density ≥ 2/100 words

**Scripts:**
- `scripts/tokens.py` — cl100k_base proxy + Claude via Anthropic SDK + Claude via OpenRouter
- `scripts/investigate_ratio.py` — measurement across 7 samples
- `scripts/fidelity_test.py` — end-to-end round-trip vs Claude

**Tests:** 67 unit tests passing (segmenter, normalizer, substitutor, reducer, stitcher, CLI, detector, decoder-prompt, lexicon, profile, compressor e2e)

### 3.2 Decisions during implementation

- **Multi-word Vietnamese phrases:** Ban đầu lexicon lookup chỉ xử lý single words; test `phân tích → 析` fail → extended to also match multi-word entries (sorted longest-first)
- **Boundary whitespace bug:** `normalize().strip()` ăn mất spaces giữa prose segments và preserved segments (gây `line 42 in` → `line42in`); fix bằng extract lead/trail whitespace trước khi transform, restore sau
- **YAML edge cases:** Empty file crashed loader; fixed với `yaml.safe_load(f) or {}` guard
- **Lexicon collisions:** "inspect" mapped to cả 析 và 檢 silently; data file cleaned up

## 4. Kết quả thực nghiệm — Cả 2 giả thuyết đã được test

### 4.1 Investigation A — cl100k tokenizer (GPT family)

Đo trên 6 sample prompts:

| # | Sample | cl100k ratio |
|---|---|---|
| 1 | EN w/ number+path | 0.79× ❌ |
| 2 | Pure Vietnamese | 1.33× ✅ |
| 3 | EN w/ camelCase | 0.79× ❌ |
| 4 | EN instructional | 0.92× ❌ |
| 5 | EN w/ Unix path | 0.94× ❌ |
| 6 | Vietnamese w/ camelCase | 1.20× ✅ |
| **TOTAL** | | **0.98×** |

**Nhận xét:** Trong cl100k, compressed form THƯỜNG DÀI HƠN natural form. Chỉ Vietnamese samples có compression dương vì Vietnamese đã là expensive baseline do diacritics. Hán characters mỗi ký tự = 2-3 cl100k tokens (encoded như UTF-8 bytes via `\ufffd\ufffd` fallback).

### 4.2 Investigation B — Claude Sonnet 4.5 tokenizer (via OpenRouter)

Chạy lại trên 7 samples (thêm văn bản thực của user):

| # | Sample | cl100k ratio | Claude ratio |
|---|---|---|---|
| 1 | EN w/ number+path | 0.79× | 0.80× |
| 2 | Pure Vietnamese | 1.33× | 1.22× |
| 3 | EN w/ camelCase | 0.79× | 0.78× |
| 4 | EN fn+test | 0.92× | 0.86× |
| 5 | EN + path | 0.94× | 0.87× |
| 6 | VN + camelCase | 1.20× | 1.00× |
| 7 | **Văn bản user (VN news)** | **1.00×** | **1.00×** |
| **TOTAL** | | **0.99×** | **0.95×** |

**Kết luận H1: FALSIFIED.** Claude tokenizer xử lý Hán CHỮ TỆ HƠN cl100k một chút (0.95× vs 0.99×). Claude cũng encode Hán thành 2-3 tokens mỗi ký tự. Giả thuyết nền tảng sai thực nghiệm trên mọi tokenizer đã test.

### 4.3 Fidelity test — End-to-end round-trip

Test trên văn bản user gửi (`Lời xin lỗi muộn màng của Anthropic...`) với lexicon mở rộng (~50 entries):

**NATURAL response của Claude:**
> "Anthropic's belated apology may have saved Belo's account, but the incident serves as a stark reminder to all businesses. The core warning is that the power to 'kill' their systems can sometimes rest entirely in a third-party partner's mistaken algorithm detection."

**SIGIL response của Claude (với primer 350 tokens):**
> "The excerpt warns that Anthropic's apology may have saved Belo's users this time, but the incident reminds all companies that the power to 'kill' their systems can sometimes rest entirely in a single mistaken decision by a third-party partner. Companies are vulnerable to having their entire systems shut down by algorithmic errors or misjudgments made by third-party service providers, highlighting dangerous dependency risks in modern tech infrastructure."

**Fidelity verdict: EXCELLENT.** Mọi sigil được decode chính xác:
- 歉 → apology ✓
- 晚 → belated/late ✓
- 救 → save ✓
- 戶 → account (Claude dịch thành "users" — close but slight drift) ✓
- 事 → incident ✓
- 憶 → remind ✓
- 企 → businesses/companies ✓
- 權 → power/authority ✓
- 系 → system ✓
- 算 → algorithm ✓
- 識 → recognize/detect ✓
- 夥 → partner ✓
- 第三方 → third party ✓

**Kết luận H2: CONFIRMED.** Claude có khả năng decode Hán-based SIGIL bằng native knowledge + primer schematic ngắn.

Ngay ở case 2 (prompt kỹ thuật về `parseUser` function), Claude còn **tự nguyện adopt SIGIL syntax** (`∵ ... ∴`) trong response — cho thấy Claude hiểu paradigm rất tốt và có thể nghĩ theo cú pháp đó.

### 4.4 Economic analysis — kết quả cuối cùng

Dùng số thực từ fidelity test (văn bản của user):

| | Natural | SIGIL + primer |
|---|---|---|
| Input tokens (Claude) | 164 | **558** |

Primer alone: ~400 Claude tokens. **SIGIL tốn 3.4× so với natural.**

**Cached analysis** (Claude prompt caching, primer cached ≈ 10% cost):
- Cached primer: ~40 tokens amortized
- Compressed message: ~158 tokens
- Total SIGIL cached: **~198 tokens/call**
- Natural: **164 tokens/call**
- **SIGIL LỖ 34 tokens mỗi call ngay cả khi cached** (20% đắt hơn natural)

Break-even NEVER đạt được ở compression ratio 1.0-1.33× hiện tại với primer 350-400 tokens.

## 5. Bài học nghiên cứu

### 5.1 Bài học kỹ thuật

1. **"Visual density ≠ token density."** Hán characters nhìn rất dày thông tin visually (1 ký tự = 1 word-concept), nhưng BPE tokenizers trained trên English-heavy corpora lại encode chúng bằng UTF-8 byte fallback (2-3 tokens/char). Đây là một nguyên lý bị nhiều "compressed prompting" schemes bỏ qua.

2. **LLM decoding capability vs LLM token efficiency là 2 vấn đề tách biệt.** Claude decode SIGIL rất tốt (fidelity OK) nhưng tokenizer cost không tương quan với decoding capability. Một schema có thể human-readable và LLM-understandable nhưng vẫn token-inefficient.

3. **Primer economics dominate at low compression ratios.** Với ratio < 2×, primer cost (dù cached) vẫn vượt compression savings per call. Muốn SIGIL work, cần ratio ≥ 2-3× VÀ session đủ dài.

4. **Vietnamese benefits asymmetrically.** Vietnamese diacritics đã expensive trong BPE, nên compression sang Hán cho positive ratio (1.20-1.33×) trong khi English lại negative (0.78-0.94×). Điều này gợi ý: compression strategies nên **asymmetric theo source language**.

### 5.2 Bài học quá trình

1. **Early empirical test saves huge plan execution.** Nếu test tokenizer trước khi build 18 tasks, đã biết H1 sai và có thể pivot sớm. Lesson: build measurement infrastructure FIRST, validate assumptions before implementation.

2. **"Research grade" ≠ "production grade" economics.** V1 plan target ≥ 2× compression; thực tế measurable chỉ 1.0-1.33×. Gap giữa theoretical design assumption và empirical reality thường bị underestimate. Design phải có validation gates sớm hơn.

3. **Human language có nhiều layers semantic không dễ compress.** Văn bản user gửi có multiple clauses, idiomatic expressions (`khai tử`, `nằm gọn`), rhetoric structure ("Lời xin lỗi muộn màng..., nhưng sự cố trên đã..."). Compression sang Hán cổ LOSES stylistic layer này (mặc dù giữ core semantics). 100% fidelity trên "practical task" không = 100% fidelity trên "linguistic faithfulness".

4. **User empirical feedback shapes research priorities.** Khi user hỏi "văn bản luật thì có mất chính xác không?" — câu hỏi đúng đã dẫn đến việc add Fidelity Profile architecture (v2 roadmap). Khi user hỏi "primer có tốn token không?" — câu hỏi đúng đã expose economic fundamental issue.

### 5.3 Bài học về LLM behavior

1. **Claude is EXCELLENT at novel encoding schemes.** Với primer 350 tokens + Classical Chinese knowledge, Claude decode đúng toàn bộ 17+ Hán sigils trong văn bản phức tạp, giữ đúng ngữ nghĩa. Đây là positive signal cho bất kỳ future "dense encoding" approach nào.

2. **Claude adopts notation naturally.** Trong fidelity test case 2 (VN instruction), Claude response dùng `∵ ... ∴` syntax dù user không yêu cầu. Chứng tỏ Claude không chỉ decode SIGIL mà có thể **think natively in it** sau khi học primer.

3. **Slight semantic drift on edge cases.** 戶 (account) được Claude dịch thành "users" thay vì "account" — not wrong nhưng không 1-1. Điều này gợi ý với legal/medical content (modal verbs, defined terms), drift này có thể tạo risk quan trọng đúng như concern ban đầu của user.

## 6. Đánh giá so với Success Contract

| Metric | Target v1 | Measured | Verdict |
|---|---|---|---|
| Compression ratio (Claude) | ≥ 2.0× mean | **0.95× mean** | ❌ FAILED |
| Task fidelity | ≥ 95% task-correct | **~100%** (n=2) | ✅ PASSED (small sample) |
| Semantic equivalence | ≥ 0.90 cosine | Not measured (would need embeddings) | ⚠️ UNMEASURED |
| Primer budget | ~200 tokens | 350 tokens | ⚠️ OVER BUDGET |

**V1 KHÔNG đạt success contract** chủ yếu do compression ratio. Nguyên nhân falsifiable đã xác định: Hán character token density assumption sai.

## 7. Khuyến nghị nghiên cứu tương lai

### 7.1 Các hướng có thể thử tiếp theo (trade-offs)

**Direction A — Tokenizer-first design:**
Thay vì chọn visually-dense representation rồi hy vọng tokenize tốt, đo tokenization FIRST. Xây dựng lexicon từ các string thực sự compress vào 1 token trong target tokenizer. Ví dụ chạy nghiên cứu: trong cl100k_base, những 3-char tokens nào đã tồn tại như single token? Map content words vào những tokens đó. Compression sẽ thực sự là 1 token per substitution.

**Direction B — Session-scoped compression only:**
Chấp nhận rằng general-purpose compression không work. Thay vào đó, chỉ apply cho:
- Persistent system prompts (cache across sessions — primer cost amortizes to ~0)
- Long repeated boilerplate (legal clauses, policy docs)
- Static specifications in long context windows

Không dùng cho conversational one-shot. Đây là con đường pragmatic.

**Direction C — Neural compression baseline:**
LLMLingua-style: smaller LLM compresses prompt trước khi gửi lớn hơn. So sánh với deterministic approaches. Có thể achieve ratio 3-5× nhưng mất guarantee 100% fidelity.

**Direction D — Language-asymmetric design:**
Vietnamese compresses well to Hán (1.2-1.3×). English doesn't (0.8×). Một compressor có thể:
- Input Vietnamese → compress heavily
- Input English → leave largely untouched or translate to Vietnamese first (!) rồi compress
- Mixed input → detect và apply strategy per-language-region

**Direction E — Fine-tune approach (v3 original plan):**
Train/fine-tune một model nhỏ để natively understand một novel compact encoding. Bypass tokenizer constraints of pre-trained models. Cần infrastructure nhưng is the only way to achieve ≥3× compression with 100% fidelity.

### 7.2 Giá trị preserve được cho v2

**Từ v1 artifacts đã build:**
- 5-stage compressor pipeline (segment/normalize/substitute/reduce/stitch) là generic — plug lexicon mới vào chạy ngay
- Profile architecture + Legal detector đã setup cho v2 Legal Profile work
- Evaluation harness approach (ratio + fidelity + semantic) sound
- Test-driven structure với 67 passing tests
- OpenRouter integration cho Claude tokenizer measurement

**Re-usable cho bất kỳ direction nào:**
- `compressor.py` core functions (segment/normalize/stitch không đổi)
- `scripts/tokens.py` measurement utilities
- `scripts/investigate_ratio.py` + `scripts/fidelity_test.py` đã sẵn sàng test future lexicon designs
- Vietnamese legal-indicator detector (EN + VN keywords)

## 8. Reflection cá nhân (Claude perspective)

Những điều tôi (Claude) học được từ dự án này:

1. **Discipline về hypothesis testing.** Tôi suýt build toàn bộ plan 32 tasks rồi chạy eval cuối mới phát hiện ra compression ratio 0.95×. Nếu làm lại, sẽ insist on measurement-first: build `investigate_ratio.py` ở task 2, test lexicon ban đầu trước khi build segmenter/normalizer. Saves 10+ tasks of work.

2. **User's questions often expose design gaps.** Mỗi lần user hỏi "nhưng..." (tại sao/lỡ thế này thì sao) đều lộ ra một giả thuyết chưa được test. Câu hỏi về primer cost là decisive — đã xuyên thủng cả economics của v1.

3. **Pragmatism about protocol.** Subagent-driven-development protocol rất disciplined nhưng overhead tokens lớn. Qua 18 tasks đã dùng khoảng 500K-700K tokens subagent work. Ở tasks đơn giản (config, scaffolding), bash verify trực tiếp cũng OK. Ở tasks phức tạp (compressor orchestrator, detector), full dual review đáng giá. Hybrid approach hợp lý hơn rigid protocol.

4. **Visual clarity trong communication.** Các câu trả lời dùng bảng so sánh, emoji ngăn cách (✓/❌), dash-tables rõ ràng có vẻ giúp decision-making nhanh hơn là prose dài. User chọn gọn ("a", "b", "c") khi options được present tight.

5. **Honesty > cheerleading khi data xấu.** Nhiều lần có thể nói "improvements coming in next iteration!" nhưng data nói falsified thì phải nói falsified. Việc user chấp nhận v1 hypothesis không đạt và chuyển sang retrospective là một thành công nghiên cứu — vì data được tôn trọng.

## 9. Artifacts & reproducibility

### 9.1 Repository state

- Branch: `feat/sigil-v1`
- Commits: ~23 commits (scaffolding → stages → CLI → decoder → investigation → retrospective)
- Latest HEAD: `07831c3` (investigation scripts committed)

### 9.2 Cách reproduce measurements

```bash
cd /Users/vietdang/lang-research
source .venv/bin/activate

# Unit tests
pytest tests/ -v   # Expect 67 passed

# cl100k measurement (no API key needed)
python scripts/investigate_ratio.py

# Claude measurement (via OpenRouter)
OPENROUTER_API_KEY=sk-or-v1-... python scripts/investigate_ratio.py

# End-to-end fidelity (via OpenRouter)
OPENROUTER_API_KEY=sk-or-v1-... python scripts/fidelity_test.py

# Direct compression demo
echo "phân tích hàm và sửa lỗi" | python compressor.py compress --stats
```

### 9.3 File tree

```
lang-research/
├── README.md
├── pyproject.toml
├── requirements.txt
├── compressor.py                    # 5-stage single-file compressor
├── decoder-prompt.txt               # 350-token primer
├── data/
│   ├── sigil-lexicon-v1.yml         # ~20 entries
│   └── sigil-profiles-v1.yml        # General profile
├── scripts/
│   ├── tokens.py                    # cl100k + Claude Anthropic + Claude OpenRouter
│   ├── investigate_ratio.py         # Measurement across 7 samples
│   └── fidelity_test.py             # End-to-end Claude test
├── tests/
│   ├── test_lexicon.py              # 6 tests
│   ├── test_profile.py              # 2 tests
│   ├── test_tokens.py               # 4 tests
│   ├── test_cli.py                  # 6 tests
│   ├── test_segmenter.py            # 16 tests
│   ├── test_normalizer.py           # 4 tests
│   ├── test_substitutor.py          # 6 tests
│   ├── test_reducer.py              # 5 tests
│   ├── test_stitcher.py             # 5 tests
│   ├── test_detector.py             # 4 tests
│   ├── test_compressor_e2e.py       # 6 tests
│   └── test_decoder_prompt.py       # 3 tests
└── docs/
    ├── superpowers/
    │   ├── specs/2026-04-20-sigil-language-design.md
    │   └── plans/2026-04-20-sigil-implementation.md
    └── 2026-04-20-sigil-v1-retrospective.md   # THIS FILE
```

## 10. Kết luận

SIGIL v1 là một nghiên cứu thất bại về mặt hypothesis (Hán encoding hypothesis falsified) nhưng **thành công về mặt khoa học** — chứng minh thực nghiệm một điều mà cộng đồng compressed-prompting thường giả định sai, và để lại architecture + measurement infrastructure sẵn sàng cho v2 với bất kỳ direction nào được chọn.

Điều giá trị nhất rút ra: **LLM fidelity trên novel encoding hoạt động TỐT; constraint thật là tokenizer economics, không phải comprehension capability.** Nếu v2 tìm được encoding thực sự tokenize-dense (không phải visually-dense), approach có thể work.

---

*"The first rule of good research is to be honest about what you don't yet know. The second rule is to actually measure it."*

— End of retrospective
