# Kế hoạch Triển khai Theo Giai đoạn — EpiTrace GIS (IMPLEMENTATION_PLAN)

## Giai đoạn 0: Tài liệu kiến trúc & Thiết kế (Hoàn tất trước khi viết mã)
- Tạo đủ 8 tài liệu chuẩn trong `docs/`.
- Xác định rõ nguồn tham chiếu quy tắc Mpox (QĐ 2265/QĐ-BYT, WHO 27/11/2024, WHO 2025, Go.Data).

## Giai đoạn 1: Hạ tầng Docker Compose (Coolify-ready) & Khung dự án
- Khởi tạo cấu trúc `backend/`, `frontend/`, `docker-compose.yml`, `.env.example`.
- Thiết lập FastAPI, SQLAlchemy 2.0, GeoAlchemy2, Alembic, cấu hình PostGIS và cơ chế múi giờ `Asia/Ho_Chi_Minh` + mã hóa PII.
- Chạy migration Alembic khởi tạo schema `pii` và toàn bộ 24 bảng.

## Giai đoạn 2: Dịch vụ cốt lõi, Phân quyền & Quy tắc bệnh
- Xây dựng module Auth/RBAC + Organization isolation + Audit logging.
- Xây dựng Disease & Versioned Rule Engine (phân biệt `draft` vs `approved`, quy tắc Mpox 21 ngày, ghi đè có lý do).
- Xây dựng Registry (`persons`, `pii.person_identities`, `cases`, phát hiện trùng lặp, chuyển đổi tiếp xúc -> ca bệnh, `investigations`, `lab_results`).

## Giai đoạn 3: Không gian GIS, Phơi nhiễm, Đồ thị BFS & Phân tích Không gian-Thời gian
- Xây dựng `locations`, `location_visits`, `events`, `event_participants`.
- Xây dựng `exposures`, `contact_followups`, `daily_monitoring` (tự động tính lại hạn 21 ngày khi phơi nhiễm lặp lại, leo thang cảnh báo khi có triệu chứng).
- Xây dựng `graph_service` (BFS động F0..Fn, chu trình, lọc, kiểu cạnh).
- Xây dựng `spatial_temporal_service` (PostGIS + time-interval + sublocation + uncertainty + environmental persistence) và `cluster_service`.
- Xây dựng `seed_demo.py` tạo bộ dữ liệu DEMO đầy đủ 12 ca, 40 người tiếp xúc, 30 địa điểm hư cấu và đầy đủ các kịch bản đặc biệt.

## Giai đoạn 4: Kiểm thử Backend toàn diện (Pytest)
- Viết và chạy toàn bộ 14 nhóm kiểm thử bắt buộc trong `TEST_PLAN.md` + chạy migration kiểm tra.

## Giai đoạn 5: Giao diện Tiếng Việt (React + TypeScript + Tailwind + MapLibre + Cytoscape + ECharts)
- Xây dựng hệ thống giao diện tiếng Việt mặc định, biểu ngữ `DEMO` rõ ràng trên mọi màn hình khi chạy dữ liệu tổng hợp.
- Trang Đăng nhập, Dashboard tổng hợp (ECharts), Không gian GIS 3 khung đồng bộ (MapLibre GL JS + thanh trượt thời gian + chọn điểm thủ công + panel chi tiết & thẩm định), Đồ thị quan hệ dịch tễ (Cytoscape.js với BFS F0..Fn), Quản lý Ca bệnh & Điều tra, Quản lý Người tiếp xúc & Theo dõi 21 ngày, Phân tích Không gian-Thời gian & Cụm ca, Quy tắc Bệnh & Phê duyệt, Nhật ký Kiểm toán & Báo cáo.

## Giai đoạn 6: Kiểm thử Frontend (Vitest + Build) & Hoàn thiện README Coolify
- Chạy `vitest` kiểm thử các thành phần và logic giao diện, `npm run build` kiểm tra TypeScript/Vite sạch lỗi, kiểm tra cấu hình Playwright và hoàn thiện `README.md` với hướng dẫn chạy Docker Compose & triển khai trên Coolify, cùng danh sách tài khoản DEMO.
