import asyncio
from pathlib import Path

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db
from app.main import create_app
from app.models import (
    AssetStatus,
    AuditLog,
    Base,
    ChecklistItemType,
    HardwareAsset,
    SoftwareLicense,
    TicketChecklist,
    User,
)
from app.services.seed_service import seed_demo_data


async def _auth_headers(client: AsyncClient, role: str) -> dict[str, str]:
    res = await client.post("/api/v1/auth/demo-login", json={"role": role})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def test_hardware_crud_scoping_and_csv_export(client: AsyncClient) -> None:
    emp_headers = await _auth_headers(client, "EMPLOYEE")
    agent_headers = await _auth_headers(client, "AGENT")

    # EMPLOYEE can view own assets but not org-wide list
    my_res = await client.get("/api/v1/assets/my", headers=emp_headers)
    assert my_res.status_code == 200
    assert len(my_res.json()) == 2
    assert (await client.get("/api/v1/assets", headers=emp_headers)).status_code == 403

    # AGENT lists and filters hardware
    list_res = await client.get("/api/v1/assets?status=IN_STOCK", headers=agent_headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 2
    assert list_res.json()["status_counts"]["IN_STOCK"] == 2

    # AGENT creates new hardware asset
    create_payload = {
        "asset_tag": "AST-KB-0101",
        "serial_number": "HHKB-PRO-2026-01",
        "category": "PERIPHERAL",
        "name": "HHKB Professional Hybrid",
        "manufacturer": "PFU",
        "model_name": "PD-KB800B",
        "purchase_price": 390000,
    }
    created = await client.post("/api/v1/assets", json=create_payload, headers=agent_headers)
    assert created.status_code == 201
    new_asset_id = created.json()["id"]
    assert created.json()["status"] == "IN_STOCK"

    # Duplicate tag/serial rejected with 409
    dup = await client.post("/api/v1/assets", json=create_payload, headers=agent_headers)
    assert dup.status_code == 409

    # EMPLOYEE cannot inspect an unassigned/other asset's detail
    assert (
        await client.get(f"/api/v1/assets/{new_asset_id}", headers=emp_headers)
    ).status_code == 403

    # CSV export includes UTF-8 BOM and newly created asset tag
    csv_res = await client.get("/api/v1/assets/export/csv", headers=agent_headers)
    assert csv_res.status_code == 200
    text = csv_res.content.decode("utf-8")
    assert text.startswith("\ufeff")
    assert "AST-KB-0101" in text


async def test_hardware_lifecycle_status_guards_and_offboarding_sync(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    agent_headers = await _auth_headers(client, "AGENT")
    admin_headers = await _auth_headers(client, "ADMIN")

    # Find leaver's assigned laptop (AST-NB-0003) linked to offboarding checklist
    leaver_laptop = (
        await db_session.execute(
            select(HardwareAsset).where(HardwareAsset.asset_tag == "AST-NB-0003")
        )
    ).scalar_one()

    # Cannot assign an already ASSIGNED asset
    users = (await client.get("/api/v1/users", headers=agent_headers)).json()
    employee_id = next(u["id"] for u in users if u["email"] == "employee@assetdesk.demo")
    bad_assign = await client.post(
        f"/api/v1/assets/{leaver_laptop.id}/assign",
        json={"user_id": employee_id, "note": "중복 지급 시도"},
        headers=agent_headers,
    )
    assert bad_assign.status_code == 409

    # Return leaver's laptop -> should auto-complete linked offboarding checklist item
    ret_res = await client.post(
        f"/api/v1/assets/{leaver_laptop.id}/return",
        json={"return_condition": "GOOD", "next_status": "IN_STOCK", "note": "퇴사 정상 반납"},
        headers=agent_headers,
    )
    assert ret_res.status_code == 200
    assert ret_res.json()["status"] == "IN_STOCK"
    assert ret_res.json()["current_user_id"] is None

    checklist_item = (
        await db_session.execute(
            select(TicketChecklist).where(
                TicketChecklist.item_type == ChecklistItemType.HARDWARE_RETURN.value,
                TicketChecklist.ref_id == leaver_laptop.id,
            )
        )
    ).scalar_one()
    assert checklist_item.is_completed is True

    # AGENT cannot RETIRE an asset (403), ADMIN can (200)
    agent_retire = await client.patch(
        f"/api/v1/assets/{leaver_laptop.id}/status",
        json={"status": AssetStatus.RETIRED.value},
        headers=agent_headers,
    )
    assert agent_retire.status_code == 403

    admin_retire = await client.patch(
        f"/api/v1/assets/{leaver_laptop.id}/status",
        json={"status": AssetStatus.RETIRED.value},
        headers=admin_headers,
    )
    assert admin_retire.status_code == 200
    assert admin_retire.json()["status"] == "RETIRED"

    # RETIRED is terminal -> cannot transition back to IN_STOCK
    terminal_res = await client.patch(
        f"/api/v1/assets/{leaver_laptop.id}/status",
        json={"status": AssetStatus.IN_STOCK.value},
        headers=admin_headers,
    )
    assert terminal_res.status_code == 409

    # Verify audit logs were written
    audits = (
        (
            await db_session.execute(
                select(AuditLog).where(
                    AuditLog.target_type == "HARDWARE_ASSET",
                    AuditLog.target_id == leaver_laptop.id,
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(audits) >= 2


async def test_software_license_seat_pool_limits_and_offboarding_sync(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    agent_headers = await _auth_headers(client, "AGENT")

    # Create a 1-seat license to verify over-allocation protection
    create_res = await client.post(
        "/api/v1/licenses",
        json={
            "name": "Linear Plus",
            "vendor": "Linear",
            "plan_name": "Plus",
            "license_type": "SEAT_BASED",
            "total_seats": 1,
            "cost_per_seat": 18000,
            "billing_cycle": "MONTHLY",
        },
        headers=agent_headers,
    )
    assert create_res.status_code == 201
    lic_id = create_res.json()["id"]

    users = (await client.get("/api/v1/users", headers=agent_headers)).json()
    emp_id = next(u["id"] for u in users if u["email"] == "employee@assetdesk.demo")
    designer_id = next(u["id"] for u in users if u["email"] == "yuna.choi@assetdesk.demo")

    # Assign 1st seat -> OK
    assign1 = await client.post(
        f"/api/v1/licenses/{lic_id}/assign",
        json={"user_id": emp_id, "note": "이슈 트래킹"},
        headers=agent_headers,
    )
    assert assign1.status_code == 200
    assert assign1.json()["used_seats"] == 1
    assert assign1.json()["available_seats"] == 0

    # Duplicate assign to same user -> 409
    dup_user = await client.post(
        f"/api/v1/licenses/{lic_id}/assign",
        json={"user_id": emp_id},
        headers=agent_headers,
    )
    assert dup_user.status_code == 409

    # Over-allocation to another user -> 409 NO_AVAILABLE_SEATS
    over_alloc = await client.post(
        f"/api/v1/licenses/{lic_id}/assign",
        json={"user_id": designer_id},
        headers=agent_headers,
    )
    assert over_alloc.status_code == 409
    assert over_alloc.json()["code"] == "NO_AVAILABLE_SEATS"

    # Expand to 2 seats, assign designer, then block shrinking below 2 seats
    assert (
        await client.patch(
            f"/api/v1/licenses/{lic_id}", json={"total_seats": 2}, headers=agent_headers
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/licenses/{lic_id}/assign",
            json={"user_id": designer_id},
            headers=agent_headers,
        )
    ).status_code == 200
    shrink_res = await client.patch(
        f"/api/v1/licenses/{lic_id}", json={"total_seats": 1}, headers=agent_headers
    )
    assert shrink_res.status_code == 409

    # Revoke leaver's Notion license -> auto-completes offboarding LICENSE_REVOKE checklist item
    notion = (
        await db_session.execute(
            select(SoftwareLicense).where(SoftwareLicense.name == "Notion Business")
        )
    ).scalar_one()
    leaver = (
        await db_session.execute(select(User).where(User.email == "haneul.kang@assetdesk.demo"))
    ).scalar_one()

    revoke_res = await client.post(
        f"/api/v1/licenses/{notion.id}/revoke",
        json={"user_id": leaver.id, "note": "퇴사 회수"},
        headers=agent_headers,
    )
    assert revoke_res.status_code == 200

    lic_checklist = (
        await db_session.execute(
            select(TicketChecklist).where(
                TicketChecklist.item_type == ChecklistItemType.LICENSE_REVOKE.value,
                TicketChecklist.ref_id == notion.id,
            )
        )
    ).scalar_one()
    assert lic_checklist.is_completed is True


async def test_concurrent_hardware_assignment_only_one_succeeds(tmp_path: Path) -> None:
    """두 개의 독립 DB 세션이 동시에 같은 재고 장비를 배정하려 할 때 1건만 성공하고 1건은 409를 반환합니다."""
    db_file = tmp_path / "concurrent.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as setup_session:
        await seed_demo_data(setup_session, force_reset=False)
        stock_asset = (
            await setup_session.execute(
                select(HardwareAsset).where(HardwareAsset.asset_tag == "AST-NB-0004")
            )
        ).scalar_one()
        users = (await setup_session.execute(select(User))).scalars().all()
        user_a_id = next(u.id for u in users if u.email == "employee@assetdesk.demo")
        user_b_id = next(u.id for u in users if u.email == "yuna.choi@assetdesk.demo")
        asset_id = stock_asset.id

    app = create_app()

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        headers = await _auth_headers(async_client, "AGENT")
        res1, res2 = await asyncio.gather(
            async_client.post(
                f"/api/v1/assets/{asset_id}/assign",
                json={"user_id": user_a_id, "note": "동시 요청 A"},
                headers=headers,
            ),
            async_client.post(
                f"/api/v1/assets/{asset_id}/assign",
                json={"user_id": user_b_id, "note": "동시 요청 B"},
                headers=headers,
            ),
        )
        statuses = sorted([res1.status_code, res2.status_code])
        assert statuses == [200, 409]

    await engine.dispose()
