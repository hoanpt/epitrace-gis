# Quy tắc Dịch tễ học & Nguồn Tham chiếu (EPIDEMIOLOGY_RULES)

> **Nguyên tắc tối thượng:** Không tự bịa đặt quy tắc dịch tễ. Mọi tham số đều trích nguồn cụ thể và phân biệt rạch ròi giữa **Quy tắc Dự thảo (`draft`)** và **Quy tắc Vận hành Đã phê duyệt (`approved`)**.

## 1. Danh mục tài liệu tham chiếu chính thức
1. **[VN-2265]** Bộ Y tế Việt Nam — *Quyết định số 2265/QĐ-BYT ngày 22 tháng 8 năm 2022* về việc ban hành "Hướng dẫn tạm thời giám sát và phòng, chống bệnh Đậu mùa khỉ".
2. **[WHO-MPOX-2024]** Tổ chức Y tế Thế giới (WHO) — *Surveillance, case investigation and contact tracing for mpox: Interim guidance*, 27 November 2024 (`WHO/HQ/EMC/SUR/2024.1`, mã B09169: https://www.who.int/publications/i/item/B09169).
3. **[WHO-CT-2025]** Tổ chức Y tế Thế giới (WHO) — *WHO guideline on contact tracing*, 2025 (ISBN `9789240102965`: https://www.who.int/publications/i/item/9789240102965).
4. **[WHO-GODATA]** Tổ chức Y tế Thế giới (WHO) — *Go.Data* outbreak investigation & contact tracing data model (https://github.com/WorldHealthOrganization/godata và https://worldhealthorganization.github.io/godata/).

---

## 2. Bộ quy tắc Đậu mùa khỉ (Mpox) — Phiên bản cấu hình trong hệ thống

### Phân biệt trạng thái Dự thảo (`draft`) và Phê duyệt (`approved`)
- Theo yêu cầu thiết kế (Mục 10 Master Prompt): Hệ thống cung cấp **quy tắc dự thảo (`draft`)** cho Mpox sử dụng cửa sổ **21 ngày** điều tra nguồn lây và theo dõi người tiếp xúc theo hướng dẫn của Việt Nam (`2265/QĐ-BYT`) và WHO (`27/11/2024`).
- Trong sản phẩm vận hành thực tế, quy tắc `draft` **không được tự động kích hoạt** cho đến khi người có thẩm quyền (`epidemiologist_lead`) thực hiện thao tác phê duyệt (`approve`) và ghi nhận nhật ký kiểm toán.
- Trong tập dữ liệu **DEMO**, hệ thống có đồng thời:
  - Phiên bản `mpox-v1.0-draft` (trạng thái `draft`, giữ nguyên ở trạng thái chờ phê duyệt để kiểm thử quy trình phê duyệt).
  - Phiên bản `mpox-v1.1-operational` (trạng thái `approved`, được phê duyệt bởi tài khoản trưởng nhóm dịch tễ mẫu cho ổ dịch DEMO, tham chiếu `2265/QĐ-BYT` & `WHO-MPOX-2024`) để phục vụ các chức năng tính toán trên giao diện DEMO, kèm khả năng tạo phiên bản `draft` mới và nâng cấp/chuyển đổi phiên bản có ghi nhận lịch sử.

---

### 2.1. Định nghĩa ca bệnh (Case Definitions)
| Phân loại | Tiêu chuẩn theo [VN-2265] & [WHO-MPOX-2024] | Ghi chú nguồn & ánh xạ |
|---|---|---|
| **Ca bệnh nghi ngờ (`suspected`)** | (1) Phát ban cấp tính dạng mụn nước/mụn mủ hoặc tổn thương niêm mạc/hạch bạch huyết không giải thích được bằng bệnh phát ban phổ biến khác (thủy đậu, sởi, herpes, giang mai...) kèm >=1 triệu chứng toàn thân (sốt > 38,5°C, đau đầu, nổi hạch, đau cơ, đau lưng, mệt mỏi) **HOẶC** (2) Người có tiếp xúc với ca có thể/xác định trong vòng **21 ngày** trước khởi phát và có triệu chứng toàn thân cấp tính kể trên kể cả khi chưa nổi ban. | [VN-2265] định nghĩa ca nghi ngờ dựa trên lâm sàng + yếu tố dịch tễ 21 ngày; [WHO-MPOX-2024] bổ sung nhánh ca tiếp xúc có triệu chứng tiền triệu chưa nổi ban. |
| **Ca bệnh có thể (`probable`)** | Người có phát ban cấp tính, tổn thương niêm mạc hoặc nổi hạch **VÀ** có mối liên hệ dịch tễ với ca bệnh có thể hoặc xác định trong vòng **21 ngày** trước khi khởi phát triệu chứng. | [WHO-MPOX-2024]. |
| **Ca bệnh xác định (`confirmed`)** | Ca bệnh có kết quả xét nghiệm sinh học phân tử **Real-time PCR dương tính** với MPXV (hoặc OPXV trong ổ dịch đã xác nhận MPXV và không lưu hành orthopoxvirus khác theo [WHO-MPOX-2024]). | [VN-2265] & [WHO-MPOX-2024]. |
| **Loại trừ (`discarded`)** | Kết quả xét nghiệm PCR âm tính hợp lệ và đánh giá lâm sàng/dịch tễ loại trừ Mpox bởi cán bộ chuyên môn. | [WHO-MPOX-2024]. |

---

### 2.2. Cửa sổ điều tra nguồn lây & Thời kỳ lây nhiễm
| Tham số | Giá trị cấu hình | Cơ sở tham chiếu |
|---|---|---|
| `incubation_min_days` | 5 ngày (thường 6–13 ngày) | [VN-2265] (5–21 ngày) |
| `incubation_max_days` / `source_investigation_window_days` | **21 ngày** trước ngày khởi phát triệu chứng | [VN-2265], [WHO-MPOX-2024] |
| `infectious_period_anchor` | Bắt đầu từ ngày khởi phát triệu chứng đầu tiên (hoặc tối đa **2 ngày trước khởi phát** theo bằng chứng cập nhật [WHO-MPOX-2024] trong cấu hình mở rộng) đến khi các nốt ban đóng vảy, rụng vảy hoàn toàn và hình thành lớp da mới bên dưới. | [WHO-MPOX-2024] |
| `environmental_persistence_hours` | Cấu hình mặc định 0 giờ cho tiếp xúc không khí thoáng; **có thể cấu hình** cửa sổ tồn lưu bề mặt/vật dụng ô nhiễm (mặc định dự thảo: 24–72 giờ đối với đồ vải/bề mặt chưa khử khuẩn để gợi ý *ứng viên phơi nhiễm gián tiếp chờ thẩm định*, không tự xác nhận). | [VN-2265] (vật dụng ô nhiễm), [WHO-MPOX-2024] (contaminated items) |

> **Lưu ý minh bạch nguồn:** Thời gian tồn lưu môi trường (environmental persistence) không có ngưỡng giờ cố định chung trong [VN-2265]; do đó mọi gợi ý phát hiện phơi nhiễm gián tiếp qua bề mặt chỉ được đánh dấu `uncertain / pending_review` kèm lý do và yêu cầu điều tra viên thẩm định.

---

### 2.3. Tiêu chí tiếp xúc gần & Phân loại phơi nhiễm
Tham chiếu [VN-2265] và [WHO-MPOX-2024]:
- **Tiếp xúc vật lý trực tiếp (`direct_physical`):** Tiếp xúc da kề da, da-niêm mạc, miệng-niêm mạc (chạm, ôm, hôn, quan hệ tình dục).
- **Tiếp xúc gián tiếp qua vật dụng (`indirect_fomite`):** Tiếp xúc quần áo, chăn ga, khăn, đồ dùng cá nhân hoặc xử lý đồ giặt bị ô nhiễm từ ca bệnh.
- **Tiếp xúc gần mặt đối mặt kéo dài (`face_to_face`):** Nói chuyện/tiếp xúc gần mặt đối mặt kéo dài không bảo hộ, đặc biệt khi ca bệnh có tổn thương vùng miệng/mặt.
- **Phơi nhiễm nghề nghiệp/y tế (`healthcare_exposure`):** Nhân viên y tế tiếp xúc trực tiếp ca bệnh hoặc bệnh phẩm khi không sử dụng đầy đủ phương tiện phòng hộ cá nhân (PPE).
- **Lây truyền dọc (`vertical`):** Mẹ sang con qua nhau thai hoặc khi sinh.

---

### 2.4. Thời hạn & Tần suất theo dõi người tiếp xúc
| Tham số | Giá trị cấu hình | Nguồn tham chiếu |
|---|---|---|
| `followup_duration_days` | **21 ngày** kể từ lần phơi nhiễm cuối cùng có giá trị (`last_exposure_at`) | [VN-2265], [WHO-MPOX-2024] |
| `followup_frequency_hours` | **24 giờ/lần** (theo dõi triệu chứng hằng ngày) | [VN-2265], [WHO-MPOX-2024], [WHO-CT-2025] |
| **Cách ly đối với người tiếp xúc không triệu chứng** | Không bắt buộc cách ly y tế tập trung nếu hoàn toàn không có triệu chứng; tự theo dõi 21 ngày, vệ sinh tay, hạn chế tiếp xúc gần nhóm nguy cơ cao | [WHO-MPOX-2024], [WHO-CT-2025] |
| **Quy tắc đặt lại hạn theo dõi khi phơi nhiễm lặp lại** | Khi phát hiện một phơi nhiễm hợp lệ mới (`verified`) có `exposure_end_at > current last_exposure_at`, ngày kết thúc theo dõi được tính lại thành `new_last_exposure_at + 21 ngày` (theo Asia/Ho_Chi_Minh), có lưu vết lịch sử cập nhật. | [VN-2265], [WHO-MPOX-2024] |
| **Tiêu chí leo thang (`escalation_criteria`)** | Khi người tiếp xúc xuất hiện sốt > 38,5°C, nổi hạch, đau đầu, đau cơ hoặc phát ban nghi ngờ -> tạo cảnh báo ưu tiên cao, chuyển sang đánh giá phân loại ca bệnh nghi ngờ (`suspected`) và giữ nguyên toàn bộ liên kết phơi nhiễm trước đó. | [VN-2265], [WHO-MPOX-2024] |
| **Can thiệp dự phòng (Preventive review)** | Ghi nhận nhu cầu đánh giá tiêm vắc-xin dự phòng sau phơi nhiễm (PEP) / tư vấn y tế theo chỉ định chuyên môn hiện hành của cơ quan y tế (chỉ đánh dấu review, không tự kê đơn). | [WHO-MPOX-2024], [WHO-CT-2025] |
| **Tiêu chí đóng ổ dịch (`outbreak_closure_criteria`)** | Không ghi nhận ca mắc mới trong ít nhất **2 lần thời kỳ ủ bệnh tối đa (42 ngày)** kể từ ngày khởi phát / cách ly ca cuối cùng và tất cả người tiếp xúc đã hoàn tất theo dõi (nguyên tắc chung WHO cho ổ dịch truyền từ người sang người; đánh dấu cấu hình tham khảo cần trưởng nhóm phê duyệt). | [WHO-GODATA] / thông lệ giám sát WHO |

---

## 3. Quy tắc không gian - thời gian & Xử lý thiếu dữ liệu
1. **Thiếu thông tin thời gian hoặc không gian:** Nếu `location_visits` hoặc `exposures` thiếu mốc giờ chính xác (`time_precision` = `day_only` hoặc `unknown`) hoặc tọa độ ước lượng (`coordinate_accuracy` = `ward_centroid` / `approximate`), thuật toán **không được** trả về kết luận khẳng định dương tính hay loại trừ âm tính; bắt buộc trả về trạng thái `uncertain` / `pending_review` kèm danh sách bằng chứng còn thiếu.
2. **Trùng lặp không gian-thời gian không đủ điều kiện phơi nhiễm:** Nếu hai người cùng đến một địa điểm rộng (ví dụ công viên, trung tâm thương mại lớn) nhưng khác phòng/khu vực phụ (`sublocation`), hoặc không giao nhau trong cửa sổ lây nhiễm / tồn lưu, hệ thống có thể ghi nhận mức độ trùng lặp thấp hoặc đánh dấu cần rà soát và lưu lại quyết định **từ chối (`rejected`)** của điều tra viên kèm lý do để tránh gợi ý lặp lại.
3. **Ghi đè có thẩm quyền:** Điều tra viên trưởng (`epidemiologist_lead`) có quyền ghi đè thời hạn theo dõi hoặc phân loại ứng viên phơi nhiễm, bắt buộc nhập `override_reason` và lưu `rule_version_id` + `audit_logs`.
