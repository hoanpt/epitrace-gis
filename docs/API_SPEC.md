# Đặc tả API REST & OpenAPI — EpiTrace GIS (API_SPEC)

Mọi endpoint sử dụng tiền tố `/api/v1`, tài liệu OpenAPI tự động tại `/api/docs` và `/api/openapi.json`. Múi giờ chuẩn trả về ISO-8601 có offset `+07:00` (`Asia/Ho_Chi_Minh`).

## 1. Xác thực & Hệ thống (`/auth`, `/health`)
- `GET /api/v1/health`: Kiểm tra trạng thái backend & PostGIS (public).
- `POST /api/v1/auth/login`: Đăng nhập trả về JWT access token + thông tin user, vai trò, đơn vị, chế độ `demo_mode`.
- `GET /api/v1/auth/me`: Thông tin phiên hiện tại & danh sách quyền.
- `GET /api/v1/organizations`: Danh sách đơn vị được phép xem.
- `GET /api/v1/administrative-areas`: Danh sách + GeoJSON ranh giới địa bàn hành chính.

## 2. Bệnh & Bộ quy tắc phiên bản (`/diseases`, `/rules`)
- `GET /api/v1/diseases`: Danh sách bệnh.
- `GET /api/v1/rules`: Danh sách `disease_rule_versions` (lọc theo bệnh, trạng thái `draft|approved|retired`).
- `POST /api/v1/rules`: Tạo phiên bản `draft` mới (ghi audit log).
- `POST /api/v1/rules/{rule_id}/approve`: Phê duyệt quy tắc (chỉ `epidemiologist_lead` / `system_admin`), cho phép chọn gán cho ổ dịch.
- `GET /api/v1/outbreaks`: Danh sách ổ dịch kèm quy tắc đang áp dụng.
- `POST /api/v1/outbreaks`: Tạo ổ dịch (chỉ cho phép gắn với `disease_rule_versions` có `status = 'approved'`).

## 3. Cá nhân, Ca bệnh, Điều tra & Xét nghiệm
- `GET /api/v1/persons`: Danh sách người (trả về PII chỉ khi user có quyền `pii:read` và thuộc `organization_id` hợp lệ; ngược lại che/ẩn định danh).
- `POST /api/v1/persons`: Tạo hồ sơ người + PII tách schema + kiểm tra trùng lặp ứng viên.
- `GET /api/v1/persons/duplicates`: Danh sách cặp hồ sơ nghi ngờ trùng lặp.
- `GET /api/v1/cases`: Lọc theo `outbreak_id`, `disease_id`, `classification`, `administrative_area_id`, `q`.
- `POST /api/v1/cases`: Tạo đợt ca bệnh mới (lưu lịch sử phân loại và `rule_version_id`).
- `GET /api/v1/cases/{case_id}`: Chi tiết ca bệnh, phiếu điều tra, xét nghiệm, lịch sử chuyển đổi từ tiếp xúc.
- `PATCH /api/v1/cases/{case_id}/classification`: Cập nhật phân loại ca bệnh (lưu `classification_history` + audit log).
- `POST /api/v1/cases/{case_id}/investigations`: Tạo/cập nhật phiếu điều tra dịch tễ.
- `POST /api/v1/cases/{case_id}/lab-results`: Nhập kết quả xét nghiệm PCR (cập nhật gợi ý hoặc cho phép xác nhận ca).

## 4. Địa điểm, Lịch sử di chuyển & Sự kiện
- `GET /api/v1/locations`: Danh sách địa điểm (kiểm tra quyền tổ chức & ẩn địa chỉ mật nếu không có quyền).
- `POST /api/v1/locations`: Thêm địa điểm mới (từ nhập tay hoặc chọn trực tiếp trên bản đồ).
- `GET /api/v1/location-visits`: Lọc theo `person_id`, `case_id`, khoảng thời gian.
- `POST /api/v1/location-visits`: Thêm lượt đến địa điểm (bắt buộc khai báo `is_inferred`, `time_precision`, `coordinate_accuracy`).
- `GET /api/v1/events` & `POST /api/v1/events`: Quản lý sự kiện chung và người tham gia (`event_participants`).

## 5. Phơi nhiễm, Theo dõi 21 ngày & Chuyển đổi thành Ca bệnh
- `GET /api/v1/exposures`: Danh sách quan hệ phơi nhiễm (lọc `outbreak_id`, `verification_status`, `person_id`).
- `POST /api/v1/exposures`: Tạo phơi nhiễm hoặc giả thuyết; nếu `verification_status = 'verified'`, tự động tạo/cập nhật `contact_followups` và tính lại hạn theo dõi 21 ngày khi phơi nhiễm mới muộn hơn.
- `POST /api/v1/exposures/{exposure_id}/review`: Thẩm định (`verified` | `rejected` | `uncertain`) kèm lý do bắt buộc khi từ chối; kích hoạt tính lại hạn theo dõi & ghi audit log.
- `GET /api/v1/followups`: Danh sách theo dõi người tiếp xúc 21 ngày.
- `POST /api/v1/followups/{followup_id}/daily-monitoring`: Ghi nhận theo dõi hằng ngày; nếu `has_symptoms = true`, tự động bật `escalation_flag` và tạo `alert` + `task`.
- `POST /api/v1/followups/{followup_id}/override`: Ghi đè thời hạn theo dõi (chỉ `epidemiologist_lead`, bắt buộc lý do).
- `POST /api/v1/followups/{followup_id}/convert-to-case`: Chuyển đổi người tiếp xúc thành ca bệnh (`suspected`/`probable`/`confirmed`), đánh dấu `converted_to_case` và **bảo toàn toàn bộ** quan hệ phơi nhiễm trước đó.

## 6. Không gian GIS, Đồ thị BFS & Phân tích Không gian-Thời gian
- `GET /api/v1/gis/workspace`: Trả về GeoJSON hợp nhất theo phạm vi quyền (ca bệnh, người tiếp xúc, điểm phơi nhiễm, sự kiện, chuỗi di chuyển báo cáo vs suy diễn, địa giới), hỗ trợ lọc `outbreak_id`, `disease_id`, `area_id`, `from_time`, `to_time`.
- `GET /api/v1/graph`: Truy vấn đồ thị BFS từ `root_case_id` với `max_depth` (`1..6`), lọc `outbreak_id`, `verification_status`, `from_time`, `to_time`. Trả về `nodes` (kèm `f_level` động), `edges` (kèm style phân loại xác minh/chờ duyệt/giả thuyết/từ chối/không rõ chiều) và chú thích cảnh báo F-level không đồng nghĩa thế hệ lây truyền.
- `POST /api/v1/spatial-temporal/analyze`: Chạy truy vấn PostGIS tìm ứng viên phơi nhiễm giao thoa không gian-thời gian theo quy tắc bệnh đã phê duyệt, trả về ứng viên kèm bằng chứng (`evidence`), điểm tin cậy và cờ `uncertain` nếu thiếu giờ/tọa độ, lưu thành `exposures` ở trạng thái `pending_review` hoặc `uncertain` nếu yêu cầu `persist=true`.
- `GET /api/v1/clusters`: Phân tích cụm ca tiềm năng (theo địa điểm/sự kiện chung và gom cụm bán kính-thời gian).

## 7. Dashboard, Nhiệm vụ, Cảnh báo, Kiểm toán & Xuất dữ liệu
- `GET /api/v1/dashboard/summary`: Chỉ số tổng hợp phi định danh (tổng ca theo phân loại, epi curve theo ngày khởi phát, người tiếp xúc đang theo dõi, cảnh báo chưa xử lý, cụm tiềm năng).
- `GET /api/v1/tasks` & `PATCH /api/v1/tasks/{task_id}`
- `GET /api/v1/alerts` & `POST /api/v1/alerts/{alert_id}/acknowledge`
- `GET /api/v1/audit-logs`: Tra cứu nhật ký kiểm toán (chỉ `system_admin`, `epidemiologist_lead`).
- `GET /api/v1/reports/export`: Xuất báo cáo tổng hợp CSV/JSON phi định danh (kiểm tra quyền `export:report`; chặn xuất dữ liệu thô PII trừ khi có vai trò đặc quyền + ghi audit log bắt buộc).
