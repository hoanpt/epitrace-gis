import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timezone import now_utc


class PortableGeometry(TypeDecorator):
    """PostGIS Geometry(srid=4326) on PostgreSQL; WKT Text on SQLite for local tests."""

    impl = Text
    cache_ok = True
    spatial_index = False
    management = False

    def __init__(self, geometry_type: str = "POINT", srid: int = 4326):
        super().__init__()
        self.geometry_type = geometry_type
        self.srid = srid

    def load_dialect_impl(self, dialect):
        if dialect is not None and dialect.name == "postgresql":
            return dialect.type_descriptor(
                Geometry(geometry_type=self.geometry_type, srid=self.srid, spatial_index=False)
            )
        return dialect.type_descriptor(Text()) if dialect is not None else Text()


JSONType = JSONB().with_variant(JSON(), "sqlite")
PointGeomType = PortableGeometry("POINT", srid=4326)
MultiPolygonGeomType = PortableGeometry("MULTIPOLYGON", srid=4326)


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    level: Mapped[str] = mapped_column(String(32), nullable=False)  # national|province|district|commune|facility
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    parent: Mapped["Organization | None"] = relationship(remote_side=[id])


class AdministrativeArea(Base):
    __tablename__ = "administrative_areas"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    level: Mapped[str] = mapped_column(String(32), nullable=False)  # province|district|commune
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("administrative_areas.id"), nullable=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=True)
    geojson_boundary: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    centroid_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    centroid_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    geom: Mapped[Any | None] = mapped_column(MultiPolygonGeomType, nullable=True)
    centroid: Mapped[Any | None] = mapped_column(PointGeomType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    permissions: Mapped[list["RolePermission"]] = relationship(back_populates="role", cascade="all, delete-orphan")


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(96), unique=True, nullable=False)
    resource: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    permission_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False)

    role: Mapped["Role"] = relationship(back_populates="permissions")
    permission: Mapped["Permission"] = relationship()


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    organization: Mapped["Organization"] = relationship()
    role: Mapped["Role"] = relationship()


class Disease(Base):
    __tablename__ = "diseases"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name_vi: Mapped[str] = mapped_column(String(255), nullable=False)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False)
    icd_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class DiseaseRuleVersion(Base):
    __tablename__ = "disease_rule_versions"
    __table_args__ = (UniqueConstraint("disease_id", "version_code", name="uq_disease_version"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    disease_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("diseases.id"), nullable=False)
    version_code: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft|approved|retired
    source_references: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    case_definitions: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    source_investigation_window_days: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    incubation_min_days: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    incubation_max_days: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    infectious_onset_offset_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    infectious_end_criteria: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    exposure_criteria: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    environmental_persistence_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    followup_duration_days: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    followup_frequency_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    escalation_criteria: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    preventive_review_rules: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    outbreak_closure_days: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approval_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    disease: Mapped["Disease"] = relationship()


class Outbreak(Base):
    __tablename__ = "outbreaks"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    disease_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("diseases.id"), nullable=False)
    active_rule_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("disease_rule_versions.id"), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    administrative_area_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("administrative_areas.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active|monitoring|closed
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closure_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    disease: Mapped["Disease"] = relationship()
    active_rule_version: Mapped["DiseaseRuleVersion"] = relationship()


class Person(Base):
    __tablename__ = "persons"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    person_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    anonymous_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    sex: Mapped[str] = mapped_column(String(16), default="unknown", nullable=False)  # male|female|other|unknown
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    age_group: Mapped[str | None] = mapped_column(String(32), nullable=True)
    occupation_group: Mapped[str | None] = mapped_column(String(128), nullable=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    administrative_area_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("administrative_areas.id"), nullable=True)
    duplicate_candidate_of: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=True)
    duplicate_status: Mapped[str] = mapped_column(String(32), default="none", nullable=False)  # none|suspected|merged
    provenance: Mapped[str] = mapped_column(String(128), default="field_investigation", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc, nullable=False)

    identity: Mapped["PersonIdentity | None"] = relationship(back_populates="person", uselist=False, cascade="all, delete-orphan")


class PersonIdentity(Base):
    __tablename__ = "person_identities"
    __table_args__ = {"schema": "pii"}

    person_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("persons.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    national_id_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    address_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidential_notes_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc, nullable=False)

    person: Mapped["Person"] = relationship(back_populates="identity")


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    person_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=False)
    outbreak_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outbreaks.id"), nullable=False)
    disease_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("diseases.id"), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    administrative_area_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("administrative_areas.id"), nullable=True)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)  # suspected|probable|confirmed|discarded
    classification_history: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    symptom_onset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    symptom_onset_precision: Mapped[str] = mapped_column(String(32), default="day_only", nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
    infectious_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    infectious_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active|recovered|deceased|unknown
    converted_from_followup_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    rule_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("disease_rule_versions.id"), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provenance: Mapped[str] = mapped_column(String(128), default="case_report", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    person: Mapped["Person"] = relationship()


class Investigation(Base):
    __tablename__ = "investigations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    investigator_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    investigation_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
    symptoms: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    clinical_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    travel_history: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    risk_exposures: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    unknown_source_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_investigation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completeness_status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)
    provenance: Mapped[str] = mapped_column(String(128), default="field_interview", nullable=False)
    rule_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("disease_rule_versions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class LabResult(Base):
    __tablename__ = "lab_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    sample_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    sample_type: Mapped[str] = mapped_column(String(64), nullable=False)
    test_method: Mapped[str] = mapped_column(String(128), nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)  # positive|negative|inconclusive|pending
    ct_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lab_name: Mapped[str] = mapped_column(String(255), nullable=False)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    provenance: Mapped[str] = mapped_column(String(128), default="lab_system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    location_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    location_type: Mapped[str] = mapped_column(String(64), nullable=False)  # residence|clinic|hospital|venue|workplace|hotel|park|transport|other
    sublocation_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    address_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_confidential_address: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    administrative_area_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("administrative_areas.id"), nullable=True)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    geom: Mapped[Any | None] = mapped_column(PointGeomType, nullable=True)
    coordinate_accuracy: Mapped[str] = mapped_column(String(32), default="building", nullable=False)  # exact_gps|building|street|ward_centroid|unknown
    uncertainty_radius_m: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    provenance: Mapped[str] = mapped_column(String(128), default="manual_map_selection", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class LocationVisit(Base):
    __tablename__ = "location_visits"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    person_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=False)
    case_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id"), nullable=True)
    location_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("locations.id"), nullable=False)
    sublocation_detail: Mapped[str | None] = mapped_column(String(128), nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_precision: Mapped[str] = mapped_column(String(32), default="hour_window", nullable=False)  # exact_minute|hour_window|day_only|unknown
    sequence_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_inferred: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    visit_purpose: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    provenance: Mapped[str] = mapped_column(String(128), default="interview_recall", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    location: Mapped["Location"] = relationship()


class Event(Base):
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    outbreak_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outbreaks.id"), nullable=False)
    location_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("locations.id"), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    time_precision: Mapped[str] = mapped_column(String(32), default="hour_window", nullable=False)
    expected_participants_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    provenance: Mapped[str] = mapped_column(String(128), default="field_investigation", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    location: Mapped["Location"] = relationship()


class EventParticipant(Base):
    __tablename__ = "event_participants"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    person_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=False)
    case_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id"), nullable=True)
    role_in_event: Mapped[str] = mapped_column(String(64), default="attendee", nullable=False)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_precision: Mapped[str] = mapped_column(String(32), default="hour_window", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False)
    provenance: Mapped[str] = mapped_column(String(128), default="event_roster", nullable=False)


class Exposure(Base):
    __tablename__ = "exposures"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    outbreak_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outbreaks.id"), nullable=False)
    disease_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("diseases.id"), nullable=False)
    source_person_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=True)
    source_case_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id"), nullable=True)
    target_person_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=False)
    location_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("locations.id"), nullable=True)
    event_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("events.id"), nullable=True)
    exposure_type: Mapped[str] = mapped_column(String(64), nullable=False)
    directionality: Mapped[str] = mapped_column(String(32), default="forward", nullable=False)  # forward|backward|bidirectional|unknown
    exposure_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exposure_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_precision: Mapped[str] = mapped_column(String(32), default="hour_window", nullable=False)
    coordinate_accuracy: Mapped[str] = mapped_column(String(32), default="building", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False)  # pending_review|verified|rejected|uncertain
    confidence_level: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    evidence_summary: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_spatial_candidate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rule_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("disease_rule_versions.id"), nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provenance: Mapped[str] = mapped_column(String(128), default="contact_tracing", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class TransmissionHypothesis(Base):
    __tablename__ = "transmission_hypotheses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    outbreak_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outbreaks.id"), nullable=False)
    source_case_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id"), nullable=True)
    target_case_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id"), nullable=False)
    exposure_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("exposures.id"), nullable=True)
    hypothesis_status: Mapped[str] = mapped_column(String(32), default="proposed", nullable=False)  # proposed|supported|rejected|unknown_source
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    rule_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("disease_rule_versions.id"), nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class ContactFollowup(Base):
    __tablename__ = "contact_followups"
    __table_args__ = (UniqueConstraint("person_id", "outbreak_id", name="uq_followup_person_outbreak"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    person_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=False)
    outbreak_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outbreaks.id"), nullable=False)
    disease_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("diseases.id"), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    primary_exposure_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("exposures.id"), nullable=True)
    monitoring_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active|completed|lost_to_followup|converted_to_case|cancelled
    last_exposure_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    monitoring_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    monitoring_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    override_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalation_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    preventive_review_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    rule_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("disease_rule_versions.id"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class DailyMonitoring(Base):
    __tablename__ = "daily_monitoring"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    followup_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("contact_followups.id", ondelete="CASCADE"), nullable=False)
    monitoring_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    contacted_successfully: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    method: Mapped[str] = mapped_column(String(32), default="phone", nullable=False)
    has_symptoms: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    symptoms_list: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    outbreak_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outbreaks.id"), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    related_person_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("persons.id"), nullable=True)
    related_case_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("cases.id"), nullable=True)
    related_exposure_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("exposures.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    outbreak_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outbreaks.id"), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="warning", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    related_entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    actor_username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(96), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)


Index("ix_exposures_outbreak_status", Exposure.outbreak_id, Exposure.verification_status, Exposure.target_person_id)
Index("ix_visits_person_time", LocationVisit.person_id, LocationVisit.arrived_at, LocationVisit.departed_at)
Index("ix_followups_org_status", ContactFollowup.organization_id, ContactFollowup.monitoring_status, ContactFollowup.monitoring_end_at)
Index("ix_audit_entity", AuditLog.entity_type, AuditLog.entity_id, AuditLog.created_at)
