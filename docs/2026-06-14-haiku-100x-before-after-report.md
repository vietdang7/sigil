# Báo cáo N=100: chất lượng & token TRƯỚC vs SAU nén (SIGIL+Headroom)
## Stress-test fidelity bằng 200 sub-agent Haiku trên cùng câu hỏi thuế

**Ngày:** 2026-06-14
**Model agent:** Claude Haiku 4.5 (model yếu — chọn cố ý để stress-test: nếu nén làm sai số, Haiku sẽ lộ ra trước Sonnet/Opus).
**Quy mô:** 100 lần BEFORE + 100 lần AFTER = **200 agent**.
**Câu hỏi (giống hệt 200 lần):** mức giảm trừ gia cảnh 2026 cho bản thân & mỗi người phụ thuộc, căn cứ văn bản + điều khoản.
**Ground truth:** bản thân **15,5 triệu/tháng**, người phụ thuộc **6,2 triệu/tháng**, căn cứ NQ 110/2025/UBTVQH15 / Điều 10 Luật 109/2025.

---

## 1. KẾT QUẢ — một bảng

| Chỉ số (trên 100 lần) | **BEFORE** (đọc nguồn THÔ) | **AFTER** (đọc nguồn NÉN SIGIL + primer) |
|---|--:|--:|
| Agent trả về (không chết) | 100/100 | 100/100 |
| Đúng số **bản thân** (15,5) | **100/100** | **100/100** |
| Đúng số **người phụ thuộc** (6,2) | **100/100** | **100/100** |
| Đúng **cả hai số** | **100/100** | **100/100** |
| Đúng **căn cứ** (văn bản/điều khoản) | 100/100 | 100/100 |
| **Hoàn toàn đúng** (số + căn cứ) | **100/100 (100%)** | **100/100 (100%)** |
| Token bundle/lần đọc | 51 052 | **41 962 (−17.8%)** |

**Kết luận thẳng:** nén SIGIL + de-diacritic **KHÔNG làm giảm độ chính xác** — kể cả với model yếu nhất (Haiku), kể cả khi văn bản đã bỏ dấu và thay ký hiệu, **100/100 lần vẫn ra đúng số**. Token đọc giảm **17.8%** mỗi lần mà **không mất gì**.

---

## 2. Thiết kế (vì sao kết quả đáng tin)

- **Bundle cố định, không gọi NotebookLM live** → loại biến nhiễu (rate-limit, mạng, RAG đổi câu trả lời). 200 agent nhận **đúng cùng input**, chỉ khác: THÔ vs NÉN.
- **BEFORE bundle** = 2 nguồn luật thô (MISA + Luật 109/2025), 51 052 token.
- **AFTER bundle** = primer giải mã + 2 nguồn ĐÃ NÉN (SIGIL `--dedia`), 41 962 token.
- **Mỗi agent tự `cat` file** → bundle vào context của chính nó (đo đúng tải token thật mỗi lần).
- **Chấm tự động trong workflow**: structured output {bản thân, người phụ thuộc, căn cứ, điều khoản} → so chuỗi với ground truth ("15,5"/"15.5", "6,2"/"6.2", "110/2025"|"109/2025"|"Điều 10"). Không chấm tay → không thiên vị.
- **AFTER khó hơn BEFORE**: agent phải GIẢI MÃ ký hiệu SIGIL trước khi trả lời (BEFORE đọc thẳng). Vậy mà tỷ lệ đúng vẫn ngang = 100%.

---

## 3. Token & chi phí thực tế của lần chạy

| | Giá trị |
|---|--:|
| Tổng agent | 200 |
| Tổng token sub-agent tiêu thụ | **9 281 210** |
| Tool calls | 944 |
| Thời gian | ~9.4 phút (564.7 s) |
| Token đọc bundle: BEFORE 100× | 5 105 200 |
| Token đọc bundle: AFTER 100× | 4 196 200 |
| **Token tiết kiệm phía AFTER (chỉ riêng đọc bundle)** | **~909 000 (−17.8%)** |

→ Nếu đây là 100 lượt tra cứu thật trong các phiên Claude Code, bản nén cắt ~**909k token** mà không sai một lần nào.

---

## 4. Đọc kết quả — trung thực về phạm vi

**Cái đã chứng minh chắc:**
- Nén SIGIL (kể cả bỏ dấu) **bảo toàn số/điều khoản** ở mức model có thể đọc lại đúng — 200/200, model yếu.
- Phần token tiết kiệm là **thật và miễn phí về chất lượng** cho tác vụ này.

**Cái KHÔNG nên suy diễn quá:**
- Bài test này đo **chất lượng đọc-hiểu bản nén** (phần SIGIL thực sự tác động). Token 17.8% ở đây là của **2 nguồn prose**; con số **23.2%** ở báo cáo trước (`2026-06-14-before-after-token-test.md`) là của **toàn pipeline** (thêm Headroom cắt JSON 39–49%).
- Tác vụ "tìm 15,5 / 6,2" tương đối **dễ tìm** (số xuất hiện nhiều lần). Đây là kịch bản thực tế phổ biến, nhưng **không phải worst-case**. Muốn tìm ngưỡng gãy, cần: nén mạnh tay hơn, hoặc số chỉ xuất hiện 1 lần ở sâu giữa văn bản dài, hoặc câu hỏi suy luận nhiều bước.
- 100% là kết quả của **đúng tác vụ này** — không có nghĩa SIGIL lossless tuyệt đối cho mọi loại câu hỏi. **Luật vàng vẫn giữ:** chạy `sigil verify` cho câu trả lời thuế.

---

## 5. So với báo cáo đơn lẻ trước

| | Single-run (Sonnet, full pipeline) | N=100 (Haiku, nguồn prose) |
|---|---|---|
| Token giảm | 23.2% (63 336→48 652) | 17.8% (51 052→41 962) |
| Chất lượng | đúng (1 lần) | **đúng 100/100 lần** ✓ |
| Đóng góp | đo token toàn luồng | **đo độ tin cậy chất lượng ở quy mô** |

Hai báo cáo bổ sung nhau: cái trước cho **mức token tiết kiệm toàn luồng**, cái này cho **bằng chứng thống kê rằng nén không phá chất lượng**.

---

## 6. Tái lập
```bash
cd /Users/vietdang/lang-research
# bundle: data/flow_ab/BUNDLE_before.txt (thô) / BUNDLE_after.txt (nén+primer)
# workflow script đã lưu:
#   ~/.claude/projects/.../workflows/scripts/haiku-100x-before-after-wf_7f99dea8-296.js
# chạy lại: Workflow({scriptPath:"<đường dẫn trên>"})  (đổi N để tăng/giảm số lần)
```
**Số chốt:** 200 Haiku, **BEFORE 100/100 đúng · AFTER 100/100 đúng**, token đọc −17.8%, 0 agent chết.
