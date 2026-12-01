# Kế hoạch Kiểm thử — EpiTrace GIS (TEST_PLAN)

## 1. Chiến lược kiểm thử
- **Backend (Pytest):** Kiểm thử đơn vị và kiểm thử tích hợp API (FastAPI `TestClient` + SQLAlchemy). Hỗ trợ chạy với PostgreSQL+PostGIS trong môi trường Docker/CI và chạy đầy đủ với SQLite kiểm thử cục bộ thông qua lớp trừu tượng không gian tương thích (đồng thời kiểm tra câu lệnh PostGIS SQL trong module `spatial_temporal_service` và migration Alembic).
- **Frontend (Vitest):** Kiểm thử đơn vị cho logic dịch tễ giao diện (định dạng múi giờ `Asia/Ho_Chi_Minh`, bộ lọc đồ thị/GIS, nhãn DEMO, đồng bộ lựa chọn, component trạng thái).
- **End-to-End (Playwright):** Kiểm thử luồng người dùng tiếng Việt từ đăng nhập -> không gian GIS 3 khung -> đồ thị BFS F0..Fn -> thẩm định ứng viên phơi nhiễm -> theo dõi 21 ngày -> dashboard.

## 2. Danh sách các ca kiểm thử bắt buộc (theo mục 13 Master Prompt)
| Mã TC | Kịch bản bắt buộc | Điều kiện kiểm tra & Kỳ vọng |
|---|---|---|
| `TC-01` | Một người có nhiều phơi nhiễm | Một `person` liên kết >=2 `exposures` từ các nguồn/địa điểm khác nhau; truy vấn trả về đầy đủ, không ghi đè mất bản ghi cũ. |
| `TC-02` | Chuyển đổi người tiếp xúc thành ca bệnh giữ nguyên quan hệ cũ | Gọi `convert-to-case` trên `contact_followup`; trạng thái theo dõi thành `converted_to_case`, bản ghi `cases` mới tạo trỏ tới `person_id` cũ và toàn bộ `exposures` trước đó vẫn giữ nguyên. |
| `TC-03` | Thay đổi cấp F động khi đổi ca gốc | Cùng một đồ thị, gọi `/graph?root_case_id=A` rồi `/graph?root_case_id=B`; `f_level` của các nút thay đổi động theo khoảng cách BFS từ gốc mới, không lưu cứng trên `persons`. |
| `TC-04` | Duyệt đồ thị có chu trình (Cyclic graph) | Tạo chuỗi phơi nhiễm A -> B -> C -> A; thuật toán BFS không lặp vô tận, gán đúng `f_level` ngắn nhất và trả về toàn bộ cạnh. |
| `TC-05` | Trùng lặp không gian-thời gian nhưng không đủ điều kiện phơi nhiễm | Hai người đến cùng địa điểm nhưng khác phòng (`sublocation`) hoặc lệch ngoài cửa sổ thời gian/tồn lưu; không tự tạo phơi nhiễm `verified`, và khi điều tra viên từ chối (`rejected`), lý do từ chối được lưu và không đánh dấu tiếp xúc gần. |
| `TC-06` | Thông tin thời gian khuyết thiếu hoặc không rõ | Bản ghi `location_visits` có `time_precision='day_only'` hoặc `unknown`; phân tích không gian-thời gian bắt buộc trả về `uncertain` / `pending_review` kèm lý do thiếu thông tin, không kết luận âm/dương tính dứt khoát. |
| `TC-07` | Tính lại hạn theo dõi khi có phơi nhiễm hợp lệ mới | Người tiếp xúc đang theo dõi đến `D0 + 21d`; ghi nhận và xác minh thêm phơi nhiễm mới tại `D5`; `monitoring_end_at` tự động cập nhật thành `D5 + 21d`. |
| `TC-08` | Thay đổi phiên bản quy tắc bệnh | Quy tắc `draft` không thể gán vận hành trực tiếp cho ổ dịch; sau khi `epidemiologist_lead` phê duyệt quy tắc mới, lịch sử phiên bản cũ vẫn bảo toàn trên các ca cũ và ca mới dùng phiên bản mới. |
| `TC-09` | Xử lý múi giờ `Asia/Ho_Chi_Minh` | Mọi mốc thời gian lưu UTC và trả về/hiển thị đúng offset `+07:00`, ranh giới ngày theo dõi 21 ngày tính chuẩn theo giờ Việt Nam (`00:00+07:00` / `23:59+07:00`). |
| `TC-10` | Truy cập hồ sơ trái phép | Tài khoản thuộc Đơn vị B cố truy cập ca bệnh/PII của Đơn vị A -> trả về `403 Forbidden`. |
| `TC-11` | Truy cập dữ liệu bản đồ trái phép | Tài khoản `viewer` hoặc khác đơn vị gọi `/api/v1/gis/workspace` cho đơn vị không được phép -> trả về `403 Forbidden`. |
| `TC-12` | Cố tình xuất dữ liệu trái phép | Tài khoản `viewer` hoặc thiếu quyền gọi `/api/v1/reports/export?scope=linelist` -> trả về `403 Forbidden` và ghi `EXPORT_DENIED` vào `audit_logs`. |
| `TC-13` | Nhật ký kiểm toán (`audit_logs`) | Mọi hành động quan trọng (login, tạo ca, sửa phân loại, duyệt quy tắc, thẩm định phơi nhiễm, từ chối truy cập/xuất) đều sinh bản ghi có `actor_user_id`, `action`, `before_state`, `after_state`, `created_at`. |
| `TC-14` | Migration CSDL & Cấu hình triển khai Docker/Coolify | Kiểm tra cấu trúc Alembic migration sạch từ rỗng tới `head`, kiểm tra `docker-compose.yml` hợp lệ và cấu hình biến môi trường Coolify. |
