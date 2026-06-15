# Playbook: kết hợp NotebookLM CLI × Headroom × SIGIL
## Luồng "kéo thông tin mới nhất từ web → trả lời tiết kiệm token, an toàn số"

**Ngày:** 2026-06-14
**Dùng cho:** mọi chủ đề pháp lý/thuế/doanh nghiệp VN cần thông tin MỚI từ internet rồi hỏi đáp.
**Nền số liệu:** đã chạy thật trên chủ đề "giảm trừ gia cảnh 2026" — xem `docs/2026-06-14-deep-flow-sigil-headroom-results.md`. Playbook này biến lần chạy đó thành quy trình bạn tự lặp được.

---

## 0. Mô hình tư duy — TOOL NÀO CHO PAYLOAD NÀO (học thuộc bảng này)

Ba công cụ, ba việc khác nhau. **Đặt sai chỗ là phí công.**

| Payload bạn đang cầm | Công cụ đúng | Mong đợi thực tế |
|---|---|---|
| Cần dữ liệu mới từ web | **NotebookLM `research`** | kéo ~40 nguồn |
| Câu hỏi cần câu trả lời | **NotebookLM `query`** (RAG) | 205k token nguồn → ~300 token trả lời |
| Output `--json` của CLI | **Headroom** | 12–39% |
| Prose tiếng Việt phải inline nguyên văn | **SIGIL** (`--dedia`) | 8–28%, **số lossless** |
| Báo cáo/prose tiếng Việt qua Headroom | (không có tác dụng) | **0% noop** |
| JSON qua SIGIL | (không phải việc của nó) | bỏ qua |

> **Luật bất di bất dịch #1:** đòn bẩy lớn nhất là **HỎI thay vì NHỒI** (`query` thay vì dán nguồn thô). Nén chỉ tỉa phần biên SAU khi đã chọn đúng pattern lấy dữ liệu.
> **Luật bất di bất dịch #2:** với thuế/số tiền/điều khoản — **luôn `sigil verify`** trước khi tin câu trả lời.

---

## 1. Chuẩn bị (1 lần)

```bash
cd /Users/vietdang/lang-research
nlm login --check                         # phải thấy "Authentication valid"
.venv/bin/python -c "import headroom, tiktoken; print('OK', headroom.__version__)"
ls scripts/flow_measure.py sigil.py       # 2 công cụ đo đã có sẵn
```

Đặt biến cho cả phiên (đổi theo chủ đề của bạn):
```bash
TOPIC="Mức giảm trừ gia cảnh và người phụ thuộc TNCN mới nhất 2026 theo Luật 109/2025/QH15"
QUESTION="Mức giảm trừ gia cảnh cho bản thân và mỗi người phụ thuộc từ 2026 là bao nhiêu? Trích căn cứ."
TITLE="deep-flow test: $(echo "$TOPIC" | cut -c1-40)"
```

---

## 2. Luồng từng bước (mỗi bước kèm chặng ĐO)

### Bước 1 — Tạo notebook, lấy ID xác định
```bash
nlm notebook create "$TITLE"
# copy "notebook_id" từ JSON trả về:
NB=<dán-notebook-id-vào-đây>
```

### Bước 2 — Deep-search web (chạy nền ~5 phút)
```bash
mkdir -p data/flow
nlm research start "$TOPIC" --mode deep --source web -n "$NB"
# ghi lại Task ID nếu muốn; rồi poll tới khi xong:
nlm research status "$NB" --max-wait 360 --poll-interval 20 --full | tee data/flow/02_status_final.txt
```
- `--mode deep` = ~40 nguồn (web only). Đổi `fast` (~30s, ~10 nguồn) khi chỉ test ống dẫn.
- Output gồm **một báo cáo tổng hợp prose** + **danh sách nguồn**.

> 🔬 **ĐO chặng báo cáo** (để tự thấy cả 2 tool đều yếu trên prose tổng hợp):
> ```bash
> .venv/bin/python scripts/flow_measure.py headroom --in data/flow/02_status_final.txt --label report
> .venv/bin/python scripts/flow_measure.py sigil    --in data/flow/02_status_final.txt --label report
> ```
> Kỳ vọng: Headroom **0%** (noop), SIGIL ~7%/19% — báo cáo deep-search vốn-từ-mở, **nén kém**. Đừng nhồi nguyên báo cáo này; nó để bạn ĐỌC, không để làm context.

### Bước 3 — Import nguồn (chạy nền, vài phút)
```bash
nlm research import "$NB" --cited-only        # chỉ nguồn được báo cáo trích dẫn (gọn)
# hoặc bỏ --cited-only để import tất cả
```

### Bước 4 — Liệt kê nguồn dạng JSON → **Headroom**
```bash
nlm list sources "$NB" --json > data/flow/04_sources.json
.venv/bin/python scripts/flow_measure.py headroom --in data/flow/04_sources.json --label list_sources
```
Kỳ vọng: **~39%** (`smart_crusher`). Đây là chỗ Headroom thật sự kéo token. Lấy danh sách `source_id` từ file này cho bước sau.

### Bước 5 — (CHỈ khi cần nguyên văn) lấy nguồn thô → **SIGIL**
```bash
SID=<source-id-của-văn-bản-luật>
nlm content source "$SID" -o data/flow/05_src.txt
.venv/bin/python sigil.py analyze --in data/flow/05_src.txt            # XEM % trước
.venv/bin/python sigil.py analyze --in data/flow/05_src.txt --dedia    # dedia thường gấp đôi
```
- `analyze` báo **< 40%** ⇒ thường **KHÔNG bõ** nén (trừ khi file cực lớn — xem ngưỡng ở §4).
- Nếu nén: `sigil.py encode --in ... --dedia --out ...` rồi dán **primer + bản nén** vào context.
- **Bắt buộc** sau khi có câu trả lời: `sigil.py verify --source 05_src.txt --target <answer>`.

### Bước 6 — HỎI (đòn bẩy chính) → **Headroom** trên vỏ JSON
```bash
nlm query notebook "$NB" "$QUESTION" --json > data/flow/06_query.json
.venv/bin/python scripts/flow_measure.py headroom --in data/flow/06_query.json --label query_json
# tách ruột answer:
.venv/bin/python -c "import json;d=json.load(open('data/flow/06_query.json'));open('data/flow/06_answer.txt','w').write(d.get('answer') or d.get('response') or '')"
cat data/flow/06_answer.txt
```

### Bước 7 — GUARD số (chốt an toàn, không bỏ qua)
```bash
.venv/bin/python sigil.py verify --source data/flow/05_src.txt --target data/flow/06_answer.txt
```
`✅ PASS` = không số nào bị bịa. `❌ FAIL` = đọc tay ngay.

---

## 3. Thí nghiệm CỐT LÕI — "HỎI vs NHỒI" (đo đòn bẩy lớn nhất)

Đây là phép so sánh đáng giá nhất của cả playbook.

**Nhánh A — NHỒI (anti-pattern):** đếm token nếu bạn dán nguồn thô vào context.
```bash
# tổng token mọi nguồn thô bạn định nhồi:
for SID in <id1> <id2> <id3>; do nlm content source "$SID" -o /tmp/s.txt 2>/dev/null; \
  .venv/bin/python -c "import tiktoken,sys;print(len(tiktoken.get_encoding('cl100k_base').encode(open('/tmp/s.txt').read())))"; done
# cộng lại (lần chạy mẫu: 2 nguồn = 205.148 token)
```

**Nhánh B — HỎI (đúng pattern):** token của câu trả lời RAG.
```bash
.venv/bin/python -c "import tiktoken;print(len(tiktoken.get_encoding('cl100k_base').encode(open('data/flow/06_answer.txt').read())))"
# lần chạy mẫu: 307 token
```

**Đối chiếu:** mẫu của chúng ta = **205.148 → 307 token (~670×)**. So với SIGIL dedia 28% hay Headroom 39% — pattern thắng áp đảo. **Kết luận: tối ưu pattern TRƯỚC, nén SAU.**

---

## 4. Ngưỡng quyết định (đọc kết quả → hành động)

| Quan sát | Hành động |
|---|---|
| Câu hỏi trả lời được bằng `nlm query` | ✅ **Dùng query.** Không nhồi nguồn. Hết chuyện. |
| Bắt buộc trích nguyên văn điều khoản | Lấy nguồn thô → `analyze` → nén nếu `--dedia ≥ ~25%` **và** file lớn |
| `analyze` < 25% và file nhỏ (<5k token) | ❌ Đừng nén — primer không hoàn vốn, dán thẳng bản tự nhiên |
| File luật rất lớn (Thông tư ~168k token) buộc phải inline | ✅ `--dedia` đáng dùng: tiết kiệm tuyệt đối lớn (−46k token), số vẫn lossless |
| Có bất kỳ `--json` nào của CLI vào context | ✅ Để Headroom cắt (12–39%) — bật `headroom wrap claude` cho tự động |
| `sigil verify` báo FAIL | 🚨 Dừng, kiểm tay. An toàn số > token. |

**Cấu hình "set-and-forget":** chạy phiên agent dưới `headroom wrap claude` → mọi tool-output/JSON tự nén, bạn chỉ cần nhớ tay phần SIGIL cho prose VN dán vào.

---

## 5. Bảng ghi kết quả (điền mỗi lần chạy)

```
Chủ đề: __________________________   Mode: deep/fast   Số nguồn: ___

Chặng                     | Tool      | Raw tok | Sau   | Giảm% | Ghi chú
Báo cáo deep-search       | Headroom  |         |       | ~0    | noop (prose)
Báo cáo deep-search       | SIGIL     |         |       |       | thấp, đừng nhồi
list sources --json       | Headroom  |         |       |       | ← Headroom thắng
nguồn luật thô (nếu lấy)  | SIGIL dd  |         |       |       | số lossless?
query --json (vỏ)         | Headroom  |         |       |       |
câu trả lời (ruột)        | SIGIL dd  |         |       |       |
--------------------------------------------------------------------
NHỒI (tổng nguồn thô): _______ tok   vs   HỎI (answer): _______ tok   = ____×
GUARD verify câu trả lời: PASS / FAIL
```

---

## 6. Checklist chạy nhanh

```
[ ] B0. nlm login --check OK
[ ] B1. Tạo notebook, lưu $NB
[ ] B2. research start --mode deep → status (nền ~5')   → ĐO báo cáo (2 tool)
[ ] B3. research import --cited-only
[ ] B4. list sources --json                              → ĐO Headroom (~39%)
[ ] B5. (nếu cần nguyên văn) content source → analyze    → ĐO SIGIL, nén nếu đáng
[ ] B6. query notebook --json                            → ĐO Headroom vỏ + tách answer
[ ] B7. sigil verify answer vs nguồn                     → GUARD số
[ ] B8. Thí nghiệm HỎI vs NHỒI (§3)                      → ghi tỉ lệ ×
[ ] B9. Điền bảng §5, đối chiếu ngưỡng §4 → quyết định
[ ] B10. Dọn: nlm delete notebook $NB (khi xong)
```

---

## Phụ lục — vì sao tin số ở đây
- Token = `tiktoken cl100k_base`, proxy Claude đã kiểm cho tiếng Việt.
- `scripts/flow_measure.py`: `headroom` mô phỏng role="tool" (đúng cách Headroom thấy tool-output); `sigil` đo codec + dedia và tự kiểm round-trip số.
- Mọi % trong playbook đến từ lần chạy thật 2026-06-14 (`data/flow/`, `docs/2026-06-14-deep-flow-sigil-headroom-results.md`), không phải con số quảng cáo.
- Headroom 0.25.0 thật trong `.venv`; SIGIL lossless số/điều khoản đã verify ở mọi chặng kể cả Thông tư 168k token.
```
