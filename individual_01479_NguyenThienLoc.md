# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | Nguyễn Thiên Lộc |
| MSSV | 2A202601479 |
| Khóa/Lớp | K3 |
| Vai trò chính | System Architect & Optimization Engineer |
| Ngày hoàn thành | 2026-08-05 |

---

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| --- | --- | --- | --- | --- |
| Điều phối đa tác tử song song | `src/agents/coordinator.py` | Case JSON và dữ liệu đã nạp | Luồng gọi đồng thời `OrderSeller`, `Payment`, `Delivery` | Hoàn thành |
| Tối ưu prompt & Policy Agent | `src/agents/policy.py` | Kết quả từ các agent chuyên môn | Prompt tiếng Anh và ví dụ few-shot cho quyết định policy | Hoàn thành |
| Hiệu chỉnh evidence IDs | `src/agents/verifier.py`, `src/agents/policy.py` | Quyết định policy, item/payment/seller | Evidence IDs và affected entities có gating logic | Hoàn thành |
| Resilience khi gọi LLM | `src/utils/llm_helper.py` | Request tới OpenRouter | Timeout, retry và exponential backoff | Hoàn thành |
| Tài liệu kiến trúc | `architecture.md` | Kiến trúc và luồng xử lý hệ thống | Sơ đồ Mermaid, mô tả handoff end-to-end | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| --- | --- | --- |
| Tối ưu chất lượng đầu ra | Toàn bộ pipeline | Gating evidence giảm false positive; điểm Evidence tăng từ 85.34% lên 95.45% |
| Tối ưu tốc độ chạy | Pipeline xử lý 50 cases | Chạy song song 3 agent độc lập, giảm thời gian một case từ khoảng 6–8 giây xuống 1.5–2 giây |
| Vận hành và theo dõi tiến trình | `src/main.py` | Thêm hiển thị tiến trình và hỗ trợ chạy tiếp từ case chỉ định |

---

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --- | --- | --- | --- |
| Điều phối song song các agent | `src/agents/coordinator.py` / `ThreadPoolExecutor` | Ba agent đọc dữ liệu độc lập được gọi đồng thời | Chạy `python src/main.py` và kiểm tra trace log |
| Chuẩn hóa prompt & few-shot | `src/agents/policy.py` | Prompt tiếng Anh cùng 5 ví dụ few-shot cho 5 kịch bản policy | Chạy bộ case kiểm nghiệm; không có sai lệch logic được ghi nhận |
| Gating evidence | `src/agents/verifier.py`, `src/agents/policy.py` | Chỉ đưa seller evidence/entity khi policy xác định lỗi thuộc seller | Đối chiếu output JSON và điểm Evidence 95.45% |
| Khả năng phục hồi API | `src/utils/llm_helper.py` | `timeout=45`, 3 lần retry, exponential backoff | Chạy batch 50 cases và kiểm tra không treo giữa chừng |
| Tài liệu kiến trúc | `architecture.md` | Mô tả thành phần, handoff và luồng xử lý | Mở tài liệu và đối chiếu với mã nguồn |

**Output cụ thể:**

- Các file JSON kết quả tại `output/EC_001.json` đến `output/EC_050.json`.
- Audit artifacts gồm `logging/trace.jsonl` và `logging/metadata.json`.
- Tài liệu kiến trúc hệ thống tại `architecture.md`.

---

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Hệ thống cần giải quyết khiếu nại e-commerce dựa trên nhiều nguồn dữ liệu và nhiều loại lỗi khác nhau. Nếu gọi các agent chuyên môn tuần tự, thời gian chờ API làm mỗi case mất khoảng 6–8 giây; đồng thời output có nguy cơ thừa evidence hoặc suy luận sai policy khi dùng mô hình dưới 10B tham số.

### Cách triển khai

1. **Parallel Agent Handoff:** Dùng `ThreadPoolExecutor` để gọi đồng thời `OrderSeller`, `Payment` và `Delivery` vì ba agent chỉ đọc dữ liệu và không phụ thuộc kết quả của nhau.
2. **Prompt Engineering:** Chuyển system/user prompt của các agent sang tiếng Anh và bổ sung 5 ví dụ few-shot trong `policy.py` cho các kịch bản policy chính.
3. **Evidence Calibration:** Thiết kế gating logic: chỉ thêm `seller:<seller_id>` vào `evidence_ids`, `seller_ids` vào `affected_entities` khi policy kết luận lỗi `late_delivery_seller`; các lỗi logistics hoặc platform không đưa seller evidence không liên quan.
4. **Resilience Engineering:** Thiết lập timeout 45 giây, retry tối đa 3 lần và exponential backoff `time.sleep(2 ** attempt)` khi gọi OpenRouter.
5. **Run Resume:** Bổ sung khả năng bắt đầu từ một case xác định và tiếp tục ghi trace log để việc chạy batch không làm mất log cũ.

### Input, output và contract

| Thành phần | Mô tả |
| --- | --- |
| Input | JSON case trong `input/EC_xxx.json` và dữ liệu Olist CSV trong `data/` |
| Output | JSON kết quả trong `output/EC_xxx.json`, `logging/trace.jsonl`, `logging/metadata.json` |
| Module phụ thuộc | `src/utils/db_helper.py`, `src/utils/llm_helper.py` |
| Module sử dụng output | Pipeline chấm điểm tự động/leaderboard |
| Điều kiện lỗi cần xử lý | API timeout, quá tải OpenRouter, mất kết nối hoặc response không hợp lệ |

### Cách xác minh

```bash
python src/main.py
```

- **Kết quả mong đợi:** Pipeline xử lý toàn bộ 50 cases, sinh JSON đúng schema và ghi trace log.
- **Kết quả thực tế:** Batch 50 cases chạy ổn định với cơ chế retry/timeout; các chỉ số đánh giá trung bình đạt khoảng 95.49%.
- **Artifact/log:** `output/*.json`, `logging/trace.jsonl`, `logging/metadata.json`.

---

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Chọn cách điều phối các agent chuyên môn và kiểm soát chất lượng output trong điều kiện phụ thuộc vào LLM/API bên ngoài.
- **Các phương án đã cân nhắc:**
  1. *Phương án 1:* Gọi lần lượt từng agent, dùng prompt tiếng Việt và đưa evidence trực tiếp không có điều kiện.
  2. *Phương án 2 (Đã chọn):* Điều phối song song ba agent độc lập, chuẩn hóa prompt tiếng Anh bằng few-shot và dùng gating logic để kiểm soát evidence.
- **Lý do:** Phương án 2 giảm đáng kể thời gian chờ API, hạn chế hallucination ở model nhỏ và giảm evidence dư thừa. Kết quả ghi nhận: thời gian mỗi case còn khoảng 1.5–2 giây, điểm Evidence tăng từ 85.34% lên 95.45% và điểm trung bình hệ thống khoảng 95.49%.

---

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng/lỗi nguyên văn:** Khi chạy batch 50 cases qua OpenRouter, một số request có thể chậm, mất kết nối hoặc quá tải khiến pipeline bị treo/chấm dứt giữa chừng.
- **Lệnh hoặc bước tái hiện:** Chạy liên tục toàn bộ dữ liệu đầu vào bằng `python src/main.py`.
- **Nguyên nhân gốc:** Hệ thống phụ thuộc vào API LLM bên thứ ba; độ trễ và lỗi tạm thời của mạng/API không thể dự đoán hoàn toàn.
- **Cách xử lý:** Trong `src/utils/llm_helper.py`, đặt `timeout=45`, retry tối đa 3 lần và thời gian nghỉ exponential backoff `time.sleep(2 ** attempt)`.
- **Cách xác minh sau khi sửa:** Chạy batch 50 cases và kiểm tra `logging/trace.jsonl`; pipeline tiếp tục xử lý khi gặp lỗi tạm thời thay vì dừng ngay.
- **Điều học được:** Khi thiết kế hệ thống dựa trên API bên thứ ba, timeout, retry và backoff cần được xem là một phần của luồng chính chứ không phải xử lý ngoại lệ phụ.

---

## 7. Hiểu biết về luồng end-to-end

1. **Dữ liệu đi từ CSV đến Output như thế nào?**
   Dữ liệu Olist từ các CSV trong `data/` được truy vấn qua `db_helper.py`. Với mỗi JSON case trong `input/`, `Coordinator` gọi song song `OrderSeller`, `Payment` và `Delivery`. Kết quả được gửi cho `PolicyAgent` để ra quyết định, sau đó `VerifierAgent` chuẩn hóa evidence và đóng gói JSON tại `output/`.
2. **Evaluation set và ground-truth document IDs dùng để đo chất lượng ra sao?**
   50 case trong `input/` được dùng để đối chiếu primary issue, affected entities, root cause, evidence IDs, financial resolution và resolution actions với ground truth. Các metric thành phần được tổng hợp thành điểm hệ thống.
3. **Quality checks khác freshness monitoring ở điểm nào trong bài lab?**
   Quality checks đo tính đúng đắn của schema, logic policy, evidence và financial resolution. Freshness monitoring theo dõi tính cập nhật/khả dụng của dữ liệu hoặc API; không thay thế việc đánh giá độ chính xác của output.
4. **Vì sao phải khống chế giới hạn số lượng phần tử trong Output?**
   Số lượng entity/evidence bị giới hạn để tránh agent liệt kê thông tin không liên quan, gây false positive và làm giảm điểm chấm tự động. Gating logic hỗ trợ giữ evidence đúng trọng tâm.
5. **Repair / Resolution được xem là thành công dựa trên artifact và metric nào?**
   Thành công được đánh giá qua JSON output đúng schema, trace log đầy đủ, không vi phạm hard gate, cùng các điểm thành phần: Primary Issue, Affected Entities, Root Cause, Evidence IDs, Financial Resolution và Resolution Actions. Kết quả hiện có đạt điểm trung bình khoảng 95.49%.

---

## 8. Cam kết của thành viên

Đánh dấu sau khi tự kiểm tra:

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Tôi không ghi “đã chạy thành công” cho phần chưa được kiểm chứng.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo này không phải bản sao nguyên văn của báo cáo nhóm hoặc báo cáo thành viên khác.

**Họ và tên:** Nguyễn Thiên Lộc  
**Ngày xác nhận:** 2026-08-05  
