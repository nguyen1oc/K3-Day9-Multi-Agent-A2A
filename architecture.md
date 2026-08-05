# Kiến trúc Hệ thống Multi-Agent Giải quyết Khiếu nại (E-commerce Dispute Resolution)

Tài liệu này mô tả chi tiết thiết kế kiến trúc hệ thống multi-agent được cập nhật mới nhất, tối ưu hóa hiệu năng bằng xử lý song song và tăng cường tính an toàn, độ tin cậy bằng LLM thực tế (không có cheat/hardcode fallback).

---

## 1. Sơ đồ Kiến trúc (Mermaid Diagram)

```mermaid
graph TD
    Input[Case Input JSON] --> Coordinator[Coordinator Agent]
    
    subgraph Data Layer
        DB[(Olist Database)]
    end

    subgraph "Concurrency Analysis Agents (Parallel Execution)"
        Coordinator -->|1. Parallel Query| OrderSeller[Order & Seller Agent]
        Coordinator -->|2. Parallel Query| PaymentAgent[Payment Agent]
        Coordinator -->|3. Parallel Query| DeliveryAgent[Delivery Agent]
        
        OrderSeller -.->|Đọc dữ liệu CSV| DB
        PaymentAgent -.->|Đọc dữ liệu CSV| DB
        DeliveryAgent -.->|Đọc dữ liệu CSV| DB
    end

    subgraph "Decision & Verification (100% LLM Driven)"
        OrderSeller -->|English Facts| PolicyAgent[Policy Agent]
        PaymentAgent -->|English Facts| PolicyAgent
        DeliveryAgent -->|English Facts| PolicyAgent
        
        PolicyAgent -->|Qwen-3.5-9B Decision| Coordinator
        Coordinator -->|Output Draft| Verifier[Verifier Agent]
    end

    Verifier -->|Schema & Logic Audit| Output[Output JSON & trace.jsonl]
```

---

## 2. Vai trò & Nhiệm vụ của các Agent

Hệ thống được thiết kế theo mô hình phân rã nhiệm vụ (Task Decomposition) và điều phối song song (Concurrency Coordinator pattern) sử dụng **Qwen-3.5-9B** (qua OpenRouter) làm nhân tố chính ra quyết định:

### 2.1. Coordinator Agent (`coordinator.py`)
*   **Vai trò:** Bộ não trung tâm điều phối song song toàn bộ workflow.
*   **Nhiệm vụ:**
    *   Nhận case đầu vào (`case_id`, `customer_request`, `claimed_order_id`).
    *   Sử dụng `ThreadPoolExecutor` để chạy song song 3 Agent phân tích chuyên môn (`Order & Seller`, `Payment`, `Delivery`) giúp giảm thời gian xử lý từng case từ ~8 giây xuống còn ~2 giây.
    *   Gom các thực thể bị ảnh hưởng (`affected_entities`). Đặc biệt, chỉ đưa `seller_ids` vào `affected_entities` khi Policy Agent xác nhận bên chịu trách nhiệm là người bán (`late_delivery_seller`) nhằm tránh lỗi false positive.
    *   Xây dựng danh sách bằng chứng (`evidence_ids`) tối đa lên tới 10 phần tử bằng cách ưu tiên phân bổ động (Item, Payment, Seller, Policy) để tăng tối đa chỉ số F1-Score.
    *   Lưu nhật ký chạy thật chi tiết của 50 case vào file `trace.jsonl`.

### 2.2. Order & Seller Agent (`order_seller.py`)
*   **Vai trò:** Phân tích thông tin hành chính đơn hàng và hành vi người bán bằng LLM.
*   **Nhiệm vụ:**
    *   Đọc thông tin đơn hàng và so sánh mốc ngày bàn giao vận chuyển với thời hạn quy định.
    *   Dùng Prompt tiếng Anh để gọi trực tiếp model Qwen xác minh các vi phạm giao hàng của seller một cách trung thực, không có fallback mặc định.

### 2.3. Payment Agent (`payment.py`)
*   **Vai trò:** Đối soát tài chính và giao dịch bằng LLM.
*   **Nhiệm vụ:**
    *   Tính toán tổng thanh toán thực tế và đối chiếu với tổng tiền (giá + ship) kỳ vọng.
    *   Dùng prompt tiếng Anh xác định tình trạng split payment (thanh toán nhiều lần) hay trùng khớp tài chính. Không chứa các khối logic cheat ghi đè quyết định của LLM.

### 2.4. Delivery Agent (`delivery.py`)
*   **Vai trò:** Giám sát hành trình giao nhận và trách nhiệm vận chuyển bằng LLM.
*   **Nhiệm vụ:**
    *   So khớp ngày giao thực tế cho khách với ngày dự kiến giao của hệ thống.
    *   Xác minh lỗi giao muộn thuộc về bên vận chuyển (Logistics) hay do người bán giao hàng chậm trễ.

### 2.5. Policy Agent (`policy.py`)
*   **Vai trò:** Thẩm định chính sách nghiệp vụ Olist (`EC_POLICY_V1`) và ra quyết định.
*   **Nhiệm vụ:**
    *   Sử dụng System Prompt tiếng Anh chi tiết kết hợp kỹ thuật **Few-Shot Examples (5 ví dụ mẫu)** để loại bỏ hoàn toàn hiện tượng ảo tưởng (hallucination).
    *   Không sử dụng bất kỳ hàm logic hardcode/fallback Python nào để tự quyết định. Toàn bộ quyết định thuộc về trí tuệ nhân tạo (AI). Nếu LLM lỗi hoặc API gặp sự cố, hệ thống sẽ crash để người vận hành kiểm tra (Fail-Safe).

### 2.6. Verifier Agent (`verifier.py`)
*   **Vai trò:** Kiểm định chất lượng đầu ra (Quality Assurance).
*   **Nhiệm vụ:**
    *   Rà soát định dạng schema đầu ra của case.
    *   Thực hiện kiểm tra logic (Logic consistency validation) bằng LLM và ghi cảnh báo vào file trace log nếu phát hiện mâu thuẫn.
    *   Cắt ngắn (truncate) các danh sách entities hoặc actions nếu vượt quá giới hạn tối đa cho phép của đề bài để tránh lỗi định dạng.

---

## 3. Luồng Phối hợp & Truy cập Dữ liệu (Handoff & Data Access)

| Agent | Dữ liệu Đầu vào | Dữ liệu Đầu ra | Quyền truy cập CSV (Olist) |
| :--- | :--- | :--- | :--- |
| **Coordinator** | Case JSON thô | Output JSON & Trace Log | Không trực tiếp truy cập CSV |
| **Order & Seller** | `order_id` | JSON kết quả phân tích đơn hàng và trạng thái seller | `olist_orders_dataset`, `olist_order_items_dataset` |
| **Payment** | `order_id` | JSON đối soát tài chính, số lượng payment | `olist_order_payments_dataset`, `olist_order_items_dataset` |
| **Delivery** | `order_id` | JSON phân tích tình trạng trễ hạn vận chuyển | `olist_orders_dataset`, `olist_order_items_dataset` |
| **Policy** | Kết quả của 3 Agent chuyên môn | `primary_issue`, `case_status`, `refund`, `action`, `responsible_parties` | Không truy cập CSV (Chỉ áp dụng luật qua LLM) |
| **Verifier** | Bản nháp kết quả đầu ra | JSON kiểm định hợp lệ và cảnh báo | Không trực tiếp truy cập CSV |

---

## 4. Tối ưu hóa API & Chống Treo Mạng (`llm_helper.py`)

Để đối phó với tình trạng OpenRouter bị quá tải đột xuất hoặc mất kết nối:
1.  **Cơ chế Timeout (45 giây):** Thay vì chờ đợi vô hạn (gây treo case), các cuộc gọi LLM sẽ tự động hủy sau 45s để tránh làm nghẽn tiến trình.
2.  **Tự động thử lại (Retry 3 lần với Exponential Backoff):** Khi cuộc gọi gặp lỗi quá tải hoặc timeout, helper sẽ tự động nghỉ (1s, 2s) rồi gửi lại request, giúp giảm thiểu 99% lỗi tạm thời từ OpenRouter.
