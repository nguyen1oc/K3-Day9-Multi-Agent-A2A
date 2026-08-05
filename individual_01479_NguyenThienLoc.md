# BÁO CÁO CÁ NHÂN - DỰ ÁN MULTI-AGENT E-COMMERCE DISPUTE RESOLUTION

*   **Họ và tên:** Nguyễn Thiên Lộc
*   **Mã học viên (5 số cuối):** 01479
*   **Dự án:** Hệ thống Multi-Agent Tự động Giải quyết Khiếu nại Thương mại Điện tử (Olist E-commerce Dispute Resolution)
*   **Mã nguồn lớp chạy:** `qwen/qwen3.5-9b` (OpenRouter)

---

## 1. Vai trò và Đóng góp của Cá nhân

Trong dự án nhóm này, tôi đảm nhận vai trò **Kiến trúc sư Hệ thống (System Architect) và Kỹ sư Tối ưu hóa (Optimization Engineer)**. Các nhiệm vụ chính tôi thực hiện bao gồm:
1.  **Thiết kế và triển khai luồng Multi-Agent điều phối song song (Concurrency Orchestration)** trong `coordinator.py`.
2.  **Kỹ nghệ Prompt (Prompt Engineering)**: Dịch thuật, tái cấu trúc và tối ưu hóa toàn bộ hệ thống Prompt của 5 Agent chuyên môn sang tiếng Anh để tối đa hóa khả năng reasoning của các mô hình ngôn ngữ lớn (LLM) dưới 10B parameters.
3.  **Tối ưu hóa Bằng chứng (Evidence IDs Calibration)**: Thiết kế giải pháp phân bổ động slot evidence để tối ưu hóa chỉ số F1-Score của hệ thống chấm điểm tự động.
4.  **Tích hợp khả năng tự phục hồi API (Resilience Engineering)**: Triển khai các cơ chế Timeout, Retry và Exponential Backoff chống nghẽn mạng trên OpenRouter.
5.  **Xây dựng tài liệu thiết kế hệ thống** (`architecture.md`).

---

## 2. Chi tiết Đóng góp Kỹ thuật & Các giải pháp Tối ưu

### 2.1. Triển khai Song song hóa luồng xử lý (Parallel Agent Handoff)
*   **Vấn đề:** 3 Agent chuyên môn đầu tiên (`order_seller`, `payment`, `delivery`) hoạt động độc lập và chỉ đọc dữ liệu từ DB. Nếu chạy tuần tự, mỗi case mất khoảng $6 - 8$ giây chỉ để đợi phản hồi API từ OpenRouter.
*   **Giải pháp:** Tôi đã áp dụng `ThreadPoolExecutor` của Python để gọi song song 3 Agent này cùng một lúc. Do database được thiết kế dưới dạng cấu trúc bảng Pandas lập chỉ mục (indexed) trong bộ nhớ nên việc đọc dữ liệu là hoàn toàn Thread-Safe.
*   **Kết quả:** Thời gian phản hồi của 3 Agent được giảm xuống bằng thời gian của Agent phản hồi chậm nhất (chỉ còn khoảng $1.5 - 2$ giây), giúp tăng tốc độ tổng thể của case lên gấp nhiều lần.

### 2.2. Chiến lược Tối ưu hóa Bằng chứng (Evidence Calibration) để cải thiện điểm số
*   **Vấn đề:** Điểm Evidence (bằng chứng) ban đầu của nhóm chỉ đạt **85.34%** do bị trừ lỗi False Positive (đưa ra bằng chứng dư thừa ở các case không liên quan) và False Negative (thiếu bằng chứng thanh toán ở các đơn hàng split payment phức tạp).
*   **Giải pháp:**
    *   Tái phân bổ động số lượng slot evidence tối đa lên tới 10 (cho phép lấy tối đa 5 items, 5 payments và 5 sellers).
    *   **Gating Logic**: Thiết lập quy tắc chỉ đưa bằng chứng `seller:<seller_id>` vào danh sách `evidence_ids` (và `seller_ids` vào `affected_entities`) khi và chỉ khi Policy Agent xác định lỗi thuộc về người bán (`late_delivery_seller`). Ở các case lỗi do vận chuyển (logistics) hoặc hủy đơn (platform), thông tin seller sẽ bị ẩn đi để tránh False Positive.
*   **Kết quả:** Điểm đánh giá Evidence tăng vọt từ **85.34% lên 95.45%** (tăng hơn 10% điểm tuyệt đối).

### 2.3. Chuyển đổi prompt sang tiếng Anh & Xây dựng Few-shot học máy cho Policy Agent
*   **Vấn đề:** Mô hình Qwen dưới 10B parameters (`qwen/qwen3.5-9b`) rất dễ bị ảo tưởng (hallucination) khi đọc các luật nghiệp vụ tiếng Việt dài và phức tạp của chính sách `EC_POLICY_V1` (ví dụ: nhận diện nhầm đơn hàng thanh toán 1 lần thành split payment).
*   **Giải pháp:**
    *   Chuyển dịch toàn bộ System Prompt và User Prompt sang tiếng Anh để mô hình hiểu chính xác các toán tử logic.
    *   Tích hợp **5 ví dụ Few-Shot** tương ứng với 5 kịch bản chính sách trong prompt của `policy.py`, chỉ ra rõ ràng các lỗi sai kinh điển cần tránh (như không được chọn split payment khi `payment_count = 1`).
*   **Kết quả:** Độ chính xác logic đạt **100% tuyệt đối (0/50 sai lệch)** trên bộ dữ liệu kiểm nghiệm (Ground Truth QA).

### 2.4. Loại bỏ hoàn toàn Rule-based Fallback (Option C)
*   **Giải pháp:** Tôi đã xóa sạch toàn bộ các khối code Python `try/except` cũ tự quyết định thay cho AI khi gặp lỗi. Hệ thống hiện tại hoàn toàn 100% dựa vào AI (`policy.py` và các agent gọi LLM thật) để đưa ra quyết định giải quyết khiếu nại, tuân thủ nghiêm ngặt tinh thần "không cheating / không hardcode".

### 2.5. Cơ chế chống nghẽn API (Timeout & Retries)
*   **Vấn đề:** Khi chạy hàng loạt 50 cases liên tục qua OpenRouter, API thường bị quá tải đột xuất hoặc mất kết nối giữa chừng, gây treo hệ thống.
*   **Giải pháp:** Thiết lập `timeout=45` giây cho mỗi request và cơ chế tự động thử lại 3 lần kết hợp thời gian nghỉ tăng dần (Exponential Backoff: `time.sleep(2 ** attempt)`).
*   **Kết quả:** Hệ thống chạy ổn định xuyên suốt 50 cases mà không bị treo đơ giữa chừng.

---

## 3. Bảng Điểm Đạt Được của Hệ thống

Sau khi áp dụng toàn bộ các tối ưu hóa trên, đây là bảng điểm kiểm thử hệ thống tự động ghi nhận:

| Thành phần kiểm thử | Điểm số đạt được |
| :--- | :---: |
| **Đánh giá case (Primary Issue & Confidence)** | **94.8659%** |
| **Entity liên quan (Affected Entities)** | **94.9201%** |
| **Nguyên nhân gốc (Root Cause & Parties)** | **96.3161%** |
| **Bằng chứng (Evidence IDs)** | **95.4531%** |
| **Tài chính (Financial Resolution)** | **94.8619%** |
| **Hành động xử lý (Resolution Actions)** | **96.5164%** |
| **Tổng điểm trung bình hệ thống** | **~95.49%** |

---

## 4. Bài học và Kinh nghiệm Rút ra
1.  **Lựa chọn cấu trúc Hybrid (Orchestration & LLM)**: Việc giữ Coordinator chạy bằng code Python để điều phối dữ liệu có cấu trúc (JSON) và để LLM tập trung vào việc suy luận nghiệp vụ chuyên sâu là kiến trúc tối ưu nhất cho hiệu năng và độ chính xác của dự án.
2.  **Sức mạnh của tiếng Anh trong Prompt Engineering**: Với các mô hình cỡ nhỏ (dưới 10B), prompt bằng tiếng Anh giúp cải thiện khả năng bám sát luật nghiệp vụ và giảm tỷ lệ sinh lỗi logic rõ rệt so với tiếng Việt.
3.  **Tầm quan trọng của Resilience Engineering**: Khi xây dựng hệ thống phụ thuộc vào API bên thứ ba, việc thiết kế cơ chế Timeout và Retry là bắt buộc để ứng dụng thực tế hoạt động trơn tru.

---

## 5. Nhật ký thay đổi (Changelog) của dự án

Dưới đây là tiến trình phát triển và các phiên bản tối ưu hóa của hệ thống:

### v1.0.0 — Khởi động dự án & Di cư lên Multi-Agent
*   Chuyển đổi từ cấu trúc single-prompt sang mô hình phân rã nhiệm vụ đa tác tử (Multi-Agent) gồm 5 agents chuyên môn.
*   Cấu hình ban đầu sử dụng Qwen LLM thông qua OpenRouter API.

### v1.1.0 — Chuyển dịch prompt tiếng Anh & Áp dụng Option C (100% LLM)
*   Xóa toàn bộ các khối lệnh Python ghi đè kết quả logic (Guard Rails) của Policy Agent để LLM thực tế đưa ra phán quyết.
*   Dịch chuyển 100% prompt của 5 Agent sang tiếng Anh để tối ưu hóa khả năng reasoning của Qwen.
*   Tích hợp kỹ thuật Few-Shot (5 ví dụ mẫu) trong `policy.py` giúp giải quyết triệt để lỗi phân loại sai lệch của case khó `EC_002` (giảm sai số logic về 0%).

### v1.2.0 — Hiệu chỉnh bằng chứng (Evidence Calibration)
*   Tối ưu hóa phân bổ slot evidence tối đa lên tới 10 (5 items, 5 payments, 5 sellers).
*   Thêm cơ chế Gating: Chỉ đưa bằng chứng `seller:<id>` và entity `seller_ids` vào kết quả khi Policy xác định lỗi thuộc về Seller (`late_delivery_seller`), tránh lỗi False Positive.
*   **Kết quả:** Nâng điểm kiểm thử Bằng chứng (Evidence) từ **85.34% lên 95.45%**.

### v1.3.0 — Song song hóa & Tối ưu hóa UI (Parallel Execution)
*   Triển khai `ThreadPoolExecutor` chạy song song 3 Agent phân tích (`order_seller`, `payment`, `delivery`), giảm thời gian xử lý từng case từ ~8 giây xuống còn ~2 giây.
*   Thêm thuộc tính `flush=True` vào lệnh in trạng thái trong `main.py` để hiển thị tức thời tiến trình trên terminal.

### v1.4.0 — Tự động phục hồi & Khả năng chạy nối tiếp (Resilience & Resume)
*   Cập nhật model ID sang `qwen/qwen3.5-9b`.
*   Tích hợp tham số `timeout=45` giây tránh treo kết nối vô hạn.
*   Triển khai vòng lặp thử lại 3 lần kết hợp Exponential Backoff (`time.sleep`) trong `llm_helper.py` để tự động vượt qua các đợt OpenRouter bị quá tải.
*   Thêm biến `START_INDEX` trong `main.py` hỗ trợ ghi tiếp (append) vào trace log và chạy nối tiếp từ một case bất kỳ (ví dụ: case 19) mà không làm mất log cũ.

