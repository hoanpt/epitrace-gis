# EpiTrace GIS

Nền tảng hỗ trợ điều tra ca bệnh, truy vết người tiếp xúc, giám sát dịch tễ và trực quan hóa GIS bằng **Tiếng Việt** (bệnh thí điểm: **Đậu mùa khỉ / Mpox**, kiến trúc đa bệnh có phiên bản quy tắc), đóng gói sẵn sàng cho **Docker Compose** và **Coolify**.

## Tài liệu kiến trúc & quy tắc (Thư mục `docs/`)
- [docs/PRD.md](docs/PRD.md)
- [docs/EPIDEMIOLOGY_RULES.md](docs/EPIDEMIOLOGY_RULES.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)
- [docs/API_SPEC.md](docs/API_SPEC.md)
- [docs/SECURITY.md](docs/SECURITY.md)
- [docs/TEST_PLAN.md](docs/TEST_PLAN.md)
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)

## Chạy bằng Docker Compose (Khuyến nghị & Coolify)

### 1. Chạy cục bộ bằng Docker Compose
```bash
cp .env.example .env
docker compose up --build -d
```
Truy cập:
- Giao diện người dùng (Tiếng Việt): `http://localhost:8080`
- Tài liệu API OpenAPI (Swagger): `http://localhost:8080/api/docs`
- Kiểm tra sức khỏe hệ thống: `http://localhost:8080/api/v1/health`

Khi container `backend` khởi động, hệ thống tự động chạy `alembic upgrade head` và khởi tạo dữ liệu tổng hợp `DEMO` (`SEED_DEMO_DATA=true`).

### 2. Triển khai trên Coolify
1. Tạo **New Resource -> Docker Compose** trong Coolify trỏ tới repository này (`docker-compose.yml`).
2. Thiết lập các biến môi trường trong Coolify (tham khảo `.env.example`):
   - `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
   - `JWT_SECRET` (chuỗi bí mật >= 32 ký tự)
   - `FIELD_ENCRYPTION_KEY` (khóa mã hóa PII >= 32 ký tự)
   - `DEMO_MODE=true` (hoặc `false` khi vận hành chính thức, kèm `SEED_DEMO_DATA=false`)
   - `VITE_BASEMAP_STYLE_URL=offline-grid` (mặc định an toàn không gửi dữ liệu ra ngoài, hoặc URL style nội bộ được phê duyệt)
3. Gán tên miền (Domain) trong Coolify vào dịch vụ `frontend` cổng `80` (Nginx tự động phục vụ SPA và chuyển tiếp `/api/*` sang `backend:8000`). File `docker-compose.yml` dùng `expose: ["80"]` nên không xung đột cổng host trên Coolify, còn chạy cục bộ `docker compose up` sẽ tự động dùng `docker-compose.override.yml` ánh xạ `${APP_PORT:-8080}:80`.

## Tài khoản DEMO mặc định — Địa bàn TP. Đà Nẵng (Mật khẩu: `Demo@12345`)
| Tên đăng nhập | Vai trò | Đơn vị | Mục đích kiểm thử |
|---|---|---|---|
| `truongnhom_dn` | Trưởng nhóm dịch tễ | CDC Đà Nẵng | Phê duyệt quy tắc bệnh, thẩm định phơi nhiễm, ghi đè thời hạn |
| `dieutravien_dn` | Điều tra viên dịch tễ | CDC Đà Nẵng | Điều tra ca, GIS 3 khung, theo dõi 21 ngày, chuyển tiếp xúc thành ca |
| `xetnghiem_dn` | Cán bộ xét nghiệm | CDC Đà Nẵng | Nhập kết quả Real-time PCR |
| `giam_sat_dn` | Giám sát tổng hợp (Viewer) | CDC Đà Nẵng | Chỉ xem Dashboard phi định danh; bị chặn PII, GIS chi tiết & xuất linelist |
| `dieutravien_hv` | Điều tra viên dịch tễ | TTYT Hòa Vang (Đà Nẵng) | Kiểm thử cách ly dữ liệu theo đơn vị độc lập |
| `admin` | Quản trị hệ thống | Sở Y tế Đà Nẵng | Toàn quyền và xem nhật ký kiểm toán `audit_logs` |

## Phát triển cục bộ & Chạy kiểm thử tự động

### Backend (FastAPI + Pytest + Alembic)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
pytest -v
```

### Frontend (React + Vite + Vitest + Build)
```bash
cd frontend
npm install
npm run test
npm run build
```

### Chạy Backend + Frontend trực tiếp (Dev Mode)
```bash
# Terminal 1 (Backend với SQLite dev hoặc PostgreSQL)
cd backend
uvicorn app.main:app --reload --port 8000

# Terminal 2 (Frontend Vite dev proxy /api -> :8000)
cd frontend
npm run dev
```
