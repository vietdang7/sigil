# SIGIL v2 — Hướng dẫn sử dụng thực tế

Tài liệu này hướng dẫn bạn cách dùng SIGIL v2 trong công việc hàng ngày với Claude.

**Đối tượng:** Người viết chủ yếu tiếng Việt, làm việc pháp lý / business / tech, dùng Claude Code hoặc API trực tiếp.

---

## Mục lục

1. [Cài đặt lần đầu](#1-cài-đặt-lần-đầu)
2. [5 phút: test ngay với 1 câu](#2-5-phút-test-ngay-với-1-câu)
3. [Dùng CLI để nén text](#3-dùng-cli-để-nén-text)
4. [sigil_chat — helper để chat với Claude qua SIGIL](#4-sigil_chat--helper-để-chat-với-claude-qua-sigil)
5. [Tích hợp vào workflow của bạn](#5-tích-hợp-vào-workflow-của-bạn)
6. [Mở rộng lexicon cho domain riêng](#6-mở-rộng-lexicon-cho-domain-riêng)
7. [Khi nào KHÔNG nên dùng](#7-khi-nào-không-nên-dùng)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Cài đặt lần đầu

Project đã ở `/Users/vietdang/lang-research` trên branch `feat/sigil-v2`. Nếu đây là máy mới hoặc bạn vừa clone về:

```bash
cd /Users/vietdang/lang-research
git checkout feat/sigil-v2

# Tạo Python venv
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -e ".[dev]"

# Verify tests pass
pytest tests/ -q
# Expected: 89 passed
```

**Set API key:**
```bash
# Option 1: OpenRouter (recommended — đã dùng trong nghiên cứu)
export OPENROUTER_API_KEY=sk-or-v1-...

# Option 2: Direct Anthropic
export ANTHROPIC_API_KEY=sk-ant-...
```

Để key persist qua session, thêm dòng export vào `~/.zshrc`:
```bash
echo 'export OPENROUTER_API_KEY=sk-or-v1-...' >> ~/.zshrc
source ~/.zshrc
```

---

## 2. 5 phút: test ngay với 1 câu

Cách đơn giản nhất để thấy SIGIL v2 hoạt động:

```bash
cd /Users/vietdang/lang-research
source .venv/bin/activate

# Nén 1 câu rồi xem output
echo "Doanh nghiệp có vốn đầu tư nước ngoài phải xin cấp Giấy chứng nhận đăng ký doanh nghiệp" | \
  python compressor_v2.py compress --stats
```

Output:
```
[sigil-v2] tokens: 36 → 10 · ratio: 3.60x
FDI_Ent must xin Issue ERC
```

Bạn thấy: **36 tokens → 10 tokens (ratio 3.6×)**. Các cụm dài như `Doanh nghiệp có vốn đầu tư nước ngoài` được ép thành `FDI_Ent`, còn `Giấy chứng nhận đăng ký doanh nghiệp` thành `ERC`.

---

## 3. Dùng CLI để nén text

### Syntax cơ bản

```bash
python compressor_v2.py compress [OPTIONS]
```

### Các flag quan trọng

| Flag | Công dụng |
|---|---|
| `--in FILE` | Đọc input từ file |
| `--out FILE` | Ghi output ra file (mặc định stdout) |
| `--stats` | Hiển thị ratio + số token trước/sau ra stderr |
| `--ldsl` | Kích hoạt L-DSL cho văn bản luật (biến "theo quy định tại Khoản X Điều Y Luật Z" → `per(Z.ArtY.X)`) |
| `--lexicon FILE` | Đường dẫn lexicon tùy chọn (mặc định `data/sigil-lexicon-v2.yml`) |

### Ví dụ 1 — Nén file văn bản

```bash
# Ghi đoạn văn vào file
cat > /tmp/input.txt <<'EOF'
Hội đồng quản trị của công ty cổ phần có trách nhiệm quyết định chiến lược 
kinh doanh và kế hoạch phát triển trung hạn. Chủ tịch Hội đồng quản trị do 
Hội đồng quản trị bầu ra từ các thành viên.
EOF

# Nén
python compressor_v2.py compress --in /tmp/input.txt --out /tmp/output.sigil --stats
```

Kết quả:
```
[sigil-v2] tokens: 82 → 49 · ratio: 1.67x
```

### Ví dụ 2 — Nén văn bản luật với L-DSL

```bash
cat > /tmp/legal.txt <<'EOF'
Theo quy định tại Khoản 2 Điều 12 Luật Doanh nghiệp, nếu công ty có từ 
2 người đại diện theo pháp luật trở lên, thì quyền và nghĩa vụ của từng 
người phải được quy định trong Điều lệ.
EOF

python compressor_v2.py compress --in /tmp/legal.txt --ldsl --stats
```

Output:
```
[sigil-v2] tokens: 89 → 40 · ratio: 2.23x
per(LDN.Art12.2), if công ty có tu 2 LegalRep trở lên, then RightsDuties cua từng người must is_allowed Provide trong Charter.
```

⚠️ **Lưu ý L-DSL:** luôn đọc output để verify reference còn chính xác (`LDN.Art12.2` = Khoản 2 Điều 12 Luật Doanh nghiệp). Nếu regex không match (ví dụ cú pháp bất thường), fallback sang chế độ không L-DSL.

### Ví dụ 3 — Pipe từ clipboard (macOS)

```bash
# Paste nội dung clipboard, nén, ghi lại clipboard
pbpaste | python compressor_v2.py compress | pbcopy
```

Giờ compressed text đã nằm trong clipboard, bạn paste thẳng vào Claude Code/web chat.

---

## 4. sigil_chat — helper để chat với Claude qua SIGIL

`scripts/sigil_chat.py` là tool one-command: gõ prompt tiếng Việt tự nhiên, tool tự nén + gọi Claude + in response ra.

### One-shot mode

```bash
export OPENROUTER_API_KEY=sk-or-v1-...

# Gõ câu hỏi vào stdin
echo "Giải thích sự khác nhau giữa công ty TNHH và công ty cổ phần" | \
  python scripts/sigil_chat.py

# Hoặc từ file
python scripts/sigil_chat.py --in /tmp/my_question.txt

# Thêm --show-compressed để debug (thấy compressed text trước khi gửi)
python scripts/sigil_chat.py --in /tmp/my_question.txt --show-compressed

# L-DSL mode cho legal
python scripts/sigil_chat.py --in /tmp/legal_q.txt --ldsl
```

### Interactive REPL mode (multi-turn)

```bash
python scripts/sigil_chat.py --repl
```

Bạn sẽ thấy:
```
sigil-chat REPL · gõ prompt tiếng Việt, Enter để gửi. Ctrl-D/Ctrl-C để thoát.
Model: anthropic/claude-sonnet-4.5 · L-DSL: OFF · Caching: ON

You (1): Giải thích thuế TNDN áp dụng cho doanh nghiệp mới thành lập
```

Multi-turn là **nơi SIGIL v2 phát huy kinh tế**: primer cached sau turn 1, mỗi turn sau chỉ tốn ~10% primer cost. Sau ~25 turns, tích lũy tiết kiệm vượt qua overhead ban đầu.

**Flags của REPL:**
- `--ldsl` — bật L-DSL cho tất cả turns
- `--show-compressed` — mỗi turn hiển thị compressed text
- `--no-cache` — tắt caching (chỉ để test, đừng dùng production)
- `--model` — đổi model (mặc định `claude-sonnet-4.5`)

---

## 5. Tích hợp vào workflow của bạn

### Shell alias (tiện nhất)

Thêm vào `~/.zshrc`:
```bash
# Compress clipboard and copy back
alias sigilp='cd /Users/vietdang/lang-research && pbpaste | source .venv/bin/activate && python compressor_v2.py compress | pbcopy && echo "compressed → clipboard"'

# Quick ask: echo question | sigilq
alias sigilq='cd /Users/vietdang/lang-research && source .venv/bin/activate && python scripts/sigil_chat.py'

# Interactive REPL
alias sigilr='cd /Users/vietdang/lang-research && source .venv/bin/activate && python scripts/sigil_chat.py --repl'

# Legal mode REPL
alias sigill='cd /Users/vietdang/lang-research && source .venv/bin/activate && python scripts/sigil_chat.py --repl --ldsl'
```

Sau `source ~/.zshrc`, bạn có thể:
```bash
# Copy đoạn văn tiếng Việt dài → sigilp → dán SIGIL vào Claude Code
sigilp

# Hỏi nhanh từ terminal
echo "Thủ tục thành lập công ty FDI gồm những bước nào?" | sigilq

# Chat đa vòng tiếng Việt
sigilr

# Chat pháp lý
sigill
```

### Dùng với Claude Code native

Claude Code không integrate SIGIL trực tiếp, nhưng bạn có thể dùng 2 cách:

**Cách 1 — Paste compressed:** Compress trước, paste vào Claude Code terminal:
```bash
echo "văn bản dài của bạn" | python compressor_v2.py compress | pbcopy
# Rồi paste vào Claude Code prompt
```

Nhược điểm: Claude Code không có primer, nên kèm primer vào prompt:
```bash
(cat decoder-prompt-v2.txt; echo; echo "---"; echo; echo "văn bản dài của bạn" | python compressor_v2.py compress) | pbcopy
```

**Cách 2 — Python integration trực tiếp:** Dùng Anthropic SDK với prompt caching:

```python
import anthropic
from compressor_v2 import LexiconV2, compress_v2
from compressor import Profile

client = anthropic.Anthropic()
lex = LexiconV2.from_file("data/sigil-lexicon-v2.yml")
prof = Profile.from_file("data/sigil-profiles-v1.yml", "general")
primer = open("decoder-prompt-v2.txt").read()

def ask(question: str, use_ldsl: bool = False) -> str:
    compressed = compress_v2(question, lex, prof, use_ldsl=use_ldsl)
    resp = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=2048,
        system=[{
            "type": "text",
            "text": primer,
            "cache_control": {"type": "ephemeral"}   # ← cache primer
        }],
        messages=[{"role": "user", "content": compressed}],
    )
    return resp.content[0].text

# Dùng
answer = ask("Phân tích rủi ro pháp lý khi FDI mua 51% cổ phần doanh nghiệp Việt Nam")
print(answer)
```

### Dùng với agent/tool bạn đang build

Wrap compress_v2 thành 1 middleware trước khi gọi LLM. Scheme chung:
```python
def call_llm_with_sigil(user_text, client, primer, lex, prof):
    compressed = compress_v2(user_text, lex, prof)
    return client.messages.create(
        system=[{"type": "text", "text": primer, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": compressed}],
        ...
    )
```

---

## 6. Mở rộng lexicon cho domain riêng

Mỗi domain (legal, business, tech, medical...) cần acronyms riêng. Bạn có thể:

### Cách 1 — Edit trực tiếp file `data/sigil-lexicon-v2.yml`

```yaml
# Thêm vào section `acronyms:`
- {sigil: "MyAcronym", vi: ["tên cụm từ dài tiếng Việt"], en: ["english equivalent"]}
```

**Nguyên tắc chọn acronym tốt:**
1. **1-2 tokens** trong BPE (viết thử bằng `python -c "from scripts.tokens import count_tokens; print(count_tokens('MyAcronym'))"`)
2. **Claude đã biết sẵn** ưu tiên (VD: FDI, LLC, JSC, ERC — Claude đã train trên tài liệu business)
3. **Không trùng nghĩa** với từ phổ thông khác (tránh ambiguity)
4. **Nếu là acronym lạ** → add vào primer

### Cách 2 — Tạo lexicon riêng cho domain

```bash
cp data/sigil-lexicon-v2.yml data/sigil-lexicon-medical.yml
# Edit data/sigil-lexicon-medical.yml — thêm từ y tế
```

Dùng:
```bash
python compressor_v2.py compress --lexicon data/sigil-lexicon-medical.yml --in patient_note.txt
```

### Cách 3 — Dùng measurement script để tìm từ đáng nén

```bash
# Tìm từ/cụm tốn token nhất trong corpus của bạn
python -c "
from scripts.tokens import count_tokens
import sys

text = open('/path/to/your/corpus.txt').read()
# Find phrases with high token-per-char ratio (dense = nén được nhiều)
words = text.split()
for w in set(words):
    if len(w) > 3 and count_tokens(w) / len(w) > 0.3:
        print(f'{count_tokens(w):3d} tokens  {w}')
" | sort -rn | head -20
```

Các từ top sẽ là candidate để add vào lexicon.

### Verify lexicon mới không phá test

```bash
pytest tests/test_compressor_v2.py -v
```

Nếu muốn, thêm test case riêng trong `tests/test_compressor_v2.py`.

---

## 7. Khi nào KHÔNG nên dùng

SIGIL v2 là tool chuyên biệt, không phải silver bullet. **Đừng dùng trong các trường hợp sau:**

### 🚫 One-shot prompt ngắn (< 5 turns)

Primer overhead (322 tokens) cần ~25 calls mới hòa vốn. Với 1 câu hỏi duy nhất:
- Natural: ~100 tokens
- SIGIL + primer: ~420 tokens
- **Net loss 3-4x**

### 🚫 Không có prompt caching

Nếu pipeline của bạn không hỗ trợ Anthropic prompt caching (hoặc TTL quá ngắn, hoặc cache miss thường xuyên) — v2 là net LOSS mọi call.

### 🚫 Văn bản pháp lý mà số rất quan trọng + không round-trip test

L-DSL có risk hallucination trên numerical references khi regex không match perfectly. Với hợp đồng / kết luận pháp lý mà sai 1 con số là hỏng:
- **Đừng dùng --ldsl** nếu chưa test round-trip
- **Luôn copy natural text ra** song song để so sánh
- Hoặc dùng v2 KHÔNG có L-DSL — safe hơn

### 🚫 Text đã short sẵn

Prompts < 50 tokens thì không có gì để nén. V2 đôi khi làm output dài hơn vì thêm sigils và acronyms không cần thiết.

### 🚫 Creative writing / văn phong quan trọng

V2 dediacriticization và acronym substitution có thể thay đổi tone, rhythm, ambiguity của văn bản. Nếu bạn muốn Claude bắt chước phong cách, giữ style tinh tế — **đừng nén**.

### ✅ Khi nào NÊN dùng

| Scenario | Dùng SIGIL v2? |
|---|---|
| Long session (>25 turns) với content về FDI/legal/business | ✅ Rất nên |
| Paste tài liệu luật dài (1000+ tokens) để hỏi Claude | ✅ Nên (50%+ savings) |
| One-shot hỏi nhanh | ❌ Không |
| Đọc-hiểu code (v2 không có M4 integration hiện tại) | ⚠️ Dùng scripts/v2_m4_code.py riêng |
| Agentic workflow lặp lại nhiều context | ✅ Rất nên |
| Creative writing tiếng Việt | ❌ Không |

---

## 8. Troubleshooting

### "OPENROUTER_API_KEY not set"
```bash
export OPENROUTER_API_KEY=sk-or-v1-...
# Để persist:
echo 'export OPENROUTER_API_KEY=sk-or-v1-...' >> ~/.zshrc
```

### "Ratio < 1× — tại sao nén xong dài hơn?"
Input của bạn có thể không khớp nhiều với lexicon. Kiểm tra:
1. Văn bản có phải tiếng Việt legal/business? (domain lexicon v2 target)
2. Input đã short sẵn? Không có gì để nén.
3. Dùng `--show-compressed` để xem v2 output cụ thể.
4. Mở rộng lexicon theo section 6.

### "Claude hallucination về số điều/khoản"
Đừng dùng `--ldsl` cho nội dung pháp lý mà số quan trọng. Hoặc:
1. Round-trip test trước: gửi compressed → Claude translate back → so với natural
2. Dùng canonical reference format trong input: "Khoản 2 Điều 12 Luật Doanh nghiệp" (đầy đủ, không viết tắt)
3. Add assertion vào primer: "PRESERVE exact article/clause numbers" (đã có trong v2 primer).

### "Tests fail sau khi tôi edit lexicon"
Edit lexicon có thể phá round-trip của existing tests (VD: tôi đã hardcode test cho `Giấy chứng nhận đăng ký doanh nghiệp → ERC`, nếu bạn đổi sigil thì test fail).

Fix: update test assertions khớp với mapping mới, hoặc add lexicon entry mà không đổi entry cũ.

### "Làm sao xem real Claude token count?"
```bash
OPENROUTER_API_KEY=... python scripts/v2_production_measure.py
```

Script này đo token thực từ Claude API cho mọi sample.

### "Tôi muốn so sánh v1 vs v2"
```bash
# v1 (Hán — falsified, chỉ để reference):
echo "văn bản" | python compressor.py compress --stats

# v2 (production):
echo "văn bản" | python compressor_v2.py compress --stats
```

---

## Tóm tắt nhanh — 3 lệnh để nhớ

```bash
# 1. Nén và xem ratio
python compressor_v2.py compress --in file.txt --stats

# 2. Hỏi Claude với SIGIL
echo "câu hỏi" | python scripts/sigil_chat.py

# 3. Chat REPL đa vòng
python scripts/sigil_chat.py --repl
```

Chúc bạn dùng vui!

---

## Tài liệu tham khảo trong repo

- **`README.md`** — overview kỹ thuật
- **`docs/2026-04-20-sigil-v2-findings.md`** — báo cáo empirical về 5 methods
- **`docs/2026-04-20-sigil-v1-retrospective.md`** — v1 falsification
- **`docs/superpowers/specs/2026-04-20-sigil-language-design.md`** — design spec gốc
- **`docs/superpowers/plans/2026-04-20-sigil-implementation.md`** — plan gốc
