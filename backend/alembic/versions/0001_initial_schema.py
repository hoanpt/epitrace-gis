"""Initial EpiTrace GIS schema with PostGIS and protected PII schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-01 21:00:00
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

from app.core.database import Base
import app.models  # noqa: F401

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        op.execute(text("CREATE SCHEMA IF NOT EXISTS pii"))

    Base.metadata.create_all(bind=bind, checkfirst=True)

    if bind.dialect.name == "postgresql":
        op.execute(
            text("CREATE INDEX IF NOT EXISTS ix_locations_geom_gist ON locations USING GIST (geom)")
        )
        op.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_administrative_areas_geom_gist ON administrative_areas USING GIST (geom)"
            )
        )
        op.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_administrative_areas_centroid_gist ON administrative_areas USING GIST (centroid)"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(text("DROP INDEX IF EXISTS ix_administrative_areas_centroid_gist"))
        op.execute(text("DROP INDEX IF EXISTS ix_administrative_areas_geom_gist"))
        op.execute(text("DROP INDEX IF EXISTS ix_locations_geom_gist"))
    Base.metadata.drop_all(bind=bind, checkfirst=True)
    if bind.dialect.name == "postgresql":
        op.execute(text("DROP SCHEMA IF EXISTS pii CASCADE"))
