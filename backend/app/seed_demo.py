import uuid
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import Base, SessionLocal
from app.core.security import encrypt_sensitive, hash_password
from app.core.timezone import UTC_TZ, VN_TZ, format_vn_iso, vn_end_of_day_after
from app.models.entities import (
    AdministrativeArea,
    Alert,
    Case,
    ContactFollowup,
    DailyMonitoring,
    Disease,
    DiseaseRuleVersion,
    Event,
    EventParticipant,
    Exposure,
    Investigation,
    LabResult,
    Location,
    LocationVisit,
    Organization,
    Outbreak,
    Permission,
    Person,
    PersonIdentity,
    Role,
    RolePermission,
    Task,
    TransmissionHypothesis,
    User,
)

DEMO_ANCHOR = datetime(2026, 11, 20, 9, 0, 0, tzinfo=VN_TZ).astimezone(UTC_TZ)


def _uid(seed_key: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"epitrace.danang.demo.{seed_key}")


def _make_square_polygon(lat: float, lon: float, d_lat: float = 0.015, d_lon: float = 0.018) -> dict:
    return {
        "type": "MultiPolygon",
        "coordinates": [
            [
                [
                    [lon - d_lon, lat - d_lat],
                    [lon + d_lon, lat - d_lat],
                    [lon + d_lon, lat + d_lat],
                    [lon - d_lon, lat + d_lat],
                    [lon - d_lon, lat - d_lat],
                ]
            ]
        ],
    }


def _reset_legacy_demo_if_present(db: Session) -> None:
    """If an older pre-Da-Nang DEMO seed (ORG-HCM) exists in pgdata, replace it cleanly with Da Nang DEMO."""
    if db.query(Organization).filter(Organization.code == "ORG-HCM").first():
        for tbl in reversed(Base.metadata.sorted_tables):
            db.execute(tbl.delete())
        db.commit()


def seed_database(db: Session) -> None:
    if db.query(Organization).filter(Organization.code == "ORG-DN").first():
        return
    _reset_legacy_demo_if_present(db)

    # 1. Organizations (100% TP. Đà Nẵng)
    org_tw = Organization(id=_uid("org.tw"), code="ORG-TW", name="Sở Y tế TP. Đà Nẵng (Cơ quan chủ quản DEMO)", level="national")
    org_dn = Organization(
        id=_uid("org.dn"), code="ORG-DN", name="Trung tâm Kiểm soát Bệnh tật TP. Đà Nẵng (CDC Đà Nẵng - DEMO)", level="province", parent_id=org_tw.id
    )
    org_hv = Organization(
        id=_uid("org.hv"), code="ORG-HV", name="TTYT Huyện Hòa Vang — Cụm Giám sát Độc lập (DEMO Đà Nẵng)", level="district", parent_id=org_tw.id
    )
    org_hc = Organization(
        id=_uid("org.hc"), code="ORG-HC", name="TTYT Quận Hải Châu (DEMO Đà Nẵng)", level="district", parent_id=org_dn.id
    )
    org_st = Organization(
        id=_uid("org.st"), code="ORG-ST", name="TTYT Quận Sơn Trà (DEMO Đà Nẵng)", level="district", parent_id=org_dn.id
    )
    db.add_all([org_tw, org_dn, org_hv, org_hc, org_st])
    db.flush()

    # 2. Administrative Areas (TP. Đà Nẵng synthetic boundaries for DEMO)
    areas_spec = [
        ("KV-HC", "Quận Hải Châu (DEMO Đà Nẵng)", "district", org_hc.id, 16.0544, 108.2208),
        ("KV-TK", "Quận Thanh Khê (DEMO Đà Nẵng)", "district", org_dn.id, 16.0615, 108.1885),
        ("KV-ST", "Quận Sơn Trà (DEMO Đà Nẵng)", "district", org_st.id, 16.0738, 108.2392),
        ("KV-NHS", "Quận Ngũ Hành Sơn (DEMO Đà Nẵng)", "district", org_dn.id, 16.0175, 108.2485),
        ("KV-HV", "Huyện Hòa Vang (DEMO Đà Nẵng)", "district", org_hv.id, 16.0082, 108.1285),
    ]
    area_objs = {}
    for code, name, level, org_id, lat, lon in areas_spec:
        a = AdministrativeArea(
            id=_uid(f"area.{code}"),
            code=code,
            name=name,
            level=level,
            organization_id=org_id,
            geojson_boundary=_make_square_polygon(lat, lon),
            centroid_lat=lat,
            centroid_lon=lon,
            centroid=f"SRID=4326;POINT({lon} {lat})",
        )
        area_objs[code] = a
        db.add(a)
    db.flush()

    # 3. Roles & Permissions
    perm_defs = [
        ("person:read", "person", "read", "Xem hồ sơ cá nhân phi định danh"),
        ("person:write", "person", "write", "Tạo và cập nhật hồ sơ cá nhân"),
        ("pii:read", "pii", "read", "Xem thông tin định danh cá nhân (PII)"),
        ("case:read", "case", "read", "Xem hồ sơ ca bệnh"),
        ("case:write", "case", "write", "Tạo và điều tra ca bệnh"),
        ("lab:write", "lab", "write", "Nhập và xác nhận kết quả xét nghiệm"),
        ("gis:read", "gis", "read", "Truy cập bản đồ GIS điều tra"),
        ("gis:write", "gis", "write", "Cập nhật địa điểm và lịch sử di chuyển"),
        ("exposure:read", "exposure", "read", "Xem danh sách phơi nhiễm"),
        ("exposure:write", "exposure", "write", "Tạo ứng viên/liên kết phơi nhiễm"),
        ("exposure:verify", "exposure", "verify", "Thẩm định xác nhận hoặc từ chối phơi nhiễm"),
        ("followup:read", "followup", "read", "Xem theo dõi người tiếp xúc"),
        ("followup:write", "followup", "write", "Ghi nhận theo dõi hằng ngày"),
        ("outbreak:write", "outbreak", "write", "Quản lý ổ dịch"),
        ("rule:manage", "rule", "manage", "Tạo quy tắc bệnh dự thảo"),
        ("rule:approve", "rule", "approve", "Phê duyệt quy tắc bệnh và ghi đè thời hạn"),
        ("dashboard:read", "dashboard", "read", "Xem bảng điều khiển tổng hợp"),
        ("export:summary", "export", "summary", "Xuất báo cáo tổng hợp phi định danh"),
        ("export:linelist", "export", "linelist", "Xuất bảng ca bệnh có kiểm soát"),
        ("audit:read", "audit", "read", "Xem nhật ký kiểm toán"),
    ]
    perms = {}
    for code, res, act, desc in perm_defs:
        p = Permission(id=_uid(f"perm.{code}"), code=code, resource=res, action=act, description=desc)
        perms[code] = p
        db.add(p)

    roles_spec = {
        "system_admin": ("Quản trị hệ thống", [c for c, *_ in perm_defs]),
        "epidemiologist_lead": (
            "Trưởng nhóm dịch tễ",
            [
                "person:read", "person:write", "pii:read", "case:read", "case:write",
                "gis:read", "gis:write", "exposure:read", "exposure:write", "exposure:verify",
                "followup:read", "followup:write", "outbreak:write", "rule:manage", "rule:approve",
                "dashboard:read", "export:summary", "export:linelist", "audit:read",
            ],
        ),
        "investigator": (
            "Điều tra viên dịch tễ",
            [
                "person:read", "person:write", "pii:read", "case:read", "case:write",
                "gis:read", "gis:write", "exposure:read", "exposure:write", "exposure:verify",
                "followup:read", "followup:write", "dashboard:read", "export:summary",
            ],
        ),
        "lab_officer": (
            "Cán bộ xét nghiệm",
            ["person:read", "case:read", "lab:write", "dashboard:read"],
        ),
        "viewer": (
            "Giám sát tổng hợp (Chỉ xem)",
            ["dashboard:read", "export:summary"],
        ),
    }
    role_objs = {}
    for rcode, (rname, rperms) in roles_spec.items():
        r = Role(id=_uid(f"role.{rcode}"), code=rcode, name=rname)
        role_objs[rcode] = r
        db.add(r)
        for pcode in rperms:
            db.add(RolePermission(id=_uid(f"rp.{rcode}.{pcode}"), role_id=r.id, permission_id=perms[pcode].id))
    db.flush()

    # 4. Demo Users (TP. Đà Nẵng, password: Demo@12345)
    pw_hash = hash_password("Demo@12345")
    users_spec = [
        ("admin", "Quản trị viên Sở Y tế Đà Nẵng (DEMO)", "admin@epitrace.danang.demo.vn", org_tw.id, "system_admin"),
        ("truongnhom_dn", "BS.CKII Trần Minh Quân (CDC Đà Nẵng - DEMO)", "quan.tm@epitrace.danang.demo.vn", org_dn.id, "epidemiologist_lead"),
        ("dieutravien_dn", "CN.YTCC Lê Thu Hà (CDC Đà Nẵng - DEMO)", "ha.lt@epitrace.danang.demo.vn", org_dn.id, "investigator"),
        ("xetnghiem_dn", "KTV. Nguyễn Văn Bình (CDC Đà Nẵng - DEMO)", "binh.nv@epitrace.danang.demo.vn", org_dn.id, "lab_officer"),
        ("giam_sat_dn", "ThS. Phạm Ngọc Anh (CDC Đà Nẵng - DEMO)", "anh.pn@epitrace.danang.demo.vn", org_dn.id, "viewer"),
        ("dieutravien_hv", "BS. Đặng Hoàng Nam (TTYT Hòa Vang - ĐN DEMO)", "nam.dh@epitrace.danang.demo.vn", org_hv.id, "investigator"),
    ]
    user_objs = {}
    for uname, fname, email, oid, rcode in users_spec:
        u = User(
            id=_uid(f"user.{uname}"),
            username=uname,
            full_name=fname,
            email=email,
            password_hash=pw_hash,
            organization_id=oid,
            role_id=role_objs[rcode].id,
            is_active=True,
        )
        user_objs[uname] = u
        db.add(u)
    db.flush()

    # 5. Diseases & Rule Versions (Draft vs Approved strictly separated)
    mpox = Disease(
        id=_uid("disease.mpox"),
        code="mpox",
        name_vi="Bệnh Đậu mùa khỉ (Mpox)",
        name_en="Mpox",
        icd_code="B04",
        description="Bệnh truyền nhiễm nhóm B theo QĐ 2265/QĐ-BYT và hướng dẫn giám sát WHO 27/11/2024.",
    )
    dengue = Disease(
        id=_uid("disease.dengue"),
        code="dengue",
        name_vi="Sốt xuất huyết Dengue",
        name_en="Dengue",
        icd_code="A97",
        description="Bệnh truyền nhiễm do muỗi truyền — minh họa kiến trúc đa bệnh có phiên bản quy tắc.",
    )
    db.add_all([mpox, dengue])
    db.flush()

    mpox_sources = [
        {"code": "VN-2265", "title": "Quyết định 2265/QĐ-BYT ngày 22/08/2022 của Bộ Y tế Việt Nam"},
        {"code": "WHO-MPOX-2024", "title": "WHO Surveillance, case investigation and contact tracing for mpox (27/11/2024)"},
        {"code": "WHO-CT-2025", "title": "WHO guideline on contact tracing (2025)"},
    ]
    mpox_case_defs = {
        "suspected": "Phát ban cấp tính dạng mụn nước/mụn mủ không giải thích được bởi nguyên nhân phổ biến khác kèm >=1 triệu chứng toàn thân, HOẶC người tiếp xúc có triệu chứng tiền triệu trong vòng 21 ngày.",
        "probable": "Phát ban cấp tính / tổn thương niêm mạc / nổi hạch VÀ có liên hệ dịch tễ với ca có thể/xác định trong 21 ngày trước khởi phát.",
        "confirmed": "Kết quả xét nghiệm Real-time PCR dương tính với MPXV (hoặc OPXV trong ổ dịch xác nhận MPXV).",
        "discarded": "Âm tính PCR và đánh giá chuyên môn loại trừ.",
    }
    mpox_exposure_criteria = {
        "types": ["direct_physical", "indirect_fomite", "face_to_face", "healthcare_exposure", "vertical"],
        "requires_human_review": True,
        "spatial_overlap_auto_confirm": False,
    }

    mpox_rule_draft = DiseaseRuleVersion(
        id=_uid("rule.mpox.draft"),
        disease_id=mpox.id,
        version_code="mpox-v1.0-draft",
        status="draft",
        source_references=mpox_sources,
        case_definitions=mpox_case_defs,
        source_investigation_window_days=21,
        incubation_min_days=5,
        incubation_max_days=21,
        infectious_onset_offset_days=2,
        infectious_end_criteria={"description": "Cho đến khi đóng vảy, rụng vảy và lên da non"},
        exposure_criteria=mpox_exposure_criteria,
        environmental_persistence_hours=24,
        followup_duration_days=21,
        followup_frequency_hours=24,
        escalation_criteria={"fever_gt_c": 38.5, "new_rash": True, "lymphadenopathy": True},
        preventive_review_rules={"pep_assessment_window_days": 4, "notes": "Đánh giá chỉ định chuyên môn theo hướng dẫn hiện hành"},
        outbreak_closure_days=42,
        created_by=user_objs["dieutravien_dn"].id,
    )
    mpox_rule_approved = DiseaseRuleVersion(
        id=_uid("rule.mpox.approved"),
        disease_id=mpox.id,
        version_code="mpox-v1.1-operational",
        status="approved",
        source_references=mpox_sources,
        case_definitions=mpox_case_defs,
        source_investigation_window_days=21,
        incubation_min_days=5,
        incubation_max_days=21,
        infectious_onset_offset_days=0,
        infectious_end_criteria={"description": "Theo QĐ 2265/QĐ-BYT: từ khởi phát đến khi rụng vảy và lành da hoàn toàn"},
        exposure_criteria=mpox_exposure_criteria,
        environmental_persistence_hours=24,
        followup_duration_days=21,
        followup_frequency_hours=24,
        escalation_criteria={"fever_gt_c": 38.5, "new_rash": True, "lymphadenopathy": True},
        preventive_review_rules={"pep_assessment_window_days": 4, "notes": "Đánh giá dự phòng sau phơi nhiễm khi đủ điều kiện"},
        outbreak_closure_days=42,
        approved_by=user_objs["truongnhom_dn"].id,
        approved_at=DEMO_ANCHOR - timedelta(days=25),
        approval_notes="Phê duyệt quy tắc vận hành DEMO tại TP. Đà Nẵng bám sát QĐ 2265/QĐ-BYT và WHO 27/11/2024.",
        created_by=user_objs["truongnhom_dn"].id,
    )
    dengue_rule_draft = DiseaseRuleVersion(
        id=_uid("rule.dengue.draft"),
        disease_id=dengue.id,
        version_code="dengue-v1.0-draft",
        status="draft",
        source_references=[{"code": "BYT-SXH", "title": "Hướng dẫn giám sát và phòng chống Sốt xuất huyết Dengue"}],
        case_definitions={"suspected": "Sốt cao đột ngột 2-7 ngày kèm dấu hiệu xuất huyết"},
        source_investigation_window_days=14,
        incubation_min_days=3,
        incubation_max_days=14,
        infectious_onset_offset_days=1,
        infectious_end_criteria={"description": "Hết giai đoạn nhiễm virus huyết (~5 ngày sau sốt)"},
        exposure_criteria={"vector_borne": True, "requires_human_review": True},
        environmental_persistence_hours=0,
        followup_duration_days=14,
        followup_frequency_hours=24,
        escalation_criteria={"warning_signs": True},
        preventive_review_rules={"vector_control": True},
        outbreak_closure_days=28,
        created_by=user_objs["truongnhom_dn"].id,
    )
    db.add_all([mpox_rule_draft, mpox_rule_approved, dengue_rule_draft])
    db.flush()

    # 6. Outbreaks (TP. Đà Nẵng)
    outbreak_dn = Outbreak(
        id=_uid("outbreak.dn"),
        code="OD-MPX-DN-2026",
        name="Ổ dịch Đậu mùa khỉ TP. Đà Nẵng — Giai đoạn DEMO",
        disease_id=mpox.id,
        active_rule_version_id=mpox_rule_approved.id,
        organization_id=org_dn.id,
        administrative_area_id=area_objs["KV-HC"].id,
        status="active",
        start_date=DEMO_ANCHOR - timedelta(days=20),
    )
    outbreak_hv = Outbreak(
        id=_uid("outbreak.hv"),
        code="OD-MPX-HV-2026",
        name="Ổ dịch Đậu mùa khỉ Hòa Vang (Đà Nẵng) — Giám sát Độc lập (DEMO)",
        disease_id=mpox.id,
        active_rule_version_id=mpox_rule_approved.id,
        organization_id=org_hv.id,
        administrative_area_id=area_objs["KV-HV"].id,
        status="active",
        start_date=DEMO_ANCHOR - timedelta(days=10),
    )
    db.add_all([outbreak_dn, outbreak_hv])
    db.flush()

    # 7. 30 Fictional Locations in TP. Đà Nẵng
    area_keys = ["KV-HC", "KV-TK", "KV-ST", "KV-NHS"]
    locations: list[Location] = []
    loc_names = [
        ("Nhà riêng Hư cấu 01 - Kiệt Hải Châu", "residence", "Phòng ngủ tầng 2", True, "exact_gps", 15.0),
        ("Phòng khám Đa khoa Sông Hàn (DEMO)", "clinic", "Phòng Khám 02", False, "building", 25.0),
        ("Trung tâm Hội nghị Cầu Rồng (DEMO)", "venue", "Hội trường B", False, "building", 35.0),
        ("Nhà thi đấu Cầu lông Sơn Trà (DEMO)", "venue", "Sân số 3", False, "building", 30.0),
        ("Bệnh viện Đa khoa Đà Nẵng Mô phỏng (DEMO)", "hospital", "Khu Khám Sàng Lọc", False, "building", 20.0),
        ("Tòa nhà Văn phòng Bạch Đằng (DEMO)", "workplace", "Tầng 5 - Phòng IT", False, "building", 25.0),
        ("Khách sạn Mỹ Khê Hư cấu (DEMO)", "hotel", "Phòng 304", False, "building", 20.0),
        ("Công viên Biển Đông Mô phỏng (DEMO)", "park", "Khu vực Ghế đá Tây", False, "street", 80.0),
        ("Quán Cà phê Bờ Sông Hàn (DEMO)", "venue", "Khu sân vườn", False, "building", 20.0),
        ("Chung cư An Hải Bắc (DEMO)", "residence", "Block A - Căn 804", True, "building", 30.0),
        ("Nhà hàng Hải Sản Biển Xanh (DEMO)", "venue", "Phòng VIP 1", False, "building", 25.0),
        ("Phòng tập Thể hình Thanh Khê (DEMO)", "venue", "Khu Locker Nam", False, "building", 25.0),
        ("Trạm Y tế Phường Thạch Thang (DEMO)", "clinic", "Phòng Tư vấn", False, "building", 25.0),
        ("Bến xe Trung tâm Đà Nẵng Mô phỏng (DEMO)", "transport", "Cổng số 4", False, "street", 60.0),
        ("Khu nhà trọ Hư cấu Ngũ Hành Sơn (DEMO)", "residence", "Phòng trọ số 6", True, "building", 25.0),
        ("Trung tâm Văn hóa Sức khỏe Hải Châu (DEMO)", "venue", "Phòng Sinh hoạt 1", False, "building", 30.0),
        ("Siêu thị Điện Biên Phủ (DEMO)", "venue", "Quầy thu ngân tầng 1", False, "building", 40.0),
        ("Phòng khám Da liễu Trần Phú (DEMO)", "clinic", "Phòng Thủ thuật 1", False, "building", 20.0),
        ("Nhà nghỉ Non Nước (DEMO)", "hotel", "Phòng 201", False, "building", 20.0),
        ("Văn phòng Công nghệ Phần mềm (DEMO)", "workplace", "Tầng 2", False, "building", 25.0),
        ("Quán Ăn Gia Đình Lê Duẩn (DEMO)", "venue", "Tầng trệt", False, "building", 25.0),
        ("Nhà riêng Hư cấu 22 - Đường Phan Châu Trinh", "residence", "Tầng 1", True, "building", 25.0),
        ("Sân bay Quốc tế Mô phỏng Đà Nẵng (DEMO)", "transport", "Ga đến Quốc tế", False, "street", 100.0),
        ("Trường Đại học Cộng đồng Đà Nẵng (DEMO)", "workplace", "Giảng đường C2", False, "building", 35.0),
        ("Hồ bơi Phước Mỹ (DEMO)", "venue", "Khu thay đồ", False, "building", 30.0),
        ("Phòng xét nghiệm Trung tâm Đà Nẵng (DEMO)", "hospital", "Quầy nhận mẫu", False, "building", 20.0),
        ("Chung cư Hòa Cường Nam (DEMO)", "residence", "Tháp B - Căn 1202", True, "building", 30.0),
        ("Chợ Đêm Sơn Trà Hư cấu (DEMO)", "venue", "Khu ẩm thực", False, "ward_centroid", 150.0),
        ("Trung tâm Thương mại Sông Thu Mô phỏng", "venue", "Tầng 3 - Rạp chiếu phim", False, "building", 45.0),
        ("Trạm Y tế Hòa Vang (DEMO Đà Nẵng)", "clinic", "Phòng Khám A", False, "building", 25.0),
    ]
    for idx, (lname, ltype, sub, conf, acc, rad) in enumerate(loc_names):
        if idx == 29:
            area = area_objs["KV-HV"]
            org_id = org_hv.id
            lat, lon = 16.0095, 108.1302
        else:
            ak = area_keys[idx % len(area_keys)]
            area = area_objs[ak]
            org_id = area.organization_id or org_dn.id
            lat = area.centroid_lat + ((idx % 7) - 3) * 0.0042
            lon = area.centroid_lon + (((idx * 3) % 7) - 3) * 0.0048
        loc = Location(
            id=_uid(f"loc.{idx+1}"),
            location_code=f"DD-{idx+1:04d}",
            name=lname,
            location_type=ltype,
            sublocation_label=sub,
            address_text=f"Số {10+idx} Đường Hư cấu {(idx%5)+1}, {area.name}",
            is_confidential_address=conf,
            administrative_area_id=area.id,
            organization_id=org_id,
            latitude=round(lat, 6),
            longitude=round(lon, 6),
            geom=f"SRID=4326;POINT({round(lon, 6)} {round(lat, 6)})",
            coordinate_accuracy=acc,
            uncertainty_radius_m=rad,
            provenance="demo_synthetic_dataset",
        )
        locations.append(loc)
        db.add(loc)
    db.flush()

    # 8. Persons: 12 cases + 40 contacts = 52 fictional persons in TP. Đà Nẵng
    surnames = ["Nguyễn", "Trần", "Lê", "Phạm", "Huỳnh", "Hoàng", "Võ", "Đặng", "Bùi", "Đỗ"]
    midnames = ["Văn", "Thị", "Minh", "Ngọc", "Hoàng", "Thanh", "Gia", "Quốc"]
    givennames = ["An", "Bình", "Châu", "Dũng", "Giang", "Hà", "Hải", "Khánh", "Linh", "Long", "Mai", "Nam", "Phong", "Quân", "Trang", "Tú"]

    persons: list[Person] = []
    for i in range(1, 53):
        is_hv = i == 12  # Case 12 is in Hoa Vang isolated org (Da Nang) for org isolation testing
        ak = "KV-HV" if is_hv else area_keys[(i - 1) % len(area_keys)]
        area = area_objs[ak]
        org_id = org_hv.id if is_hv else org_dn.id
        pid = _uid(f"person.{i}")
        fname = f"{surnames[i % len(surnames)]} {midnames[(i * 2) % len(midnames)]} {givennames[(i * 3) % len(givennames)]} #{i:02d}"
        byear = 1982 + (i % 22)
        p = Person(
            id=pid,
            person_code=f"NG-{i:04d}",
            anonymous_code=f"ANON-{i:04d}",
            sex="male" if i % 3 != 0 else "female",
            birth_year=byear,
            age_group="18-29" if byear >= 1997 else "30-44",
            occupation_group="Nhân viên văn phòng" if i % 2 == 0 else "Dịch vụ / Du lịch",
            organization_id=org_id,
            administrative_area_id=area.id,
            duplicate_status="none",
            provenance="demo_synthetic_dataset",
        )
        ident = PersonIdentity(
            person_id=pid,
            full_name=fname,
            national_id_encrypted=encrypt_sensitive(f"04809{i:07d}"),
            phone_encrypted=encrypt_sensitive(f"090500{i:04d}"),
            address_detail=f"Căn hộ hư cấu {i:02d}, {area.name}",
        )
        persons.append(p)
        db.add(p)
        db.add(ident)
    db.flush()

    # Duplicate record candidates: link person 49 -> person 13, person 50 -> person 14
    persons[48].duplicate_candidate_of = persons[12].id
    persons[48].duplicate_status = "suspected"
    persons[49].duplicate_candidate_of = persons[13].id
    persons[49].duplicate_status = "suspected"

    # 9. 12 Case Episodes (MPX-0001 .. MPX-0012)
    case_specs = [
        (0, "confirmed", 18, "active", False, False),   # MPX-0001: Index F0
        (1, "confirmed", 14, "active", False, False),   # MPX-0002: Linked to MPX-0001
        (2, "confirmed", 12, "active", False, False),   # MPX-0003: Shared event Cau Rong
        (3, "probable", 11, "active", False, False),    # MPX-0004: Shared event Cau Rong
        (4, "confirmed", 9, "active", False, False),    # MPX-0005: Cycle / multiple exposures
        (5, "confirmed", 5, "active", False, True),     # MPX-0006: Contact converted to confirmed case!
        (6, "confirmed", 7, "active", True, False),     # MPX-0007: Unknown source investigation!
        (7, "suspected", 4, "active", False, False),    # MPX-0008
        (8, "confirmed", 6, "active", False, False),    # MPX-0009: Badminton event Son Tra
        (9, "probable", 3, "active", False, False),     # MPX-0010
        (10, "discarded", 15, "recovered", False, False), # MPX-0011: PCR negative discarded
        (11, "confirmed", 8, "active", True, False),    # MPX-0012: Hoa Vang isolated org (Da Nang)
    ]
    cases: list[Case] = []
    converted_fu_id = _uid("followup.converted.6")
    for idx, (p_idx, cls, onset_ago, outcome, unk_src, is_conv) in enumerate(case_specs):
        p = persons[p_idx]
        ob = outbreak_hv if p_idx == 11 else outbreak_dn
        onset = DEMO_ANCHOR - timedelta(days=onset_ago)
        c = Case(
            id=_uid(f"case.{idx+1}"),
            case_code=f"MPX-{idx+1:04d}",
            person_id=p.id,
            outbreak_id=ob.id,
            disease_id=mpox.id,
            organization_id=p.organization_id,
            administrative_area_id=p.administrative_area_id,
            classification=cls,
            classification_history=[
                {
                    "classification": "suspected",
                    "changed_at": format_vn_iso(onset + timedelta(days=1)),
                    "changed_by": "dieutravien_dn",
                    "rule_version_id": str(mpox_rule_approved.id),
                    "reason": "Tiếp nhận ca nghi ngờ ban đầu tại TP. Đà Nẵng (DEMO)",
                },
                {
                    "classification": cls,
                    "changed_at": format_vn_iso(onset + timedelta(days=2)),
                    "changed_by": "truongnhom_dn",
                    "rule_version_id": str(mpox_rule_approved.id),
                    "reason": "Cập nhật phân loại theo kết quả xét nghiệm và yếu tố dịch tễ",
                },
            ],
            symptom_onset_at=onset,
            symptom_onset_precision="hour_window",
            reported_at=onset + timedelta(days=1),
            infectious_start_at=onset,
            infectious_end_at=onset + timedelta(days=21),
            outcome=outcome,
            converted_from_followup_id=converted_fu_id if is_conv else None,
            rule_version_id=mpox_rule_approved.id,
            verification_status="verified" if cls in {"confirmed", "discarded"} else "pending_review",
            reviewed_by=user_objs["truongnhom_dn"].id,
            reviewed_at=onset + timedelta(days=2),
            provenance="demo_synthetic_dataset",
        )
        cases.append(c)
        db.add(c)
    db.flush()

    for idx, (p_idx, cls, onset_ago, outcome, unk_src, is_conv) in enumerate(case_specs):
        c = cases[idx]
        onset = DEMO_ANCHOR - timedelta(days=onset_ago)
        db.add(
            Investigation(
                id=_uid(f"inv.{idx+1}"),
                case_id=c.id,
                investigator_id=user_objs["dieutravien_hv" if p_idx == 11 else "dieutravien_dn"].id,
                investigation_date=onset + timedelta(days=1),
                symptoms={"fever_gt_38_5": True, "vesicular_rash": cls != "discarded", "lymphadenopathy": cls == "confirmed"},
                clinical_notes="Hồ sơ lâm sàng tổng hợp tại TP. Đà Nẵng phục vụ trình diễn DEMO.",
                travel_history=[{"destination": "Nội thành Đà Nẵng", "notes": "Không đi ngoài địa bàn trong 21 ngày"}] if not unk_src else [],
                risk_exposures={"close_contact_21d": not unk_src},
                unknown_source_flag=unk_src,
                source_investigation_notes=(
                    "Không tìm thấy mối liên hệ dịch tễ rõ ràng trong 21 ngày trước khởi phát; đang tiếp tục rà soát GIS Đà Nẵng."
                    if unk_src
                    else "Đã khai thác lịch sử tiếp xúc trong 21 ngày."
                ),
                completeness_status="in_progress" if unk_src else "completed",
                rule_version_id=mpox_rule_approved.id,
            )
        )

        if cls in {"confirmed", "discarded"}:
            db.add(
                LabResult(
                    id=_uid(f"lab.{idx+1}"),
                    case_id=c.id,
                    sample_code=f"XN-MPX-{idx+1:04d}",
                    sample_type="Dịch nốt phỏng / Phết họng",
                    test_method="Real-time PCR MPXV",
                    result="negative" if cls == "discarded" else "positive",
                    ct_value=None if cls == "discarded" else round(21.5 + idx * 0.8, 1),
                    collected_at=onset + timedelta(days=1, hours=4),
                    reported_at=onset + timedelta(days=2),
                    lab_name="Khoa Xét nghiệm CDC Đà Nẵng (DEMO)",
                    verified_by=user_objs["xetnghiem_dn"].id,
                )
            )
    db.flush()

    # 10. Shared Events (TP. Đà Nẵng)
    ev1 = Event(
        id=_uid("event.1"),
        event_code="SK-0001",
        name="Hội thảo Cộng đồng Cầu Rồng (DEMO)",
        event_type="conference",
        outbreak_id=outbreak_dn.id,
        location_id=locations[2].id,
        organization_id=org_dn.id,
        start_at=DEMO_ANCHOR - timedelta(days=16, hours=4),
        end_at=DEMO_ANCHOR - timedelta(days=16),
        time_precision="exact_minute",
        expected_participants_count=35,
        description="Sự kiện tập trung nhiều ca và người tiếp xúc trong ổ dịch DEMO Đà Nẵng.",
    )
    ev2 = Event(
        id=_uid("event.2"),
        event_code="SK-0002",
        name="Giải Cầu lông Sơn Trà (DEMO)",
        event_type="sports",
        outbreak_id=outbreak_dn.id,
        location_id=locations[3].id,
        organization_id=org_dn.id,
        start_at=DEMO_ANCHOR - timedelta(days=10, hours=3),
        end_at=DEMO_ANCHOR - timedelta(days=10),
        time_precision="hour_window",
        expected_participants_count=20,
        description="Sự kiện thể thao có tiếp xúc gần và dùng chung phòng thay đồ.",
    )
    ev3 = Event(
        id=_uid("event.3"),
        event_code="SK-0003",
        name="Sinh hoạt CLB Sức khỏe Hải Châu (DEMO)",
        event_type="social_gathering",
        outbreak_id=outbreak_dn.id,
        location_id=locations[15].id,
        organization_id=org_dn.id,
        start_at=DEMO_ANCHOR - timedelta(days=6, hours=2),
        end_at=DEMO_ANCHOR - timedelta(days=6),
        time_precision="hour_window",
        expected_participants_count=12,
        description="Buổi sinh hoạt chung có nhiều mối tiếp xúc chồng chéo.",
    )
    db.add_all([ev1, ev2, ev3])
    db.flush()

    for pid_idx in [0, 2, 3, 12, 13, 14, 15]:
        db.add(
            EventParticipant(
                id=_uid(f"ep.1.{pid_idx}"),
                event_id=ev1.id,
                person_id=persons[pid_idx].id,
                case_id=cases[pid_idx].id if pid_idx < 12 else None,
                verification_status="verified",
            )
        )
    for pid_idx in [4, 8, 16, 17, 18]:
        db.add(
            EventParticipant(
                id=_uid(f"ep.2.{pid_idx}"),
                event_id=ev2.id,
                person_id=persons[pid_idx].id,
                case_id=cases[pid_idx].id if pid_idx < 12 else None,
                verification_status="verified",
            )
        )
    for pid_idx in [5, 7, 19, 20]:
        db.add(
            EventParticipant(
                id=_uid(f"ep.3.{pid_idx}"),
                event_id=ev3.id,
                person_id=persons[pid_idx].id,
                case_id=cases[pid_idx].id if pid_idx < 12 else None,
                verification_status="pending_review",
            )
        )

    # 11. Location Visits (reported vs inferred paths + spatial-temporal test scenarios)
    for seq, (loc_idx, days_ago, dur_h, inferred, sub, prec) in enumerate(
        [
            (0, 18, 10, False, "Phòng ngủ tầng 2", "hour_window"),
            (1, 17, 2, False, "Phòng Khám 02", "exact_minute"),
            (2, 16, 4, False, "Hội trường B", "exact_minute"),
            (4, 15, 6, True, "Khu Khám Sàng Lọc", "hour_window"),
        ],
        start=1,
    ):
        arr = DEMO_ANCHOR - timedelta(days=days_ago, hours=4)
        db.add(
            LocationVisit(
                id=_uid(f"lv.c1.{seq}"),
                person_id=persons[0].id,
                case_id=cases[0].id,
                location_id=locations[loc_idx].id,
                sublocation_detail=sub,
                arrived_at=arr,
                departed_at=arr + timedelta(hours=dur_h),
                time_precision=prec,
                sequence_order=seq,
                is_inferred=inferred,
                visit_purpose="Di chuyển điều tra DEMO Đà Nẵng",
            )
        )

    extra_visits = [
        (1, 1, 0, 17, 3, False, "Phòng ngủ tầng 2", "hour_window"),
        (1, 2, 8, 15, 2, False, "Khu sân vườn", "exact_minute"),
        (2, 1, 2, 16, 4, False, "Hội trường B", "exact_minute"),
        (2, 2, 6, 11, 3, False, "Phòng 304", "hour_window"),
        (4, 1, 3, 10, 3, False, "Sân số 3", "hour_window"),
        (5, 1, 8, 15, 2, False, "Khu sân vườn", "exact_minute"),
        (5, 2, 15, 6, 2, False, "Phòng Sinh hoạt 1", "hour_window"),
        (8, 1, 3, 10, 3, False, "Sân số 3", "hour_window"),
        # Spatial-temporal overlap WITHOUT qualifying exposure (different room at hotel DD-0007 -> rejected!)
        (10, 1, 6, 11, 2, False, "Phòng 509 (Tầng khác)", "exact_minute"),
        # Contact #21 (persons[20]) overlaps with MPX-0001 at Clinic DD-0002 -> pending spatial candidate!
        (20, 1, 1, 17, 1, False, "Phòng Khám 02", "exact_minute"),
        # Contact #22 (persons[21]) has day_only / missing time precision at Cafe DD-0009 -> uncertain!
        (21, 1, 8, 15, 0, False, "Khu sân vườn", "day_only"),
    ]
    for p_idx, seq, l_idx, d_ago, dur_h, inf, sub, prec in extra_visits:
        arr = DEMO_ANCHOR - timedelta(days=d_ago, hours=3)
        db.add(
            LocationVisit(
                id=_uid(f"lv.p{p_idx}.{seq}"),
                person_id=persons[p_idx].id,
                case_id=cases[p_idx].id if p_idx < 12 else None,
                location_id=locations[l_idx].id,
                sublocation_detail=sub,
                arrived_at=arr,
                departed_at=(arr + timedelta(hours=dur_h)) if dur_h > 0 else None,
                time_precision=prec,
                sequence_order=seq,
                is_inferred=inf,
            )
        )

    for c_idx in range(12, 52):
        if c_idx in {20, 21}:
            continue
        loc = locations[(c_idx * 2) % 29]
        arr = DEMO_ANCHOR - timedelta(days=(c_idx % 12) + 2, hours=2)
        db.add(
            LocationVisit(
                id=_uid(f"lv.contact.{c_idx}"),
                person_id=persons[c_idx].id,
                location_id=loc.id,
                sublocation_detail=loc.sublocation_label,
                arrived_at=arr,
                departed_at=arr + timedelta(hours=2),
                time_precision="hour_window",
                sequence_order=1,
                is_inferred=False,
            )
        )
    db.flush()

    # 12. Exposures
    verified_pairs = [
        (0, 0, 1, 0, None, "direct_physical", "forward", 17, "verified"),
        (0, 0, 2, 2, 0, "shared_event", "forward", 16, "verified"),
        (0, 0, 3, 2, 0, "face_to_face", "forward", 16, "pending_review"),
        (1, 1, 5, 8, None, "face_to_face", "forward", 15, "verified"),
        (2, 2, 4, 6, None, "direct_physical", "forward", 13, "verified"),
        (4, 4, 0, 1, None, "indirect_fomite", "unknown", 11, "uncertain"),
        (4, 4, 8, 3, 1, "shared_event", "forward", 10, "verified"),
        (5, 5, 7, 15, 2, "shared_event", "forward", 6, "pending_review"),
        (0, 0, 12, 2, 0, "face_to_face", "forward", 16, "verified"),
        (2, 2, 12, 10, None, "direct_physical", "forward", 4, "verified"),
        (2, 2, 10, 6, None, "spatial_temporal_candidate", "unknown", 11, "rejected"),
    ]
    exposure_objs: list[Exposure] = []
    for idx, (s_p, s_c, t_p, l_i, e_i, etype, direc, d_ago, vstat) in enumerate(verified_pairs):
        ts = DEMO_ANCHOR - timedelta(days=d_ago)
        exp = Exposure(
            id=_uid(f"exp.core.{idx+1}"),
            outbreak_id=outbreak_dn.id,
            disease_id=mpox.id,
            source_person_id=persons[s_p].id,
            source_case_id=cases[s_c].id,
            target_person_id=persons[t_p].id,
            location_id=locations[l_i].id if l_i is not None else None,
            event_id=[ev1, ev2, ev3][e_i].id if e_i is not None else None,
            exposure_type=etype,
            directionality=direc,
            exposure_start_at=ts - timedelta(hours=2),
            exposure_end_at=ts,
            time_precision="exact_minute" if vstat == "verified" else "hour_window",
            coordinate_accuracy="building",
            verification_status=vstat,
            confidence_level="high" if vstat == "verified" else "low",
            evidence_summary={"source": "demo_dataset_danang"},
            rejection_reason="Khác phòng/tầng tại Khách sạn Mỹ Khê, không dùng chung vật dụng hay tiếp xúc trực tiếp." if vstat == "rejected" else None,
            is_spatial_candidate=(etype == "spatial_temporal_candidate"),
            rule_version_id=mpox_rule_approved.id,
            reviewed_by=user_objs["truongnhom_dn"].id if vstat in {"verified", "rejected"} else None,
            reviewed_at=ts + timedelta(hours=5) if vstat in {"verified", "rejected"} else None,
        )
        exposure_objs.append(exp)
        db.add(exp)

    contact_exposures: dict[int, Exposure] = {}
    for c_idx in range(13, 52):
        src_c_idx = c_idx % 9
        d_ago = (c_idx % 14) + 2
        ts = DEMO_ANCHOR - timedelta(days=d_ago)
        loc_idx = (c_idx * 2) % 29
        vstat = "pending_review" if c_idx in {20, 21} else "verified"
        exp = Exposure(
            id=_uid(f"exp.c.{c_idx}"),
            outbreak_id=outbreak_dn.id,
            disease_id=mpox.id,
            source_person_id=persons[src_c_idx].id,
            source_case_id=cases[src_c_idx].id,
            target_person_id=persons[c_idx].id,
            location_id=locations[loc_idx].id,
            exposure_type="face_to_face" if c_idx % 2 == 0 else "indirect_fomite",
            directionality="forward",
            exposure_start_at=ts - timedelta(hours=1),
            exposure_end_at=ts,
            time_precision="day_only" if c_idx == 21 else "hour_window",
            coordinate_accuracy="building",
            verification_status=vstat,
            confidence_level="medium",
            is_spatial_candidate=(c_idx in {20, 21}),
            rule_version_id=mpox_rule_approved.id,
            reviewed_by=user_objs["dieutravien_dn"].id if vstat == "verified" else None,
            reviewed_at=ts + timedelta(hours=4) if vstat == "verified" else None,
        )
        contact_exposures[c_idx] = exp
        db.add(exp)
    db.flush()

    db.add(
        TransmissionHypothesis(
            id=_uid("hyp.1"),
            outbreak_id=outbreak_dn.id,
            source_case_id=cases[4].id,
            target_case_id=cases[6].id,
            hypothesis_status="proposed",
            rationale="Giả thuyết lây truyền gián tiếp đang điều tra cho ca nguồn chưa rõ MPX-0007 tại Đà Nẵng.",
            evidence={"common_district": "KV-ST", "requires_verification": True},
            rule_version_id=mpox_rule_approved.id,
        )
    )

    # 13. 40 Contact Follow-ups
    fu_conv_start = DEMO_ANCHOR - timedelta(days=15)
    db.add(
        ContactFollowup(
            id=converted_fu_id,
            person_id=persons[5].id,
            outbreak_id=outbreak_dn.id,
            disease_id=mpox.id,
            organization_id=org_dn.id,
            primary_exposure_id=exposure_objs[3].id,
            monitoring_status="converted_to_case",
            last_exposure_at=fu_conv_start,
            monitoring_start_at=fu_conv_start,
            monitoring_end_at=vn_end_of_day_after(fu_conv_start, 21),
            escalation_flag=True,
            preventive_review_status="reviewed",
            rule_version_id=mpox_rule_approved.id,
        )
    )

    p12_last = DEMO_ANCHOR - timedelta(days=4)
    fu_12 = ContactFollowup(
        id=_uid("followup.12"),
        person_id=persons[12].id,
        outbreak_id=outbreak_dn.id,
        disease_id=mpox.id,
        organization_id=org_dn.id,
        primary_exposure_id=exposure_objs[9].id,
        monitoring_status="active",
        last_exposure_at=p12_last,
        monitoring_start_at=DEMO_ANCHOR - timedelta(days=16),
        monitoring_end_at=vn_end_of_day_after(p12_last, 21),
        escalation_flag=False,
        preventive_review_status="reviewed",
        rule_version_id=mpox_rule_approved.id,
    )
    db.add(fu_12)

    followups_created: list[tuple[int, ContactFollowup, bool]] = []
    for c_idx in range(13, 52):
        exp = contact_exposures[c_idx]
        last_exp = exp.exposure_end_at
        fu_status = "completed" if c_idx in {45, 46} else "active"
        esc = c_idx in {14, 15}
        fu = ContactFollowup(
            id=_uid(f"followup.{c_idx}"),
            person_id=persons[c_idx].id,
            outbreak_id=outbreak_dn.id,
            disease_id=mpox.id,
            organization_id=org_dn.id,
            primary_exposure_id=exp.id,
            monitoring_status=fu_status,
            last_exposure_at=last_exp,
            monitoring_start_at=last_exp,
            monitoring_end_at=vn_end_of_day_after(last_exp, 21),
            escalation_flag=esc,
            preventive_review_status="pending" if c_idx % 3 == 0 else "reviewed",
            rule_version_id=mpox_rule_approved.id,
        )
        db.add(fu)
        followups_created.append((c_idx, fu, esc))
    db.flush()

    for c_idx, fu, esc in followups_created:
        db.add(
            DailyMonitoring(
                id=_uid(f"dm.{c_idx}.1"),
                followup_id=fu.id,
                monitoring_date=(DEMO_ANCHOR - timedelta(days=1)).date(),
                contacted_successfully=True,
                method="phone",
                has_symptoms=esc,
                temperature_c=38.7 if esc else 36.7,
                symptoms_list=["Sốt > 38.5°C", "Mệt mỏi"] if esc else [],
                notes="Cần khám sàng lọc gấp" if esc else "Sức khỏe ổn định, không triệu chứng",
                recorded_by=user_objs["dieutravien_dn"].id,
            )
        )
    db.flush()

    # 14. Tasks & Alerts
    db.add_all(
        [
            Task(
                id=_uid("task.1"),
                outbreak_id=outbreak_dn.id,
                organization_id=org_dn.id,
                related_case_id=cases[6].id,
                title="Điều tra bổ sung nguồn lây ca MPX-0007 (chưa rõ nguồn)",
                description="Phỏng vấn lại lịch sử di chuyển 21 ngày và đối chiếu GIS tại Sơn Trà, Đà Nẵng.",
                task_type="source_investigation",
                priority="high",
                status="open",
                assigned_to=user_objs["dieutravien_dn"].id,
                due_at=DEMO_ANCHOR + timedelta(days=1),
            ),
            Task(
                id=_uid("task.2"),
                outbreak_id=outbreak_dn.id,
                organization_id=org_dn.id,
                related_exposure_id=contact_exposures[20].id,
                title="Thẩm định ứng viên phơi nhiễm tại Phòng khám Sông Hàn",
                description="Kiểm tra thời gian tiếp xúc thực tế của NG-0021 với ca MPX-0001.",
                task_type="exposure_verification",
                priority="high",
                status="open",
                assigned_to=user_objs["truongnhom_dn"].id,
                due_at=DEMO_ANCHOR + timedelta(hours=18),
            ),
            Alert(
                id=_uid("alert.1"),
                outbreak_id=outbreak_dn.id,
                organization_id=org_dn.id,
                alert_type="symptom_escalation",
                severity="critical",
                title="Người tiếp xúc NG-0015 có sốt 38.7°C trong kỳ theo dõi 21 ngày",
                message="Cần đánh giá chuyển phân loại ca nghi ngờ theo quy tắc mpox-v1.1-operational.",
                related_entity_type="contact_followup",
                related_entity_id=str(_uid("followup.14")),
                is_acknowledged=False,
            ),
            Alert(
                id=_uid("alert.2"),
                outbreak_id=outbreak_dn.id,
                organization_id=org_dn.id,
                alert_type="duplicate_candidate",
                severity="warning",
                title="Phát hiện 2 cặp hồ sơ nghi ngờ trùng lặp",
                message="Vui lòng rà soát danh sách trùng lặp trước khi gộp hồ sơ cá nhân.",
                related_entity_type="person",
                related_entity_id=str(persons[48].id),
                is_acknowledged=False,
            ),
        ]
    )

    record_audit_log(
        db,
        action="DEMO_DATASET_SEEDED",
        entity_type="system",
        actor_username="system_seed",
        organization_id=org_dn.id,
        after_state={"city": "TP. Đà Nẵng", "cases": 12, "contacts": 40, "locations": 30, "demo_mode": True},
        reason="Khởi tạo dữ liệu tổng hợp DEMO định danh giả tại TP. Đà Nẵng",
    )
    db.commit()


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed_database(session)
        print("[EpiTrace GIS] Seed Da Nang DEMO dataset completed successfully.")
    finally:
        session.close()
