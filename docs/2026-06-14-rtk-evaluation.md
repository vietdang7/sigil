# RTK (`rtk-ai/rtk`) — Đánh giá có áp dụng được cho trường hợp của tôi không

**Ngày:** 2026-06-14
**Câu hỏi:** Cách tiết kiệm token của RTK có dùng được cho (A) phiên dev/agent của tôi và (B) sản phẩm nén prose pháp lý VN (SIGIL) không?
**Phương pháp:** Cài **RTK 0.42.4 thật** (`brew install rtk`), chạy battery lệnh thô vs `rtk`-wrapped trên CHÍNH repo này, đo token bằng **cl100k** (proxy Claude đã xác thực ở v3), 3 lần/case. Code: `scripts/rtk_eval.py` · số liệu thô: `data/rtk_eval_results.json`.

---

## TL;DR (đọc trước)

- **RTK là gì:** CLI proxy bằng Rust, nén **output của lệnh dev** (ls, git, test, json, log, diff, read code) trước khi đưa vào LLM. **KHÔNG phải bộ nén prose.** Thật, phổ biến: homebrew-core, Apache-2.0, ~24.7k lượt cài/30 ngày.
- **Angle A — phiên dev/agent của bạn: CÓ, áp dụng được.** Đo thật thấy tiết kiệm lớn trên output máy: JSON 98%, git diff 67%, git log 63%, ls 83%, test-fail 61%. Nên cài + wrap Claude Code. *Nhưng* các con số to nhất là **lossy-có-chủ-đích** (có tee-log khôi phục), và `read` mặc định = 0%.
- **Angle B — sản phẩm nén prose VN của bạn: KHÔNG.** Trên `data/user_doc_pit.txt` (luật TNCN tiếng Việt), RTK trả về **byte-identical, 0%** ở MỌI mức (none/minimal/aggressive/ultra). RTK không có bộ nén ngôn ngữ tự nhiên → **không thay được, cũng không bổ trợ được SIGIL** ở slice prose VN.
- **Quan hệ với hệ của bạn:** RTK ≈ ô của **Headroom** (nén output máy/JSON/log), overlap với SIGIL ≈ 0. Đúng kết luận đã có với Headroom: **chạy song song, mỗi tool một loại nội dung.**

---

## Số đo thật (cl100k ≈ Claude, 3 lần/case, ổn định)

| Case (output máy) | raw tok | rtk tok | Tiết kiệm | Fidelity |
|---|---:|---:|---:|---|
| `json probe_big.json` | 6,715 | 107 | **98.4%** | lossy (rút gọn value) — đủ để xem shape |
| `json --keys-only` | 6,715 | 27 | **99.6%** | lossy (chỉ cấu trúc) |
| `ls -la` → `rtk ls` | 663 | 114 | **82.8%** | ~lossless (bỏ cột nhiễu) |
| `git diff HEAD~3` | 15,237 | 5,064 | **66.8%** | gần lossless — giữ nội dung dòng đổi, gọn header |
| `git log -20` | 2,411 | 894 | **62.9%** | lossless (one-line/commit) |
| `pytest` (có FAIL) | 197 | 76 | **61.4%** | lossy-đúng-mục-đích — giữ test lỗi + assertion, có tee-log |
| `find -name *.py` | 215 | 132 | 38.6% | ~lossless (tree gọn) |
| `git show HEAD` | 550 | 407 | 26.0% | gần lossless |
| `read code --level minimal` | 4,435 | 4,211 | 5.1% | **lossless logic** (chỉ xóa comment/dòng trống) |
| `git status` | 212 | 183 | 13.7% | lossless |
| `read code` (mặc định) | 4,435 | 4,435 | **0%** | passthrough — mặc định KHÔNG nén |
| `read code --level aggressive` | 4,435 | 402 | 90.9% | **rất lossy** — chỉ skeleton (chữ ký + `// ... implementation`), mất hết thân hàm |

### Hai case bị loại khỏi kết luận (trung thực):
- **`rtk grep`: HỎNG trong môi trường này.** Trả `"44695 matches in 0 files: [+44695 more]"` — không có kết quả thật. Nguyên nhân: rtk gọi `ripgrep`, mà `rg` ở máy này bị shell-function của Claude Code shadow. → con số "100%" là **lỗi, không phải nén**. Bỏ.
- **`pytest` khi PASS:** output chỉ 23 token, không có gì để nén. Giá trị thật của `rtk test` chỉ xuất hiện khi **FAIL** (đã đo riêng: 61%, và càng nhiều dòng lỗi càng cao).

---

## Angle A — Phiên dev/agent của bạn: CÓ áp dụng

**Kết luận: nên cài và wrap Claude Code.** RTK ăn token đúng chỗ tốn nhất trong phiên agent: tool output dài (JSON, log, diff, test, listing). Số đo độc lập của tôi **khớp vùng claim 60–95%** của họ trên các loại output này — *nhưng chỉ trên output máy verbose, không phải mọi lệnh.*

**Caveat phải biết (đo được, không phải lý thuyết):**
1. `read` mặc định = **0%** (giữ full). Muốn nén code phải chấp nhận `--level minimal` (5%, lossless logic) hoặc `aggressive` (91% nhưng **chỉ còn skeleton**, mất thân hàm — chỉ hợp để "xem file có gì").
2. Các đòn lớn nhất (`json`, `read aggressive`, `test`) là **lossy**. RTK ghi **tee-log full** ra `~/Library/Application Support/rtk/tee/...` khi lệnh fail → LLM đọc lại bản đầy đủ được. An toàn nếu nhớ có nó.
3. `rtk grep` phụ thuộc ripgrep, **hỏng** trong môi trường Claude Code này → đừng tin tưởng subcommand này ở đây.
4. Tiết kiệm thật phụ thuộc bạn chạy lệnh gì. Phiên nhiều `cat file`/đọc code thuần → lợi ít. Phiên nhiều test/build/diff/JSON → lợi nhiều.

**Cách dùng:** `rtk init` (sinh hướng dẫn cho assistant), rồi để Claude Code gọi `rtk ls/git/test/json/...`. Theo dõi bằng `rtk gain`.

---

## Angle B — Sản phẩm nén prose VN của bạn (SIGIL): KHÔNG áp dụng

**Bằng chứng quyết định:** trên `data/user_doc_pit.txt` (văn bản luật thuế TNCN tiếng Việt), `rtk read` ở **mọi mức** (none/minimal/aggressive/ultra-compact) cho output **byte-identical với bản gốc** (chỉ khác đúng 1 ký tự newline cuối file), tiết kiệm **0%**.

**Vì sao:** RTK nén bằng cách hiểu **cấu trúc của định dạng máy** (cây thư mục, AST code, bảng JSON, header diff, dòng log lặp). Prose ngôn ngữ tự nhiên không có cấu trúc đó → RTK không có gì để cắt mà không phá nghĩa, nên nó **cố tình passthrough**. Đây chính xác là hành vi `router:noop` của Headroom trên cùng loại văn bản.

→ **RTK không thay được SIGIL, cũng không bổ trợ được SIGIL** trên slice prose pháp lý VN. Kỹ thuật filter/group/dedup của họ **không chuyển giao** sang bài toán của bạn. SIGIL (codec từ điển lossless 17–74%) vẫn là công cụ DUY NHẤT cho slice này.

---

## Đặt RTK vào bức tranh tổng (RTK vs Headroom vs SIGIL)

| | Nén cái gì | Trên prose VN | Overlap với SIGIL |
|---|---|---|---|
| **RTK** | Output **lệnh CLI** (ls/git/test/json/log/diff) | **0% (passthrough)** | ~0 |
| **Headroom** | **Message/JSON/log/code** của agent (router + CCR + cache) | 0% (`router:noop`) | ~0 |
| **SIGIL** | **Prose pháp lý/DN tiếng Việt** | **17–74% lossless** | — |

- **RTK vs Headroom:** trùng mục tiêu (cắt output máy), khác cách. RTK = chuyên gia **output-của-từng-lệnh-CLI**, đơn giản, deterministic, cài 1 phát, hợp dùng tay/agent gọi lệnh. Headroom = nén **luồng message/hội thoại** ở tầng proxy/MCP, có CCR khôi phục + cache-align. **Không cần cả hai** cho cùng việc — chọn 1. RTK dễ bắt đầu hơn; Headroom mạnh hơn ở luồng message dài.
- **Cả ba bổ trợ nhau:** RTK/Headroom lo token MÁY trong phiên agent; SIGIL lo token PROSE VN. Dùng SIGIL cho tài liệu luật/hợp đồng dài + (RTK **hoặc** Headroom) cho tool-output.

---

## Khuyến nghị

1. **Cài RTK + `rtk init`** cho phiên Claude Code của bạn — đòn bẩy token lớn trên JSON/diff/log/test, gần như free. (Hoặc Headroom nếu bạn muốn nén ở tầng message/MCP — chọn một.)
2. **Đừng kỳ vọng RTK đụng tới sản phẩm SIGIL.** Đã chứng minh 0% trên prose VN. Không fork, không tích hợp — không có gì để lấy về cho bài toán nén prose.
3. **Khi dùng RTK, nhớ:** `read` mặc định không nén; các mức nén mạnh là lossy nhưng có tee-log; `rtk grep` không đáng tin trong môi trường này.
4. Mô hình mental đúng: **RTK = đồng nghĩa với Headroom (ô output máy), trực giao với SIGIL (ô prose VN).** Giống hệt kết luận bạn đã rút ra với Headroom.

## Tái lập
```bash
brew install rtk            # 0.42.4
.venv/bin/python scripts/rtk_eval.py 3   # battery 18 case, 3 lần/case, cl100k
# VN passthrough: diff <(cat data/user_doc_pit.txt) <(rtk read data/user_doc_pit.txt --level aggressive)
# fail-test: rtk test <python> -m pytest -q  (giữ FAILURES + tee-log)
```
