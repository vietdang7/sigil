# Nội dung thuyết trình: SIGIL · Headroom · Lý thuyết nén token

**Soạn ngày:** 2026-06-14
**Khán giả:** Quản lý / kinh doanh (không cần nền kỹ thuật sâu)
**Thời lượng:** ~20–30 phút · **~24 slide**
**Mục đích file này:** nội dung để đưa vào Claude design dựng slide. Mỗi slide có 4 phần:
- **[CHỮ TRÊN SLIDE]** — text cô đọng hiển thị (giữ ít chữ, để design đẹp).
- **[LỜI NÓI]** — script bạn nói khi đứng thuyết trình.
- **[HÌNH ẢNH]** — gợi ý trực quan cho người thiết kế.

> Nguyên tắc xuyên suốt: **mọi con số trong bài đều là số ĐO THẬT trên máy** (tokenizer cl100k ≈ Claude cho tiếng Việt), không phải con số quảng cáo. Đây chính là điểm tạo uy tín của bài nói.

---

## PHẦN 0 — MỞ ĐẦU

### Slide 1 — Trang bìa
**[CHỮ TRÊN SLIDE]**
- Tiêu đề lớn: **Nén Token cho LLM tiếng Việt**
- Phụ đề: *SIGIL · Headroom — và sự thật đằng sau "tiết kiệm token"*
- Tên người trình bày · 2026

**[LỜI NÓI]**
"Hôm nay tôi chia sẻ một dự án về tiết kiệm chi phí khi dùng AI cho tài liệu pháp lý / doanh nghiệp tiếng Việt. Có hai công cụ: SIGIL và Headroom. Nhưng quan trọng hơn công cụ là những bài học chúng tôi rút ra — trong đó có một bài học tiết kiệm gấp **670 lần**, mà không phải nhờ nén."

**[HÌNH ẢNH]** Hình nền tối, một khối văn bản dày đặc bên trái "co lại" thành khối nhỏ gọn bên phải (ẩn dụ nén). Bảng màu: xanh đậm + accent vàng.

---

### Slide 2 — Vấn đề: Token là tiền
**[CHỮ TRÊN SLIDE]**
- **Mỗi lần hỏi AI = trả tiền theo "token".**
- Token = đơn vị tính tiền của LLM (như phút gọi, như dung lượng data).
- Tài liệu càng dài → càng nhiều token → càng tốn tiền **và** càng chậm.
- Câu hỏi của dự án: **Cắt token mà KHÔNG sai một con số nào.**

**[LỜI NÓI]**
"Khi ta đưa một văn bản luật vào AI để hỏi, ta trả tiền theo số 'token' — hãy hình dung như phút gọi điện thoại. Văn bản càng dài, hóa đơn càng lớn và máy trả lời càng chậm. Mục tiêu dự án rất rõ: làm sao cắt được token để tiết kiệm tiền — nhưng tuyệt đối không được làm sai một con số, một điều khoản nào. Vì với pháp lý và thuế, sai một con số là hỏng cả câu trả lời."

**[HÌNH ẢNH]** Hình một "đồng hồ taxi" hoặc hóa đơn đang nhảy số khi văn bản dài chạy vào. Icon: tài liệu → $ → ⏱.

---

## PHẦN 1 — LÝ THUYẾT NÉN TOKEN (dễ hiểu)

### Slide 3 — Token là gì (bằng ẩn dụ)
**[CHỮ TRÊN SLIDE]**
- AI không đọc "chữ", nó đọc **mảnh chữ** (token).
- Tiếng Anh: 1 từ thường = 1 mảnh → rẻ.
- Tiếng Việt có dấu: 1 từ thường bị **xé thành nhiều mảnh** → đắt hơn.

**[LỜI NÓI]**
"Để hiểu vì sao tiếng Việt tốn tiền hơn, cần biết AI không đọc nguyên chữ — nó cắt văn bản thành các 'mảnh' gọi là token. Tiếng Anh được các mô hình 'học thuộc' rất tốt nên một từ thường chỉ tốn một mảnh. Tiếng Việt thì khác: vì có dấu thanh, dấu mũ, một từ thường bị xé thành nhiều mảnh nhỏ. Cùng một ý nghĩa, viết bằng tiếng Việt thường tốn nhiều token hơn — tức là đắt hơn — so với tiếng Anh."

**[HÌNH ẢNH]** So sánh hai dòng: "investment" = [1 ô] vs "đầu tư" = [đ][ầ][u][ ][t][ư] nhiều ô. Trực quan hóa "xé mảnh".

---

### Slide 4 — Vì sao tiếng Việt là "ca khó"
**[CHỮ TRÊN SLIDE]**
- **95%** từ tiếng Việt có dấu.
- **80%** trong số đó bị mơ hồ nếu bỏ dấu (ma / má / mà / mả / mã / mạ).
- → Bỏ dấu để tiết kiệm = **mạo hiểm sai nghĩa**.
- Đây là lý do bài toán này khó, và các công cụ nén tiếng Anh **không dùng lại được**.

**[LỜI NÓI]**
"Tại sao không bỏ dấu đi cho gọn? Vì 95% từ tiếng Việt có dấu, và 80% trong số đó trở nên mơ hồ khi bỏ dấu — 'ma, má, mà, mả, mã, mạ' viết không dấu đều thành 'ma'. Máy khôi phục dấu giỏi nhất cũng chỉ đúng 96–98%, và rớt xuống 76% với từ lạ — mà tên riêng, tên cơ quan pháp lý chính là những 'từ lạ' đó. Nói cách khác: thủ thuật bỏ dấu là 'lossy' — có mất mát — nên không an toàn cho pháp lý. Đây cũng là lý do các công cụ nén làm cho tiếng Anh không thể bê nguyên sang tiếng Việt."

**[HÌNH ẢNH]** Một từ "ma" ở giữa, tỏa ra 6 nghĩa khác nhau (ma/má/mà/mả/mã/mạ) với icon cảnh báo. Nhấn con số 95% và 80%.

---

### Slide 5 — Có 3 chỗ để cắt token (không chỉ 1)
**[CHỮ TRÊN SLIDE]**
1. **INPUT** — tài liệu ta đưa vào (nén văn bản).
2. **OUTPUT** — câu trả lời AI sinh ra (yêu cầu trả lời cô đọng).
3. **CÁCH LẤY DỮ LIỆU** — hỏi đúng chỗ thay vì nhồi tất cả. ⭐
- Phần lớn người ta chỉ nghĩ tới (1). Đòn bẩy lớn nhất lại nằm ở (3).

**[LỜI NÓI]**
"Khi nói 'tiết kiệm token', đa số chỉ nghĩ tới việc nén tài liệu đầu vào. Nhưng thực ra có ba chỗ: input — tài liệu mình đưa vào; output — câu trả lời máy sinh ra; và quan trọng nhất, cách mình lấy dữ liệu. Giữ slide này trong đầu, vì cuối bài tôi sẽ chứng minh chỗ thứ ba — cách lấy dữ liệu — mạnh hơn cả hai chỗ kia cộng lại tới mức gây sốc."

**[HÌNH ẢNH]** Sơ đồ 3 khối: [INPUT] → [AI] → [OUTPUT], với khối thứ 3 "CÁCH LẤY DỮ LIỆU" được highlight bằng ngôi sao/đèn rọi.

---

### Slide 6 — Bản đồ các phương pháp đã có (SOTA)
**[CHỮ TRÊN SLIDE]**
| Phương pháp | Nén được | Dùng được trên Claude? |
|---|---|---|
| LLMLingua / LLMLingua‑2 (input) | 2–20× | ✅ nhưng *lossy* (có mất mát) |
| Gist / 500xCompressor (input) | 26–480× | ❌ cần sửa ruột mô hình |
| TALE (output cô đọng) | ~50–67% | ✅ nhưng chưa kiểm cho tiếng Việt |
| TOON (dữ liệu bảng/JSON) | 40–59% | ✅ chỉ cho JSON, không cho văn xuôi |

**[LỜI NÓI]**
"Chúng tôi đã khảo sát kỹ các phương pháp hàng đầu thế giới — đây là kết quả deep-research, 25 phát hiện đã được kiểm chứng chéo. Tóm lại: phương pháp nén mạnh nhất (gấp 26–480 lần) đòi quyền can thiệp vào ruột mô hình — ta không có với Claude. Phương pháp dùng được trên Claude thì hoặc là 'lossy' — chấp nhận mất mát — hoặc chỉ áp dụng cho dữ liệu dạng bảng, không phải văn xuôi tiếng Việt. Nói cách khác: **không có sẵn công cụ nào vừa mạnh, vừa an toàn, vừa hợp tiếng Việt pháp lý.** Đó là khoảng trống SIGIL ra đời để lấp."

**[HÌNH ẢNH]** Ma trận 2 trục: trục X = mức nén, trục Y = an toàn/fidelity. Các phương pháp là chấm; góc "mạnh + an toàn + tiếng Việt" trống → đánh dấu "SIGIL ở đây".

---

### Slide 7 — Sự thật phũ phàng: không có "viên đạn bạc"
**[CHỮ TRÊN SLIDE]**
- **Nén mạnh = chấp nhận mất mát** (lossy). Muốn an toàn tuyệt đối thì nén ít hơn.
- Tiếng Việt có **sàn token**: từ chức năng (của, và, trong, tại, được…) chiếm ~nửa văn bản, gần như không nén nổi.
- → Bài học #1: **đừng hứa "giảm 50% mọi lúc". Hứa đúng phạm vi.**

**[LỜI NÓI]**
"Một thông điệp trung thực: trong nén token có một sự đánh đổi không thể tránh. Nén càng mạnh thì càng dễ mất mát thông tin. Muốn an toàn tuyệt đối cho con số pháp lý thì phải chấp nhận nén vừa phải thôi. Thêm nữa, tiếng Việt có một 'sàn cứng': các từ nối như 'của, và, trong, tại, được' chiếm khoảng một nửa văn bản và gần như không nén được. Vậy nên bất kỳ ai hứa với bạn 'giảm 50% token mọi lúc mọi nơi' đều đang nói quá. Triết lý của dự án này là ngược lại: chỉ hứa đúng cái đo được."

**[HÌNH ẢNH]** Cân thăng bằng: một bên "Mức nén", một bên "An toàn số liệu". Hoặc thanh trượt trade-off.

---

## PHẦN 2 — SIGIL

### Slide 8 — SIGIL là gì (định vị 1 câu)
**[CHỮ TRÊN SLIDE]**
- **SIGIL = bộ nén văn xuôi pháp lý / doanh nghiệp tiếng Việt.**
- Nguyên tắc vàng: **lossless tuyệt đối cho mọi con số, Điều, Khoản, %.**
- Cắt token ở phần thuật ngữ — giữ nguyên 100% phần "không được sai".

**[LỜI NÓI]**
"SIGIL là công cụ chúng tôi tự xây, chuyên cho một loại nội dung: văn xuôi pháp lý và doanh nghiệp tiếng Việt. Nguyên tắc thiêng liêng của nó: mọi con số, mọi Điều, Khoản, phần trăm phải được giữ nguyên tuyệt đối — 'lossless'. Nó chỉ cắt token ở phần thuật ngữ dài dòng, còn phần 'không được phép sai' thì giữ nguyên xi."

**[HÌNH ẢNH]** Logo/wordmark "SIGIL". Một văn bản luật với các con số được khoanh vùng phát sáng ("vùng bất khả xâm phạm").

---

### Slide 9 — SIGIL hoạt động thế nào (3 mảnh ghép)
**[CHỮ TRÊN SLIDE]**
1. **Từ điển 1:1** — mỗi cụm dài ↔ một mã ngắn (vd: "Giấy chứng nhận đăng ký đầu tư" → `IRC`). Giải mã được chính xác, không đoán mò.
2. **Primer** — bảng giải mã đặt 1 lần đầu phiên (được cache giá rẻ) để AI hiểu mã.
3. **Tham chiếu điều khoản** — "Khoản 1 Điều 23 Luật Đầu tư" → `per(LDT.A23.K1)`, số giữ nguyên.

**[LỜI NÓI]**
"Cơ chế gồm ba mảnh, rất đơn giản về tư tưởng. Một: một cuốn từ điển 1‑đổi‑1 — mỗi cụm thuật ngữ dài được thay bằng một mã ngắn cố định. Vì là 1‑đổi‑1 nên giải mã ngược lại luôn chính xác, máy không phải đoán. Hai: một 'primer' — bảng giải mã — dán một lần ở đầu phiên để AI hiểu các mã; phần này được lưu cache nên gần như miễn phí ở các lần sau. Ba: cách viết tắt tham chiếu điều khoản, trong đó con số luôn được giữ nguyên. Điểm mấu chốt: đây là nén 'có quy tắc cố định', không phải nhờ AI đoán nghĩa — nên an toàn hơn nhiều."

**[HÌNH ẢNH]** Sơ đồ 3 bước với mũi tên. Khối 1: bảng từ điển hai cột. Khối 2: icon "primer + cache". Khối 3: ví dụ tham chiếu điều khoản. Có thể minh họa 1 câu trước/sau khi mã hóa.

---

### Slide 10 — "Đai an toàn": GUARD số liệu
**[CHỮ TRÊN SLIDE]**
- Triết lý: **ĐỪNG tin bất kỳ bộ nén nào giữ đúng số. Hãy KIỂM.**
- `verify`: quét mọi con số trong câu trả lời, đối chiếu nguồn.
- `✅ PASS` = không bịa số · `❌ FAIL` = dừng, kiểm tay ngay.

**[LỜI NÓI]**
"Đây là phần tôi tâm đắc nhất. Cả thế giới nghiên cứu nén đều cảnh báo: đừng tin compressor tự giữ đúng con số. Nên SIGIL có một 'đai an toàn' tên là GUARD: sau khi có câu trả lời, nó tự động quét mọi con số trong câu trả lời và đối chiếu với văn bản gốc. Nếu xuất hiện một con số 'lạ' không có trong nguồn — nghĩa là AI có thể đã bịa — nó báo FAIL và bắt người kiểm tay. Với thuế và pháp lý, lớp kiểm tra máy móc này quan trọng hơn cả tỉ lệ nén."

**[HÌNH ẢNH]** Hình "lá chắn" với hai trạng thái đèn: xanh PASS / đỏ FAIL. Dòng số chạy qua một bộ lọc.

---

### Slide 11 — Kết quả đo thật: SIGIL cắt được bao nhiêu?
**[CHỮ TRÊN SLIDE]**
| Loại văn bản | Mức giảm token |
|---|---|
| Điều khoản pháp lý dày thuật ngữ | **lên tới 74%** |
| Tài liệu luật tuyển chọn (PIT) | 17% (codec) / 31% (+bỏ dấu) |
| Trang luật thô lấy từ web | 8–28% |
- **Số / điều khoản: lossless 100% ở MỌI mẫu** — kể cả Thông tư 168.000 token.

**[LỜI NÓI]**
"Đây là số đo thật, không phải lý thuyết. Với điều khoản pháp lý dày đặc thuật ngữ — đúng 'vùng sở trường' — SIGIL cắt tới 74% token. Với tài liệu luật thực tế thì khiêm tốn hơn, 17 đến 31%. Còn trang luật lấy thô từ web, dính HTML và văn phong giải thích, chỉ 8–28%. Điểm quan trọng nhất nằm ở dòng cuối: trên MỌI mẫu, kể cả một Thông tư dài 168 nghìn token, toàn bộ con số và điều khoản được giữ nguyên 100%. Tỉ lệ nén thì dao động; độ an toàn số liệu thì tuyệt đối."

**[HÌNH ẢNH]** Biểu đồ cột mức nén theo loại văn bản (74% nổi bật). Một huy hiệu "100% lossless số liệu" đóng dấu lên toàn bộ.

---

### Slide 12 — Bài học xương máu: "fidelity 100%" là ảo tưởng
**[CHỮ TRÊN SLIDE]**
- Bản v2 từng tuyên bố "fidelity ~100%". → **Chúng tôi tự kiểm và BÁC BỎ nó.**
- 30 lượt chạy model thật: model yếu (Haiku) **sai ~50%** với chế độ nén mạnh — đảo IRC↔ERC, bịa cơ quan, thậm chí từ chối giải mã.
- → SIGIL chỉ đáng tin trong **vùng hẹp**: văn bản pháp lý + model đủ mạnh (Sonnet+) + primer định nghĩa rõ.

**[LỜI NÓI]**
"Và đây là phần trung thực nhất của dự án. Phiên bản đầu từng tự tin tuyên bố 'độ chính xác gần 100%'. Chúng tôi không tin lời mình, nên đã tự kiểm bằng 30 lượt chạy AI thật — và bác bỏ chính tuyên bố đó. Kết quả: với model yếu và chế độ nén mạnh tay, tỉ lệ sai lên tới 50% — máy đảo lẫn hai loại giấy phép đầu tư và doanh nghiệp, bịa ra tên cơ quan, thậm chí từ chối giải mã. Bài học: SIGIL chỉ đáng tin trong một vùng hẹp — văn bản pháp lý, model đủ mạnh, và bảng giải mã định nghĩa rõ ràng. Một công cụ trung thực phải nói rõ giới hạn của chính nó."

**[HÌNH ẢNH]** Hình "vùng an toàn" (green zone) nhỏ nằm trong vùng rủi ro lớn. Hoặc bảng ✅/❌ minh họa vài lỗi (IRC↔ERC).

---

### Slide 13 — Demo: trước & sau (một ví dụ thật)
**[CHỮ TRÊN SLIDE]**
- Câu hỏi: *"Giảm trừ gia cảnh 2026 cho bản thân và người phụ thuộc?"*
- **TRƯỚC:** dán nguyên văn → câu trả lời đúng.
- **SAU:** dán bản nén + primer → câu trả lời **giống hệt**.
  - Bản thân **15,5 triệu/tháng** · Người phụ thuộc **6,2 triệu/tháng**
  - Căn cứ: NQ 110/2025, Điều 10 Luật 109/2025 · GUARD **✅ PASS**

**[LỜI NÓI]**
"Một ví dụ cụ thể. Cùng một câu hỏi thuế thu nhập cá nhân 2026. Ở nhánh 'trước', ta dán nguyên văn luật, AI trả lời đúng. Ở nhánh 'sau', ta dán bản đã nén cộng bảng giải mã — AI tự giải mã và trả lời giống hệt: 15,5 triệu một tháng cho bản thân, 6,2 triệu cho mỗi người phụ thuộc, kèm đúng căn cứ pháp lý. Và GUARD báo PASS — không có con số nào bị bịa. Nén nhưng không mất chất lượng."

**[HÌNH ẢNH]** Bố cục hai cột TRƯỚC | SAU, hai câu trả lời đặt cạnh nhau với dấu "=" ở giữa và tick xanh. Con số 15,5 / 6,2 in đậm.

---

## PHẦN 3 — HEADROOM & HỆ SINH THÁI

### Slide 14 — Headroom là gì
**[CHỮ TRÊN SLIDE]**
- **Headroom = bộ nén nội dung MÁY** (kết quả công cụ dạng JSON, log, code).
- Tự động nhận diện loại nội dung → chọn cách nén phù hợp.
- Đo thật: **64–66%** trên JSON lặp. **0% trên văn xuôi tiếng Việt** (cố ý bỏ qua).

**[LỜI NÓI]**
"Headroom là một công cụ mã nguồn mở, và nó nén một loại nội dung hoàn toàn khác SIGIL: nội dung 'máy' — tức là các kết quả mà công cụ của AI trả về, như dữ liệu JSON, log, mã nguồn. Trên JSON lặp đi lặp lại, nó cắt 64–66%, rất mạnh. Nhưng đây là điểm thú vị: gặp văn xuôi tiếng Việt, nó cắt 0% — nó cố ý không đụng vào, vì biết mình không hiểu loại nội dung đó. Chính sự 'biết từ chối' này làm nó ghép hoàn hảo với SIGIL."

**[HÌNH ẢNH]** Một bộ định tuyến (router) nhận nhiều loại tệp (JSON, log, code, văn xuôi VN) và chuyển mỗi loại vào một ống nén khác nhau; ống "văn xuôi VN" đi thẳng qua không nén (noop).

---

### Slide 15 — Ba công cụ, ba việc — KHÔNG giẫm chân nhau
**[CHỮ TRÊN SLIDE]**
| Công cụ | Nén cái gì | Trên văn xuôi VN |
|---|---|---|
| **SIGIL** | Văn xuôi pháp lý VN | **17–74%** ✅ |
| **Headroom** | Message/JSON/log/code của AI | 0% (bỏ qua) |
| **RTK** | Output lệnh CLI (git, test, ls) | 0% (bỏ qua) |
- Vùng chồng lấn ≈ **0** → dùng song song, mỗi cái lấp chỗ cái kia bỏ trống.

**[LỜI NÓI]**
"Chúng tôi đã đo thêm một công cụ thứ ba, RTK, để chắc chắn không bỏ sót. Bức tranh rất gọn: SIGIL lo văn xuôi tiếng Việt; Headroom và RTK lo nội dung máy. Vùng chồng lấn gần như bằng không — chúng không cạnh tranh mà bổ trợ. Mỗi công cụ giỏi đúng một loại nội dung, và đặt cạnh nhau thì phủ được gần hết những thứ ngốn token trong một phiên làm việc với AI. Kết luận thực dụng: dùng song song, không cần tích hợp phức tạp."

**[HÌNH ẢNH]** Sơ đồ Venn 3 vòng gần như tách rời (overlap ~0), mỗi vòng một công cụ và loại nội dung. Hoặc 3 làn đường song song.

---

### Slide 16 — Ghép vào một quy trình thực tế
**[CHỮ TRÊN SLIDE]**
```
Hỏi dữ liệu mới (web) ─► RAG trả lời ◄── ĐÒN BẨY #1 (rẻ nhất)
                              │
              Vỏ JSON ───────┴──► Headroom (12–39%)
              Văn xuôi luật ─────► SIGIL nếu phải trích nguyên văn (8–28%)
                              │
                       GUARD số (sigil verify) ◄── chốt an toàn
```

**[LỜI NÓI]**
"Ghép tất cả lại thành một quy trình. Ưu tiên cao nhất: hỏi để hệ thống trả lời từ nguồn, thay vì nhồi cả nguồn vào — tôi sẽ nói kỹ ở slide sau vì sao đây là đòn bẩy số một. Mọi dữ liệu dạng JSON đi qua Headroom. Chỉ khi buộc phải trích nguyên văn điều khoản thì mới dùng SIGIL. Và cuối cùng, luôn chạy GUARD kiểm số trước khi tin câu trả lời. Mỗi công cụ đứng đúng vị trí của nó."

**[HÌNH ẢNH]** Dựng lại sơ đồ luồng trên cho đẹp: pipeline ngang với 3 nhánh nén và 1 chốt GUARD ở cuối. Highlight "ĐÒN BẨY #1".

---

### Slide 17 — A/B test thật: combo tiết kiệm bao nhiêu?
**[CHỮ TRÊN SLIDE]**
- Cùng 1 câu hỏi thuế · 2 lần chạy AI thật (Sonnet 4.6).
- **TRƯỚC:** 63.336 token · **SAU (+SIGIL +Headroom):** 48.652 token
- **Tiết kiệm −23,2%** · câu trả lời **khớp 100%** · GUARD **PASS**.

**[LỜI NÓI]**
"Đây là phép thử quan trọng nhất phần này: chạy thật, hai lần, cùng một câu hỏi. Khi không nén, AI nạp 63 nghìn token để trả lời. Khi áp combo SIGIL cộng Headroom đúng vai, còn 48 nghìn — giảm 23%. Câu trả lời vẫn khớp 100%, GUARD vẫn PASS. 23% trên mỗi lần tra cứu, nhân với cả một phiên làm việc dài, là con số đáng kể về chi phí và tốc độ."

**[HÌNH ẢNH]** Hai cột lớn 63.336 vs 48.652, mũi tên giảm, nhãn −23,2%. Hai tick xanh "khớp 100%" + "GUARD PASS".

---

## PHẦN 4 — BÀI HỌC LỚN & KHUYẾN NGHỊ

### Slide 18 — Cú sốc: HỎI thay vì NHỒI = rẻ hơn ~670 LẦN
**[CHỮ TRÊN SLIDE]**
- Nhồi 2 nguồn luật thô vào AI = **205.148 token**.
- Hỏi qua hệ RAG (để AI trả lời từ nguồn trên server) = **307 token**.
- **Chênh ~670×.** Nén giỏi nhất chỉ cắt được vài chục %.

**[LỜI NÓI]**
"Và đây là phát hiện gây sốc nhất của cả dự án. Nếu ta nhồi hai văn bản luật thô vào AI, đó là 205 nghìn token. Nhưng nếu ta để hệ thống RAG trả lời câu hỏi ngay từ nguồn — tức là 'hỏi' thay vì 'nhồi' — chỉ tốn 307 token. Chênh nhau khoảng 670 lần. Hãy so: bộ nén giỏi nhất của chúng tôi cắt được vài chục phần trăm; còn chọn đúng cách lấy dữ liệu thì cắt 99,85%. Ẩn dụ: đừng khuân cả thư viện lên bàn rồi mới đọc tìm — hãy hỏi thủ thư."

**[HÌNH ẢNH]** So sánh cực đại: một khối khổng lồ 205.148 cạnh một chấm nhỏ xíu 307, nhãn "~670×". Ẩn dụ thư viện vs thủ thư.

---

### Slide 19 — Thứ tự đòn bẩy (làm đúng thứ tự mới có tiền)
**[CHỮ TRÊN SLIDE]**
1. **Chọn đúng cách lấy dữ liệu** (hỏi, đừng nhồi) — tới ~670×.
2. **Nén nội dung máy** (Headroom/RTK) — 12–66%, gần như tự động.
3. **Nén văn xuôi VN** (SIGIL) — 8–74%, chỉ khi đáng.
- **Nén chỉ là tỉa phần biên SAU khi đã chọn đúng pattern.**

**[LỜI NÓI]**
"Bài học rút ra thành một thứ tự ưu tiên. Trước hết, chọn đúng cách lấy dữ liệu — đây là đòn bẩy lớn nhất, gấp hàng trăm lần. Thứ hai, để công cụ tự nén nội dung máy, gần như miễn phí. Cuối cùng mới đến nén văn xuôi tiếng Việt bằng SIGIL, và chỉ khi nó thực sự đáng. Thông điệp: nén không phải là việc làm đầu tiên — nó là khâu tỉa phần biên sau khi đã làm đúng việc lớn. Nhiều người làm ngược, lao vào tối ưu nén mà quên hỏi 'mình có cần nhồi cả đống này không'."

**[HÌNH ẢNH]** Kim tự tháp 3 tầng (đáy = cách lấy dữ liệu, lớn nhất; đỉnh = SIGIL). Hoặc thang đòn bẩy với độ dài khác nhau.

---

### Slide 20 — Khi nào ĐÁNG nén, khi nào KHÔNG
**[CHỮ TRÊN SLIDE]**
| Tình huống | Quyết định |
|---|---|
| Hỏi 1–2 câu lẻ, tài liệu ngắn | ❌ Đừng nén — dán thẳng |
| Phiên dài, tra cùng bộ tài liệu nhiều lần | ✅ Nén SIGIL (primer hoàn vốn) |
| Buộc phải nhồi văn bản luật rất lớn | ✅ SIGIL (cắt tuyệt đối nhiều, số an toàn) |
| Có JSON/log/tool-output | ✅ Headroom — gần như luôn đáng |
| GUARD báo FAIL | 🚨 Dừng, kiểm tay |

**[LỜI NÓI]**
"Để khỏi lạm dụng, đây là bảng quyết định thực dụng. Hỏi vài câu lẻ trên tài liệu ngắn thì đừng nén — chi phí bảng giải mã không hoàn vốn, cứ dán thẳng. Ngược lại, phiên làm việc dài tra đi tra lại cùng bộ tài liệu, hoặc buộc phải nhồi một văn bản luật rất lớn, thì SIGIL đáng dùng. Nội dung máy dạng JSON thì gần như luôn nên bật Headroom vì nó tự động và không rủi ro. Và bất cứ khi nào GUARD báo lỗi — dừng lại, kiểm tay. Đây chính là sự trung thực: công cụ tự nói 'lúc này đừng dùng tôi'."

**[HÌNH ẢNH]** Bảng quyết định dạng checklist với màu xanh/đỏ. Hoặc sơ đồ cây quyết định đơn giản.

---

### Slide 21 — Trung thực số đo: demo luôn đẹp hơn thực tế
**[CHỮ TRÊN SLIDE]**
- Clause tuyển chọn = 74%. Trang luật web thật = 8–28%.
- Con số quảng cáo "60–95%" chỉ đúng với JSON cực lặp (best‑case).
- **Quy tắc:** luôn `analyze` đo trước khi nén. **Nén thật < demo.**

**[LỜI NÓI]**
"Một lời nhắc trung thực để các anh chị không bị 'việt vị' khi tự thử. Con số đẹp 74% là trên đoạn tuyển chọn lý tưởng; văn bản thật lấy từ web chỉ 8 đến 28%. Những con số quảng cáo '60 đến 95%' mà ta hay nghe chỉ đúng trong trường hợp tốt nhất — JSON lặp cực mạnh. Vì thế dự án có một lệnh 'analyze' để đo trước, và nó dám khuyến nghị 'KHÔNG NÊN NÉN' khi không đáng. Một công cụ tốt là công cụ dám nói khi nào đừng dùng nó."

**[HÌNH ẢNH]** Biểu đồ "kỳ vọng vs thực tế": cột demo cao, cột thực tế thấp hơn, có nhãn. Icon kính lúp "analyze trước".

---

### Slide 22 — Khuyến nghị triển khai (làm gì ngay)
**[CHỮ TRÊN SLIDE]**
1. **Ưu tiên RAG/hỏi đúng chỗ** — đòn bẩy lớn nhất, làm trước.
2. **Bật Headroom (hoặc RTK)** cho phiên agent — token máy giảm ngay, ít rủi ro.
3. **Dùng SIGIL có chọn lọc** — tài liệu luật VN dài, dùng lại nhiều, model Sonnet+.
4. **Luôn chạy GUARD** trước khi tin số liệu pháp lý/thuế.
5. **Đừng hứa quá** — báo cáo đúng phạm vi đo được.

**[LỜI NÓI]**
"Tóm lại thành năm việc nên làm. Một: ưu tiên hỏi đúng chỗ, dùng RAG — làm trước vì lợi nhất. Hai: bật Headroom cho các phiên làm việc với AI, token máy giảm ngay mà gần như không rủi ro. Ba: dùng SIGIL có chọn lọc, cho tài liệu luật dài và dùng lại nhiều, với model đủ mạnh. Bốn: luôn chạy GUARD trước khi tin một con số pháp lý. Năm, và quan trọng về văn hóa: đừng hứa quá — chỉ báo cáo đúng cái đo được. Đó là thứ giữ uy tín cho cả nhóm."

**[HÌNH ẢNH]** Checklist 5 mục đánh số, mỗi mục một icon. Có thể dạng "roadmap" mức A → B → C.

---

## PHẦN 5 — KẾT

### Slide 23 — Tóm tắt một slide (mang về điều gì)
**[CHỮ TRÊN SLIDE]**
- **Token = tiền.** Tiếng Việt + pháp lý = ca khó (dấu, số không được sai).
- **SIGIL** nén văn xuôi VN 8–74%, **lossless số liệu**, có GUARD.
- **Headroom/RTK** nén nội dung máy; ba công cụ **bổ trợ, không giẫm chân**.
- **Đòn bẩy lớn nhất không phải nén** — mà là **hỏi thay vì nhồi (~670×)**.
- **Giá trị cốt lõi: trung thực số đo + an toàn con số.**

**[LỜI NÓI]**
"Nếu chỉ mang về một slide, là slide này. Token là tiền, và tiếng Việt pháp lý là bài toán khó vì dấu và vì không được sai số. SIGIL nén văn xuôi tiếng Việt và giữ con số tuyệt đối an toàn, có đai bảo vệ GUARD. Headroom và RTK lo nội dung máy; ba công cụ bổ trợ nhau. Nhưng đòn bẩy lớn nhất không nằm ở nén — mà ở việc hỏi đúng chỗ thay vì nhồi tất cả, chênh tới 670 lần. Và xuyên suốt là hai giá trị: trung thực với số đo, và an toàn cho con số."

**[HÌNH ẢNH]** 5 dòng key takeaway với icon, dòng "670×" và "lossless" làm điểm nhấn thị giác.

---

### Slide 24 — Cảm ơn & Hỏi đáp
**[CHỮ TRÊN SLIDE]**
- **Cảm ơn đã lắng nghe.**
- *"Tối ưu cách lấy dữ liệu trước — nén sau. Và luôn kiểm con số."*
- [Thông tin liên hệ / mã QR repo nếu muốn]

**[LỜI NÓI]**
"Cảm ơn mọi người. Một câu để nhớ: tối ưu cách lấy dữ liệu trước, nén sau, và luôn kiểm con số. Tôi xin nhận câu hỏi."

**[HÌNH ẢNH]** Slide cảm ơn tối giản, có chỗ cho QR/contact. Lặp lại motif "nén" của trang bìa để đóng khung bài nói.

---

## PHỤ LỤC (dự phòng cho Q&A — KHÔNG cần lên slide)

**Nếu bị hỏi "tokenizer đo bằng gì, có chính xác cho Claude không?"**
> Đo bằng `tiktoken cl100k_base`. Đã kiểm trực tiếp: với tiếng Việt, tokenizer của Claude hành xử rất giống cl100k (lệch ~0,5% trên một phép đo thật), nên cl100k là proxy tin cậy. Anthropic không công bố tokenizer offline; chỉ có API count_tokens.

**Nếu bị hỏi "vì sao không bỏ dấu hết cho gọn?"**
> Bỏ dấu là lossy: khôi phục giỏi nhất 96–98%, rớt còn 76% với từ lạ (tên riêng, cơ quan) — đúng những thứ pháp lý không được sai. Có dùng bỏ dấu cho INPUT (ta không khôi phục, AI đọc thẳng, số không có dấu nên nguyên vẹn) nhưng không dùng khi cần khôi phục.

**Nếu bị hỏi "primer tốn bao nhiêu, bao giờ hoàn vốn?"**
> Primer ~1.419 token, nạp 1 lần/phiên, được cache (đọc lại rẻ ~10%). Hoàn vốn khi tài liệu nén đủ lớn và dùng lại nhiều lần trong phiên. Hỏi lẻ → không hoàn vốn → tool tự khuyến nghị không nén.

**Nếu bị hỏi "có tích hợp SIGIL vào Headroom thành 1 sản phẩm không?"**
> Có 3 mức: (A) chạy song song — khuyến nghị, làm được ngay; (B) SIGIL tiền xử lý rồi đưa vào cơ chế lưu‑gốc của Headroom — cần adapter mỏng; (C) cắm SIGIL thành compressor nội bộ của Headroom — phải viết Rust + fork, chỉ đáng khi làm sản phẩm thương mại.

**Nếu bị hỏi "lossy vs lossless khác gì?"**
> Lossless = nén rồi giải nén ra đúng y nguyên (như file ZIP). Lossy = nén có mất mát, giải ra gần đúng (như ảnh JPG). SIGIL lossless cho số/điều khoản; bỏ dấu và LLMLingua là lossy.

**Các nguồn số liệu trong bài (để bạn tự tin trả lời):**
- `docs/2026-06-13-sigil-v3-method.md` — phương pháp + kết quả input/output.
- `docs/2026-06-13-sigil-v2-real-model-audit.md` — 30 lượt audit fidelity.
- `docs/headroom-sigil-combo.md` — số đo Headroom 64–66% / 0% prose VN.
- `docs/2026-06-14-deep-flow-sigil-headroom-results.md` — luồng thật + "670×".
- `docs/2026-06-14-before-after-token-test.md` — A/B 63k→48k (−23%).
- `docs/2026-06-14-rtk-evaluation.md` — đối chiếu RTK.
- `docs/2026-06-13-deep-research-token-compression.json` — 25 claim SOTA đã verify.
