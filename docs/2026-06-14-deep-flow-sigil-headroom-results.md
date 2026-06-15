# Luồng phức tạp: NotebookLM deep-search × SIGIL × Headroom — KẾT QUẢ ĐO THẬT

**Ngày:** 2026-06-14
**Chủ đề deep-search:** "Mức giảm trừ gia cảnh & người phụ thuộc TNCN mới nhất 2026, Luật 109/2025/QH15"
**Notebook:** `733c1055-a6e4-4b21-b7ae-b3db797983fb` · **Mode:** deep (47 nguồn web tìm thấy, 35 nguồn import)
**Công cụ đo:** `scripts/flow_measure.py` (tiktoken cl100k — proxy Claude). Mọi con số dưới đây **chạy thật**, không suy diễn.

---

## Bảng đo từng chặng (hop)

| Hop | Payload | Loại | Công cụ đúng vai | Raw tok | Sau nén | Giảm | Số lossless |
|---|---|---|---|--:|--:|--:|:--:|
| [2] | Báo cáo deep-search (report + 47 nguồn) | prose VN + URL | Headroom | 18 761 | 18 761 | **0%** (noop) | — |
| [2] | ↳ cùng payload | | SIGIL codec/dedia | 18 761 | 17 506 / **15 184** | 6.7% / **19.1%** | OK |
| [4] | `list sources --json` | **JSON máy** | **Headroom** | 4 415 | **2 693** | **39.0%** ✓ | — |
| [5] | Nguồn: Luật 109/2025 (LuatVietnam) | statutory VN | SIGIL codec/dedia | 36 982 | 33 945 / **29 710** | 8.2% / **19.7%** | OK |
| [5] | ↳ cùng nguồn | | Headroom | 36 982 | 36 982 | **0%** (noop) | — |
| [5] | Nguồn: Thông tư 86/2024 (lớn) | statutory VN | SIGIL codec/dedia | 168 166 | 146 813 / **121 367** | 12.7% / **27.8%** | OK |
| [5] | ↳ cùng nguồn | | Headroom | 168 166 | 168 166 | **0%** (noop) | — |
| [6] | `query --json` (vỏ envelope) | **JSON máy** | **Headroom** | 3 060 | **2 676** | 12.5% ✓ | — |
| [6] | Câu trả lời (ruột prose) | VN ngắn | SIGIL codec/dedia | 307 | 258 / **224** | 16% / **27%** | OK |
| [7] | GUARD `sigil verify` câu trả lời vs nguồn luật | — | — | — | — | — | **✅ PASS** |

---

## 4 phát hiện cốt lõi (thẳng thắn)

### 1. Phân vai ĐÚNG như lý thuyết — không giẫm chân
- **Headroom chỉ ăn JSON máy**: `list sources --json` **39%**, `query --json` **12.5%**. Gặp BẤT KỲ prose tiếng Việt nào (báo cáo, luật, câu trả lời) → **0% noop**, mọi lần.
- **SIGIL chỉ ăn prose VN**: 7–28%, dedia gần gấp đôi codec. Trên JSON thì không phải việc của nó.
→ Hai cái **bổ trợ thật**, dùng song song là đúng.

### 2. SIGIL trên văn bản luật THẬT từ web chỉ 8–13% (codec) / 20–28% (dedia)
Thấp hơn tài liệu PIT tuyển chọn tay (17/31%) và xa con số 74% của "clause dày đặc". Lý do: trang web luật có **nhiễu HTML, điều hướng, bài liên quan, văn phong giải thích** — không phải clause thuần. **Bài học: nén thực tế < demo. Luôn `analyze` trước.**

### 3. Số/điều khoản LOSSLESS trên mọi payload — kể cả Thông tư 168k token
GUARD round-trip OK ở mọi chặng; `verify` câu trả lời cuối **PASS**. Đây là giá trị lõi: với thuế, an toàn số quan trọng hơn tỉ lệ nén. Câu trả lời trích đúng **15,5 triệu/tháng** (bản thân) và **6,2 triệu/tháng** (người phụ thuộc) theo **Nghị quyết 110/2025/UBTVQH15** + Điều 10 Luật 109/2025 — thông tin MỚI mà deep-search kéo từ web về.

### 4. ⚠️ ĐÒN BẨY TOKEN LỚN NHẤT KHÔNG PHẢI LÀ NÉN — MÀ LÀ CÁCH LẤY DỮ LIỆU
Con số gây sốc:
- Nhồi 2 nguồn luật thô vào context = 36 982 + 168 166 = **205 148 token**.
- Hỏi qua `nlm query notebook` (NotebookLM RAG trả lời từ nguồn ngay trên server) = **307 token** cho câu trả lời.

→ **query thay vì dump nguồn = rẻ hơn ~670 lần.** SIGIL dedia giỏi lắm cắt được 28% của đống thô; **chọn đúng pattern lấy dữ liệu cắt được 99.85%.** Nén chỉ tỉa phần biên SAU khi đã chọn đúng pattern.

---

## Kiến trúc khuyến nghị cho luồng "thông tin mới nhất" này

```
NotebookLM deep-search (kéo web)  ──►  nlm query notebook --json   ◄── ĐÒN BẨY #1 (RAG, 99%+)
                                            │
                              vỏ JSON ──────┴──────► Headroom (12–39%)   ◄── đòn bẩy #2
                                       câu trả lời prose ──► SIGIL nếu cần inline (16–27%)
                                            │
                                      sigil verify (GUARD số)        ◄── chốt an toàn
```

- **Mặc định: HỎI, đừng nhồi.** Dùng `nlm query` / `nlm cross` để NotebookLM trả lời từ 35 nguồn → vài trăm token, không phải 205k.
- **Chỉ inline nguồn thô khi buộc phải** (cần trích nguyên văn điều khoản): lúc đó `sigil encode --dedia` cắt 20–28% và GIỮ NGUYÊN số. Thông tư 168k → 121k là khoản tiết kiệm tuyệt đối **lớn nhất** trong cả luồng (−46 799 token) nếu bạn bắt buộc phải nhồi nó.
- **Mọi `--json` của CLI** đi qua Headroom (`headroom wrap claude` tự làm việc này trong phiên agent).
- **Luôn `sigil verify`** câu trả lời cuối trước khi dùng cho mục đích thuế.

---

## Tái lập
```bash
cd /Users/vietdang/lang-research
NB=733c1055-a6e4-4b21-b7ae-b3db797983fb
# đo bất kỳ payload:
.venv/bin/python scripts/flow_measure.py headroom --in <file.json>   # JSON máy
.venv/bin/python scripts/flow_measure.py sigil    --in <file.txt>    # prose VN
# artifact luồng nằm ở data/flow/  (01_research_start … 06_answer)
```
Nền tảng: `docs/headroom-sigil-combo.md`, `docs/2026-06-14-test-sigil-headroom-pit.md`.
