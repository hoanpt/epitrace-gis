# Kiến trúc Hệ thống — EpiTrace GIS (ARCHITECTURE)

## 1. Kiến trúc tổng thể: Monolith Mô-đun (Modular Monolith)
Tuân thủ nguyên tắc khởi đầu bằng **Modular Monolith** để đảm bảo tính toàn vẹn giao dịch (ACID) giữa hồ sơ y tế, không gian GIS, đồ thị phơi nhiễm và nhật ký kiểm toán, đồng thời dễ dàng triển khai và vận hành trên **Coolify** bằng **Docker Compose**.

```
                        +----------------------------------+
                        |      Coolify / Reverse Proxy     |
                        +----------------+-----------------+
                                         | HTTP(S)
                                         v
                        +----------------------------------+
                        |  Frontend Service (Nginx + SPA)  |
                        |  React + TypeScript + Vite       |
                        |  - Static UI (/ )                |
                        |  - Proxy (/api -> backend:8000)  |
                        +----------------+-----------------+
                                         | Internal Docker Network
                                         v
                        +----------------------------------+
                        |   Backend Service (FastAPI)      |
                        |   Modular Monolith (Python 3.12) |
                        |   - auth & rbac                  |
                        |   - orgs & admin_areas           |
                        |   - diseases & rule_engine       |
                        |   - outbreaks, persons, cases    |
                        |   - investigations & labs        |
                        |   - locations, visits, events    |
                        |   - exposures & followups        |
                        |   - graph_engine (BFS F0..Fn)    |
                        |   - spatial_temporal (PostGIS)   |
                        |   - tasks, alerts, dashboard     |
                        |   - audit & guarded exports      |
                        +----------------+-----------------+
                                         | SQLAlchemy + GeoAlchemy2
                                         v
                        +----------------------------------+
                        |  Database Service                |
                        |  PostgreSQL 16 + PostGIS 3.4     |
                        |  - public schema (domain)        |
                        |  - pii schema (protected PII)    |
                        +----------------------------------+
```

## 2. Tổ chức mô-đun Backend (`backend/app/`)
- `core/`: Cấu hình (`config.py`), bảo mật JWT/Argon2-bcrypt/mã hóa trường nhạy cảm (`security.py`), kết nối CSDL (`database.py`), xử lý múi giờ `Asia/Ho_Chi_Minh` (`timezone.py`), audit middleware/service (`audit.py`).
- `models/`: Định nghĩa bảng SQLAlchemy + GeoAlchemy2 tách biệt schema `pii` và `public`, hỗ trợ chỉ mục PostGIS (`GIST`) và tương thích kiểm thử đa ngữ cảnh.
- `schemas/`: Pydantic v2 schemas cho request/response, OpenAPI tiếng Việt rõ ràng.
- `modules/`:
  - `auth/`: Đăng nhập, thông tin phiên, quản lý người dùng, vai trò, quyền.
  - `organizations/`: Đơn vị y tế (CDC, TTYT) và cây địa bàn hành chính (`administrative_areas`).
  - `rules/`: Quản lý bệnh (`diseases`), phiên bản quy tắc (`disease_rule_versions`), phê duyệt quy tắc, ghi đè có lý do.
  - `outbreaks/`: Quản lý ổ dịch, gắn quy tắc đã phê duyệt.
  - `registry/`: Quản lý `persons` (PII tách riêng), `cases`, chuyển đổi từ người tiếp xúc thành ca bệnh, phát hiện trùng lặp hồ sơ.
  - `clinical/`: Phiếu điều tra (`investigations`), kết quả xét nghiệm (`lab_results`).
  - `gis/`: Địa điểm (`locations`), lịch sử di chuyển (`location_visits`), sự kiện (`events`, `event_participants`), GeoJSON phục vụ MapLibre (có kiểm soát quyền truy cập bản đồ).
  - `tracing/`: Phơi nhiễm (`exposures`), giả thuyết lây truyền (`transmission_hypotheses`), theo dõi 21 ngày (`contact_followups`, `daily_monitoring`), tự động tính lại hạn theo dõi khi có phơi nhiễm lặp lại.
  - `analysis/`:
    - `graph_service.py`: Duyệt đồ thị BFS động tính F0..Fn, lọc theo ổ dịch, bệnh, cửa sổ thời gian, trạng thái xác minh, hỗ trợ chu trình, đa nguồn, sự kiện chung.
    - `spatial_temporal_service.py`: Truy vấn giao thoa không gian-thời gian (PostGIS `ST_DWithin` / bán kính bất định + cửa sổ thời gian + thời gian tồn lưu + kiểm tra `sublocation`/phòng), trả về bằng chứng và lý do, xử lý dữ liệu khuyết thiếu thành `uncertain`.
    - `cluster_service.py`: Gom cụm không gian-thời gian và điểm phơi nhiễm chung ở mức gợi ý phân tích.
  - `workflow/`: Nhiệm vụ (`tasks`), cảnh báo (`alerts`), dashboard thống kê phi định danh (`dashboard`), xuất báo cáo kiểm soát (`exports`).

## 3. Kiến trúc Frontend (`frontend/src/`)
- **React 18 + TypeScript + Vite**
- **Tailwind CSS + shadcn/ui-style primitives** (Radix UI primitives + class-variance-authority + lucide-react icons).
- **Không gian làm việc 3 khung đồng bộ (`GISWorkspacePage`):**
  - Trái: Bộ lọc bệnh, ổ dịch, địa bàn hành chính, danh sách ca bệnh & người tiếp xúc, tìm kiếm.
  - Giữa: Bản đồ tương tác **MapLibre GL JS** (chuyển lớp: vị trí ca bệnh, vị trí người tiếp xúc, điểm phơi nhiễm, sự kiện, chuỗi di chuyển báo cáo, ranh giới hành chính, bản đồ nhiệt), thanh trượt & phát lại dòng thời gian (`Time Slider`), chọn tọa độ thủ công trên bản đồ.
  - Phải: Chi tiết hồ sơ ca bệnh / người tiếp xúc đang chọn, dòng thời gian điều tra, danh sách phơi nhiễm, mạng lưới tiếp xúc thu gọn, nhiệm vụ được giao, thao tác thẩm định (`Xác minh` / `Từ chối` / `Đánh dấu chưa chắc chắn`).
- **Đồ thị quan hệ dịch tễ (`GraphPage`):** **Cytoscape.js** kết hợp điều khiển chọn ca gốc F0, độ sâu `1..N`, lọc trạng thái xác minh, chú giải rõ cạnh xác minh / chờ duyệt / giả thuyết / từ chối / không rõ chiều.
- **Biểu đồ & Dashboard (`DashboardPage`):** **Apache ECharts** hiển thị đường cong dịch (Epi Curve), tỷ lệ tuân thủ theo dõi 21 ngày, phân bố phân loại ca, cảnh báo và cụm tiềm năng (chỉ dùng dữ liệu tổng hợp phi định danh).
- **Đồng bộ trạng thái toàn cục:** `SelectionContext` / URL search params đồng bộ ID cá nhân / ca bệnh đang chọn giữa Bản đồ, Đồ thị, Danh sách ca và Dòng thời gian.

## 4. Triển khai Coolify (Docker Compose)
- File `docker-compose.yml` tại thư mục gốc định nghĩa 3 dịch vụ: `db` (`postgis/postgis:16-3.4-alpine`), `backend`, `frontend`.
- Giao tiếp nội bộ qua mạng Docker riêng; `frontend` (Nginx) lắng nghe cổng `80` (ánh xạ `${APP_PORT:-8080}:80` cho chạy cục bộ và tương thích ngược với Coolify reverse proxy), chuyển tiếp `/api/*` sang `http://backend:8000`.
- Không sử dụng bind-mount mã nguồn ở môi trường production Coolify; mọi dữ liệu bền vững lưu tại named volume `pgdata`.
- Chạy migration `alembic upgrade head` tự động khi container `backend` khởi động (`entrypoint.sh`).
