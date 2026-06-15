# Headroom + SIGIL v3 — Đánh giá kết hợp & hướng dẫn dùng

**Ngày:** 2026-06-14
**Câu hỏi:** Có kết hợp Headroom (`chopratejas/headroom`) với SIGIL v3 không?
**Kết luận:** CÓ — bổ trợ hoàn hảo, mỗi công cụ nén một loại nội dung khác nhau. Đã đo bằng **Headroom 0.25.0 thật** (cài trong `lang-research/.venv`), không phải lý thuyết.

---

## TL;DR
- **Headroom** = nén nội dung MÁY của agent (JSON tool output, log, code, RAG). Đo thật: **64-66%** trên JSON. **0% (`router:noop`) trên prose tiếng Việt.**
- **SIGIL v3** = nén prose pháp lý/doanh nghiệp tiếng Việt. **17-74%** tùy mật độ thuật ngữ, lossless số/điều khoản.
- Overlap ≈ 0 → **dùng song song**, mỗi cái lấp chỗ cái kia bỏ trống. Không cần fork, không cần adapter.

---

## Số đo thật (Headroom 0.25.0, tokenizer cl100k ≈ Claude)

| Nội dung | Headroom | Transform | SIGIL v3 |
|---|---|---|---|
| JSON lặp mạnh (80 records) | **66%** | `smart_crusher` | — (không xử lý) |
| JSON đa dạng (40 records) | **64%** | `smart_crusher` | — |
| Hội thoại nhiều lượt (trộn) | ~14% | smart_crusher | — |
| Log có ERROR/FATAL | 0% | `protected:error_output` (cố ý giữ lỗi) | — |
| **Luật TNCN (tiếng Việt)** | **0%** | **`router:noop`** | **17% (codec) / 31% (+dedia)** |
| Clause pháp lý VN dày thuật ngữ | 0% (noop) | — | **74%**, fidelity verified |

**Điểm mấu chốt:** trên cùng văn bản luật tiếng Việt, Headroom trả `noop` (0%), SIGIL làm được. Đó là lý do hai bên bổ trợ.

---

## Headroom là gì (tóm tắt kiến trúc)
- **ContentRouter** → phát hiện loại nội dung → chọn compressor.
- **SmartCrusher** (JSON/array, Rust), **CodeCompressor** (AST/tree-sitter), log/diff/search compressor, **Kompress** (model HF nén prose, *train trên agentic traces tiếng Anh*).
- **CCR** (Compress-Cache-Retrieve): bản gốc lưu local, LLM gọi `headroom_retrieve` khi cần → lossy-nhưng-khôi-phục-được.
- **CacheAligner**: ổn định prefix để ăn KV-cache provider (chính là "prompt caching" — đã được sản phẩm hóa).
- Triển khai: library `compress(messages)`, proxy, **MCP server**, `headroom wrap claude`. Apache-2.0. Rust core + Python.

### Hành vi thực tế cần biết (đo được)
- Mặc định **bảo vệ 4 message gần nhất** (`protect_recent=4`) → chỉ nén nội dung CŨ trong hội thoại nhiều lượt. Query đơn lẻ → không làm gì.
- **Tự bảo vệ log có ERROR/FATAL** (không nén để khỏi mất tín hiệu lỗi) — tinh thần giống guard của SIGIL.
- Con số quảng cáo **60-95% là best-case** trên JSON cực lặp; thực tế trộn ~14-66%.
- Prose tiếng Việt: **0% vĩnh viễn** (`router:noop`).

---

## 3 mức tích hợp

**A. Chạy song song (KHUYẾN NGHỊ — làm được ngay, số liệu đã xác nhận đúng)**
- `headroom wrap claude` (hoặc MCP) → tự cắt tool output/JSON/code trong phiên Claude Code.
- skill `sigil-codec` → cắt tài liệu luật/hợp đồng VN dài (chỗ Headroom noop).
- Không xung đột, không sửa code.

**B. SIGIL tiền xử lý → CCR của Headroom**
- Encode prose VN bằng SIGIL trước, để Headroom lưu gốc (CCR) + cache-align. Cần adapter mỏng, không fork. CCR cho phép SIGIL nén mạnh tay hơn (de-diacritic) vì gốc luôn khôi phục được.

**C. Cắm SIGIL thành compressor nội bộ (cần FORK)**
- Headroom không có plugin registry: dispatch hardcode trong `live_zone.rs`, compressor phải implement trait `LossyTransform`/`LosslessTransform` bằng **Rust** + thêm nhận diện "prose-pháp-lý-VN" vào ContentRouter.
- Chỉ đáng nếu làm sản phẩm. Điểm sáng: SmartCrusher có sẵn seam `RegulatoryConstraint` — hợp với nguyên tắc "không bỏ số/điều khoản".

---

## Khuyến nghị
1. **Cài Headroom + wrap Claude Code** để cắt tool-output/JSON (đòn bẩy token lớn nhất cho công việc agent). Giữ skill `sigil-codec` cho tài liệu luật VN dài.
2. Phần lớn token bị ngốn trong phiên agent là tool output/RAG → **Headroom một mình có thể tiết kiệm nhiều hơn SIGIL** trên tổng context. SIGIL là chuyên gia cho slice prose VN.
3. Headroom KHÔNG nâng trần nén prose VN — vật lý tokenizer + vốn từ mở vẫn giới hạn SIGIL ở 17-74%. Ghép vào chỉ mở rộng PHẠM VI loại nội dung.
4. Bắt đầu ở mức **A**. Lên **B** nếu muốn một pipeline. **C** chỉ khi đóng gói sản phẩm nén cho thị trường pháp lý VN.

---

## Cách tái lập số đo
```bash
cd /Users/vietdang/lang-research
.venv/bin/pip install --only-binary :all: headroom-ai   # 0.25.0, import name: `headroom`
# compress(messages, model=..., config=CompressConfig(protect_recent=1, min_tokens_to_compress=20, ...))
# transforms_applied cho biết router chọn gì: smart_crusher | protected:* | noop
```
- SIGIL: `.venv/bin/python sigil.py analyze --in <file>` (codec) / `--dedia` (thêm ~20%).
- Tài liệu nền: `docs/2026-06-13-sigil-v3-method.md`, `docs/2026-06-13-deep-research-token-compression.json`.
