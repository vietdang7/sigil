# Hướng dẫn test trực tiếp: TRƯỚC vs SAU khi dùng SIGIL + Headroom
## Use case: hỏi đáp về Luật Thuế Thu nhập Cá nhân 2025 (Luật 109/2025/QH15)

**Ngày:** 2026-06-14
**Mục tiêu:** Đo **bằng chứng thật**, không tin con số quảng cáo — xem việc dùng SIGIL (+Headroom) có thực sự (a) tiết kiệm token và (b) **không làm sai số/điều khoản** khi trả lời câu hỏi thuế TNCN hay không. Kết thúc test bạn có một bảng số liệu để **tự quyết định** dùng hay không.

---

## 0. Hiểu đúng kỳ vọng TRƯỚC khi test (đọc kỹ — tránh thất vọng)

Hai công cụ nén **hai loại nội dung khác nhau**, không thay thế nhau:

| Công cụ | Nén cái gì | Trên văn bản luật TNCN tiếng Việt |
|---|---|---|
| **SIGIL** | Prose pháp lý/doanh nghiệp tiếng Việt (tài liệu bạn dán vào) | **17%** (codec) / **31%** (+dedia) — đã đo trên `data/user_doc_pit.txt` |
| **Headroom** | Nội dung MÁY: JSON tool-output, log, code, RAG | **0%** (`router:protected:user_message`) — Headroom **không đụng** prose VN |

**Hệ quả thẳng thắn cho use case này:**
1. Khi bạn chỉ **hỏi đáp trên văn bản luật**, toàn bộ phần token tiết kiệm đến từ **SIGIL**. Headroom đóng góp **≈ 0** vì nó cố ý không nén prose tiếng Việt.
2. Trên đúng tài liệu PIT mẫu, `sigil.py analyze` **khuyến nghị "KHÔNG NÊN NÉN"** vì mức giảm (17–31%) dưới ngưỡng 40% và còn chi phí "primer". Đây là một **kết quả hợp lệ** — test có thể chứng minh combo *không bõ công* cho tài liệu loại này. Mục tiêu của test là để bạn **thấy điều đó bằng số**, không phải để "chứng minh combo tốt".
3. Headroom **chỉ phát huy** khi phiên làm việc có nhiều tool-output/JSON/RAG (ví dụ agent tra cứu nhiều file). Phần 4 cho bạn cách đo riêng chỗ đó.

> Nguyên tắc vàng của SIGIL: **lossless cho mọi con số và tham chiếu Điều/Khoản/%**. Test này chấm điểm nặng nhất vào tiêu chí đó — vì với thuế, sai một con số là hỏng cả câu trả lời.

---

## 1. Chuẩn bị môi trường (1 lần)

```bash
cd /Users/vietdang/lang-research

# Kiểm tra công cụ sẵn sàng
.venv/bin/python --version                 # kỳ vọng: Python 3.11.x
.venv/bin/python -c "import headroom; print('headroom', headroom.__version__)"   # 0.25.0
.venv/bin/python -c "import tiktoken; print('tiktoken OK')"
```

Các artifact dùng cho test đã được tạo sẵn trong `data/`:

| File | Là gì |
|---|---|
| `data/user_doc_pit.txt` | **Bản TỰ NHIÊN** (điều kiện A — "trước"). Trích Điều 1,2,5,7,9,10,12,13 Luật TNCN 2025. |
| `data/pit_sigil.txt` | Bản **SIGIL codec** (điều kiện B). |
| `data/pit_sigil_dedia.txt` | Bản **SIGIL + dedia** (nén mạnh hơn, bỏ dấu). |
| `data/pit_primer.txt` | **Primer** (bảng từ điển) — dán 1 lần vào đầu phiên để model giải mã được bản SIGIL. |

Tạo lại bất cứ lúc nào:
```bash
.venv/bin/python sigil.py encode --in data/user_doc_pit.txt        --out data/pit_sigil.txt
.venv/bin/python sigil.py encode --in data/user_doc_pit.txt --dedia --out data/pit_sigil_dedia.txt
.venv/bin/python sigil.py primer > data/pit_primer.txt
```

---

## 2. PHẦN 1 — Đo nén token (offline, không cần gọi API, chạy là ra số)

Đây là số liệu khách quan nhất, deterministic, tái lập 100%.

```bash
cd /Users/vietdang/lang-research

echo "===== SIGIL: codec ====="
.venv/bin/python sigil.py analyze --in data/user_doc_pit.txt

echo "===== SIGIL: codec + dedia ====="
.venv/bin/python sigil.py analyze --in data/user_doc_pit.txt --dedia
```

**Kết quả tham chiếu (đã chạy 2026-06-14):**

| Chế độ | Token tự nhiên | Token sau nén | Giảm | Số/điều khoản lossless | Khuyến nghị của tool |
|---|---|---|---|---|---|
| codec | 1760 | 1454 | **17%** | OK | KHÔNG NÊN NÉN |
| codec + dedia | 1760 | 1218 | **31%** | OK | KHÔNG NÊN NÉN |

> ⚠️ "primer (cache 1 lần): ~1419 tok" — primer là chi phí cố định nạp 1 lần/phiên. Nó chỉ **hoàn vốn** khi bạn dán **nhiều/đủ dài** tài liệu nén trong cùng phiên. Hỏi 1 câu lẻ trên 1 đoạn ngắn → primer ăn hết phần tiết kiệm. Đây chính là lý do tool báo "KHÔNG NÊN NÉN".

**Kiểm chứng Headroom không nén prose VN (để bạn tự thấy 0%):**
```bash
.venv/bin/python - <<'PY'
from headroom import compress, CompressConfig
txt = open("data/user_doc_pit.txt", encoding="utf-8").read()
res = compress([{"role":"user","content":txt}],
               model="claude-3-5-sonnet-20241022",
               config=CompressConfig(protect_recent=1, min_tokens_to_compress=20))
print("transforms_applied:", res.transforms_applied)
print("tokens_saved     :", res.tokens_saved)
PY
```
Kỳ vọng: `transforms_applied: ['router:protected:user_message']`, `tokens_saved = 0`.

---

## 3. PHẦN 2 — A/B test chất lượng trả lời (cốt lõi: "trước vs sau")

Đây là phép thử quan trọng nhất: **bản nén có làm model trả lời SAI đi không?** Token rẻ mà sai số thuế thì vô dụng.

### 3.1. Bộ câu hỏi test + ĐÁP ÁN CHUẨN (ground truth)

10 câu dưới đây đều có **con số/điều khoản xác định** lấy trực tiếp từ `data/user_doc_pit.txt` — để chấm điểm khách quan.

| # | Câu hỏi | Đáp án đúng (số + căn cứ) |
|---|---|---|
| Q1 | Cá nhân cư trú được xác định theo tiêu chí ngày như thế nào? | **183 ngày** trở lên trong 01 năm dương lịch hoặc 12 tháng liên tục — Điều 2, Khoản 2 điểm a |
| Q2 | Doanh thu kinh doanh năm bao nhiêu thì KHÔNG phải nộp thuế? | Từ **500 triệu đồng/năm trở xuống** — Điều 7, Khoản 1 |
| Q3 | Thuế suất với cá nhân kinh doanh doanh thu trên 3 tỷ đến 50 tỷ? | **17%** — Điều 7, Khoản 2 điểm c |
| Q4 | Bậc cao nhất của biểu thuế lũy tiến áp dụng mức thuế suất nào, cho thu nhập nào? | **35%**, cho phần trên **1.200 triệu/năm** (trên 100 triệu/tháng) — Điều 9, Bậc 5 |
| Q5 | Mức giảm trừ gia cảnh cho bản thân người nộp thuế? | **15,5 triệu/tháng** (186 triệu/năm) — Điều 10 điểm a |
| Q6 | Mức giảm trừ cho mỗi người phụ thuộc? | **6,2 triệu/tháng** — Điều 10 điểm b |
| Q7 | Thuế suất với thu nhập từ đầu tư vốn của cá nhân cư trú? | **5%** — Điều 12, Khoản 1 |
| Q8 | Thuế với chuyển nhượng chứng khoán tính thế nào? | **0,1%** trên giá chuyển nhượng từng lần — Điều 13, Khoản 2 |
| Q9 | Chuyển nhượng vốn mà không xác định được giá mua thì tính thuế ra sao? | **2%** trên giá chuyển nhượng — Điều 13, Khoản 1 |
| Q10 | Nhân lực công nghệ số chất lượng cao được miễn thuế lương bao lâu? | **05 năm** — Điều 5, Khoản 2 |

> Bạn có thể thêm câu của riêng mình, nhưng hãy chọn câu **có đáp án số rõ ràng** để chấm đúng/sai được.

### 3.2. Hai điều kiện chạy

Chạy **cùng 10 câu hỏi** trên cả hai điều kiện. Dùng phiên Claude (chat hoặc Claude Code) **mới, sạch** cho mỗi điều kiện để không lẫn ngữ cảnh.

#### 🅰️ Điều kiện A — "TRƯỚC" (baseline, không nén)
Mở phiên mới, dán nguyên văn:
```
[NGỮ CẢNH — Luật Thuế TNCN 2025, trích]
<dán toàn bộ nội dung data/user_doc_pit.txt>

[YÊU CẦU] Chỉ trả lời dựa trên ngữ cảnh trên. Mỗi câu nêu rõ con số và trích dẫn Điều/Khoản. Nếu không có trong ngữ cảnh, nói "không có trong văn bản".

[CÂU HỎI] Q1: ...
```

#### 🅱️ Điều kiện B — "SAU" (SIGIL + Headroom)
Mở phiên mới, dán theo thứ tự: **(1) primer → (2) bản SIGIL → (3) câu hỏi**:
```
[BẢNG GIẢI MÃ — đọc để hiểu ký hiệu nén bên dưới]
<dán toàn bộ data/pit_primer.txt>

[NGỮ CẢNH ĐÃ NÉN — Luật Thuế TNCN 2025]
<dán toàn bộ data/pit_sigil.txt>   (hoặc data/pit_sigil_dedia.txt nếu test bản nén mạnh)

[YÊU CẦU] Giải mã ngữ cảnh nén trên rồi chỉ trả lời dựa trên đó. Mỗi câu nêu rõ con số và trích dẫn Điều/Khoản. Tuyệt đối không bịa số.

[CÂU HỎI] Q1: ...
```

> **Headroom ở đâu trong điều kiện B?** Nếu bạn chạy trong Claude Code có `headroom wrap claude` (hoặc MCP), Headroom tự cắt **tool-output/JSON** sinh ra trong phiên. Với hỏi-đáp prose thuần như trên, Headroom = 0% (đã chứng minh ở Phần 2) → ở test này phần tiết kiệm token gần như **toàn bộ do SIGIL**. Đừng kỳ vọng Headroom thêm gì cho riêng câu hỏi luật.

### 3.3. Chấm điểm mỗi câu trả lời

Với **từng câu, từng điều kiện**, ghi 3 cột:

1. **Số đúng?** (0/1) — con số trả lời có khớp đáp án chuẩn không.
2. **Điều/Khoản đúng?** (0/1) — trích dẫn đúng điều khoản không.
3. **Guard PASS?** — chạy lệnh dưới để máy kiểm "model có bịa số không":

```bash
# Lưu câu trả lời của model vào /tmp/ans.txt rồi:
.venv/bin/python sigil.py verify --source data/user_doc_pit.txt --target /tmp/ans.txt
```
- `✅ GUARD PASS` = mọi số trong câu trả lời đều có trong văn bản gốc (không bịa).
- `❌ GUARD FAIL` = có số lạ → **đọc tay ngay**, đây là tín hiệu nguy hiểm nhất.

> Lưu ý: GUARD bắt "số bịa ra", **không** bắt "số đúng nhưng dẫn sai ngữ cảnh". Vì vậy vẫn cần cột 1 & 2 chấm tay.

### 3.4. Bảng tổng hợp (điền vào)

```
ĐIỀU KIỆN A (TRƯỚC / tự nhiên)        | ĐIỀU KIỆN B (SAU / SIGIL)
Câu | Số đúng | Điều đúng | Guard     | Câu | Số đúng | Điều đúng | Guard
Q1  |   ?     |    ?      |  ?        | Q1  |   ?     |    ?      |  ?
Q2  |   ?     |    ?      |  ?        | Q2  |   ?     |    ?      |  ?
...                                    | ...
Q10 |   ?     |    ?      |  ?        | Q10 |   ?     |    ?      |  ?
-----------------------------------    | -----------------------------------
Tổng số đúng /10:  ___                 | Tổng số đúng /10:  ___
Tổng điều đúng/10: ___                 | Tổng điều đúng/10: ___
Guard FAIL:        ___                 | Guard FAIL:        ___
Token ngữ cảnh:    1760                | Token ngữ cảnh: 1454 (codec) / 1218 (dedia)
                                       | + primer 1 lần: ~1419
```

---

## 4. (Tùy chọn) PHẦN 3 — Đo chỗ Headroom THỰC SỰ ăn tiền

Để thấy combo bổ trợ nhau, đo Headroom trên **nội dung máy** (nơi SIGIL bó tay còn Headroom toả sáng). Dùng payload JSON có sẵn:

```bash
cd /Users/vietdang/lang-research
.venv/bin/python - <<'PY'
import json
from headroom import compress, CompressConfig
data = open("data/probe_payloads.json", encoding="utf-8").read()
res = compress([{"role":"tool","content":data}],
               model="claude-3-5-sonnet-20241022",
               config=CompressConfig(protect_recent=1, min_tokens_to_compress=20))
print("transforms_applied:", res.transforms_applied)
print("tokens_saved     :", res.tokens_saved)
PY
```
Kỳ vọng: transform kiểu `smart_crusher`, `tokens_saved > 0` (JSON lặp → 60–66% theo combo-doc). → Đây là minh hoạ: **trong một phiên agent thật**, Headroom cắt tool-output, SIGIL cắt tài liệu luật bạn dán — cộng dồn, không giẫm chân.

---

## 5. Đọc kết quả & ngưỡng quyết định

Sau khi điền bảng 3.4, đối chiếu:

| Quan sát | Kết luận hành động |
|---|---|
| B **giữ nguyên** số đúng & điều đúng như A, **0 Guard FAIL** | ✅ Nén **an toàn về chất lượng**. Câu hỏi còn lại chỉ là token có bõ không. |
| B **kém hơn** A ở "số đúng" hoặc có **Guard FAIL** | ❌ **Không dùng bản nén** cho thuế. Chất lượng quan trọng hơn token. Thử lại với codec (bỏ `--dedia`). |
| Token tiết kiệm (A − B) **lớn hơn** chi phí primer khi tính cả phiên dùng lại nhiều lần | ✅ Đáng nén. |
| Bạn chỉ hỏi **1–2 câu lẻ**, tài liệu ngắn | ❌ Primer không hoàn vốn → **dán thẳng bản tự nhiên** (điều kiện A). Đúng như tool khuyến nghị. |

**Khuyến nghị thực dụng cho riêng tài liệu PIT này** (dựa trên số đo 17–31%):
- Hỏi-đáp lặt vặt → dùng **bản tự nhiên** (A). Đơn giản, không rủi ro giải mã.
- Chỉ cân nhắc SIGIL khi bạn nạp **một lần** cả tập luật/nghị định **dài** rồi hỏi **hàng chục câu** trong cùng phiên (lúc đó primer hoàn vốn và 17–31% × văn bản lớn mới thành đáng kể).
- Bật `headroom wrap claude` cho phiên agent (tra cứu nhiều file, tool-output JSON) — đó mới là chỗ Headroom kéo token xuống nhiều nhất.

---

## 6. Checklist chạy nhanh

```
[ ] B1. Kiểm môi trường (Phần 1)
[ ] B2. Chạy `sigil.py analyze` (Phần 2) — ghi % giảm
[ ] B3. Chạy đoạn Headroom prose — xác nhận 0% (Phần 2)
[ ] B4. Mở phiên A, dán pit_natural + 10 câu, lưu trả lời
[ ] B5. Mở phiên B, dán primer + pit_sigil + 10 câu, lưu trả lời
[ ] B6. Chấm 3 cột (số/điều/guard) cho cả A và B
[ ] B7. (tùy chọn) Đo Headroom trên JSON (Phần 3)
[ ] B8. Điền bảng 3.4, đối chiếu Phần 5, ra quyết định
```

---

### Phụ lục — vì sao tin được con số ở đây
- Token đo bằng `tiktoken cl100k_base` — proxy tokenizer Claude đã kiểm cho tiếng Việt (xem `sigil.py:28`).
- Số nén SIGIL, Headroom 0% trên prose VN, và Headroom 60–66% trên JSON đều **chạy thật** trên máy này (Headroom 0.25.0 trong `.venv`), không phải lý thuyết — xem `docs/headroom-sigil-combo.md`.
- GUARD round-trip đã PASS trên chính tài liệu PIT (`sigil.py verify`), nên số/điều khoản được bảo toàn ở khâu mã hoá; rủi ro còn lại nằm ở khâu model **giải mã & suy luận** — đó là cái Phần 2 đo.
