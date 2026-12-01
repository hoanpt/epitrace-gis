# Kịch bản Dữ liệu Bệnh nhân Giả định & Vận hành Hệ thống — EpiTrace GIS

> **Lưu ý:** Toàn bộ nhân vật, địa chỉ, số điện thoại và tọa độ dưới đây là **dữ liệu giả định hư cấu 100%** để minh họa cách hệ thống kiểm tra ràng buộc và vận hành từ đầu đến cuối theo quy trình dịch tễ Mpox (QĐ `2265/QĐ-BYT`, WHO `27/11/2024`).

---

## 1. Bộ dữ liệu bệnh nhân giả định (4 người · 3 địa điểm · 1 sự kiện)

### Nhóm cá nhân (`persons` + `pii.person_identities`)
| Mã giả định | Họ tên (Lưu ở schema `pii`) | Giới tính / Năm sinh | Địa bàn / Đơn vị | Vai trò trong kịch bản |
|---|---|---|---|---|
| **BN-A** | Nguyễn Minh Khoa *(Giả định)* | Nam / 1994 | Quận 1 (`ORG-HCM`) | **Ca bệnh chỉ điểm (`F0` khi chọn làm gốc)** — Đã xác định PCR (+) |
| **TX-B** | Trần Gia Bảo *(Giả định)* | Nam / 1996 | Quận 1 (`ORG-HCM`) | Tiếp xúc trực tiếp tại Phòng khám -> Có triệu chứng ngày 5 -> **Chuyển thành ca bệnh** |
| **TX-C** | Lê Thị Thảo *(Giả định)* | Nữ / 1992 | Quận 3 (`ORG-HCM`) | Tiếp xúc gián tiếp qua **sự kiện chung**, sau đó **phơi nhiễm lặp lại** -> Reset hạn 21 ngày |
| **TX-D** | Phạm Quốc Huy *(Giả định)* | Nam / 1989 | Quận 1 (`ORG-HCM`) | Đến cùng Khách sạn với BN-A nhưng **khác tầng/phòng** + 1 lượt **thiếu giờ (`day_only`)** |

### Địa điểm giả định (`locations`)
| Mã | Tên địa điểm | Loại | Khu vực phụ (`sublocation`) | Tọa độ (WGS84) | Độ chính xác |
|---|---|---|---|---|---|
| **LOC-1** | Phòng khám Đa khoa Hoàng Hoa *(Giả định)* | `clinic` | `Phòng Khám 02` | `10.7769, 106.7009` | `building` (25m) |
| **LOC-2** | Trung tâm Sinh hoạt Cộng đồng *(Giả định)* | `venue` | `Hội trường A` | `10.7812, 106.6950` | `building` (30m) |
| **LOC-3** | Khách sạn Ánh Trăng *(Giả định)* | `hotel` | `Phòng 302` | `10.7790, 106.7035` | `building` (20m) |

---

## 2. Luồng vận hành từng bước & Ràng buộc được kích hoạt

### Bước 1: Đăng ký người (`POST /api/v1/persons`)
- Cán bộ `dieutravien_hcm` nhập hồ sơ **BN-A**:
  ```json
  {
    "full_name": "Nguyễn Minh Khoa (Giả định)",
    "sex": "male",
    "birth_year": 1994,
    "national_id": "079094000999",
    "phone": "0909000999",
    "address_detail": "Số 10 Đường Giả Định, Quận 1",
    "provenance": "field_investigation"
  }
  ```
- **Ràng buộc & Vận hành:**
  - `sex` chỉ chấp nhận `male | female | other | unknown`; `birth_year` phải nằm trong `1900..2026`.
  - `national_id` và `phone` được mã hóa **Fernet** trước khi lưu vào `pii.person_identities`. Bảng `public.persons` chỉ giữ `person_code` (`NG-0053`), `anonymous_code`, `age_group` (`18-29`).
  - Nếu nhập lại người cùng `full_name` + `birth_year` trong cùng `organization_id`, hệ thống tự động gắn `duplicate_status = "suspected"` (không tự gộp hồ sơ).

### Bước 2: Khởi tạo đợt ca bệnh & Xét nghiệm (`POST /api/v1/cases`, `POST /lab-results`, `PATCH /classification`)
- Tạo ca bệnh cho **BN-A** trong ổ dịch `OD-MPX-HCM-2026` (đang gắn quy tắc `mpox-v1.1-operational` ở trạng thái `approved`):
  ```json
  {
    "person_id": "<id_BN_A>",
    "outbreak_id": "<id_OD_MPX_HCM_2026>",
    "classification": "suspected",
    "symptom_onset_at": "2026-11-10T08:00:00+07:00",
    "symptom_onset_precision": "hour_window"
  }
  ```
- **Ràng buộc & Vận hành:**
  - Không thể gắn ổ dịch với quy tắc `draft` (chặn `400`).
  - Mỗi cá nhân chỉ có tối đa 1 đợt ca bệnh đang hoạt động (`classification != 'discarded'`) trong cùng 1 ổ dịch (chặn `409 Conflict` nếu tạo trùng).
  - Hệ thống tính cửa sổ lây nhiễm ước tính (`infectious_start_at` .. `infectious_end_at`) và ghi nhận lịch sử phân loại ban đầu.
  - Khi cán bộ xét nghiệm (`xetnghiem_hcm`) nhập Real-time PCR dương tính (`ct_value: 22.4`) và Trưởng nhóm (`truongnhom_hcm`) cập nhật phân loại sang `confirmed`, mảng `classification_history` nối thêm mục mới kèm `rule_version_id` và ghi `audit_logs`.

### Bước 3: Ghi nhận lịch sử di chuyển (`POST /api/v1/location-visits`)
- **BN-A** đi tới `LOC-1` lúc `2026-11-11T09:00:00+07:00` → `11:00:00+07:00` (`is_inferred: false`, `sublocation_detail: "Phòng Khám 02"`).
- **TX-B** đi tới `LOC-1` lúc `2026-11-11T09:30:00+07:00` → `10:15:00+07:00` (`sublocation_detail: "Phòng Khám 02"`).
- **TX-D** đi tới `LOC-3` (Khách sạn) cùng ngày `2026-11-12`, nhưng ở `Phòng 605 (Tầng khác)` (khác `Phòng 302` của BN-A), và có thêm 1 lượt đến `LOC-2` chỉ nhớ ngày (`arrived_at: "2026-11-13T00:00:00+07:00"`, `departed_at: null`, `time_precision: "day_only"`).
- **Ràng buộc & Vận hành:**
  - Nếu `departed_at < arrived_at` hoặc tọa độ ngoài `[-90..90, -180..180]`, hệ thống chặn `422`.
  - Lượt `is_inferred: true` được vẽ bằng **nét đứt màu tím** trên bản đồ MapLibre để phân biệt với lộ trình báo cáo.

### Bước 4: Phân tích Không gian-Thời gian PostGIS (`POST /api/v1/spatial-temporal/analyze`)
- Hệ thống dùng `ST_DWithin` / `ST_Distance` (PostGIS) + khoảng thời gian + `environmental_persistence_hours = 24`:
  1. **BN-A ↔ TX-B tại `LOC-1`:** Giao thoa trực tiếp cùng `Phòng Khám 02` → trả về ứng viên `pending_review` (KHÔNG tự xác nhận).
  2. **BN-A ↔ TX-D tại `LOC-3`:** Phát hiện `sublocation_conflict: true` (`Phòng 302` vs `Phòng 605`) → gắn trạng thái `uncertain`, giải thích khác phòng. Khi điều tra viên từ chối (`rejected`) kèm lý do bắt buộc, hệ thống ghi nhận `previously_rejected` để không gợi ý lặp lại.
  3. **BN-A ↔ TX-D tại `LOC-2`:** Vì `time_precision = "day_only"` và thiếu `departed_at`, hệ thống bắt buộc trả về `uncertain` kèm `missing_information`, tuyệt đối không kết luận dương/âm tính.

### Bước 5: Thẩm định phơi nhiễm & Theo dõi 21 ngày (`POST /api/v1/exposures/{id}/review`)
- Điều tra viên thẩm định cặp **BN-A → TX-B** là `verified`:
  - Tự động sinh `contact_followups` cho **TX-B** với hạn `monitoring_end_at` = `2026-11-11 + 21 ngày` = `2026-12-02T23:59:59+07:00` (chuẩn `Asia/Ho_Chi_Minh`).
- Với **TX-C**: ban đầu xác minh phơi nhiễm tại sự kiện `LOC-2` ngày `2026-11-12` (hạn `2026-12-03T23:59:59+07:00`). Đến ngày `2026-11-18`, phát hiện phơi nhiễm hợp lệ mới (`verified`) muộn hơn → hệ thống **tự động tính lại hạn theo dõi** thành `2026-11-18 + 21 ngày` = `2026-12-09T23:59:59+07:00` và ghi `FOLLOWUP_DEADLINE_RECALCULATED` vào `audit_logs`.

### Bước 6: Theo dõi hằng ngày & Chuyển tiếp xúc thành Ca bệnh (`POST /daily-monitoring`, `POST /convert-to-case`)
- Ngày `2026-11-16`, cán bộ ghi nhận `daily_monitoring` cho **TX-B** với `temperature_c: 38.8`:
  - Vì `38.8 >= 38.5`, hệ thống tự động bật `escalation_flag = true`, tạo `Alert` khẩn và `Task` đánh giá ca nghi ngờ.
- Cán bộ bấm **Chuyển thành ca (`convert-to-case`)** cho **TX-B**:
  - `contact_followups.monitoring_status` chuyển thành `converted_to_case`.
  - Tạo bản ghi `cases` mới trỏ tới `person_id` của TX-B với `converted_from_followup_id` được lưu vết.
  - **Toàn bộ bản ghi `exposures` trước đó của TX-B được giữ nguyên** (nếu bấm lại lần 2 sẽ bị chặn `400`).

### Bước 7: Đồ thị BFS động & Phân quyền bảo mật
- Khi chọn `root_case_id` = **BN-A**, đồ thị gán `BN-A = F0`, `TX-B = F1`. Khi đổi `root_case_id` = **TX-B**, `TX-B` trở thành `F0`, `BN-A` thành `F1` — chứng minh cấp F là thuộc tính duyệt đồ thị động.
- Nếu tài khoản `giam_sat_hcm` (`viewer`) cố gọi `/api/v1/gis/workspace` hoặc `/api/v1/reports/export?scope=linelist`, hoặc tài khoản `dieutravien_hn` (`ORG-HN`) cố đọc hồ sơ `BN-A` (`ORG-HCM`), hệ thống chặn `403 Forbidden` và ghi bản ghi từ chối vào `audit_logs`.
