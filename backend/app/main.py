from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import engine
from app.modules.analysis.router import router as analysis_router
from app.modules.auth.router import router as auth_router
from app.modules.gis.router import router as gis_router
from app.modules.registry.router import router as registry_router
from app.modules.rules.router import router as rules_router
from app.modules.tracing.router import router as tracing_router
from app.modules.workflow.router import router as workflow_router

settings = get_settings()

app = FastAPI(
    title="EpiTrace GIS API",
    description="Hệ thống điều tra ca bệnh, truy vết người tiếp xúc, giám sát dịch tễ và trực quan hóa GIS (Mặc định tiếng Việt).",
    version=settings.APP_VERSION,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Hệ thống"])
def root_info():
    return {
        "app": settings.APP_NAME,
        "message": "Đây là máy chủ API Backend của EpiTrace GIS. Vui lòng truy cập giao diện Web qua dịch vụ frontend (cổng 80) hoặc xem tài liệu API tại /api/docs.",
        "docs": "/api/docs",
        "health": "/api/v1/health",
    }


@app.get("/api/v1/health", tags=["Hệ thống"])
def health_check():
    db_ok = False
    postgis_version = None
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
            if conn.dialect.name == "postgresql":
                row = conn.execute(text("SELECT PostGIS_Version()")).first()
                postgis_version = row[0] if row else None
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "timezone": settings.APP_TIMEZONE,
        "demo_mode": settings.DEMO_MODE,
        "database_connected": db_ok,
        "postgis_version": postgis_version,
    }


app.include_router(auth_router, prefix="/api/v1")
app.include_router(rules_router, prefix="/api/v1")
app.include_router(registry_router, prefix="/api/v1")
app.include_router(gis_router, prefix="/api/v1")
app.include_router(tracing_router, prefix="/api/v1")
app.include_router(analysis_router, prefix="/api/v1")
app.include_router(workflow_router, prefix="/api/v1")
