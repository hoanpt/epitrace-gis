# Thiết kế Cơ sở Dữ liệu — EpiTrace GIS (DATABASE_SCHEMA)

## 1. Nguyên tắc thiết kế
- **Hệ quản trị:** PostgreSQL 16 + PostGIS 3.4.
- **Khóa chính:** UUID (`uuid.uuid4`, kiểu `UUID` chuẩn PostgreSQL).
- **Múi giờ:** Mọi cột thời gian dùng `TIMESTAMPTZ` (lưu UTC trong PostgreSQL, chuẩn hóa và hiển thị theo `Asia/Ho_Chi_Minh`).
- **Tách biệt PII:** Thông tin định danh cá nhân (họ tên đầy đủ, số định danh/CCCD, điện thoại, địa chỉ chi tiết) được đặt trong schema riêng `pii` (`pii.person_identities`) và được mã hóa ở lớp ứng dụng đối với trường định danh nhạy cảm; dữ liệu phân tích và bảng điều khiển chỉ đọc từ schema `public` với mã định danh giả danh (`anonymous_code`, `display_alias`).
- **Không gian PostGIS:** Sử dụng kiểu `Geometry(Point, 4326)` và `Geometry(MultiPolygon, 4326)` kèm chỉ mục không gian `GIST`.
- **Nguồn gốc & độ chính xác dữ liệu:** Mọi thực thể điều tra đều lưu `provenance` (nguồn ghi nhận), `verification_status`, `coordinate_accuracy`, `time_precision`, `reviewed_by`, `reviewed_at`, `rule_version_id`.

## 2. Danh sách đầy đủ 23+ bảng chuẩn hóa (đúng theo mục 6 Master Prompt)

### Nhóm Phân quyền & Tổ chức
1. `organizations`: `id (UUID PK)`, `code`, `name`, `level` (`national|province|district|commune|facility`), `parent_id (FK)`, `created_at`.
2. `administrative_areas`: `id (UUID PK)`, `code`, `name`, `level`, `parent_id (FK)`, `organization_id (FK)`, `geom (MultiPolygon 4326, GIST)`, `centroid (Point 4326)`.
3. `roles`: `id (UUID PK)`, `code`, `name`, `description`.
4. `permissions`: `id (UUID PK)`, `code`, `resource`, `action`, `description`.
5. `role_permissions` (bảng liên kết N-N): `role_id`, `permission_id`.
6. `users`: `id (UUID PK)`, `username`, `full_name`, `email`, `password_hash`, `organization_id (FK)`, `role_id (FK)`, `is_active`, `created_at`.

### Nhóm Bệnh & Bộ quy tắc phiên bản
7. `diseases`: `id (UUID PK)`, `code` (`mpox`, ...), `name_vi`, `name_en`, `icd_code`, `description`, `is_active`.
8. `disease_rule_versions`: `id (UUID PK)`, `disease_id (FK)`, `version_code`, `status` (`draft|approved|retired`), `source_references (JSONB)`, `case_definitions (JSONB)`, `source_investigation_window_days`, `incubation_min_days`, `incubation_max_days`, `infectious_onset_offset_days`, `infectious_end_criteria (JSONB)`, `exposure_criteria (JSONB)`, `environmental_persistence_hours`, `followup_duration_days`, `followup_frequency_hours`, `escalation_criteria (JSONB)`, `preventive_review_rules (JSONB)`, `outbreak_closure_days`, `approved_by (FK users)`, `approved_at`, `approval_notes`, `created_by (FK users)`, `created_at`.

### Nhóm Ổ dịch, Cá nhân & Ca bệnh
9. `outbreaks`: `id (UUID PK)`, `code`, `name`, `disease_id (FK)`, `active_rule_version_id (FK)`, `organization_id (FK)`, `administrative_area_id (FK)`, `status` (`active|monitoring|closed`), `start_date`, `closed_at`, `closure_notes`, `created_at`.
10. `persons` (`public.persons` - hồ sơ cốt lõi phi định danh trực tiếp cho liên kết dịch tễ): `id (UUID PK)`, `person_code`, `anonymous_code`, `sex`, `birth_year`, `age_group`, `occupation_group`, `organization_id (FK)`, `administrative_area_id (FK)`, `duplicate_candidate_of (FK persons)`, `duplicate_status` (`none|suspected|merged`), `provenance`, `created_at`, `updated_at`.
    - Kèm bảng bảo vệ `pii.person_identities`: `person_id (UUID PK/FK -> public.persons.id)`, `full_name`, `national_id_encrypted`, `phone_encrypted`, `address_detail`, `confidential_notes_encrypted`, `updated_at`.
11. `cases`: `id (UUID PK)`, `case_code`, `person_id (FK)`, `outbreak_id (FK)`, `disease_id (FK)`, `organization_id (FK)`, `administrative_area_id (FK)`, `classification` (`suspected|probable|confirmed|discarded`), `classification_history (JSONB)`, `symptom_onset_at`, `symptom_onset_precision`, `reported_at`, `infectious_start_at`, `infectious_end_at`, `outcome` (`active|recovered|deceased|unknown`), `converted_from_followup_id (FK nullable)`, `rule_version_id (FK)`, `verification_status`, `reviewed_by (FK)`, `reviewed_at`, `provenance`, `created_at`.
12. `investigations`: `id (UUID PK)`, `case_id (FK)`, `investigator_id (FK users)`, `investigation_date`, `symptoms (JSONB)`, `clinical_notes`, `travel_history (JSONB)`, `risk_exposures (JSONB)`, `unknown_source_flag (BOOLEAN)`, `source_investigation_notes`, `completeness_status`, `provenance`, `rule_version_id (FK)`, `created_at`.
13. `lab_results`: `id (UUID PK)`, `case_id (FK)`, `sample_code`, `sample_type`, `test_method` (`Real-time PCR MPXV`, ...), `result` (`positive|negative|inconclusive|pending`), `ct_value`, `collected_at`, `reported_at`, `lab_name`, `verified_by (FK)`, `provenance`, `created_at`.

### Nhóm Không gian, Di chuyển & Sự kiện
14. `locations`: `id (UUID PK)`, `location_code`, `name`, `location_type`, `sublocation_label` (ví dụ: Phòng 302, Tầng 2, Khu A), `address_text`, `is_confidential_address (BOOLEAN)`, `administrative_area_id (FK)`, `organization_id (FK)`, `geom (Point 4326, GIST)`, `coordinate_accuracy` (`exact_gps|building|street|ward_centroid|unknown`), `uncertainty_radius_m`, `provenance`, `created_at`.
15. `location_visits`: `id (UUID PK)`, `person_id (FK)`, `case_id (FK nullable)`, `location_id (FK)`, `sublocation_detail`, `arrived_at`, `departed_at`, `time_precision` (`exact_minute|hour_window|day_only|unknown`), `sequence_order`, `is_inferred (BOOLEAN)` (phân biệt vị trí được báo cáo và chuỗi di chuyển suy diễn), `visit_purpose`, `verification_status`, `provenance`, `created_at`.
16. `events`: `id (UUID PK)`, `event_code`, `name`, `event_type`, `outbreak_id (FK)`, `location_id (FK)`, `organization_id (FK)`, `start_at`, `end_at`, `time_precision`, `expected_participants_count`, `description`, `verification_status`, `provenance`, `created_at`.
17. `event_participants`: `id (UUID PK)`, `event_id (FK)`, `person_id (FK)`, `case_id (FK nullable)`, `role_in_event`, `arrived_at`, `departed_at`, `time_precision`, `verification_status`, `provenance`.

### Nhóm Phơi nhiễm, Theo dõi tiếp xúc & Giả thuyết
18. `exposures`: `id (UUID PK)`, `outbreak_id (FK)`, `disease_id (FK)`, `source_person_id (FK nullable)` (cho phép null nếu nguồn chưa xác định hoặc qua sự kiện), `source_case_id (FK nullable)`, `target_person_id (FK)`, `location_id (FK nullable)`, `event_id (FK nullable)`, `exposure_type` (`direct_physical|indirect_fomite|face_to_face|healthcare_exposure|vertical|shared_event|spatial_temporal_candidate|unknown`), `directionality` (`forward|backward|bidirectional|unknown`), `exposure_start_at`, `exposure_end_at`, `time_precision`, `coordinate_accuracy`, `verification_status` (`pending_review|verified|rejected|uncertain`), `confidence_level`, `evidence_summary (JSONB)`, `rejection_reason`, `is_spatial_candidate (BOOLEAN)`, `rule_version_id (FK)`, `reviewed_by (FK)`, `reviewed_at`, `provenance`, `created_at`.
19. `transmission_hypotheses`: `id (UUID PK)`, `outbreak_id (FK)`, `source_case_id (FK nullable)`, `target_case_id (FK)`, `exposure_id (FK nullable)`, `hypothesis_status` (`proposed|supported|rejected|unknown_source`), `rationale`, `evidence (JSONB)`, `rule_version_id (FK)`, `reviewed_by (FK)`, `reviewed_at`, `created_at`.
20. `contact_followups`: `id (UUID PK)`, `person_id (FK)`, `outbreak_id (FK)`, `disease_id (FK)`, `organization_id (FK)`, `primary_exposure_id (FK nullable)`, `monitoring_status` (`active|completed|lost_to_followup|converted_to_case|cancelled`), `last_exposure_at`, `monitoring_start_at`, `monitoring_end_at` (`last_exposure_at + 21d`), `override_end_at (nullable)`, `override_reason`, `escalation_flag (BOOLEAN)`, `preventive_review_status` (`not_required|pending|reviewed`), `rule_version_id (FK)`, `updated_at`, `created_at`.
21. `daily_monitoring`: `id (UUID PK)`, `followup_id (FK)`, `monitoring_date`, `contacted_successfully (BOOLEAN)`, `method` (`phone|visit|self_report`), `has_symptoms (BOOLEAN)`, `temperature_c`, `symptoms_list (JSONB)`, `notes`, `recorded_by (FK)`, `recorded_at`.

### Nhóm Điều hành & Kiểm toán
22. `tasks`: `id (UUID PK)`, `outbreak_id (FK)`, `organization_id (FK)`, `related_person_id (FK nullable)`, `related_case_id (FK nullable)`, `related_exposure_id (FK nullable)`, `title`, `description`, `task_type`, `priority` (`low|medium|high|urgent`), `status` (`open|in_progress|done|cancelled`), `assigned_to (FK users)`, `due_at`, `completed_at`, `created_at`.
23. `alerts`: `id (UUID PK)`, `outbreak_id (FK)`, `organization_id (FK)`, `alert_type`, `severity` (`info|warning|critical`), `title`, `message`, `related_entity_type`, `related_entity_id`, `is_acknowledged (BOOLEAN)`, `acknowledged_by (FK)`, `acknowledged_at`, `created_at`.
24. `audit_logs`: `id (UUID PK)`, `actor_user_id (FK nullable)`, `actor_username`, `organization_id (FK nullable)`, `action`, `entity_type`, `entity_id`, `before_state (JSONB)`, `after_state (JSONB)`, `reason`, `ip_address`, `created_at`.

## 3. Chỉ mục quan trọng
- GIST trên `administrative_areas.geom`, `locations.geom`.
- B-tree composite trên `exposures (outbreak_id, verification_status, target_person_id)`, `location_visits (person_id, arrived_at, departed_at)`, `contact_followups (organization_id, monitoring_status, monitoring_end_at)`, `audit_logs (entity_type, entity_id, created_at)`.
