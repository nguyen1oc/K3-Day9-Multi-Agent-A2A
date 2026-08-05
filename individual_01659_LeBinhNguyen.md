# Báo cáo cá nhân — Multi-Agent A2A

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
|---|---|
| Họ và tên | Lê Bình Nguyên |
| 5 số cuối MSSV | 01659 |
| Khóa/Lớp | K3 |
| Vai trò chính | Thiết kế và triển khai adaptive multi-agent pipeline |
| Ngày hoàn thành | 2026-08-05 |

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
|---|---|---|---|---|
| Data access và phân quyền | `src/data_store.py`, `src/contracts.py` | Olist CSV, case JSON | Các scoped data view bất biến | Hoàn thành |
| Specialist agents | `src/agents.py` | Scoped view và assigned task | Typed handoff gồm facts/evidence/analysis | Hoàn thành |
| Adaptive orchestration | `src/orchestrator.py` | Case header và handoff state | Route decision, output JSON, trace | Hoàn thành |
| Model/prompt configuration | `src/config.py`, `src/prompt_registry.py`, `src/prompts/` | Agent ID | Model, soul và system prompt | Hoàn thành |
| OpenRouter integration | `src/openrouter.py` | System prompt và payload JSON | Structured model response | Hoàn thành |
| Output hard gate | `src/validation.py` | Output candidate, valid evidence set | Pass/fail | Hoàn thành |
| CLI và audit metadata | `src/main.py` | CLI arguments, `.env` | Output, trace, metadata | Hoàn thành |
| Automated tests | `tests/test_pipeline.py` | Pipeline và dữ liệu chính thức | Kết quả unit test | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Module được hỗ trợ | Kết quả |
|---|---|---|
| Debug structured output | OpenRouter client | Xử lý `content=null`, fenced JSON, tool arguments và reasoning field |
| Kiểm tra dữ liệu biên | Financial aggregation | Xử lý order không có item/payment bằng `Decimal("0")` |
| Tối ưu orchestration | Coordinator | Chỉ cho phép một corrective re-route, sau đó dùng fallback thay vì loop vô hạn |

## 3. Kết quả theo vai trò

| Nhiệm vụ | Artifact liên quan | Kết quả | Cách xác minh |
|---|---|---|---|
| Xây dựng data projections | `src/contracts.py`, `src/data_store.py` | Mỗi agent chỉ nhận dữ liệu domain của mình | Test scoped-access |
| Xây dựng adaptive routing | `src/orchestrator.py`, `src/prompts/coordinator.md` | Coordinator route từng agent dựa trên claim và evidence state | Mocked LLM routing test |
| Áp dụng EC_POLICY_V1 | `PolicyAgent` | Issue, cause, party, refund và action theo priority | Chạy 50 official cases offline |
| Chặn evidence giả | `src/validation.py` | Evidence phải thuộc valid set dựng từ CSV/policy | Unit test và runtime assertion |
| Tạo audit trail | `trace.jsonl` | Ghi route, handoff, fallback và result check | Đọc từng dòng JSONL |

Kết quả kiểm thử gần nhất:

```text
Ran 10 tests
OK
```

Bộ test đã chạy qua đủ 50 input chính thức trong bộ nhớ tạm và xác nhận đủ 50 `case_id` duy nhất. Phân bố kết quả tham chiếu khi chạy toàn bộ pipeline: 8 `late_delivery_seller`, 8 `late_delivery_logistics`, 8 `canceled_order_paid`, 8 `unavailable_order_paid`, 9 `valid_split_payment` và 9 `unsupported_late_claim`.

Tại thời điểm hoàn thiện báo cáo, `output/` có 23 kết quả và 27 placeholder `{}` từ `EC_024` đến `EC_050` theo trạng thái chuẩn bị chạy OpenRouter; báo cáo không ghi nhận các placeholder là kết quả đã hoàn thành.

## 4. Giải thích phần kỹ thuật

### Vấn đề cần giải quyết

Một customer claim không đủ để kết luận trách nhiệm. Hệ thống phải join dữ liệu order, item/seller, payment và delivery; xác định sự kiện có thể kiểm chứng; áp dụng đúng thứ tự policy; sau đó tạo output không chứa evidence giả. Ngoài correctness, kiến trúc cần thể hiện việc phân công, handoff và re-route thật thay vì chỉ đặt nhiều tên agent trong một prompt.

### Cách triển khai

`OlistStore` đọc CSV ở chế độ read-only và index theo `order_id`. Khi nhận case, store không truyền toàn bộ raw context cho mọi agent mà tạo các capability scope:

- `OrderSellerScope`: order status, carrier handoff và item/seller rows.
- `PaymentScope`: payment rows và aggregate expected order total.
- `DeliveryScope`: actual và estimated delivery timestamps.
- `VerificationScope`: tập evidence ID hợp lệ cho hard gate.
- `CaseHeader`: metadata, order status và customer request cho Coordinator.

Coordinator đọc claim, catalog sub-agent và state các handoff rồi trả một trong hai action: `delegate` hoặc `finalize`. Mỗi lần chỉ một sub-agent chạy. Sub-agent nhận `assigned_task` cùng scoped data, tính facts deterministic và dùng model để phân tích domain. Nếu thiếu evidence hoặc route sai, Coordinator được corrective re-route đúng một lần. Lỗi tiếp theo hoặc hết tám turn kích hoạt deterministic fallback: chạy các agent bắt buộc còn thiếu, tính lại Policy và tiếp tục tạo output thay vì làm dừng toàn bộ lượt chạy.

Policy Agent áp dụng `EC_POLICY_V1` theo priority trong README. Tiền được tính bằng `Decimal`, làm tròn hai chữ số; reconciliation dùng tolerance 0.10 BRL. Coordinator tạo output từ trusted handoffs. `validate_result()` là hard gate không dùng LLM, kiểm tra schema invariants, enum, tiền không âm và evidence provenance.

### Input, output và contract

| Thành phần | Mô tả |
|---|---|
| Input | `input/EC_xxx.json` và ba CSV orders/items/payments |
| Routing input | `CaseHeader`, customer request, completed handoffs, last error, re-route budget |
| Agent output | `Handoff(agent, case_id, facts, evidence_ids, model_analysis)` |
| Final output | JSON đúng schema README trong `output/EC_xxx.json` |
| Audit output | JSON Lines trong `trace.jsonl` |
| Điều kiện lỗi | Unknown order, policy không hỗ trợ, output/evidence không hợp lệ |
| Điều kiện fallback | Re-route lần hai, hết routing turn hoặc model trả structured output lỗi |

### Cách xác minh

```bash
python -m unittest discover -s tests -v
python -m src.main --offline
python -m src.main --require-openrouter --case EC_001
```

- Kỳ vọng test: 10 test pass.
- Kỳ vọng OpenRouter smoke test: tạo `output/EC_001.json`, trace có `route_decision`, `handoff` và `result_checked`.
- Lưu ý: chỉ chạy đủ 50 case sau khi smoke test một case thành công.

## 5. Quyết định kỹ thuật quan trọng

- **Bối cảnh:** LLM có thể route linh hoạt nhưng không đáng tin cậy tuyệt đối khi tính tiền hoặc tạo evidence.
- **Phương án 1:** Cho một LLM đọc toàn bộ CSV và tự tạo output.
- **Phương án 2:** Hard-code toàn bộ workflow, LLM chỉ review ở cuối.
- **Phương án chọn:** Adaptive hybrid pipeline. Coordinator LLM quyết định domain và phân việc; specialist model phân tích scoped facts; các phép tính, policy priority và output hard gate vẫn deterministic.
- **Lý do:** Giữ được multi-agent orchestration thật nhưng hạn chế hallucination, bảo vệ dữ liệu theo domain, tái lập phép tính và không làm một lỗi model phá hỏng cả 50 case.
- **Bằng chứng:** Test xác nhận agent không có field ngoài scope, route lỗi lần hai kích hoạt fallback, OpenRouter parser xử lý nhiều dạng structured response và toàn bộ 50 official cases đi qua offline pipeline.

Provider là OpenRouter. Model của từng agent, parameter size, temperature và token budget được khai báo công khai trong `AGENT_MODEL_CONFIG`; API key chỉ nằm trong `.env`. Mọi model cấu hình đều không vượt giới hạn 10B.

## 6. Lỗi và blocker đã xử lý

### Aggregate rỗng sai kiểu

- **Triệu chứng:** `AttributeError: 'int' object has no attribute 'quantize'`.
- **Nguyên nhân:** `sum()` trên collection rỗng trả integer `0`.
- **Cách xử lý:** Dùng `Decimal("0")` làm giá trị khởi tạo.
- **Xác minh:** 50 official cases chạy qua unit test.

### OpenRouter trả `content=null`

- **Triệu chứng:** `TypeError` khi gọi `json.loads(None)`; sau đó có trường hợp `finish_reason='length'`.
- **Nguyên nhân:** Reasoning model dùng hết output budget hoặc provider đặt structured data ngoài `message.content`.
- **Cách xử lý:** Parser hỗ trợ content dạng dict/string, fenced JSON, tool-call arguments và reasoning field; tắt reasoning cho tác vụ JSON; lỗi inference được lưu vào handoff và chuyển sang deterministic guard/fallback.
- **Xác minh:** Các test `content=null`, tool arguments và reasoning JSON đều pass.

### Routing có nguy cơ lặp

- **Triệu chứng:** Coordinator có thể route lại agent cũ hoặc gọi Policy quá sớm nhiều lần.
- **Nguyên nhân:** Không có re-route budget và terminal fallback rõ ràng.
- **Cách xử lý:** Chỉ cho phép một corrective re-route; lỗi tiếp theo kích hoạt fallback và tiếp tục case.
- **Xác minh:** Test route sai liên tục vẫn trả output hợp lệ và trace có `fallback_activated`.

## 7. Hiểu biết về luồng end-to-end

1. `main.py` nạp `.env`, kiểm tra model/prompt registry, xóa trace cũ và index CSV.
2. Mỗi input được chuyển thành các scoped view bất biến dựa trên `claimed_order_id`.
3. Coordinator đọc customer request và handoff state để chọn domain cần điều tra.
4. Executor truyền đúng scope và assigned task cho sub-agent được chọn.
5. Sub-agent tính facts/evidence, gọi OpenRouter để phân tích rồi handoff về Coordinator.
6. Coordinator route thêm agent nếu cần; Policy chỉ được gọi khi đủ facts cho rule liên quan.
7. Coordinator yêu cầu finalize khi Policy decision đã có bằng chứng hỗ trợ.
8. Code dựng output, chạy deterministic hard gate rồi ghi `output/EC_xxx.json`.
9. Mọi route decision, handoff, fallback và result check được ghi vào `trace.jsonl`.
10. Sau lượt chạy, `metadata.json` ghi provider, model/prompt mapping, runtime và số case xử lý.

## 8. Cam kết

- [x] Nội dung báo cáo phản ánh đúng phần việc và kết quả đã xác minh.
- [x] Có thể giải thích luồng end-to-end, contract và quyền dữ liệu giữa các agent.
- [x] Không ghi “đã chạy thành công” cho OpenRouter 50 case khi chưa có trace tương ứng.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo không sao chép nội dung không liên quan từ bài lab khác.

**Họ và tên:** Lê Bình Nguyên  
**Ngày xác nhận:** 2026-08-05
