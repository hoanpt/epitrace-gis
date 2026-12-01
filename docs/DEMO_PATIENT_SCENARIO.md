# Kịch bản Dữ liệu Bệnh nhân Giả định tại TP. Đà Nẵng (4 Cấp độ Phức tạp) — EpiTrace GIS

> **Lưu ý:** Toàn bộ nhân vật, địa chỉ, số điện thoại và tọa độ trên địa bàn **TP. Đà Nẵng** (Hải Châu, Thanh Khê, Sơn Trà, Ngũ Hành Sơn, Hòa Vang) dưới đây là **dữ liệu giả định hư cấu 100%** để minh họa cách hệ thống kiểm tra ràng buộc và vận hành từ mức cơ bản đến phức tạp toàn trình.

---

## Mức 1 (Cơ bản): Chuỗi 1-1, Lộ trình Báo cáo vs Suy diễn & Theo dõi 21 ngày
- **Nhân vật giả định:** `BN-A` (*Nguyễn Minh Khoa*, Nam, 1994, `ORG-DN`) khởi phát `2026-11-10T08:00:00+07:00`, PCR MPXV dương tính (`Ct = 22.4`); `TX-B` (*Trần Gia Bảo*, Nam, 1996) cùng khám tại `LOC-1` (*Phòng khám Đa khoa Sông Hàn — Phòng Khám 02*, Quận Hải Châu) lúc `09:30–10:15`.
- **Vận hành & Ràng buộc:**
  - PII (họ tên, CCCD, SĐT) tách sang `pii.person_identities` và mã hóa Fernet.
  - Lộ trình báo cáo (`is_inferred: false`) vẽ nét liền xanh; lộ trình suy diễn (`is_inferred: true`) vẽ nét đứt tím.
  - Khi điều tra viên bấm **Xác minh**, `contact_followups` được tạo với hạn `2026-12-02T23:59:59+07:00` (+21 ngày theo `Asia/Ho_Chi_Minh`).

## Mức 2 (Trung bình): Sự kiện chung, Đa nguồn phơi nhiễm, Phơi nhiễm lặp lại & Trùng lặp
- **Nhân vật giả định:** Hội thảo Cầu Rồng (`SK-0001`, Hải Châu) kết nối nhiều ca/tiếp xúc; `TX-C` (*Lê Thị Thảo*, Nữ, 1992, Thanh Khê) có 2 lần phơi nhiễm hợp lệ từ 2 nguồn khác nhau (`2026-11-12` và `2026-11-18`). Đồng thời có hồ sơ nhập trùng họ tên + năm sinh.
- **Vận hành & Ràng buộc:**
  - Một người giữ nhiều bản ghi `exposures` độc lập.
  - Phơi nhiễm `verified` thứ hai muộn hơn (`18/11`) tự động **đặt lại hạn theo dõi 21 ngày** thành `2026-12-09T23:59:59+07:00` và ghi `FOLLOWUP_DEADLINE_RECALCULATED`.
  - Hồ sơ trùng họ tên + năm sinh tự gắn `duplicate_status = "suspected"` để rà soát thủ công.

## Mức 3 (Nâng cao): Chu trình đồ thị, Chiều không rõ, Khác phòng & Dữ liệu khuyết thiếu
- **Nhân vật giả định:** Nhóm 3 ca tại Sơn Trà & Hải Châu tạo chu trình `A -> B -> C -> A` với 1 cạnh có `directionality = "unknown"`; ca `MPX-0007` đánh dấu `unknown_source_flag = true`; `TX-D` (*Phạm Quốc Huy*, Nam, 1989) đến cùng *Khách sạn Mỹ Khê* (`LOC-3`, Sơn Trà) nhưng ở `Phòng 605` (khác `Phòng 304`), và có 1 lượt đến quán cà phê bờ sông Hàn chỉ nhớ ngày (`time_precision = "day_only"`, thiếu `departed_at`).
- **Vận hành & Ràng buộc:**
  - Đồ thị BFS xử lý chu trình không lặp vô tận và phân biệt nét đứt cho chiều không rõ.
  - PostGIS phát hiện `sublocation_conflict` (cùng tòa nhà nhưng khác phòng) và lưu lý do khi bị từ chối (`previously_rejected`).
  - Dữ liệu thiếu giờ (`day_only`) buộc trả về `uncertain` kèm danh sách bằng chứng còn thiếu, không tự kết luận âm hay dương tính.

## Mức 4 (Toàn trình): Leo thang triệu chứng, Chuyển đổi thành Ca, Phân tách đơn vị & Kiểm toán
- **Tình huống:** Ngày `16/11`, `TX-B` ghi nhận `daily_monitoring` có `temperature_c = 38.8°C`. Điều tra viên chuyển `TX-B` thành ca bệnh xác định. Trong khi đó, nhân viên cụm giám sát độc lập Hòa Vang (`ORG-HV`, `dieutravien_hv`) hoặc tài khoản `viewer` (`giam_sat_dn`) thử truy cập dữ liệu `ORG-DN` hoặc xuất `linelist`.
- **Vận hành & Ràng buộc:**
  - Nhiệt độ `>= 38.5°C` tự bật `escalation_flag = true`, tạo `Alert` khẩn và `Task` đánh giá ca nghi ngờ.
  - `convert-to-case` chuyển `monitoring_status = "converted_to_case"`, tạo ca mới giữ nguyên `person_id` và **bảo toàn toàn bộ `exposures` cũ** (bấm lần 2 bị chặn `400`).
  - Đổi ca gốc BFS sang `TX-B` khiến `TX-B` thành `F0`, `BN-A` thành `F1` (chứng minh F-level là động).
  - Truy cập khác đơn vị (`ORG-HV` -> `ORG-DN`) hoặc `viewer` gọi `/gis/workspace` hay `/reports/export?scope=linelist` đều bị chặn `403 Forbidden` và ghi vào `audit_logs`.
