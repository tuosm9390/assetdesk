from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import (
    AssetAssignment,
    AssetCategory,
    AssetStatus,
    Attachment,
    AuditLog,
    BillingCycle,
    ChecklistItemType,
    Department,
    HardwareAsset,
    Holiday,
    KbArticle,
    LicenseAssignment,
    LicenseStatus,
    LicenseType,
    Notification,
    NotificationType,
    RefreshToken,
    SlaPolicy,
    SoftwareLicense,
    Ticket,
    TicketCategory,
    TicketChecklist,
    TicketComment,
    TicketPriority,
    TicketStatus,
    TicketType,
    User,
    UserRole,
    UserStatus,
)

DEMO_PASSWORD = "demo1234!"

DEMO_EMAIL_BY_ROLE: dict[UserRole, str] = {
    UserRole.EMPLOYEE: "employee@assetdesk.demo",
    UserRole.AGENT: "agent@assetdesk.demo",
    UserRole.ADMIN: "admin@assetdesk.demo",
}


async def seed_demo_data(db: AsyncSession, *, force_reset: bool = False) -> dict[str, int]:
    """데모 시나리오용 초기 데이터를 생성하거나(비어 있을 때), force_reset 시 초기화합니다."""
    existing_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    if existing_users > 0 and not force_reset:
        return {"skipped": 1}

    if force_reset:
        # FK 의존성 역순으로 테이블 정리
        for model in (
            AuditLog,
            Notification,
            Attachment,
            TicketComment,
            TicketChecklist,
            Ticket,
            KbArticle,
            LicenseAssignment,
            SoftwareLicense,
            AssetAssignment,
            HardwareAsset,
            RefreshToken,
            User,
            Department,
            SlaPolicy,
            Holiday,
        ):
            await db.execute(delete(model))
        await db.flush()

    now = datetime.now(UTC)
    today = date.today()
    pw_hash = hash_password(DEMO_PASSWORD)

    # 1. 부서
    dept_it = Department(name="IT운영팀", code="IT")
    dept_dev = Department(name="프로덕트개발팀", code="DEV")
    dept_design = Department(name="프로덕트디자인팀", code="DESIGN")
    dept_hr = Department(name="피플팀", code="HR")
    dept_sales = Department(name="비즈니스팀", code="SALES")
    db.add_all([dept_it, dept_dev, dept_design, dept_hr, dept_sales])
    await db.flush()

    # 2. 사용자 (3개 데모 대표 계정 + 실무 시나리오용 임직원)
    admin = User(
        department_id=dept_it.id,
        email=DEMO_EMAIL_BY_ROLE[UserRole.ADMIN],
        password_hash=pw_hash,
        name="박서준",
        job_title="IT 인프라 팀장",
        role=UserRole.ADMIN.value,
        status=UserStatus.ACTIVE.value,
    )
    agent = User(
        department_id=dept_it.id,
        email=DEMO_EMAIL_BY_ROLE[UserRole.AGENT],
        password_hash=pw_hash,
        name="이지현",
        job_title="IT 헬프데스크 매니저",
        role=UserRole.AGENT.value,
        status=UserStatus.ACTIVE.value,
    )
    employee = User(
        department_id=dept_dev.id,
        email=DEMO_EMAIL_BY_ROLE[UserRole.EMPLOYEE],
        password_hash=pw_hash,
        name="김민수",
        job_title="풀스택 엔지니어",
        role=UserRole.EMPLOYEE.value,
        status=UserStatus.ACTIVE.value,
    )
    designer = User(
        department_id=dept_design.id,
        email="yuna.choi@assetdesk.demo",
        password_hash=pw_hash,
        name="최유나",
        job_title="프로덕트 디자이너",
        role=UserRole.EMPLOYEE.value,
        status=UserStatus.ACTIVE.value,
    )
    new_hire = User(
        department_id=dept_dev.id,
        email="dohyun.jung@assetdesk.demo",
        password_hash=pw_hash,
        name="정도현",
        job_title="백엔드 엔지니어 (입사 예정)",
        role=UserRole.EMPLOYEE.value,
        status=UserStatus.ONBOARDING.value,
    )
    leaver = User(
        department_id=dept_sales.id,
        email="haneul.kang@assetdesk.demo",
        password_hash=pw_hash,
        name="강하늘",
        job_title="어카운트 매니저 (퇴사 예정)",
        role=UserRole.EMPLOYEE.value,
        status=UserStatus.OFFBOARDING.value,
    )
    hr_lead = User(
        department_id=dept_hr.id,
        email="soyeon.han@assetdesk.demo",
        password_hash=pw_hash,
        name="한소연",
        job_title="피플 매니저",
        role=UserRole.EMPLOYEE.value,
        status=UserStatus.ACTIVE.value,
    )
    users = [admin, agent, employee, designer, new_hire, leaver, hr_lead]
    db.add_all(users)
    await db.flush()

    # 3. SLA 정책 & 공휴일
    sla_p1 = SlaPolicy(
        priority=TicketPriority.P1.value,
        first_response_minutes=30,
        resolution_minutes=240,
        business_hours_only=False,
    )
    sla_p2 = SlaPolicy(
        priority=TicketPriority.P2.value,
        first_response_minutes=60,
        resolution_minutes=480,
        business_hours_only=True,
    )
    sla_p3 = SlaPolicy(
        priority=TicketPriority.P3.value,
        first_response_minutes=240,
        resolution_minutes=1440,
        business_hours_only=True,
    )
    sla_p4 = SlaPolicy(
        priority=TicketPriority.P4.value,
        first_response_minutes=480,
        resolution_minutes=2400,
        business_hours_only=True,
    )
    db.add_all([sla_p1, sla_p2, sla_p3, sla_p4])

    holidays = [
        Holiday(holiday_date=date(2026, 1, 1), name="신정"),
        Holiday(holiday_date=date(2026, 3, 1), name="삼일절"),
        Holiday(holiday_date=date(2026, 5, 5), name="어린이날"),
        Holiday(holiday_date=date(2026, 6, 6), name="현충일"),
        Holiday(holiday_date=date(2026, 8, 15), name="광복절"),
        Holiday(holiday_date=date(2026, 10, 3), name="개천절"),
        Holiday(holiday_date=date(2026, 10, 9), name="한글날"),
        Holiday(holiday_date=date(2026, 12, 25), name="성탄절"),
    ]
    db.add_all(holidays)
    await db.flush()

    # 4. 하드웨어 자산
    mbp_emp = HardwareAsset(
        asset_tag="AST-NB-0001",
        serial_number="C02Z9123MD6R",
        category=AssetCategory.LAPTOP.value,
        name="MacBook Pro 14 (M3 Pro)",
        manufacturer="Apple",
        model_name="A2992",
        status=AssetStatus.ASSIGNED.value,
        current_user_id=employee.id,
        purchased_at=today - timedelta(days=320),
        warranty_expires_at=today + timedelta(days=410),
        purchase_price=3290000,
        location="본사 7층 개발존",
    )
    mon_emp = HardwareAsset(
        asset_tag="AST-MN-0012",
        serial_number="DL-U2723QE-8821",
        category=AssetCategory.MONITOR.value,
        name="Dell UltraSharp 27 4K",
        manufacturer="Dell",
        model_name="U2723QE",
        status=AssetStatus.ASSIGNED.value,
        current_user_id=employee.id,
        purchased_at=today - timedelta(days=320),
        warranty_expires_at=today + timedelta(days=775),
        purchase_price=790000,
        location="본사 7층 개발존",
    )
    mbp_designer = HardwareAsset(
        asset_tag="AST-NB-0002",
        serial_number="C02Z9188MD6R",
        category=AssetCategory.LAPTOP.value,
        name="MacBook Pro 16 (M3 Max)",
        manufacturer="Apple",
        model_name="A2991",
        status=AssetStatus.ASSIGNED.value,
        current_user_id=designer.id,
        purchased_at=today - timedelta(days=200),
        warranty_expires_at=today + timedelta(days=530),
        purchase_price=4890000,
        location="본사 6층 디자인존",
    )
    nb_leaver = HardwareAsset(
        asset_tag="AST-NB-0003",
        serial_number="PF3X9920LEN",
        category=AssetCategory.LAPTOP.value,
        name="ThinkPad X1 Carbon Gen 11",
        manufacturer="Lenovo",
        model_name="21HM002EKR",
        status=AssetStatus.ASSIGNED.value,
        current_user_id=leaver.id,
        purchased_at=today - timedelta(days=680),
        warranty_expires_at=today + timedelta(days=25),
        purchase_price=2450000,
        location="본사 5층 비즈니스존",
    )
    nb_stock = HardwareAsset(
        asset_tag="AST-NB-0004",
        serial_number="C02M4NEW0099",
        category=AssetCategory.LAPTOP.value,
        name="MacBook Pro 14 (M4 Pro)",
        manufacturer="Apple",
        model_name="A3112",
        status=AssetStatus.IN_STOCK.value,
        current_user_id=None,
        purchased_at=today - timedelta(days=14),
        warranty_expires_at=today + timedelta(days=1080),
        purchase_price=3490000,
        location="본사 3층 IT 창고",
    )
    mon_stock = HardwareAsset(
        asset_tag="AST-MN-0015",
        serial_number="LG-27UP850-4410",
        category=AssetCategory.MONITOR.value,
        name="LG 27인치 4K UHD 모니터",
        manufacturer="LG Electronics",
        model_name="27UP850N",
        status=AssetStatus.IN_STOCK.value,
        current_user_id=None,
        purchased_at=today - timedelta(days=40),
        warranty_expires_at=today + timedelta(days=690),
        purchase_price=580000,
        location="본사 3층 IT 창고",
    )
    nb_repair = HardwareAsset(
        asset_tag="AST-NB-0005",
        serial_number="C02Z4410REP",
        category=AssetCategory.LAPTOP.value,
        name="MacBook Air 15 (M2)",
        manufacturer="Apple",
        model_name="A2941",
        status=AssetStatus.IN_REPAIR.value,
        current_user_id=None,
        purchased_at=today - timedelta(days=540),
        warranty_expires_at=today + timedelta(days=190),
        purchase_price=1990000,
        location="애플 공인 서비스센터 (배터리 교체)",
    )
    assets = [mbp_emp, mon_emp, mbp_designer, nb_leaver, nb_stock, mon_stock, nb_repair]
    db.add_all(assets)
    await db.flush()

    db.add_all(
        [
            AssetAssignment(
                asset_id=mbp_emp.id,
                user_id=employee.id,
                assigned_by=agent.id,
                assigned_at=now - timedelta(days=300),
                note="신규 입사 표준 개발 장비 지급",
            ),
            AssetAssignment(
                asset_id=mon_emp.id,
                user_id=employee.id,
                assigned_by=agent.id,
                assigned_at=now - timedelta(days=300),
                note="개발팀 듀얼 모니터 지급",
            ),
            AssetAssignment(
                asset_id=mbp_designer.id,
                user_id=designer.id,
                assigned_by=agent.id,
                assigned_at=now - timedelta(days=195),
                note="디자인팀 고사양 노트북 지급",
            ),
            AssetAssignment(
                asset_id=nb_leaver.id,
                user_id=leaver.id,
                assigned_by=admin.id,
                assigned_at=now - timedelta(days=650),
                note="영업팀 외근용 경량 노트북 지급",
            ),
        ]
    )

    # 5. SaaS / 소프트웨어 라이선스
    lic_github = SoftwareLicense(
        name="GitHub Enterprise",
        vendor="GitHub",
        plan_name="Enterprise Cloud",
        license_type=LicenseType.SEAT_BASED.value,
        total_seats=20,
        cost_per_seat=29000,
        billing_cycle=BillingCycle.MONTHLY.value,
        renewal_date=today + timedelta(days=120),
        status=LicenseStatus.ACTIVE.value,
        notes="개발팀 소스코드 저장소 및 Actions",
    )
    lic_figma = SoftwareLicense(
        name="Figma Organization",
        vendor="Figma",
        plan_name="Organization",
        license_type=LicenseType.SEAT_BASED.value,
        total_seats=5,
        cost_per_seat=62000,
        billing_cycle=BillingCycle.ANNUAL.value,
        renewal_date=today + timedelta(days=18),
        status=LicenseStatus.EXPIRING.value,
        notes="갱신 30일 이내 - 유휴 시트 점검 필요",
    )
    lic_jetbrains = SoftwareLicense(
        name="JetBrains All Products Pack",
        vendor="JetBrains",
        plan_name="Commercial Annual",
        license_type=LicenseType.SEAT_BASED.value,
        total_seats=10,
        cost_per_seat=380000,
        billing_cycle=BillingCycle.ANNUAL.value,
        renewal_date=today + timedelta(days=85),
        status=LicenseStatus.ACTIVE.value,
        notes="IntelliJ / PyCharm / WebStorm 통합 라이선스",
    )
    lic_notion = SoftwareLicense(
        name="Notion Business",
        vendor="Notion Labs",
        plan_name="Business",
        license_type=LicenseType.SEAT_BASED.value,
        total_seats=30,
        cost_per_seat=22000,
        billing_cycle=BillingCycle.MONTHLY.value,
        renewal_date=today + timedelta(days=12),
        status=LicenseStatus.EXPIRING.value,
        notes="전사 위키 및 프로젝트 협업",
    )
    licenses = [lic_github, lic_figma, lic_jetbrains, lic_notion]
    db.add_all(licenses)
    await db.flush()

    db.add_all(
        [
            LicenseAssignment(
                license_id=lic_github.id,
                user_id=employee.id,
                assigned_by=agent.id,
                note="프로덕트개발팀 기본 시트",
            ),
            LicenseAssignment(
                license_id=lic_jetbrains.id,
                user_id=employee.id,
                assigned_by=agent.id,
                note="PyCharm/WebStorm 사용",
            ),
            LicenseAssignment(
                license_id=lic_figma.id,
                user_id=designer.id,
                assigned_by=agent.id,
                note="디자인 시스템 편집 권한",
            ),
            LicenseAssignment(
                license_id=lic_notion.id,
                user_id=employee.id,
                assigned_by=admin.id,
                note="전사 기본 계정",
            ),
            LicenseAssignment(
                license_id=lic_notion.id,
                user_id=leaver.id,
                assigned_by=admin.id,
                note="전사 기본 계정 (퇴사 시 회수 대상)",
            ),
        ]
    )

    # 6. 샘플 티켓 (장애, 요청, 입사, 퇴사)
    tkt_1 = Ticket(
        ticket_number="TKT-2026-0001",
        type=TicketType.INCIDENT.value,
        category=TicketCategory.HARDWARE.value,
        priority=TicketPriority.P2.value,
        status=TicketStatus.IN_PROGRESS.value,
        title="MacBook Pro USB-C 포트 충전 간헐적 끊김 현상",
        description="오전부터 좌측 상단 포트에 어댑터를 연결해도 충전이 자주 끊깁니다. 4K 모니터 출력도 가끔 깜빡입니다.",
        requester_id=employee.id,
        assignee_id=agent.id,
        hardware_asset_id=mbp_emp.id,
        sla_policy_id=sla_p2.id,
        first_responded_at=now - timedelta(hours=2),
        sla_response_due_at=now - timedelta(hours=1),
        sla_resolution_due_at=now + timedelta(hours=5),
    )
    tkt_2 = Ticket(
        ticket_number="TKT-2026-0002",
        type=TicketType.INCIDENT.value,
        category=TicketCategory.NETWORK.value,
        priority=TicketPriority.P1.value,
        status=TicketStatus.OPEN.value,
        title="[긴급] 7층 개발존 사내 VPN 접속 타임아웃 발생",
        description="프로덕션 점검을 위해 사내 VPN 연결 시 인증 단계에서 타임아웃이 발생하고 있습니다.",
        requester_id=employee.id,
        assignee_id=None,
        sla_policy_id=sla_p1.id,
        sla_response_due_at=now + timedelta(minutes=25),
        sla_resolution_due_at=now + timedelta(hours=3, minutes=45),
    )
    tkt_3 = Ticket(
        ticket_number="TKT-2026-0003",
        type=TicketType.OFFBOARDING.value,
        category=TicketCategory.ACCOUNT.value,
        priority=TicketPriority.P2.value,
        status=TicketStatus.IN_PROGRESS.value,
        title="[퇴사 오프보딩] 강하늘 님 장비 및 SaaS 라이선스 회수",
        description="금주 금요일 퇴사 예정입니다. 지급된 노트북 및 Notion 라이선스, 사내 계정 회수 부탁드립니다.",
        requester_id=hr_lead.id,
        assignee_id=agent.id,
        target_user_id=leaver.id,
        sla_policy_id=sla_p2.id,
        first_responded_at=now - timedelta(hours=5),
        sla_response_due_at=now - timedelta(hours=4),
        sla_resolution_due_at=now + timedelta(days=1),
    )
    tkt_4 = Ticket(
        ticket_number="TKT-2026-0004",
        type=TicketType.ONBOARDING.value,
        category=TicketCategory.HARDWARE.value,
        priority=TicketPriority.P3.value,
        status=TicketStatus.OPEN.value,
        title="[입사 온보딩] 정도현 님(백엔드) 개발 장비 및 계정 준비",
        description="다음 주 월요일 입사 예정인 백엔드 엔지니어 장비 지급 및 GitHub/JetBrains 계정 준비 요청드립니다.",
        requester_id=hr_lead.id,
        assignee_id=agent.id,
        target_user_id=new_hire.id,
        sla_policy_id=sla_p3.id,
        sla_response_due_at=now + timedelta(hours=3),
        sla_resolution_due_at=now + timedelta(days=2),
    )
    tickets = [tkt_1, tkt_2, tkt_3, tkt_4]
    db.add_all(tickets)
    await db.flush()

    # 체크리스트 (오프보딩 & 온보딩)
    db.add_all(
        [
            TicketChecklist(
                ticket_id=tkt_3.id,
                title=f"[하드웨어 회수] {nb_leaver.asset_tag} {nb_leaver.name}",
                item_type=ChecklistItemType.HARDWARE_RETURN.value,
                ref_id=nb_leaver.id,
                sort_order=1,
            ),
            TicketChecklist(
                ticket_id=tkt_3.id,
                title=f"[라이선스 회수] {lic_notion.name} 시트 회수",
                item_type=ChecklistItemType.LICENSE_REVOKE.value,
                ref_id=lic_notion.id,
                sort_order=2,
            ),
            TicketChecklist(
                ticket_id=tkt_3.id,
                title="[계정 비활성화] Google Workspace / Slack 접근 차단",
                item_type=ChecklistItemType.MANUAL.value,
                sort_order=3,
            ),
            TicketChecklist(
                ticket_id=tkt_4.id,
                title="[계정 생성] Google Workspace / Slack 사내 계정 발급",
                item_type=ChecklistItemType.MANUAL.value,
                sort_order=1,
            ),
            TicketChecklist(
                ticket_id=tkt_4.id,
                title="[장비 지급] 재고 MacBook Pro 14 및 4K 모니터 배정",
                item_type=ChecklistItemType.HARDWARE_ASSIGN.value,
                sort_order=2,
            ),
            TicketChecklist(
                ticket_id=tkt_4.id,
                title="[라이선스 할당] GitHub Enterprise / JetBrains 시트 부여",
                item_type=ChecklistItemType.LICENSE_ASSIGN.value,
                sort_order=3,
            ),
        ]
    )

    # 댓글 (공개 댓글 + 담당자 전용 내부 메모)
    db.add_all(
        [
            TicketComment(
                ticket_id=tkt_1.id,
                author_id=agent.id,
                content="안녕하세요 민수님! 우선 다른 USB-C 케이블과 우측 포트에서도 동일 증상이 발생하는지 확인 부탁드립니다.",
                is_internal=False,
            ),
            TicketComment(
                ticket_id=tkt_1.id,
                author_id=agent.id,
                content="[내부 메모] AST-NB-0001 보증 기간 잔여 확인 완료. 메인보드 포트 불량 의심 시 예비 장비(AST-NB-0004) 대여 준비.",
                is_internal=True,
            ),
        ]
    )

    # 7. 지식베이스 (KB)
    kb_articles = [
        KbArticle(
            title="사내 VPN 연결 오류 및 타임아웃 해결 가이드",
            category=TicketCategory.NETWORK.value,
            tags="vpn,네트워크,타임아웃,인증서",
            content="## VPN 연결이 안 될 때 확인 사항\n1. 최신 VPN 클라이언트(v4.2+)가 설치되어 있는지 확인하세요.\n2. 사내 비밀번호를 최근 변경했다면 키체인에 저장된 기존 자격 증명을 삭제 후 재로그인하세요.\n3. 여전히 타임아웃이 발생하면 P1 네트워크 장애 티켓을 등록해 주세요.",
            author_id=agent.id,
            view_count=48,
            helpful_count=19,
        ),
        KbArticle(
            title="MacBook USB-C 충전 및 외장 모니터 출력 문제 점검",
            category=TicketCategory.HARDWARE.value,
            tags="macbook,충전,모니터,usb-c",
            content="## MacBook 전원/모니터 점검 순서\n1. 정품 67W 이상 어댑터 또는 Dell 모니터 PD 케이블 연결 상태를 확인하세요.\n2. macOS 재시동 후 다른 Thunderbolt 포트를 테스트해 보세요.\n3. 보증 기간 내 장비는 IT운영팀에서 예비 노트북 대여 후 수리를 진행합니다.",
            author_id=agent.id,
            view_count=31,
            helpful_count=12,
        ),
        KbArticle(
            title="SaaS 소프트웨어 라이선스 신규 신청 및 갱신 절차",
            category=TicketCategory.SOFTWARE.value,
            tags="라이선스,figma,jetbrains,github,신청",
            content="## 라이선스 신청 방법\n- 헬프데스크에서 `서비스 요청 > 소프트웨어` 카테고리로 티켓을 등록하세요.\n- 팀장 승인 및 잔여 시트 확인 후 영업시간 기준 4시간 이내에 할당됩니다.",
            author_id=admin.id,
            view_count=64,
            helpful_count=25,
        ),
    ]
    db.add_all(kb_articles)

    # 8. 초기 알림 & 감사 로그
    db.add_all(
        [
            Notification(
                user_id=agent.id,
                type=NotificationType.SLA_WARNING.value,
                title="긴급(P1) 미배정 티켓 접수",
                message="TKT-2026-0002: 7층 개발존 사내 VPN 접속 타임아웃 발생",
                link_url=f"/tickets/{tkt_2.id}",
            ),
            Notification(
                user_id=employee.id,
                type=NotificationType.COMMENT_ADDED.value,
                title="담당자 답변이 등록되었습니다",
                message="TKT-2026-0001 티켓에 이지현 매니저가 댓글을 남겼습니다.",
                link_url=f"/tickets/{tkt_1.id}",
            ),
            AuditLog(
                actor_id=admin.id,
                target_type="HARDWARE_ASSET",
                target_id=mbp_emp.id,
                action="ASSIGN",
                before_state={"status": "IN_STOCK", "current_user_id": None},
                after_state={"status": "ASSIGNED", "current_user_id": employee.id},
            ),
        ]
    )

    await db.commit()

    return {
        "departments": 5,
        "users": len(users),
        "hardware_assets": len(assets),
        "software_licenses": len(licenses),
        "tickets": len(tickets),
        "kb_articles": len(kb_articles),
    }
