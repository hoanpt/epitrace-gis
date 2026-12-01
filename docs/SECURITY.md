# Chính sách Bảo mật & Quyền riêng tư — EpiTrace GIS (SECURITY)

## 1. Xác thực & Phân quyền phía máy chủ (Server-side RBAC + Organization Isolation)
- **Xác thực:** JWT ký HS256 với secret cấu hình qua biến môi trường (`JWT_SECRET`), mật khẩu băm bằng `bcrypt` (passlib/bcrypt). Token mang `user_id`, `role_code`, `organization_id`, `exp`.
- **Phân quyền ở mức đối tượng & đơn vị (`organization_id`):**
  - Mọi truy vấn ca bệnh, người tiếp xúc, phiếu điều tra, bản đồ GIS và xuất báo cáo đều kiểm tra ở tầng service phía server:
    - `system_admin` hoặc đơn vị tuyến quốc gia (`level = 'national'`): Xem được các đơn vị cấp dưới theo cây phân cấp `organizations`.
    - Cán bộ tuyến tỉnh/CDC hoặc quận/huyện: **Bị chặn** truy cập hồ sơ, bản đồ hoặc xuất báo cáo của đơn vị khác ngoài cây đơn vị của mình (`403 Forbidden`) và ghi lại `audit_logs` cho các lần truy cập trái phép hoặc cố tình xuất dữ liệu trái phép.
- **Các vai trò chuẩn:**
  - `system_admin`: Quản trị hệ thống, người dùng, xem audit log toàn hệ thống.
  - `epidemiologist_lead`: Điều tra viên trưởng, phê duyệt quy tắc bệnh, thẩm định phơi nhiễm, ghi đè thời hạn theo dõi, xuất báo cáo.
  - `investigator`: Điều tra viên dịch tễ (nhập ca, phiếu điều tra, theo dõi tiếp xúc, đề xuất/thẩm định trong phạm vi đơn vị).
  - `lab_officer`: Nhập và xác nhận kết quả xét nghiệm trong phạm vi đơn vị.
  - `viewer`: Giám sát/lãnh đạo chỉ xem dashboard tổng hợp phi định danh và báo cáo tổng hợp; **không có quyền xem PII, không được truy cập bản đồ chi tiết cấp tọa độ nhà ở và không được xuất dữ liệu thô**.

## 2. Bảo vệ Dữ liệu Định danh Cá nhân (PII) & Tách dữ liệu Dashboard
- **Tách schema:** `public.persons` chỉ lưu mã giả danh (`person_code`, `anonymous_code`), năm sinh, giới tính; toàn bộ họ tên đầy đủ, số CCCD/định danh, số điện thoại, địa chỉ nhà lưu tại bảng `pii.person_identities`.
- **Mã hóa trường nhạy cảm:** Số định danh (`national_id_encrypted`), số điện thoại (`phone_encrypted`) và ghi chú mật (`confidential_notes_encrypted`) được mã hóa đối xứng chuẩn `Fernet` (`cryptography`) với khóa `FIELD_ENCRYPTION_KEY` trước khi ghi xuống CSDL.
- **Dashboard & Báo cáo công khai:** Chỉ truy vấn tổng hợp (đếm, phân nhóm theo quận/huyện, đường cong dịch theo ngày), áp dụng kiểm soát tiết lộ thông tin (không công bố tọa độ nhà ở bệnh nhân, không chứa trường PII).

## 3. Bảo mật GIS & Không theo dõi GPS liên tục
- **Cấm theo dõi GPS liên tục cá nhân:** Hệ thống chỉ ghi nhận điểm đến và khoảng thời gian do cán bộ điều tra nhập từ phỏng vấn (`location_visits`), không có SDK hay endpoint thu thập tọa độ nền liên tục.
- **Bản đồ nền cấu hình được & Bảo vệ truy vấn địa chỉ:** URL style/tile bản đồ nền cấu hình qua `VITE_BASEMAP_STYLE_URL` (có hỗ trợ chế độ lưới vector ngoại tuyến hoàn toàn hoặc tile nội bộ). Hệ thống **không bao giờ** gửi địa chỉ bệnh nhân hay chuỗi tìm kiếm chứa PII tới dịch vụ geocoding bên thứ ba; mọi thao tác chọn tọa độ đều thực hiện thủ công trên bản đồ hoặc từ danh mục địa điểm nội bộ.
- **Kiểm soát dữ liệu bản đồ (`/api/v1/gis/workspace`):** Người dùng chỉ có quyền `viewer` hoặc ngoài đơn vị bị từ chối truy cập lớp tọa độ chi tiết (`403 Forbidden`) hoặc chỉ nhận dữ liệu tổng hợp cấp địa bàn nếu được cấp phép.

## 4. Kiểm soát Xuất dữ liệu, Kiểm toán & Lưu trữ
- Mọi thao tác: đăng nhập thành công/thất bại, xem PII, tạo/sửa ca bệnh, thay đổi phân loại, phê duyệt quy tắc, thẩm định phơi nhiễm, ghi đè thời hạn, từ chối truy cập/xuất dữ liệu trái phép đều ghi vào `audit_logs` (bất biến ở API).
- Kiểm soát xuất dữ liệu (`export:summary`, `export:case_linelist`): Tài khoản `viewer` hoặc thiếu quyền xuất bị từ chối `403` và ghi audit log `EXPORT_DENIED`.
- **Chính sách lưu trữ (Retention):** Hỗ trợ trường cấu hình `retention_days` và kịch bản ẩn danh hóa dữ liệu cũ khi kết thúc ổ dịch.
- **Dữ liệu phát triển & kiểm thử:** Chỉ sử dụng 100% dữ liệu tổng hợp hư cấu (`DEMO`), tuyệt đối không đưa dữ liệu bệnh nhân thật vào mã nguồn hay công cụ AI.
