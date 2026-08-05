# Kiến Trúc Hệ Thống Multi-Agent (A2A) — E-Commerce Dispute Resolution

Hệ thống xử lý khiếu nại thương mại điện tử tự động dựa trên mô hình **Multi-Agent (Agent-to-Agent)**, trong đó các Agent chuyên biệt tương tác, bàn giao bằng chứng (handoff) và kiểm chứng kết quả theo chuỗi logic nghiêm ngặt.

---

## 1. Sơ Đồ Kiến Trúc & Luồng Handoff (Workflow Diagram)

```mermaid
flowchart TD
    A[Input Case EC_xxx.json] --> B[Coordinator Agent]
    B -->|1. Load Order Data| C[(DataLoader CSV)]
    C -->|Return Order, Items, Payments| B
    
    B -->|2. Handoff Data| D[Order & Seller Agent]
    D -->|Order Status, Handoff Limit Check| B
    
    B -->|3. Handoff Data| E[Delivery Agent]
    E -->|Customer vs Estimated Delivery Check| B
    
    B -->|4. Handoff Data| F[Payment Agent]
    F -->|Reconcile Payments vs Items+Freight| B
    
    B -->|5. Handoff All Findings| G[Policy Agent]
    G -->|Apply EC_POLICY_V1 Matrix| B
    
    B -->|6. Handoff Draft Resolution| H[Verifier Agent]
    H -->|Format Evidence IDs & Check Limits| B
    
    B -->|7. Write JSON Output| I[output/EC_xxx.json]
    B -->|8. Record Event Trace| J[trace.jsonl]
```

---

## 2. Vai Trò, Quyền Hạn & Phạm Vi Xử Lý Của Các Agent

| Agent | Vai trò & Quyền truy cập | Đầu vào (Input) | Đầu ra (Output) |
| :--- | :--- | :--- | :--- |
| **Coordinator Agent** | **Điều phối hệ thống**: Tiếp nhận case input, gọi các agent phụ thuộc, lưu vết `trace.jsonl` và xuất kết quả `output/`. | `case_id`, `claimed_order_id` từ input JSON | Trạng thái hoàn thành case và file JSON output |
| **Order & Seller Agent** | **Điều tra Đơn hàng & Gian hàng**: Kiểm tra trạng thái đơn (`order_status`), danh sách items, sellers và hạn bàn giao hàng (`shipping_limit_date`). | Dữ liệu `orders`, `order_items`, `sellers` | `seller_handoff_late` (boolean), danh sách sellers vi phạm |
| **Delivery Agent** | **Điều tra Vận chuyển**: So sánh ngày giao thực tế (`order_delivered_customer_date`) với ngày ước tính (`order_estimated_delivery_date`). | Mốc thời gian vận chuyển từ `orders` | `delivered_late` (boolean) |
| **Payment Agent** | **Đối soát Dòng tiền**: Kiểm tra số dòng thanh toán, đối soát tổng tiền payment với tổng (giá item + cước freight). | Dữ liệu `order_payments` và tổng item + freight | `payment_count`, `reconciled` (boolean), chênh lệch BRL |
| **Policy Agent** | **Áp dụng Quy tắc Nghiệp vụ**: Nhận kết quả từ 3 agent trên, tra cứu bảng `EC_POLICY_V1` để ra quyết định chính xác. | Phân tích của Order, Delivery và Payment Agents | `primary_issue`, `cause_code`, `responsible_party`, `recommended_refund`, `action` |
| **Verifier Agent** | **Kiểm định & Đóng gói Output**: Tạo cấu trúc Evidence ID chuẩn, khống chế số phần tử tối đa (max 5 entity IDs, 10 evidence IDs, 3 causes, 5 actions) và xác thực JSON schema. | Draft resolution từ Policy Agent & dữ liệu gốc | Object JSON chuẩn Schema xuất ra `output/` |

---

## 3. Luồng Trao Đổi Bằng Chứng (Handoff Protocol)

1. **Phase 1: Extraction & Ingestion**
   `Coordinator` nhận `claimed_order_id` và truy vấn `DataLoader` để trích xuất toàn bộ dữ liệu có liên quan từ CSV.
2. **Phase 2: Domain Analysis Handoff**
   - `OrderSellerAgent` phân tích: `order_status` và mốc `shipping_limit_date`.
   - `DeliveryAgent` phân tích: tính hợp lệ về thời gian giao nhận.
   - `PaymentAgent` phân tích: đối soát kế toán dòng tiền.
3. **Phase 3: Synthesis & Policy Handoff**
   `PolicyAgent` tổng hợp thông tin từ 3 Agent trên để đưa ra 1 trong 6 mã vấn đề chính (`canceled_order_paid`, `unavailable_order_paid`, `late_delivery_seller`, `late_delivery_logistics`, `valid_split_payment`, `unsupported_late_claim`).
4. **Phase 4: Schema & Constraint Verification Handoff**
   `VerifierAgent` kiểm tra lại toàn bộ entity IDs, tạo evidence IDs dạng `order:<id>`, `item:<id>:<seq>`, `payment:<id>:<seq>`, `seller:<id>`, `policy:<code>` và đóng gói file JSON.
5. **Phase 5: Trace Audit Logging**
   Toàn bộ 6 bước handoff cho từng case được ghi lại vào `trace.jsonl` với mốc thời gian và payload tương ứng.
---

## 4. Mandatory Model Verification (50/50)

Every input case is sent to LLMVerifierAgent after the deterministic domain and policy analysis. The declared llama-3.1-8b-instant model receives the case facts and proposed policy result, then returns is_consistent, confidence, and reason.

- The model is called for all 50 cases, not only a sample.
- Each response is recorded as VERIFY_POLICY_WITH_LLM in trace.jsonl.
- Invalid responses and API failures are retried up to three times; persistent failure stops the pipeline, so a case cannot be reported as model-verified without a valid model response.
- The deterministic policy engine remains authoritative, while the LLM verdict is retained as an independent audit signal.
