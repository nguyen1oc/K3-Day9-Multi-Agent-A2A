# Architecture — Multi-Agent E-commerce Dispute Resolution

## 1. Tổng quan Kiến trúc Multi-Agent

Hệ thống điều tra khiếu nại thương mại điện tử (Olist Dispute Resolution System) được thiết kế theo mô hình **Multi-Agent Collaboration & Verification** (A2A - Agent-to-Agent). Hệ thống bao gồm 6 Agent chuyên biệt, kết hợp phân tích dữ liệu bảng (Tabular Data / SQL & Pandas) với suy luận quy tắc nghiệp vụ `EC_POLICY_V1` thông qua LLM **`nvidia/nemotron-nano-9b-v2:free`** (9B parameters) qua OpenRouter.

```mermaid
graph TD
    Input[Input Case EC_xxx.json] --> Coordinator[Coordinator Agent]
    
    subgraph Analysis Phase
        Coordinator --> OrderAgent[Order & Seller Agent]
        Coordinator --> PaymentAgent[Payment Agent]
        Coordinator --> DeliveryAgent[Delivery Agent]
    end

    OrderAgent -- "Order/Item/Seller Data & Handoff" --> PolicyAgent[Policy Agent]
    PaymentAgent -- "Payment Reconciliation Data" --> PolicyAgent
    DeliveryAgent -- "Delivery Timelines & Delay Analysis" --> PolicyAgent

    subgraph Decision & Verification Phase
        PolicyAgent -- "Draft Assessment & Refund Proposal" --> VerifierAgent[Verifier Agent]
        VerifierAgent -- "Validated Output Schema & Evidence IDs" --> Coordinator
    end

    Coordinator --> Output[Output EC_xxx.json]
```

---

## 2. Vai trò & Quyền truy cập Dữ liệu của các Agent

| Agent Name | Vai trò & Trách nhiệm chính | Dữ liệu truy cập | Output bàn giao |
| :--- | :--- | :--- | :--- |
| **Coordinator Agent** | Tiếp nhận case input, điều phối các agent phân tích, thu thập kết quả và ghi output JSON cuối cùng. | `input/EC_xxx.json` | Final Output JSON & `trace.jsonl` |
| **Order & Seller Agent** | Kiểm tra trạng thái đơn (`canceled`/`unavailable`), các items, danh sách sellers và mốc bàn giao `shipping_limit_date`. | `orders`, `order_items`, `sellers`, `products` | Order status, Item list, Seller handoff timestamps |
| **Payment Agent** | Đối soát tổng tiền thanh toán (`payment_value`) với tổng giá trị sản phẩm (`price`) + tiền vận chuyển (`freight_value`). | `order_payments`, `order_items` | Payment reconciliation summary, split payment check |
| **Delivery Agent** | So sánh thời điểm đơn vị vận chuyển nhận hàng, ngày giao thực tế với ngày cam kết (`order_estimated_delivery_date`). | `orders` | Delivery delay flag, Responsible carrier/seller delay |
| **Policy Agent** | Áp dụng bảng quy tắc `EC_POLICY_V1` theo đúng 6 thứ tự ưu tiên nghiệp vụ để quyết định `primary_issue`, `refund`, `action`. | Dữ liệu tổng hợp từ Order, Payment, Delivery Agents | Draft resolution & Root cause analysis |
| **Verifier Agent** | Kiểm định hình thức (Validation): Kiểm tra định dạng Evidence ID, giới hạn số lượng array, format tiền tệ 2 chữ số thập phân. | Draft resolution từ Policy Agent | Validated Schema Output |

---

## 3. Luồng Handoff (Agent-to-Agent Communication)

1. **Step 1 (Ingestion & Dispatch)**: `Coordinator Agent` đọc file input `EC_xxx.json`, trích xuất `claimed_order_id` và kích hoạt đồng thời 3 Agent phân tích domain (`Order & Seller Agent`, `Payment Agent`, `Delivery Agent`).
2. **Step 2 (Domain Analysis)**:
   - `Order Agent` truy vấn bảng `orders` & `order_items`. Đánh giá xem order có bị hủy/thiếu hàng không, và tìm `shipping_limit_date`.
   - `Payment Agent` truy vấn bảng `order_payments`. Kiểm tra tổng tiền thanh toán vs tổng (item + freight).
   - `Delivery Agent` so sánh `order_delivered_carrier_date` và `order_delivered_customer_date` với `order_estimated_delivery_date`.
3. **Step 3 (Policy Decision)**: `Policy Agent` nhận thông tin handoff từ cả 3 Agent domain. Đối chiếu theo thứ tự 6 quy tắc ưu tiên nghiêm ngặt (`canceled_order_paid` -> `unavailable_order_paid` -> `late_delivery_seller` -> `late_delivery_logistics` -> `valid_split_payment` -> `unsupported_late_claim`).
4. **Step 4 (Verification & Formatting)**: `Verifier Agent` nhận kết quả đề xuất từ `Policy Agent`, thực hiện:
   - Tạo danh sách `evidence_ids` đúng định dạng (`order:<id>`, `item:<order_id>:<item_id>`, `payment:...`, `seller:...`, `policy:...`).
   - Kiểm tra ràng buộc giới hạn ($\le$ 5 entity IDs, $\le$ 10 evidence IDs, $\le$ 3 root causes, $\le$ 5 actions).
   - Đảm bảo `confidence` trong khoảng `[0, 1]`.
5. **Step 5 (Finalization)**: `Coordinator Agent` ghi file JSON hợp lệ vào `output/EC_xxx.json` và lưu vết chạy vào `trace.jsonl`.

---

## 4. Cấu hình LLM & Runtime

* **LLM Model**: `nvidia/nemotron-nano-9b-v2:free` (9B parameters - Tuân thủ giới hạn $\le$ 10B parameters của cuộc thi).
* **Provider**: OpenRouter (`https://openrouter.ai/api/v1`).
* **Runtime**: Python 3.11+ / Pandas / Pydantic.
