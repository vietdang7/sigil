# SIGIL v2 — Real-Model Fidelity Audit (Haiku + Sonnet)

**Ngày:** 2026-06-13
**Người kiểm:** audit độc lập qua 30 lượt chạy model thật (spawned subagents, dùng chung Claude subscription)
**Tiền đề:** Findings v2 (2026-04-20) tuyên bố "fidelity ~100%" nhưng tự thừa nhận 2 open risk:
*"Semantic equivalence: Not measured"* và *"Test on ≥ 30 real documents before publish."* Đây là phần kiểm đó.

## TL;DR — Verdict

**Tuyên bố "fidelity 100%" bị bác bỏ.** Trên 30 lượt chạy thật, fidelity dao động mạnh theo
(model × domain × độ-mạnh-tay-của-lexicon). SIGIL v2 **chỉ đáng tin** trong một vùng hẹp:
văn bản pháp lý/doanh nghiệp dày acronym + model Sonnet trở lên + primer định nghĩa đủ acronym.
Ngoài vùng đó nó **mất nghĩa, đảo nghĩa, hoặc model từ chối giải mã** — đặc biệt trên Haiku và trên văn xuôi thường.

## Phương pháp

- **6 mẫu** tiếng Việt thật, đa domain: legal (đầu tư, có số Điều/Khoản), business FDI, corporate governance, tax, news prose, casual technical.
- **3 biến thể lexicon:**
  - `aggressive` = production hiện tại (acronym + swap động từ/danh từ + strip dấu function words + L-DSL)
  - `minimal` = **đề xuất**: CHỈ acronym chuẩn + tham chiếu L-DSL; bỏ mọi swap từ đơn mơ hồ + bỏ strip dấu
  - `conservative` = trung gian (đo token, không chạy model)
- **2 loại test trên model thật (Haiku 4.5 + Sonnet 4.6):**
  - *Decode round-trip*: cho [primer + đoạn nén] → yêu cầu khôi phục tiếng Việt gốc → chấm bảo toàn số/thực thể/nghĩa.
  - *Task*: cho [primer + đoạn nén + câu hỏi] → chấm câu trả lời (use case thật).
- **30 lượt chạy:** 12 decode-aggressive + 8 decode-minimal + 8 task-aggressive + 2 task-minimal.
- **Đo token:** `cl100k_base` + `o200k_base` làm proxy (KHÔNG có Claude tokenizer thật vì không gọi API trực tiếp). Mọi tỉ số nén dưới đây là cl100k — coi như định hướng, không phải con số Claude chính xác.

## Kết quả nén (cl100k, proxy)

| Mẫu | natural | aggressive | minimal | agg ratio | min ratio |
|---|---|---|---|---|---|
| legal-numbers | 109 | 44 | 66 | 2.48× | 1.65× |
| business-fdi | 125 | 42 | 72 | 2.98× | 1.74× |
| corp-governance | 141 | 70 | 107 | 2.01× | 1.32× |
| tax-incentive | 124 | 99 | 115 | 1.25× | 1.08× |
| news-prose | 119 | 69 | **119** | 1.72× | **1.00×** |
| casual-tech | 96 | 67 | **96** | 1.43× | **1.00×** |

**Đọc số này:** Toàn bộ khả năng nén nằm ở việc thay cụm pháp lý/doanh nghiệp dài → acronym.
Trên văn xuôi không-domain, `minimal` không nén được gì (1.00×); `aggressive` "nén" được nhưng bằng cách
phá nghĩa (xem dưới). Primer = **267 cl100k tokens** → cần prompt caching + nhiều call mới hoà vốn.

## Bảng điểm fidelity (30 lượt)

Quy ước: ✅ PASS (đúng nghĩa + đủ số/thực thể) · 🟡 PARTIAL (lệch nhẹ, không sai sự thật) · ❌ FAIL (sai sự thật/đảo nghĩa/hoán đổi/từ chối/bịa thực thể).

### Decode — AGGRESSIVE
| Mẫu | Haiku | Sonnet |
|---|---|---|
| legal-numbers | ❌ IRC→"đăng ký kinh doanh"; BR→"Chi nhánh" (bịa) | 🟡 BR→"Bộ phận tiếp nhận" |
| business-fdi | ❌ **hoán đổi IRC↔ERC** | ✅ |
| corp-governance | ✅ (rớt "công ty") | ✅ |
| tax-incentive | ✅ | ✅ |
| news-prose | ❌ **TỪ CHỐI hoàn toàn** | ❌ **đảo nghĩa**: "cứu vãn được tài khoản"→"đóng tài khoản" |
| casual-tech | 🟡 rò rỉ "is_allowed" | 🟡 rò rỉ "is_allowed" + bịa "điều kiện" |

### Decode — MINIMAL (đề xuất)
| Mẫu | Haiku | Sonnet |
|---|---|---|
| legal-numbers | ❌ IRC→"đăng ký kinh doanh" | ✅ |
| business-fdi | ❌ hoán đổi IRC↔ERC | ✅ |
| corp-governance | ✅ | ✅ |
| tax-incentive | ✅ | ✅ |
| news-prose | (= văn gốc, không cần test) | (= văn gốc) |
| casual-tech | (= văn gốc) | (= văn gốc) |

### Task
| Mẫu / lexicon | Haiku | Sonnet |
|---|---|---|
| legal-numbers / agg | 🟡 đúng điều khoản, thực thể mờ | 🟡 BR→"Ban Quản lý" (bịa) |
| business-fdi / agg | ❌ IRC→"đăng ký kinh doanh" | ✅ |
| news-prose / agg | ❌ **TỪ CHỐI** | ❌ **đảo nghĩa** "đã đóng tài khoản" |
| tax-incentive / agg | ✅ số đúng hết | — |
| casual-tech / agg | 🟡 rò rỉ "is_allowed" | — |
| news-prose / min | ✅ **đúng nghĩa, không từ chối** | — |
| business-fdi / min | ❌ IRC→"**mã số thuế**" (bịa) | — |

**Tổng hợp thô:** Haiku-aggressive ~50% FAIL. Sonnet vững hơn nhiều nhưng vẫn FAIL trên văn xuôi dày abbreviation. Minimal xoá sạch nhóm thảm hoạ văn xuôi, nhưng **không** cứu được lỗi acronym chưa định nghĩa trên Haiku.

## Hai chế độ lỗi tách biệt

### Lỗi A — Acronym không được định nghĩa trong primer (IRC/ERC/BR)
Primer ghi *"ERC/IRC/LLC/JSC/FDI/VAT/CIT/BoD/SH are standard"* nhưng **không định nghĩa**.
Haiku không phân biệt được IRC (đăng ký **đầu tư**) vs ERC (đăng ký **doanh nghiệp**) — đoán thành
"đăng ký kinh doanh", "mã số thuế", thậm chí hoán đổi hai loại giấy. `BR` (Phòng ĐKKD) bị bịa thành
"Chi nhánh"/"Ban Quản lý"/"Bộ phận tiếp nhận". **Xuất hiện ở CẢ aggressive lẫn minimal** → đây là lỗi
primer, không phải lỗi nén. Sonnet phần lớn vượt qua được; Haiku thì không.

> Hệ quả với công việc pháp lý: hoán đổi IRC↔ERC hay bịa cơ quan thẩm quyền là **sai chí mạng** trong tư vấn đầu tư.

### Lỗi B — Abbreviation tự chế trên văn xuôi (apol/sv/acct/cust/prt/rcg/rem/algo/incident + is_allowed)
Lexicon ánh xạ cụm thường dùng (lời xin lỗi→apol, cứu vãn→sv, tài khoản→acct, khách hàng→cust,
đối tác→prt, nhận diện→rcg, nhắc nhở→rem, thuật toán→algo, sự cố→incident) — **không cái nào có trong primer.**
Kết quả: Haiku **từ chối giải mã** ("không phải tiếng Việt hợp lệ"); Sonnet **đảo nghĩa** câu chốt.
Chỉ có ở `aggressive`. `minimal` bỏ nhóm này → Haiku xử lý news-prose trơn tru (vì lúc đó chỉ là tiếng Việt thường).

### Bug nhỏ kèm theo (đã quan sát trực tiếp)
- `"đôi khi"` → `"đôi when"`: swap từ đơn `khi→when` cắt nát cụm đa từ lẽ ra được bảo vệ.
- `"được"` → `is_allowed`: "được" là tiểu từ bị động/kết quả tần suất cao, KHÔNG phải "allowed" → rò rỉ thành khái niệm giả ("vấn đề is_allowed", "điều kiện is_allowed") ngay trong câu trả lời.
- Sigil `"?"` gán nhầm vào câu trần thuật ("Khi hệ thống báo lỗi...").
- `"theo quy định."` → `"per."`: "per" cụt, không tân ngữ, đứng cuối câu.

## Kinh tế (ước tính, cl100k)

Best case faithful = business-fdi, minimal, Sonnet:
natural 125 → nén 72; primer cached read ≈ 0.1×267 ≈ 27/call → 72+27 = 99 vs 125 ⇒ **tiết kiệm ~21%/call**,
hoà vốn sau ~13 call dùng lại cùng primer. Aggressive faithful (Sonnet, legal/business) tiết kiệm ~45%/call
nhưng đánh đổi bằng độ giòn. Trên nội dung ngắn/văn xuôi: **net loss** (primer không amortize nổi). Kết luận kinh tế của doc cũ ("luôn thắng khi cache") chỉ đúng cho tài liệu dài, dày acronym, gọi lặp nhiều lần.

## Đề xuất (ưu tiên giảm dần)

1. **Sửa primer — định nghĩa TƯỜNG MINH mọi acronym được dùng.** Tối thiểu: `IRC = Giấy chứng nhận đăng ký ĐẦU TƯ`, `ERC = Giấy chứng nhận đăng ký DOANH NGHIỆP`, `BR = Phòng đăng ký kinh doanh`. Bỏ chữ "are standard" — nó là nguồn lỗi A. (Đánh đổi: primer dài thêm ⇒ cần caching mạnh hơn.)
2. **Loại bỏ nhóm lexicon văn xuôi tự chế** (`words` + các phrase như apol/sv/acct/cust/prt/rcg/rem/algo/incident) và **bỏ ánh xạ `được→is_allowed`.** Đây là nơi sống của lỗi B thảm hoạ, mà lại không áp dụng cho văn bản pháp lý/doanh nghiệp.
3. **Domain gating:** chỉ chạy SIGIL trên văn bản pháp lý/doanh nghiệp. KHÔNG dùng cho văn xuôi thường (nén = 0 với minimal, hoặc phá nghĩa với aggressive).
4. **Model gating:** aggressive chỉ chấp nhận với Sonnet trở lên; với Haiku nên dùng minimal + primer đã sửa, và vẫn round-trip-test acronym.
5. **Sửa bug:** bảo vệ cụm đa từ trước khi swap từ đơn (đôi khi/lúc này/hiện nay...); tắt sigil "?" cho câu không phải nghi vấn; xử lý "per" mồ côi (giữ "theo quy định" khi không có tham chiếu số).
6. **Cập nhật README/findings:** hạ tuyên bố "1.65× + fidelity ~100%" xuống đúng phạm vi đã đo: "1.3–1.7× an toàn trên legal/business với Sonnet+primer-đầy-đủ; aggressive 2–3× nhưng giòn; không phù hợp văn xuôi/Haiku."

## Giới hạn của chính bản audit này
- Token đo bằng cl100k/o200k, **không phải Claude tokenizer thật** → tỉ số nén chỉ định hướng.
- Subagent có system prompt thiên về coding (dù `tool_uses=0` ở mọi lượt, hành xử như bộ trả lời thuần).
- Người chấm là Opus (cùng họ model) — tiêu chí chấm dựa trên sự kiện khách quan (số/thực thể) để giảm thiên lệch.
- 6 mẫu × điều kiện = mẫu nhỏ; xu hướng rõ nhưng chưa đủ cho con số phần trăm chính xác.
