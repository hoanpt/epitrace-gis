from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, Field, model_validator


class LoginRequest(BaseModel):
    username: str
    password: str


class UserSummary(BaseModel):
    id: UUID
    username: str
    full_name: str
    email: str
    role_code: str
    role_name: str
    organization_id: UUID
    organization_name: str
    permissions: list[str]
    demo_mode: bool


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class DiseaseRuleCreate(BaseModel):
    disease_id: UUID
    version_code: str = Field(min_length=2, max_length=64)
    source_references: list[dict[str, Any]] = Field(default_factory=list)
    case_definitions: dict[str, Any] = Field(default_factory=dict)
    source_investigation_window_days: int = Field(default=21, ge=1, le=90)
    incubation_min_days: int = Field(default=5, ge=0, le=60)
    incubation_max_days: int = Field(default=21, ge=1, le=90)
    infectious_onset_offset_days: int = Field(default=0, ge=0, le=14)
    infectious_end_criteria: dict[str, Any] = Field(default_factory=dict)
    exposure_criteria: dict[str, Any] = Field(default_factory=dict)
    environmental_persistence_hours: int = Field(default=24, ge=0, le=720)
    followup_duration_days: int = Field(default=21, ge=1, le=90)
    followup_frequency_hours: int = Field(default=24, ge=1, le=168)
    escalation_criteria: dict[str, Any] = Field(default_factory=dict)
    preventive_review_rules: dict[str, Any] = Field(default_factory=dict)
    outbreak_closure_days: int = Field(default=42, ge=1, le=180)

    @model_validator(mode="after")
    def check_incubation_range(self):
        if self.incubation_max_days < self.incubation_min_days:
            raise ValueError("incubation_max_days phải lớn hơn hoặc bằng incubation_min_days.")
        return self


class RuleApproveRequest(BaseModel):
    approval_notes: str = "Phê duyệt áp dụng quy tắc vận hành"
    retire_previous: bool = True
    assign_outbreak_id: UUID | None = None


class OutbreakCreate(BaseModel):
    code: str
    name: str
    disease_id: UUID
    active_rule_version_id: UUID
    organization_id: UUID | None = None
    administrative_area_id: UUID | None = None
    start_date: datetime


class PersonCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    sex: Literal["male", "female", "other", "unknown"] = "unknown"
    birth_year: int | None = Field(default=None, ge=1900, le=2026)
    occupation_group: str | None = Field(default=None, max_length=128)
    national_id: str | None = None
    phone: str | None = None
    address_detail: str | None = None
    administrative_area_id: UUID | None = None
    organization_id: UUID | None = None
    provenance: str = "field_investigation"


class CaseCreate(BaseModel):
    person_id: UUID
    outbreak_id: UUID
    classification: Literal["suspected", "probable", "confirmed", "discarded"] = "suspected"
    symptom_onset_at: datetime | None = None
    symptom_onset_precision: Literal["exact_minute", "hour_window", "day_only", "unknown"] = "day_only"
    administrative_area_id: UUID | None = None
    provenance: str = "case_report"


class CaseClassificationUpdate(BaseModel):
    classification: Literal["suspected", "probable", "confirmed", "discarded"]
    reason: str = Field(min_length=3)


class InvestigationCreate(BaseModel):
    symptoms: dict[str, Any] = Field(default_factory=dict)
    clinical_notes: str | None = None
    travel_history: list[dict[str, Any]] = Field(default_factory=list)
    risk_exposures: dict[str, Any] = Field(default_factory=dict)
    unknown_source_flag: bool = False
    source_investigation_notes: str | None = None
    completeness_status: str = "completed"


class LabResultCreate(BaseModel):
    sample_code: str = Field(min_length=2, max_length=64)
    sample_type: str = Field(min_length=2, max_length=64)
    test_method: str = "Real-time PCR MPXV"
    result: Literal["positive", "negative", "inconclusive", "pending"]
    ct_value: float | None = Field(default=None, ge=0.0, le=50.0)
    collected_at: datetime
    reported_at: datetime | None = None
    lab_name: str = Field(min_length=2, max_length=255)


class LocationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    location_type: Literal["residence", "clinic", "hospital", "venue", "workplace", "hotel", "park", "transport", "other"]
    sublocation_label: str | None = Field(default=None, max_length=128)
    address_text: str | None = None
    is_confidential_address: bool = False
    administrative_area_id: UUID | None = None
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    coordinate_accuracy: Literal["exact_gps", "building", "street", "ward_centroid", "unknown"] = "building"
    uncertainty_radius_m: float = Field(default=50.0, ge=0.0, le=50000.0)
    provenance: str = "manual_map_selection"


class LocationVisitCreate(BaseModel):
    person_id: UUID
    case_id: UUID | None = None
    location_id: UUID
    sublocation_detail: str | None = Field(default=None, max_length=128)
    arrived_at: datetime | None = None
    departed_at: datetime | None = None
    time_precision: Literal["exact_minute", "hour_window", "day_only", "unknown"] = "hour_window"
    sequence_order: int = Field(default=1, ge=1)
    is_inferred: bool = False
    visit_purpose: str | None = None
    provenance: str = "interview_recall"

    @model_validator(mode="after")
    def check_time_order(self):
        if self.arrived_at and self.departed_at and self.departed_at < self.arrived_at:
            raise ValueError("departed_at không được nhỏ hơn arrived_at.")
        return self


class EventCreate(BaseModel):
    name: str
    event_type: str
    outbreak_id: UUID
    location_id: UUID
    start_at: datetime
    end_at: datetime
    time_precision: str = "hour_window"
    expected_participants_count: int | None = None
    description: str | None = None


class EventParticipantAdd(BaseModel):
    person_id: UUID
    case_id: UUID | None = None
    role_in_event: str = "attendee"
    arrived_at: datetime | None = None
    departed_at: datetime | None = None
    time_precision: str = "hour_window"


class ExposureCreate(BaseModel):
    outbreak_id: UUID
    source_person_id: UUID | None = None
    source_case_id: UUID | None = None
    target_person_id: UUID
    location_id: UUID | None = None
    event_id: UUID | None = None
    exposure_type: Literal[
        "direct_physical",
        "indirect_fomite",
        "face_to_face",
        "healthcare_exposure",
        "vertical",
        "shared_event",
        "spatial_temporal_candidate",
        "unknown",
    ] = "direct_physical"
    directionality: Literal["forward", "backward", "bidirectional", "unknown"] = "forward"
    exposure_start_at: datetime | None = None
    exposure_end_at: datetime | None = None
    time_precision: Literal["exact_minute", "hour_window", "day_only", "unknown"] = "hour_window"
    coordinate_accuracy: Literal["exact_gps", "building", "street", "ward_centroid", "unknown"] = "building"
    verification_status: Literal["pending_review", "verified", "rejected", "uncertain"] = "pending_review"
    confidence_level: Literal["low", "medium", "high"] = "medium"
    evidence_summary: dict[str, Any] = Field(default_factory=dict)
    provenance: str = "contact_tracing"

    @model_validator(mode="after")
    def check_exposure_constraints(self):
        if self.source_person_id and self.source_person_id == self.target_person_id:
            raise ValueError("Người nguồn và người tiếp xúc mục tiêu không được trùng nhau.")
        if self.exposure_start_at and self.exposure_end_at and self.exposure_end_at < self.exposure_start_at:
            raise ValueError("exposure_end_at không được nhỏ hơn exposure_start_at.")
        return self


class ExposureReviewRequest(BaseModel):
    decision: Literal["verified", "rejected", "uncertain"]
    reason: str | None = None
    exposure_type: str | None = None


class DailyMonitoringCreate(BaseModel):
    monitoring_date: date
    contacted_successfully: bool = True
    method: Literal["phone", "visit", "self_report"] = "phone"
    has_symptoms: bool = False
    temperature_c: float | None = Field(default=None, ge=34.0, le=43.0)
    symptoms_list: list[str] = Field(default_factory=list)
    notes: str | None = None


class FollowupOverrideRequest(BaseModel):
    override_end_at: datetime
    reason: str = Field(min_length=3)


class ConvertToCaseRequest(BaseModel):
    classification: Literal["suspected", "probable", "confirmed"] = "suspected"
    symptom_onset_at: datetime | None = None
    symptom_onset_precision: Literal["exact_minute", "hour_window", "day_only", "unknown"] = "hour_window"
    notes: str | None = None


class SpatialAnalyzeRequest(BaseModel):
    outbreak_id: UUID
    distance_threshold_m: float = Field(default=100.0, ge=1.0, le=10000.0)
    persist_candidates: bool = False


class TaskUpdateRequest(BaseModel):
    status: str
