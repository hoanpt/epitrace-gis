from datetime import date, datetime
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field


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
    version_code: str
    source_references: list[dict[str, Any]] = Field(default_factory=list)
    case_definitions: dict[str, Any] = Field(default_factory=dict)
    source_investigation_window_days: int = 21
    incubation_min_days: int = 5
    incubation_max_days: int = 21
    infectious_onset_offset_days: int = 0
    infectious_end_criteria: dict[str, Any] = Field(default_factory=dict)
    exposure_criteria: dict[str, Any] = Field(default_factory=dict)
    environmental_persistence_hours: int = 24
    followup_duration_days: int = 21
    followup_frequency_hours: int = 24
    escalation_criteria: dict[str, Any] = Field(default_factory=dict)
    preventive_review_rules: dict[str, Any] = Field(default_factory=dict)
    outbreak_closure_days: int = 42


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
    full_name: str
    sex: str = "unknown"
    birth_year: int | None = None
    occupation_group: str | None = None
    national_id: str | None = None
    phone: str | None = None
    address_detail: str | None = None
    administrative_area_id: UUID | None = None
    organization_id: UUID | None = None
    provenance: str = "field_investigation"


class CaseCreate(BaseModel):
    person_id: UUID
    outbreak_id: UUID
    classification: str = "suspected"
    symptom_onset_at: datetime | None = None
    symptom_onset_precision: str = "day_only"
    administrative_area_id: UUID | None = None
    provenance: str = "case_report"


class CaseClassificationUpdate(BaseModel):
    classification: str
    reason: str


class InvestigationCreate(BaseModel):
    symptoms: dict[str, Any] = Field(default_factory=dict)
    clinical_notes: str | None = None
    travel_history: list[dict[str, Any]] = Field(default_factory=list)
    risk_exposures: dict[str, Any] = Field(default_factory=dict)
    unknown_source_flag: bool = False
    source_investigation_notes: str | None = None
    completeness_status: str = "completed"


class LabResultCreate(BaseModel):
    sample_code: str
    sample_type: str
    test_method: str = "Real-time PCR MPXV"
    result: str
    ct_value: float | None = None
    collected_at: datetime
    reported_at: datetime | None = None
    lab_name: str


class LocationCreate(BaseModel):
    name: str
    location_type: str
    sublocation_label: str | None = None
    address_text: str | None = None
    is_confidential_address: bool = False
    administrative_area_id: UUID | None = None
    latitude: float
    longitude: float
    coordinate_accuracy: str = "building"
    uncertainty_radius_m: float = 50.0
    provenance: str = "manual_map_selection"


class LocationVisitCreate(BaseModel):
    person_id: UUID
    case_id: UUID | None = None
    location_id: UUID
    sublocation_detail: str | None = None
    arrived_at: datetime | None = None
    departed_at: datetime | None = None
    time_precision: str = "hour_window"
    sequence_order: int = 1
    is_inferred: bool = False
    visit_purpose: str | None = None
    provenance: str = "interview_recall"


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
    exposure_type: str = "direct_physical"
    directionality: str = "forward"
    exposure_start_at: datetime | None = None
    exposure_end_at: datetime | None = None
    time_precision: str = "hour_window"
    coordinate_accuracy: str = "building"
    verification_status: str = "pending_review"
    confidence_level: str = "medium"
    evidence_summary: dict[str, Any] = Field(default_factory=dict)
    provenance: str = "contact_tracing"


class ExposureReviewRequest(BaseModel):
    decision: str  # verified | rejected | uncertain
    reason: str | None = None
    exposure_type: str | None = None


class DailyMonitoringCreate(BaseModel):
    monitoring_date: date
    contacted_successfully: bool = True
    method: str = "phone"
    has_symptoms: bool = False
    temperature_c: float | None = None
    symptoms_list: list[str] = Field(default_factory=list)
    notes: str | None = None


class FollowupOverrideRequest(BaseModel):
    override_end_at: datetime
    reason: str


class ConvertToCaseRequest(BaseModel):
    classification: str = "suspected"
    symptom_onset_at: datetime | None = None
    symptom_onset_precision: str = "hour_window"
    notes: str | None = None


class SpatialAnalyzeRequest(BaseModel):
    outbreak_id: UUID
    distance_threshold_m: float = 100.0
    persist_candidates: bool = False


class TaskUpdateRequest(BaseModel):
    status: str
