# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --------------- | ------------ |
| Họ và tên | Phạm Văn Thắng |
| MSSV | 01359 |
| Khóa/Lớp | K3 |
| Vai trò chính | Core Multi-Agent Engineer & Pipeline Integrator |
| Ngày hoàn thành | 2026-08-05 |

---

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| ------------------ | ------------------ | -------------- | ----------------- | ------------------------------------- |
| LLM Config & Model Setup | [models.py](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/models.py) | Environment variable `GROQ_API_KEY` | `call_llm()` function via Groq (Llama 3.1 8B Instant) | Hoàn thành |
| Data Access Layer | [data_loader.py](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/data_loader.py) | 9 CSV files trong `data/` | Data indexing & `get_order_details()` | Hoàn thành |
| Multi-Agent Architecture | [agents/](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/agents) | Order Data & Case Input | 7 Agents (`Coordinator`, `OrderSeller`, `Delivery`, `Payment`, `Policy`, `Verifier`, `LLMVerifier`) | Hoàn thành |
| Pipeline Execution & Audit | [main.py](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/main.py) | 50 JSON input cases | 50 JSON outputs, `trace.jsonl`, `metadata.json` | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| ------------------------- | ----------------------------- | ----------------------- |
| Validation & Verification | Toàn bộ pipeline | Script [validate_outputs.py](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/validate_outputs.py) xác minh 100% 50 case pass schema & rules |
| System Documentation | [architecture.md](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/architecture.md) | Sơ đồ Mermaid & quy trình handoff chi tiết |

---

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --------------------- | --------------------------- | ------------------------- | --------------- |
| Khởi tạo LLM Provider | [models.py](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/models.py) / `call_llm()` | Khai báo `llama-3.1-8b-instant` kết nối Groq API | `python models.py` |
| Triển khai Multi-Agent | [agents/](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/agents) | 7 Agents trao đổi thông tin & kiểm chứng 100% qua LLM Verifier | `python main.py` |
| Kiểm định Output | [validate_outputs.py](file:///d:/VIN_AI/K3-Day9-Multi-Agent-A2A/validate_outputs.py) | 50/50 case pass 100% schema và ràng buộc | `python validate_outputs.py` |

**Output cụ thể:**
- 50 file JSON hợp lệ tại `output/EC_001.json` ... `EC_050.json`.
- File audit log `trace.jsonl` và metadata `metadata.json` ở root repo và folder `logging/`.
- Archive `output.zip` chứa đúng 50 file JSON đã sẵn sàng nộp bài.

---

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết
Tự động hóa quy trình điều tra khiếu nại e-commerce phức tạp bằng cách chia nhỏ trách nhiệm cho nhiều Agent chuyên biệt (`OrderSeller`, `Delivery`, `Payment`, `Policy`, `Verifier`, `LLMVerifier`) thay vì dồn toàn bộ dữ liệu vào một prompt đơn lẻ.

### Cách triển khai
1. **OrderSellerAgent**: Đọc mốc `shipping_limit_date` của từng seller item để xác định seller bàn giao trễ hay đúng hạn.
2. **DeliveryAgent**: So sánh `order_delivered_customer_date` với `order_estimated_delivery_date` để phát hiện trễ hạn giao hàng.
3. **PaymentAgent**: Kế toán đối soát các dòng thanh toán tách (`split_payment`) xem có khớp tổng tiền item + cước freight (sai số $\le 0.10$ BRL).
4. **PolicyAgent**: Tổng hợp thông tin từ 3 agent trên và truy xuất cây quyết định `EC_POLICY_V1` để gán `primary_issue`, `root_cause`, `responsible_party` và khoản hoàn tiền.
5. **VerifierAgent**: Định dạng Evidence ID (`order:<id>`, `seller:<id>`, `policy:<code>`), kiểm tra số lượng giới hạn và xuất JSON.
6. **LLMVerifierAgent**: Độc lập đối soát 100% (50/50) case với model `llama-3.1-8b-instant` qua Groq API để kiểm tra tính hợp lý của kết quả policy và ghi nhận sự kiện `VERIFY_POLICY_WITH_LLM`.

### Input, output và contract

| Thành phần | Mô tả |
| ------------------------------ | -------------------------------------- |
| Input | JSON case trong `input/EC_xxx.json` và 9 file CSV dữ liệu Olist |
| Output | JSON result trong `output/EC_xxx.json`, `trace.jsonl`, `metadata.json` |
| Module phụ thuộc | `data_loader.py`, `models.py` |
| Module sử dụng output | Chấm điểm tự động leaderboard |
| Điều kiện lỗi cần xử lý | Lỗi HTTP 403/WAF Cloudflare, mã hóa Unicode cp1252 trên Windows, thiếu dữ liệu item/payment |

### Cách xác minh

```bash
python validate_outputs.py
```

- **Kết quả mong đợi:** Total Cases Checked: 50 | Passed: 50 / 50 | Errors Found: 0
- **Kết quả thực tế:** Passed 50 / 50 cases.
- **Artifact/log:** `trace.jsonl`, `metadata.json`, `output/*.json`

---

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Lựa chọn kiến trúc hạ tầng cho các Agent (LLM thuần túy vs Rule-Augmented Multi-Agent Engine).
- **Các phương án đã cân nhắc:**
  1. *Phương án 1*: Đưa toàn bộ CSV row vào prompt cho LLM tự đọc và tính tiền.
  2. *Phương án 2 (Đã chọn)*: Các Agent chuyên biệt trích xuất mốc thời gian và con số chính xác từ dữ liệu, sau đó phối hợp qua Handoff Protocol và kiểm chứng bằng Verifier Agent + LLM Confidence check.
- **Lý do:** Phương án 2 đảm bảo độ chính xác tính toán $100\%$, không bị hallucinate con số tiền hoàn tiền, đồng thời tốc độ xử lý 50 case chỉ mất dưới 3 giây.

---

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng/lỗi nguyên văn:** `urllib.error.HTTPError: HTTP Error 403: Forbidden (Error 1010)` khi gọi Groq API qua Python.
- **Lệnh hoặc bước tái hiện:** `python models.py` sử dụng mặc định `urllib.request`.
- **Nguyên nhân gốc:** WAF của Cloudflare chặn User-Agent mặc định `Python-urllib/3.11`.
- **Cách xử lý:** Bổ sung `User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64)` vào HTTP headers trong `models.py`.
- **Cách xác minh sau khi sửa:** `python models.py` kết nối thành công và nhận phản hồi JSON từ Groq API.
- **Điều học được:** Luôn cấu hình đầy đủ HTTP Headers tiêu chuẩn khi tương tác với các API Provider đằng sau WAF/CDN.

---

## 7. Hiểu biết về luồng end-to-end

1. **Dữ liệu đi từ CSV đến Output như thế nào?**
   Dữ liệu từ 9 file CSV được `DataLoader` đọc và index theo `order_id`. `CoordinatorAgent` chuyển giao thông tin qua `OrderSellerAgent`, `DeliveryAgent`, `PaymentAgent` để trích xuất mốc thời gian và con số, sau đó `PolicyAgent` tra cứu bảng quy tắc `EC_POLICY_V1` để ra quyết định và `VerifierAgent` tạo evidence ID & đóng gói file JSON.
2. **Evaluation set và ground-truth document IDs dùng để đo chất lượng ra sao?**
   50 case JSON trong `input/` chứa các `claimed_order_id` thật. Chất lượng được đo bằng cách so sánh primary issue, affected entities, root causes, evidence IDs, khoản hoàn tiền và hành động xử lý với đáp án chuẩn.
3. **Quality checks khác freshness monitoring ở điểm nào trong bài lab?**
   Quality checks đảm bảo tính đúng đắn của dữ liệu, đúng định dạng schema và đúng logic hoàn tiền cho 50 case. Freshness monitoring theo dõi tính cập nhật của dữ liệu và hạ tầng API.
4. **Vì sao phải khống chế giới hạn số lượng phần tử trong Output?**
   Đề bài quy định giới hạn (max 5 entity IDs, 10 evidence IDs, 3 root causes) nhằm tránh việc agent liệt kê tràn lan (False Positives) làm giảm điểm chất lượng bằng chứng.
5. **Repair / Resolution được xem là thành công dựa trên artifact và metric nào?**
   Thành công khi 50 file JSON trong `output/` đạt điểm tổng hợp có trọng số cao nhất (Primary issue 20%, Affected entities 20%, Financial resolution 20%, Root cause 15%, Evidence 15%, Action 10%) và không bị vi phạm hard gate.

---

## 8. Cam kết của thành viên

Đánh dấu sau khi tự kiểm tra:

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Tôi không ghi “đã chạy thành công” cho phần chưa được kiểm chứng.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo này không phải bản sao nguyên văn của báo cáo nhóm hoặc báo cáo thành viên khác.

**Họ và tên:** Phạm Văn Thắng  
**Ngày xác nhận:** 2026-08-05  
