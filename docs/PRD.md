# Tài liệu Yêu cầu Sản phẩm (PRD) — EpiTrace GIS

## 1. Mục tiêu dự án
**EpiTrace GIS** là nền tảng mô-đun phục vụ công tác điều tra ca bệnh, truy vết người tiếp xúc, giám sát dịch tễ và trực quan hóa GIS hướng tới môi trường vận hành thực tế tại Việt Nam.

- **Ngôn ngữ mặc định:** Tiếng Việt (100% giao diện mặc định bằng tiếng Việt; thuật ngữ chuyên môn bám sát hướng dẫn Bộ Y tế Việt Nam và WHO).
- **Bệnh thí điểm:** Bệnh Đậu mùa khỉ (Mpox).
- **Kiến trúc đa bệnh:** Hỗ trợ nhiều bệnh truyền nhiễm thông qua bộ quy tắc bệnh có phiên bản và kiểm soát phê duyệt (`disease_rule_versions`).
- **Môi trường triển khai:** Monolith mô-đun đóng gói bằng Docker Compose, sẵn sàng triển khai trên **Coolify** và vận hành tại hạ tầng nội bộ/CDC.

## 2. Đối tượng sử dụng
1. **Điều tra viên dịch tễ / Cán bộ y tế công cộng (CDC tỉnh/thành phố, Trung tâm Y tế):** Nhập phiếu điều tra ca bệnh, ghi nhận lịch sử di chuyển, địa điểm, sự kiện, lập danh sách người tiếp xúc, rà soát ứng viên phơi nhiễm và cập nhật theo dõi hằng ngày.
2. **Trưởng nhóm dịch tễ / Người phê duyệt quy tắc (`epidemiologist_lead`):** Thẩm định ứng viên phơi nhiễm không gian-thời gian, phê duyệt giả thuyết lây truyền, phê duyệt kích hoạt phiên bản quy tắc bệnh mới, thực hiện ghi đè có lý do.
3. **Cán bộ xét nghiệm (`lab_officer`):** Nhập và xác thực kết quả xét nghiệm (Real-time PCR MPXV/OPXV).
4. **Lãnh đạo / Giám sát tổng hợp (`viewer` / `org_admin`):** Xem bảng điều khiển tổng hợp phi định danh theo phân quyền đơn vị/địa bàn, xuất báo cáo tổng hợp được kiểm soát.
5. **Quản trị hệ thống (`system_admin`):** Quản lý tài khoản, vai trò, đơn vị tổ chức, địa bàn hành chính, kiểm tra nhật ký kiểm toán (`audit_logs`).

## 3. Nguyên tắc dịch tễ học cốt lõi (Bắt buộc)
1. **Tách biệt danh tính cá nhân (`persons`) và đợt bệnh (`cases`):** Một người có thể có nhiều hồ sơ ca bệnh ở các thời điểm hoặc bệnh khác nhau, và có thể vừa là người tiếp xúc trong một chuỗi vừa chuyển thành ca bệnh.
2. **Tách biệt phân loại ca bệnh và trạng thái theo dõi người tiếp xúc:** Phân loại ca (`suspected`, `probable`, `confirmed`, `discarded`) độc lập với trạng thái theo dõi tiếp xúc (`active`, `completed`, `lost_to_followup`, `converted_to_case`, `rejected`).
3. **Cấp F (F0, F1, F2, ..., Fn) là bậc đồ thị động:** Được tính bằng thuật toán BFS từ một ca gốc (root case) đang chọn trên đồ thị, tuyệt đối không lưu cứng thành nhãn cố định trên hồ sơ cá nhân.
4. **Bậc đồ thị không đồng nghĩa thế hệ lây truyền:** Việc một nút nằm ở mức F1 hay F2 chỉ phản ánh độ dài đường đi trên đồ thị quan hệ tại thời điểm duyệt, không khẳng định chuỗi truyền bệnh sinh học.
5. **Hỗ trợ đa nguồn phơi nhiễm, truy vết xuôi & ngược, sự kiện chung, chiều lây truyền không xác định:** Một người có thể có nhiều bản ghi `exposures`; hỗ trợ đánh dấu `unknown_direction`.
6. **Không tự động kết luận lây nhiễm hoặc tiếp xúc gần chỉ dựa trên GIS:** Trùng lặp không gian-thời gian chỉ tạo **ứng viên phơi nhiễm** (`pending_review` / `uncertain`), bắt buộc phải qua điều tra viên dịch tễ thẩm định trước khi trở thành bản ghi phơi nhiễm đã xác minh (`verified`).
7. **Bảo toàn lịch sử thay đổi phân loại và phiên bản quy tắc:** Mọi thay đổi phân loại ca, ghi đè thời hạn theo dõi, hoặc kích hoạt quy tắc đều ghi nhận phiên bản quy tắc và nhật ký kiểm toán.

## 4. Phạm vi MVP (Milestone 1) & Các mô-đun đầy đủ
Toàn bộ 18 mô-đun được thiết kế thống nhất trong kiến trúc monolith mô-đun:
1. Xác thực & phân quyền theo vai trò + phạm vi đơn vị (`RBAC` + `organization_id`).
2. Quản lý tổ chức & địa bàn hành chính (Tỉnh/TP, Quận/Huyện, Phường/Xã với ranh giới PostGIS).
3. Quản lý danh mục bệnh & bộ quy tắc dịch tễ có phiên bản (phân biệt `draft` / `approved` / `retired`).
4. Quản lý ổ dịch (`outbreaks`).
5. Sổ đăng ký người & ca bệnh (`persons`, `cases`, phát hiện trùng lặp ứng viên).
6. Phiếu điều tra ca bệnh (`investigations`).
7. Kết quả xét nghiệm (`lab_results`).
8. Địa điểm & lịch sử di chuyển (`locations`, `location_visits`).
9. Sổ đăng ký phơi nhiễm & người tiếp xúc (`exposures`).
10. Theo dõi người tiếp xúc & giám sát hằng ngày (`contact_followups`, `daily_monitoring`, tự động tính lại hạn theo dõi khi có phơi nhiễm lặp lại).
11. Không gian làm việc GIS 3 khung đồng bộ (`GIS Investigation Workspace`).
12. Đồ thị quan hệ dịch tễ tương tác (`Cytoscape.js` với BFS F0..Fn).
13. Dòng thời gian ca bệnh & ổ dịch (`Timeline` + thanh trượt thời gian trên bản đồ).
14. Phát hiện ứng viên phơi nhiễm không gian-thời gian bằng PostGIS.
15. Phân tích cụm ca tiềm năng (gom cụm không gian-thời gian & điểm phơi nhiễm chung ở mức hỗ trợ điều tra).
16. Nhiệm vụ & cảnh báo (`tasks`, `alerts`).
17. Bảng điều khiển dịch tễ (`Apache ECharts`, tách dữ liệu phi định danh khỏi PII).
18. Nhật ký kiểm toán (`audit_logs`) & báo cáo tổng hợp có kiểm soát xuất dữ liệu.

## 5. Giả định & Câu hỏi mở cần làm rõ khi đưa vào vận hành thực tế
### Giả định (Assumptions)
- **A1 (Bản đồ nền):** Hệ thống sử dụng cấu hình provider bản đồ nền (mặc định kiểu vectơ/tile OSM hoặc tile nội bộ cấu hình qua biến môi trường `VITE_BASEMAP_STYLE_URL`). Không gửi địa chỉ bệnh nhân hay truy vấn tìm kiếm có PII ra nhà cung cấp geocoding bên thứ ba.
- **A2 (Dữ liệu địa giới hành chính):** Trong giai đoạn DEMO, hệ thống cung cấp ranh giới tổng hợp/hư cấu dạng GeoJSON cho các đơn vị hành chính mô phỏng tại Việt Nam; khi triển khai thực tế sẽ nạp shapefile/GeoJSON chuẩn của Cục Đo đạc, Bản đồ hoặc Tổng cục Thống kê.
- **A3 (Chế độ DEMO):** Khi khởi chạy với biến `DEMO_MODE=true`, mọi màn hình bắt buộc hiển thị biểu ngữ `DEMO — DỮ LIỆU TỔNG HỢP HƯ CẤU`.

### Câu hỏi mở (Unresolved Questions)
- **Q1:** Đơn vị triển khai sử dụng máy chủ tile bản đồ ngoại tuyến nội bộ hay dịch vụ tile được Bộ Y tế/Sở Y tế phê duyệt?
- **Q2:** Quy trình kết nối hệ thống xét nghiệm (LIS) và báo cáo ca bệnh Thông tư 54/2015/TT-BYT trong giai đoạn sau có yêu cầu chuẩn HL7 FHIR hay API riêng?
- **Q3:** Chính sách lưu trữ dữ liệu (`retention`) cụ thể theo từng nhóm bệnh (bao lâu ẩn danh hóa hoặc lưu trữ lạnh)?
