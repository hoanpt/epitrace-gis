#!/bin/sh
set -e

echo "[EpiTrace GIS] Waiting for PostgreSQL TCP readiness..."
python - <<'PY'
import os, time
from sqlalchemy import create_engine, text

url = os.environ.get("DATABASE_URL")
if url:
    for i in range(30):
        try:
            eng = create_engine(url, pool_pre_ping=True)
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            print("[EpiTrace GIS] Database connection ready.")
            break
        except Exception as exc:
            print(f"[EpiTrace GIS] Waiting for DB ({i+1}/30): {exc}")
            time.sleep(1)
    else:
        raise SystemExit("Database did not become ready in time.")
PY

echo "[EpiTrace GIS] Running Alembic database migrations..."
alembic upgrade head

if [ "${SEED_DEMO_DATA}" = "true" ]; then
  echo "[EpiTrace GIS] Ensuring deterministic DEMO dataset is seeded..."
  python -m app.seed_demo
fi

echo "[EpiTrace GIS] Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
