#!/bin/sh
set -e

echo "[EpiTrace GIS] Running Alembic database migrations..."
alembic upgrade head

if [ "${SEED_DEMO_DATA}" = "true" ]; then
  echo "[EpiTrace GIS] Ensuring deterministic DEMO dataset is seeded..."
  python -m app.seed_demo
fi

echo "[EpiTrace GIS] Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
