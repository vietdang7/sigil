# Báo cáo A/B: token TRƯỚC vs SAU khi thêm SIGIL + Headroom
## Cùng một câu hỏi thuế TNCN, đo bằng 2 lần chạy Sonnet 4.6 thật

**Ngày:** 2026-06-14
**Câu hỏi test (giống hệt cả 2 nhánh):**
> "Mức giảm trừ gia cảnh năm 2026 cho bản thân người nộp thuế và cho mỗi người phụ thuộc là bao nhiêu? Nêu căn cứ pháp lý (số hiệu văn bản, điều/khoản) và thời điểm áp dụng."

**Notebook:** `733c1055…` (35 nguồn web về giảm trừ gia cảnh 2026, đã deep-search).
**Đo bằng:** tiktoken cl100k (proxy Claude). Hai agent Sonnet 4.6 chạy thật, không mô phỏng.

---

## 1. KẾT QUẢ — một dòng

| | Token tool-output nạp vào context | Câu trả lời |
|---|--:|---|
| **BEFORE** (Claude Code + nlm CLI) | **63 336** | đúng ✓ |
| **AFTER** (+ Headroom + SIGIL) | **48 652** | đúng ✓ (số khớp 100%) |
| **Tiết kiệm** | **−14 684 (−23.2%)** | không mất fidelity |

> "Token tool-output" = tổng token của các output lệnh `nlm` mà agent đọc vào context để trả lời. Đây chính là phần Claude Code **thực sự tốn** cho việc tra cứu, và là phần duy nhất SIGIL/Headroom tác động.

---

## 2. Cách chạy (đã thực thi, tái lập được)

### Nhánh BEFORE — "bình thường"
Spawn **Sonnet 4.6** đóng vai trợ lý trong Claude Code, đưa câu hỏi + notebook, KHÔNG nhắc gì về nén. Nó tự hành xử như trợ lý cẩn thận:
1. `nlm query notebook … --json` → câu trả lời RAG
2. `nlm list sources … --json` → 35 nguồn
3. `nlm content source <Luật 109> ` → **mở nguyên văn luật để verify**
4. `nlm content source <nguồn MISA>` → mở thêm 1 nguồn verify

→ 4 output thô đổ vào context = **63 336 token**. (Agent báo dùng 47 796 token tổng — gồm cả suy luận.)

### Nhánh AFTER — thêm 2 bộ nén
Lấy **đúng 4 output đó**, áp công cụ đúng vai:
- 2 file `--json` → **Headroom** (nén nội dung máy)
- 2 file prose luật → **SIGIL `--dedia`** (nén prose VN, lossless số)
- cộng **primer SIGIL 1 lần** (~1 419 token, để model giải mã)

Rồi spawn **Sonnet 4.6 thứ hai** trả lời CÙNG câu hỏi nhưng **chỉ từ bản nén + primer** (khó hơn: không có query mớm sẵn). Nó tự giải mã ký hiệu SIGIL và trả lời.

---

## 3. Token tiết kiệm theo từng payload

| Output CLI | Loại | Công cụ | BEFORE | AFTER | Giảm |
|---|---|---|--:|--:|--:|
| `query … --json` | JSON máy | **Headroom** | 7 888 | 4 032 | **48.9%** |
| `list sources --json` | JSON máy | **Headroom** | 4 415 | 2 693 | **39.0%** |
| nguồn MISA (prose) | prose VN | **SIGIL dedia** | 14 051 | 10 798 | 23.2% |
| nguồn Luật 109 (prose) | prose VN | **SIGIL dedia** | 36 982 | 29 710 | 19.7% |
| SIGIL primer | (1 lần) | — | 0 | +1 419 | — |
| **TỔNG** | | | **63 336** | **48 652** | **23.2%** |

**Đọc bảng:**
- Headroom thắng đậm % trên JSON (39–49%) nhưng JSON nhỏ → tiết kiệm tuyệt đối vừa phải (~5 600 token).
- SIGIL thắng % khiêm tốn (20–23%) nhưng prose luật to → tiết kiệm tuyệt đối lớn nhất (~10 500 token, riêng Luật 109 cắt 7 272).
- Hai cái cộng lại mới ra 23% tổng — **đúng tinh thần bổ trợ, mỗi cái lo một loại payload.**

---

## 4. Chất lượng — KHÔNG mất gì

| Tiêu chí | BEFORE | AFTER (từ bản nén) |
|---|---|---|
| Bản thân | 15,5 triệu/tháng | **15,5 triệu/tháng** ✓ |
| Người phụ thuộc | 6,2 triệu/tháng | **6,2 triệu/tháng** ✓ |
| Căn cứ | NQ 110/2025/UBTVQH15, Điều 10 Luật 109/2025 | **giống hệt** ✓ |
| Hiệu lực | 01/01/2026 + 01/07/2026 | **giống hệt** ✓ |
| GUARD `sigil verify` | — | **✅ PASS** (không bịa số) |

AFTER agent giải mã ký hiệu SIGIL đúng (`Cut`=giảm trừ, `Resolution`=Nghị quyết, `PIT`, `NA`=Quốc hội…) và còn moi thêm được Công văn 1296/CT-NVT từ nguồn nén. **Nén không làm hỏng số/điều khoản.**

---

## 5. ⚠️ Cảnh báo trung thực — khi nào 23% này THỰC SỰ đáng

Con số tiết kiệm là **trên footprint context** (phần tài liệu nằm trong context). Nhưng có 2 chi phí ẩn:

1. **Chi phí giải mã.** Model phải tốn token suy luận để giải mã SIGIL. Trong **một câu hỏi lẻ**, overhead giải mã có thể ăn gần hết phần tiết kiệm — thực tế agent AFTER tiêu tổng nhiều token hơn BEFORE (63k vs 48k token agent) vì phải đọc primer + giải mã. Tiết kiệm 23% chỉ hiện rõ ở **footprint**, không phải ở "token sinh ra 1 câu trả lời lẻ".
2. **Primer cố định ~1 419 token**, chỉ hoàn vốn khi prose nén đủ lớn.

**Vậy 23% đáng khi nào?**
- ✅ **Phiên Claude Code DÀI, nhiều lượt, tra cùng bộ tài liệu** → context được mang theo/đọc lại qua nhiều turn → 23% nhân lên mỗi turn, primer + decode trả 1 lần. Đây là thắng lớn.
- ✅ **Khi buộc phải nhồi nguồn luật thô lớn** (như Luật 109 36k token) → SIGIL cắt tuyệt đối nhiều.
- ✅ **Headroom thì gần như luôn đáng** (lossless-retrievable, không có primer, không cần giải mã thủ công) → bật `headroom wrap claude` là xong.
- ❌ **Một câu hỏi lẻ, dùng `nlm query` là đủ** → đừng nhồi nguồn thô. Lúc đó BEFORE chỉ ~12k token (2 JSON), nén ít tác dụng, mà overhead SIGIL không bõ.

---

## 6. Bài học cốt lõi (đọc kỹ phần này)

1. **Phần lớn 63k token BEFORE đến từ việc agent MỞ NGUYÊN VĂN 2 nguồn luật để verify (51k/63k).** Chính hành vi "cẩn thận đọc luật gốc" tạo ra tải token — và đó là chỗ SIGIL có đất diễn.
2. **Nếu agent chỉ tin `nlm query`** (không mở nguồn thô) thì BEFORE đã chỉ ~12k token ngay từ đầu — rẻ hơn cả AFTER-có-nhồi. → **Đòn bẩy số 1 vẫn là "hỏi thay vì nhồi", nén là số 2.**
3. **Công thức tối ưu nhất:** `nlm query` để lấy câu trả lời (rẻ) **+** Headroom tự nén mọi JSON **+** SIGIL chỉ khi buộc phải inline nguyên văn điều khoản dài, kèm `sigil verify` chốt số.

---

## 7. Tái lập

```bash
cd /Users/vietdang/lang-research
# BEFORE: bundle thô agent đã nạp
ls data/flow_ab/raw/         # 01_query.json 02_list.json 03_source.txt 04_law.txt
# đo thô:
.venv/bin/python scripts/flow_measure.py headroom --in data/flow_ab/raw/01_query_gtgc.json
.venv/bin/python scripts/flow_measure.py headroom --in data/flow_ab/raw/02_list_sources.json
.venv/bin/python scripts/flow_measure.py sigil    --in data/flow_ab/raw/03_source_2c70eb7b.txt
.venv/bin/python scripts/flow_measure.py sigil    --in data/flow_ab/raw/04_source_c693ed43.txt
# AFTER bản nén SIGIL nằm ở data/flow_ab/comp/*.sigil ; primer: sigil.py primer
# GUARD: sigil.py verify --source <nguồn> --target <câu trả lời>
```

**Số tổng:** BEFORE 63 336 → AFTER 48 652 token (**−23.2%**), câu trả lời khớp 100%, GUARD PASS.
Nền: `docs/2026-06-14-playbook-deep-flow-3-tools.md`, `docs/headroom-sigil-combo.md`.
