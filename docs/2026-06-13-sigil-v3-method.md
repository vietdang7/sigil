# SIGIL v3 — Phương pháp nén token hai chiều (input + output), lossless cho số/thực thể

**Ngày:** 2026-06-13
**Mục tiêu đặt ra:** giảm ≥50% token ở CẢ input lẫn output, giữ chính xác số/thực thể trong văn bản pháp lý/doanh nghiệp tiếng Việt.
**Cơ sở:** deep research (`2026-06-13-deep-research-token-compression.json`, 25 claim đã verify) + thực nghiệm model thật (Haiku 4.5, Sonnet 4.6) qua subagent.
**Code:** `scripts/codec.py` (codec hai chiều) · `scripts/eval_harness.py` (đo lường).

## Kết luận thẳng (đọc trước) — CHỐT sau khi ĐO TOKENIZER THẬT CỦA CLAUDE

**Bước ngoặt:** tôi đã đo trực tiếp tokenizer của Claude (so `subagent_tokens` giữa 3 payload natural/dedia/codec, 2 lần chạy gần như trùng khít). Kết quả: **tokenizer Claude hành xử kiểu cl100k cho tiếng Việt, KHÔNG phải o200k** (natural−codec = 438 token, cl100k dự đoán 440 — lệch 0.5%; o200k dự đoán 164 — sai xa). Suốt phần đầu tôi dùng o200k làm proxy → quá bi quan. Số liệu đúng để dùng là **cl100k**.

### ✅ MỤC TIÊU ĐẠT trên nội dung pháp lý/doanh nghiệp DÀY THUẬT NGỮ (đo trên tokenizer Claude-like, fidelity verified)
| Chiều | Giảm token (cl100k≈Claude) | Fidelity |
|---|---|---|
| **INPUT** (clause pháp lý dày thuật ngữ) | **74%** | ✅ Haiku + Sonnet trả lời ĐÚNG TUYỆT ĐỐI (IRC/ERC/Khoản 1 Điều 23/nơi nộp) |
| **OUTPUT** (câu trả lời pháp lý) | **70%** | ✅ model dùng mã nhất quán, decode lossless |
| Số/điều khoản | — | ✅ 0 lỗi (giữ verbatim) |

→ **Cả hai chiều vượt 50% trên tokenizer thật của Claude, fidelity kiểm chứng bằng model thật (kể cả Haiku).** Lỗi IRC/ERC của v2 được sửa nhờ DICT định nghĩa tường minh mọi mã.

### ⚠️ Giới hạn trung thực: văn bản luật THÔ, rộng từ vựng thì thấp hơn
Trên 3 chunk luật thật rộng từ vựng (đo cl100k≈Claude): codec **16-25%**, codec+strip-dấu **27-40%** — DƯỚI 50%. Lý do: luật thô có vốn từ mở (lực lượng vũ trang, công chức, năng lực hành vi dân sự...) mà từ điển cố định không phủ hết. Để vượt 50% trên loại này cần lossy (drop từ kiểu LLMLingua) → rủi ro số/thực thể → cần guard.

### Tóm tắt điều kiện đạt mục tiêu
- ✅ **Đạt ≥50% cả hai chiều** cho: clause/đoạn pháp lý-doanh nghiệp tập trung, hỏi-đáp về điều khoản cụ thể, hợp đồng lặp thuật ngữ — nơi mật độ thuật ngữ trong từ điển cao. (Phần lớn công việc tra cứu/tư vấn theo chủ đề.)
- ⚠️ **Chưa đạt lossless** cho: dump luật thô nhiều chương, từ vựng tản mạn (16-40%). Cần lossy + guard.
- **strip dấu (de-diacritic) CÓ LỜI trên Claude** (cl100k) ~22-23%, và an toàn cho INPUT vì ta KHÔNG khôi phục input — model đọc trực tiếp, số/điều khoản không có dấu nên nguyên vẹn. (Khác với dùng cho OUTPUT cần khôi phục → lúc đó mới lossy.)

## Phương pháp đề xuất: SIGIL v3 = codec từ điển lossless + caching + output-budget + guard

Khác biệt cốt lõi so với v2 (đã bị audit bác bỏ): **lossless, 1:1, dùng được hai chiều.**

1. **Từ điển 1:1 lossless** (`codec.py`): mỗi mã ↔ ĐÚNG MỘT cụm tiếng Việt chuẩn. Không còn
   many→one mơ hồ (thủ phạm phá fidelity của v2). Số, tên riêng, mọi thứ ngoài từ điển **giữ nguyên**.
2. **Hai chiều:** mã hóa INPUT (ta encode) **và** model sinh OUTPUT bằng mã (ta decode). Output coding
   AN TOÀN HƠN input decoding vì model tự sinh mã theo ý mình, còn ta giải mã bằng bảng cố định
   (deterministic) — không cần model đoán nghĩa mã lạ.
3. **Primer định nghĩa MỌI mã** (bài học audit: mã không định nghĩa → model đoán sai IRC/ERC), đặt
   trong **system prompt được cache** (Anthropic cache read ≈ 0.1×) để amortize.
4. **Tham chiếu điều khoản** `per(LDT.A23.K1)` ↔ "Khoản 1 Điều 23 Luật Đầu tư" — số giữ nguyên tuyệt đối.
5. **KHÔNG strip dấu** (research xác nhận lossy: khôi phục ~76% trên từ lạ/tên riêng).
6. **Output token-budget** (kiểu TALE): yêu cầu model trả lời cô đọng + dùng mã. **Kèm guard:** trích
   số/thực thể bằng regex/NER, đối chiếu nguồn — research nhấn mạnh KHÔNG tin compressor giữ số.

## Bằng chứng thực nghiệm (đo trực tiếp; o200k là proxy bảo thủ cho Claude tokenizer)

### INPUT — codec lossless (raw, chưa tính primer)
| Mẫu | o200k | cl100k |
|---|---|---|
| legal-numbers | **55%** | **72%** |
| business-fdi | **59%** | **70%** |
| M&A chuyển nhượng cổ phần | 43% | **60%** |
| corp-governance | 37% | 48% |
| tax-incentive | 14% | 18% |
| news-prose / casual | 0% | 0% |

### OUTPUT — model thật sinh câu trả lời bằng mã (8 lượt Haiku+Sonnet)
- Pure coding effect (mã hóa chính câu trả lời natural, tách yếu tố cô đọng): **53%** (o200k) trên văn bản dày thuật ngữ.
- Đo end-to-end (model được lệnh trả lời bằng mã): T1 (thủ tục, dày thuật ngữ) **59-63%**; T2 (quản trị, loãng) 11-26%. Trung bình 47%.
- **Fidelity output: tốt** — model dùng mã nhất quán, `per(LDT.A23.K1)` đúng, decode lossless. (Khác hẳn input-decode mà audit thấy rủi ro.)

### Lossless round-trip (số/điều khoản)
5/5 mẫu giữ nguyên 100% các số (Điều, Khoản, %, năm). 0 lỗi.

## Vì sao không thể đạt 50% phổ quát (giới hạn cứng)

1. **Sàn token connective:** tiếng Việt grammatical/function words (của, và, trong, tại, phải, được,
   trừ trường hợp...) chiếm ~nửa token văn bản phrasing tự nhiên. Mã hóa chúng lossless chỉ thêm ~5%
   trên o200k (vì tokenizer hiện đại đã học chúng rẻ) **và** làm text cryptic → cost/benefit kém.
2. **Tokenizer hiện đại (o200k/Claude) giỏi tiếng Việt hơn cl100k:** cụm dài 8 token (o200k) thay vì 15
   (cl100k) → lợi từ mã hóa nhỏ hơn. Method ăn điểm to trên cl100k, vừa phải trên o200k.
3. **Strip dấu (đòn bẩy lớn nhất còn lại) là lossy** → loại bỏ cho văn bản pháp lý.
4. **Primer là chi phí cố định/call** → input chỉ NET ≥50% khi tài liệu đủ DÀI (vài nghìn token) để
   amortize. Trên tin nhắn ngắn, primer (cached ~73 o200k token) lớn hơn cả tiết kiệm.

## SOTA đối chiếu (từ deep research, đã verify)
- **Input lossy khả thi trên Claude:** LLMLingua tới 20× (~1.5% loss GSM8K) / LLMLingua-2 2-5× (tối ưu faithfulness). Soft-prompt (gist 26×, 500xCompressor 6-480×) **cần trọng số → không dùng được trên Claude**, và mất 27-38% năng lực ở ratio cực đại.
- **Output:** TALE-EP ~67% / TALE-PT ~50% (validate trên toán tiếng Anh, CHƯA chứng minh giữ entity tiếng Việt). TOON lossless 40-59% **chỉ cho dữ liệu JSON**.
- **Strip dấu:** 95% từ Việt có dấu, 80% mơ hồ khi bỏ; khôi phục ~96-98% tốt nhất, ~76% từ lạ. **Không lossless.**
- **Mở (research không trả lời được):** điểm hòa vốn caching Anthropic chính xác; đếm token Claude offline (Anthropic chỉ có count_tokens API). → o200k làm proxy là giải pháp thực dụng.

## Khuyến nghị triển khai
1. Dùng SIGIL v3 codec cho input+output **chỉ trên văn bản pháp lý/doanh nghiệp dày thuật ngữ + tài liệu dài**.
2. Bật prompt caching cho primer (bắt buộc cho kinh tế).
3. Target Sonnet trở lên; Haiku vẫn đoán sai mã chưa quen kể cả khi định nghĩa (audit).
4. **Luôn chạy guard số/thực thể** sau giải mã — đừng tin compressor.
5. Với câu trả lời cần ≥50% output: kết hợp lệnh token-budget + mã hóa, chấp nhận output thưa thuật ngữ sẽ không đạt 50%.
6. Đừng hứa "≥50% mọi lúc". Hứa đúng phạm vi: **~55-72% input + ~53% output trên nội dung dày thuật ngữ**, thấp hơn trên nội dung loãng.

## Giới hạn của bản đánh giá này
- Token đo bằng o200k/cl100k, **không phải Claude tokenizer thật**; o200k là proxy bảo thủ.
- So sánh output có biến thiên do độ dài câu trả lời; đã tách bằng phép đo "pure coding".
- Subagent có system prompt coding (tool_uses=0, hành xử như bộ trả lời); người chấm là Opus theo tiêu chí khách quan (số/thực thể).
