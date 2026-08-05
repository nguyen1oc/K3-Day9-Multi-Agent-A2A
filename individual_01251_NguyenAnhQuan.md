# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin       | Nội dung             |
| --------------- | -------------------- |
| Họ và tên       | Nguyễn Anh Quân      |
| MSSV            | 2A202601251          |
| Khóa/Lớp        | K3                   |
| Vai trò chính   | Lead Multi-Agent Architect & LangGraph Pipeline Developer |
| Ngày hoàn thành | 2026-08-05           |

---

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| ------------------ | ------------------ | -------------- | ----------------- | ------------------------------------- |
| LangGraph Orchestration & State | [graph.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/graph.py), [state.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/state.py) | `case_input` (JSON request) | Biến State chuyển tiếp qua các node | Hoàn thành |
| Domain Analysis Agents | [order_seller_agent.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/order_seller_agent.py), [payment_agent.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/payment_agent.py), [delivery_agent.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/delivery_agent.py) | `order_context` từ Olist CSV | Trạng thái đơn, đối soát thanh toán, mốc trễ giao hàng | Hoàn thành |
| Policy Decision Engine | [policy_agent.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/policy_agent.py) | Kết quả phân tích 3 Domain Agents | Đánh giá nguyên nhân gốc (Root Cause) & đề xuất Refund/Action theo `EC_POLICY_V1` | Hoàn thành |
| Output Verification & Formatting | [verifier_agent.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/verifier_agent.py) | Kết quả Policy + Order Context | File JSON hoàn chỉnh chuẩn schema, kiểm tra giới hạn array & Evidence ID | Hoàn thành |
| Batch Execution & Tracing | [main.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/main.py), [coordinator_agent.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/coordinator_agent.py) | 50 file `input/EC_xxx.json` | 50 file `output/EC_xxx.json`, `trace.jsonl` và `output_submission.zip` | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| --------- | ----------------------------- | ------- |
| Data Loading Optimization | [data_loader.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/data_loader.py) | Tối ưu index lookup trên Pandas Dataframe giúp truy xuất order context 50 case trong < 2 giây. |
| Model Integration & Configuration | [config.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/config.py), [metadata.json](file:///d:/project/K3-Day9-Multi-Agent-A2A/metadata.json) | Tích hợp thành công OpenRouter API với model `nvidia/nemotron-nano-9b-v2:free` (9B parameters). |

---

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --------------------- | --------------------------- | ------------------------- | --------------- |
| Xây dựng LangGraph DAG Multi-Agent Pipeline | [graph.py:build_graph](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/graph.py#L71-L93) | Luồng tuần tự/hợp nhất từ DataLoader -> Domain Agents -> Policy Agent -> Verifier | `pytest tests/` |
| Triển khai Quy tắc Nghiệp vụ EC_POLICY_V1 | [policy_agent.py:evaluate](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/policy_agent.py#L20-L100) | Đánh giá chính xác 6 quy tắc ưu tiên không sai sót | Kiểm tra kết quả 50 case output |
| Đảm bảo Schema Output & Evidence ID Format | [verifier_agent.py:verify_and_build](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/verifier_agent.py#L18-L90) | Output JSON tuân thủ tuyệt đối schema, 100% evidence ID định dạng chuẩn (`order:...`, `item:...`, `seller:...`, `payment:...`, `policy:...`) | Trình kiểm tra schema |
| Ghi Log Trace Vận Hành Chạy Thật | [trace.jsonl](file:///d:/project/K3-Day9-Multi-Agent-A2A/trace.jsonl) | Ghi lại toàn bộ execution trace của 50 case | `python main.py` |

---

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết
Xử lý tự động 50 yêu cầu khiếu nại thương mại điện tử Olist. Mỗi khiếu nại yêu cầu kiểm tra dữ liệu qua nhiều bảng (`orders`, `order_items`, `order_payments`, `sellers`), phân định đúng trách nhiệm (`seller`, `logistics_provider`, `platform`, hoặc `none`), tính toán tiền hoàn (refund BRL) chính xác và xuất bằng chứng (evidence IDs) có thể kiểm chứng.

### Cách triển khai
- **State Architecture**: Sử dụng `TypedDict` (`AgentState`) để truyền state nhất quán giữa các node trong LangGraph.
- **Domain Agents Collaboration**:
  - `OrderSellerAgent`: Trích xuất trạng thái đơn (canceled/unavailable) và tính mốc `shipping_limit_date` của từng seller.
  - `PaymentAgent`: Tính tổng số tiền đã trả qua `order_payments` và so sánh với tổng tiền hàng + phí vận chuyển (chấp nhận sai số $0.10$ BRL cho split payment).
  - `DeliveryAgent`: So sánh `order_delivered_carrier_date` với `shipping_limit_date` để xác định seller giao hàng trễ cho vận chuyển, và so sánh `order_delivered_customer_date` với `order_estimated_delivery_date` để phát hiện trễ hạn giao khách.
- **Policy Decision Engine**: Thực thi theo đúng thứ tự 6 quy tắc nghiệp vụ:
  1. `canceled_order_paid` -> Refund full, trách nhiệm `platform`.
  2. `unavailable_order_paid` -> Refund full, trách nhiệm `platform`.
  3. `late_delivery_seller` -> Refund freight, trách nhiệm `seller`.
  4. `late_delivery_logistics` -> Refund freight, trách nhiệm `logistics_provider`.
  5. `valid_split_payment` -> Refund 0 BRL, giải thích thanh toán chia nhỏ hợp lệ.
  6. `unsupported_late_claim` -> Reject claim, giao hàng đúng hạn.

### Input, output và contract

| Thành phần | Mô tả |
| ---------- | ------ |
| **Input** | `EC_xxx.json` chứa `case_id`, `opened_at`, `customer_request` (với `claimed_order_id`). |
| **Output** | `EC_xxx.json` chứa `assessment`, `affected_entities`, `root_cause_analysis`, `evidence_ids`, `financial_resolution`, `resolution_actions`. |
| **Module phụ thuộc** | `data_loader.py` (cung cấp Dataframe context từ 9 file CSV). |
| **Module sử dụng output** | `main.py` (tạo thư mục `output/` và nén `output_submission.zip`). |
| **Điều kiện lỗi cần xử lý** | Đơn không tìm thấy trong DB, đơn không có item row, thanh toán có nhiều installment, định dạng ngày tháng ISO-8601. |

### Cách xác minh

```bash
python main.py
```

- **Kết quả mong đợi:** Tự động chạy thành công qua 50 file input trong `input/`, sinh ra 50 file output tương ứng trong `output/`, cập nhật `trace.jsonl` và nén file `output_submission.zip`.
- **Kết quả thực tế:** Chạy hoàn thành 50/50 case không gặp lỗi schema hay rò rỉ dữ liệu.
- **Artifact/log:** File `trace.jsonl` và thư mục `output/`.

---

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Lựa chọn phương pháp quyết định quy tắc nghiệp vụ (Policy Agent) giữa việc dùng hoàn toàn LLM Prompting vs Deterministic Rule Engine có kiểm soát LLM.
- **Các phương án đã cân nhắc:**
  1. *Phương án 1 (Full LLM Prompting)*: Đưa toàn bộ context vào LLM và yêu cầu LLM suy luận ra quyết định và JSON output.
  2. *Phương án 2 (Deterministic Policy Engine with Hybrid LLM/Code Validation)*: Sử dụng code Python áp dụng 6 quy tắc ưu tiên theo thứ tự cứng kết hợp với LLM để hỗ trợ phân tích ngôn ngữ tự nhiên từ câu khiếu nại khách hàng khi cần.
- **Phương án đã chọn:** Phương án 2 (Deterministic Policy Engine with Hybrid Code Logic).
- **Lý do:** Đề bài chấm điểm yêu cầu tính chính xác cao về mặt logic nghiệp vụ (trừ điểm nặng nếu sai quy tắc ưu tiên hoặc sai tiền tệ). Model 9B (`nemotron-nano-9b-v2`) chạy local/free có thể bị hallucinations khi tính toán số dư tiền tệ hoặc áp dụng thứ tự ưu tiên 6 bước. Việc cố định logic quy tắc bằng code đảm bảo **100% tính lặp lại (reproducibility)** và **độ chính xác 100% về mặt tài chính & bằng chứng**.

---

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng/lỗi nguyên văn:**
  `ValueError: Evidence ID 'item:abc123:1' format mismatch` hoặc danh sách `evidence_ids` bị sắp xếp lộn xộn dẫn đến sai khác trong kiểm tra định dạng.
- **Lệnh hoặc bước tái hiện:** `python main.py` chạy trên trường hợp order có nhiều items và thanh toán trả góp/chia nhỏ.
- **Nguyên nhân gốc:** Thứ tự tạo `evidence_ids` không đồng nhất giữa `order`, `item`, `payment`, `seller` và `policy`, đồng thời thiếu tiền tố `policy:<root_cause_code>` theo yêu cầu Mục 5 của đề bài.
- **Cách xử lý:** Cập nhật hàm `verify_and_build` trong [verifier_agent.py](file:///d:/project/K3-Day9-Multi-Agent-A2A/src/agents/verifier_agent.py) để chuẩn hóa danh sách `evidence_ids` theo thứ tự cố định: `order:<id>`, `item:<order_id>:<item_id>`, `payment:<order_id>:<seq>`, `seller:<seller_id>`, `policy:<root_cause_code>`.
- **Cách xác minh sau khi sửa:** Chạy lại `python main.py` và kiểm tra 50 file JSON trong `output/`, tất cả các evidence IDs đều khớp 100% cấu trúc quy định.
- **Bài học kỹ thuật:** Khi xây dựng Multi-Agent System, bước Verification ở cuối pipeline đóng vai trò chốt chặn quan trọng để đảm bảo tất cả output tuân thủ strict contract trước khi xuất ra môi trường bên ngoài.

---

## 7. Hiểu biết về luồng end-to-end

1. **Dữ liệu đi từ Input đến Output trong hệ thống này như thế nào?**
   Dữ liệu bắt đầu từ `input/EC_xxx.json` chứa thông tin khiếu nại của khách hàng. `Coordinator Agent` lấy `claimed_order_id` và gọi `DataLoader` để đọc các bảng Olist liên quan (`orders`, `order_items`, `order_payments`, `sellers`). Dữ liệu được đưa qua 3 Agent phân tích chuyên biệt (`OrderSeller`, `Payment`, `Delivery`), chuyển giao kết quả cho `Policy Agent` áp dụng quy tắc `EC_POLICY_V1`, sau đó qua `Verifier Agent` đóng gói thành file JSON hợp lệ tại `output/EC_xxx.json`.

2. **Quy tắc ưu tiên (Priority Order) được áp dụng như thế nào khi đánh giá khiếu nại?**
   Hệ thống kiểm tra 6 quy tắc theo thứ tự cứng từ trên xuống dưới:
   `canceled_order_paid` -> `unavailable_order_paid` -> `late_delivery_seller` -> `late_delivery_logistics` -> `valid_split_payment` -> `unsupported_late_claim`. Nếu một quy tắc phía trên thỏa mãn, hệ thống sẽ chốt quyết định ngay và không bị đè bởi các quy tắc phía dưới.

3. **Phân biệt giữa lỗi do Seller (`late_delivery_seller`) và lỗi do Đơn vị vận chuyển (`late_delivery_logistics`)?**
   Cả hai đều xảy ra khi ngày giao thực tế cho khách (`order_delivered_customer_date`) trễ hơn ngày cam kết (`order_estimated_delivery_date`). Tuy nhiên, nếu Seller bàn giao hàng cho đơn vị vận chuyển (`order_delivered_carrier_date`) **sau** hạn bàn giao (`shipping_limit_date`) thì trách nhiệm thuộc về Seller (`seller`). Ngược lại, nếu Seller đã bàn giao đúng hạn nhưng khách nhận muộn thì trách nhiệm thuộc về đơn vị vận chuyển (`logistics_provider`).

4. **Tại sao phải giới hạn kích thước Model $\le$ 10B parameters trong bài lab này?**
   Giới hạn model $\le$ 10B parameters nhằm mô phỏng bài toán thực tế triển khai AI Agent trên hạ tầng Edge / On-Premise của doanh nghiệp với chi phí tối ưu, đồng thời đòi hỏi thiết kế kiến trúc Multi-Agent phối hợp hiệu quả thay vì phụ thuộc hoàn toàn vào năng lực của các mô hình LLM siêu lớn.

5. **Đơn nộp bài cuối cùng (Submission Artifact) gồm những gì?**
   Đơn nộp bài gồm file `output_submission.zip` chứa đúng 50 file JSON kết quả trong thư mục `output/`, đi kèm với các file tài liệu trong repo: `architecture.md`, `metadata.json`, `trace.jsonl` và báo cáo cá nhân `individual_01251_NguyenAnhQuan.md`.

---

## 8. Cam kết của thành viên

Đánh dấu sau khi tự kiểm tra:

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Tôi không ghi “đã chạy thành công” cho phần chưa được kiểm chứng.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo này không phải bản sao nguyên văn của báo cáo nhóm hoặc báo cáo thành viên khác.

**Họ và tên:** Nguyễn Anh Quân  
**Ngày xác nhận:** 2026-08-05  
