# Kiến trúc Hệ thống Multi-Agent Giải quyết Khiếu nại (E-commerce Dispute Resolution)

Tài liệu này mô tả chi tiết sơ đồ thiết kế, vai trò, quyền truy cập dữ liệu và luồng phối hợp (handoff) giữa các Agent trong hệ thống.

---

## 1. Sơ đồ Kiến trúc (Mermaid Diagram)

```mermaid
graph TD
    Input[Case Input JSON] --> Coordinator[Coordinator Agent]
    
    subgraph Data Layer
        DB[(Olist Database)]
    end

    subgraph Analysis Agents
        Coordinator -->|1. Yêu cầu phân tích đơn hàng & seller| OrderSeller[Order & Seller Agent]
        Coordinator -->|2. Yêu cầu đối soát thanh toán| PaymentAgent[Payment Agent]
        Coordinator -->|3. Yêu cầu kiểm tra thời gian giao hàng| DeliveryAgent[Delivery Agent]
        
        OrderSeller -.->|Đọc dữ liệu| DB
        PaymentAgent -.->|Đọc dữ liệu| DB
        DeliveryAgent -.->|Đọc dữ liệu| DB
    end

    subgraph Decision & Verification
        OrderSeller -->|Kết quả phân tích| PolicyAgent[Policy Agent]
        PaymentAgent -->|Kết quả phân tích| PolicyAgent
        DeliveryAgent -->|Kết quả phân tích| PolicyAgent
        
        PolicyAgent -->|Kết luận, Refund & Action| Coordinator
        Coordinator -->|Kiểm tra kết quả đầu ra| Verifier[Verifier Agent]
    end

    Verifier -->|Hợp lệ| Output[Output JSON & trace.jsonl]
    Verifier -->|Lỗi| Error[Báo lỗi & Sửa đổi]
```

---

## 2. Vai trò & Nhiệm vụ của các Agent

Hệ thống được thiết kế theo mô hình phân rã nhiệm vụ (Task Decomposition) và điều phối trung tâm (Coordinator pattern):

### 2.1. Coordinator Agent (`coordinator.py`)
*   **Vai trò:** Bộ não trung tâm điều phối toàn bộ workflow của case khiếu nại.
*   **Nhiệm vụ:**
    *   Nhận case đầu vào (`case_id`, `customer_request`, `claimed_order_id`).
    *   Kích hoạt và phân chia công việc cho các Agent phân tích chuyên môn (`Order & Seller`, `Payment`, `Delivery`).
    *   Thu thập kết quả từ các Agent phân tích và chuyển sang cho `Policy Agent`.
    *   Tổng hợp dữ liệu thô thành schema kết quả hoàn chỉnh.
    *   Chuyển kết quả qua `Verifier Agent` trước khi xuất file.
    *   Ghi vết toàn bộ nhật ký giao tiếp giữa các Agent vào file `trace.jsonl`.

### 2.2. Order & Seller Agent (`order_seller.py`)
*   **Vai trò:** Phân tích thông tin hành chính đơn hàng và hành vi của người bán.
*   **Nhiệm vụ:**
    *   Truy vấn thông tin cơ bản của đơn hàng từ `olist_orders_dataset.csv`.
    *   Xác định xem trạng thái đơn hàng có thuộc diện hủy (`canceled`) hoặc không khả dụng (`unavailable`) hay không.
    *   So khớp ngày bàn giao thực tế cho bên vận chuyển (`order_delivered_carrier_date`) với hạn giao hàng của từng sản phẩm (`shipping_limit_date` trong `olist_order_items_dataset.csv`).
    *   Xác định danh sách các `seller_id` bàn giao hàng muộn cho đơn vị vận chuyển.

### 2.3. Payment Agent (`payment.py`)
*   **Vai trò:** Đối soát tài chính và giao dịch.
*   **Nhiệm vụ:**
    *   Truy vấn các giao dịch thanh toán từ `olist_order_payments_dataset.csv`.
    *   Tính toán tổng số tiền thực tế khách hàng đã thanh toán (`payment_total_brl`).
    *   Tính toán tổng giá trị đơn hàng kỳ vọng (`item_total_brl` + `freight_total_brl`).
    *   So khớp chênh lệch giữa thực tế thanh toán và kỳ vọng (với sai số cho phép $\le 0.10$ BRL).
    *   Xác định xem đơn hàng có sử dụng phương thức thanh toán chia nhỏ (Split Payment - nhiều dòng thanh toán) hay không.

### 2.4. Delivery Agent (`delivery.py`)
*   **Vai trò:** Giám sát hành trình giao nhận và trách nhiệm vận chuyển.
*   **Nhiệm vụ:**
    *   So sánh ngày giao thực tế cho khách hàng (`order_delivered_customer_date`) với ngày dự kiến giao (`order_estimated_delivery_date`).
    *   Xác định đơn hàng có bị giao trễ (`is_late_delivery`) hay không và trễ bao nhiêu ngày.
    *   Xác định lỗi giao trễ do đơn vị vận chuyển (Carrier) bằng cách kiểm tra xem vận chuyển đã nhận hàng đúng hạn từ người bán hay chưa.

### 2.5. Policy Agent (`policy.py`)
*   **Vai trò:** Thẩm định chính sách và đề xuất giải quyết khiếu nại.
*   **Nhiệm vụ:**
    *   Nhận thông tin tổng hợp từ 3 Agent chuyên môn.
    *   Áp dụng chính sách hỗ trợ khách hàng `EC_POLICY_V1` theo đúng thứ tự ưu tiên được mô tả trong luật nghiệp vụ.
    *   Đưa ra kết luận cuối cùng về: Vấn đề chính (`primary_issue`), bên chịu trách nhiệm (`responsible_parties`), mã nguyên nhân gốc (`root_cause_code`), số tiền đề xuất hoàn (`recommended_refund_brl`), và hành động xử lý (`resolution_actions`).

### 2.6. Verifier Agent (`verifier.py`)
*   **Vai trò:** Kiểm định chất lượng đầu ra (Quality Assurance).
*   **Nhiệm vụ:**
    *   Nhận kết quả đầu ra tổng hợp cuối cùng.
    *   Kiểm tra định dạng và cấu trúc schema JSON xem có khớp với yêu cầu đề bài không.
    *   Đảm bảo các ID bằng chứng (`evidence_ids`) được định dạng đúng cú pháp (e.g., `order:<id>`, `item:<order_id>:<item_id>`, `policy:<cause_code>`).
    *   Rà soát giới hạn số lượng phần tử (tối đa 5 ID cho mỗi entity set, 10 evidence, 3 root causes, 3 responsible parties và 5 actions).
    *   Báo cáo lỗi / Cảnh báo về cho Coordinator xử lý nếu phát hiện điểm bất thường.

---

## 3. Luồng Phối hợp & Truy cập Dữ liệu (Handoff & Data Access)

| Agent | Dữ liệu Đầu vào | Dữ liệu Đầu ra | Quyền truy cập CSV (Olist) |
| :--- | :--- | :--- | :--- |
| **Coordinator** | Case JSON thô | Output JSON & Trace Log | Không trực tiếp truy cập CSV |
| **Order & Seller** | `order_id` | Trạng thái hủy/không khả dụng, danh sách seller trễ hạn | `olist_orders_dataset`, `olist_order_items_dataset` |
| **Payment** | `order_id` | Tổng thanh toán, tổng giá trị hàng + ship, chênh lệch thanh toán, trạng thái split-payment | `olist_order_payments_dataset`, `olist_order_items_dataset` |
| **Delivery** | `order_id` | Tình trạng giao muộn cho khách, trách nhiệm của carrier | `olist_orders_dataset`, `olist_order_items_dataset` |
| **Policy** | Kết quả phân tích của 3 Agent chuyên môn | `primary_issue`, `case_status`, `refund`, `action`, `responsible_parties`, `root_cause_code` | Không truy cập CSV (Chỉ áp dụng luật) |
| **Verifier** | Bản nháp kết quả đầu ra | Trạng thái hợp lệ, danh sách lỗi/cảnh báo, kết quả đã được chuẩn hóa | Không trực tiếp truy cập CSV |

---

## 4. Quy trình Xử lý (Workflow) từng bước

1.  **Khởi động:** Hệ thống quét thư mục `input/` để lấy danh sách các case khiếu nại.
2.  **Khởi tạo Database:** `OlistDatabase` tải toàn bộ các file CSV vào bộ nhớ và đánh chỉ mục để tối ưu tốc độ tìm kiếm.
3.  **Vòng lặp điều phối (cho mỗi Case):**
    *   `Coordinator` trích xuất `order_id` từ case.
    *   `Coordinator` gửi yêu cầu song song hoặc tuần tự đến các agent: `Order & Seller`, `Payment`, `Delivery` để thu thập dữ liệu phân tích tương ứng.
    *   Các agent này thực hiện truy vấn nhanh trên database đã được đánh chỉ mục và trả kết quả về.
    *   `Coordinator` chuyển tiếp toàn bộ kết quả phân tích dữ liệu cho `Policy Agent`.
    *   `Policy Agent` chạy bộ lọc quy tắc (Priority-based ruleset) để xác định xem case khiếu nại này thuộc trường hợp nào, ai chịu trách nhiệm và cần hoàn bao nhiêu tiền.
    *   `Coordinator` nhận lại quyết định từ `Policy Agent`, thu thập thông tin các thực thể liên quan (`affected_entities`) và bằng chứng kiểm chứng (`evidence_ids`) rồi đóng gói lại thành cấu trúc Schema hoàn chỉnh.
    *   `Coordinator` gửi kết quả đóng gói này cho `Verifier Agent` kiểm định.
    *   Nếu kết quả hợp lệ, `Coordinator` ghi file JSON vào thư mục `output/` và ghi nhật ký hoạt động của các agent vào `logging/trace.jsonl`.
4.  **Kết thúc:** Toàn bộ 50 cases được giải quyết nhanh chóng với độ chính xác cao và vết hoạt động được lưu lại đầy đủ.
