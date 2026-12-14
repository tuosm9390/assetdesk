from pathlib import Path

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import HardwareAsset, User
from app.storage.factory import get_storage_provider
from app.storage.local import LocalDiskStorage


async def _auth_headers(client: AsyncClient, role: str) -> dict[str, str]:
    res = await client.post("/api/v1/auth/demo-login", json={"role": role})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def test_ticket_creation_asset_scoping_and_internal_note_isolation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    emp_headers = await _auth_headers(client, "EMPLOYEE")
    agent_headers = await _auth_headers(client, "AGENT")

    my_assets = (await client.get("/api/v1/assets/my", headers=emp_headers)).json()
    my_asset_id = my_assets[0]["id"]

    # Another employee's asset (designer's MacBook) cannot be attached by employee
    other_asset = (
        await db_session.execute(
            select(HardwareAsset).where(HardwareAsset.asset_tag == "AST-NB-0002")
        )
    ).scalar_one()
    forbidden_res = await client.post(
        "/api/v1/tickets",
        json={
            "type": "INCIDENT",
            "category": "HARDWARE",
            "priority": "P2",
            "title": "타인 장비 연결 시도",
            "hardware_asset_id": other_asset.id,
        },
        headers=emp_headers,
    )
    assert forbidden_res.status_code == 403

    # Employee creates ticket linked to own asset
    created_res = await client.post(
        "/api/v1/tickets",
        json={
            "type": "INCIDENT",
            "category": "HARDWARE",
            "priority": "P2",
            "title": "트랙패드 클릭 불량",
            "description": "하단 클릭감이 갑자기 없어졌습니다.",
            "hardware_asset_id": my_asset_id,
        },
        headers=emp_headers,
    )
    assert created_res.status_code == 201
    ticket = created_res.json()
    ticket_id = ticket["id"]
    assert ticket["hardware_asset"]["id"] == my_asset_id
    assert ticket["sla_resolution_due_at"] is not None

    # Employee cannot post internal note
    bad_note = await client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"content": "내부 메모 시도", "is_internal": True},
        headers=emp_headers,
    )
    assert bad_note.status_code == 403

    # Agent posts 1 public comment + 1 internal note
    pub_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"content": "확인 중입니다.", "is_internal": False},
        headers=agent_headers,
    )
    assert pub_res.status_code == 201
    assert pub_res.json()["first_responded_at"] is not None

    int_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"content": "[내부] 보증 수리 접수 예정", "is_internal": True},
        headers=agent_headers,
    )
    assert int_res.status_code == 201
    assert len(int_res.json()["comments"]) == 2

    # Employee detail view strips internal note completely
    emp_detail = (await client.get(f"/api/v1/tickets/{ticket_id}", headers=emp_headers)).json()
    assert len(emp_detail["comments"]) == 1
    assert emp_detail["comments"][0]["is_internal"] is False


async def test_ticket_lifecycle_sla_pause_auto_resume_and_csat(client: AsyncClient) -> None:
    emp_headers = await _auth_headers(client, "EMPLOYEE")
    agent_headers = await _auth_headers(client, "AGENT")

    ticket_id = (
        await client.post(
            "/api/v1/tickets",
            json={
                "type": "SERVICE_REQUEST",
                "category": "SOFTWARE",
                "priority": "P3",
                "title": "Docker Desktop 설치 권한 요청",
            },
            headers=emp_headers,
        )
    ).json()["id"]

    # Agent starts working -> IN_PROGRESS
    in_prog = await client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=agent_headers,
    )
    assert in_prog.status_code == 200
    assert in_prog.json()["status"] == "IN_PROGRESS"

    # Agent pauses SLA waiting for user
    waiting = await client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"status": "WAITING_FOR_USER", "note": "설치 사유서 첨부 부탁드립니다."},
        headers=agent_headers,
    )
    assert waiting.status_code == 200
    assert waiting.json()["sla_status"] == "PAUSED"
    assert waiting.json()["sla_paused_at"] is not None

    # Requester replies -> automatically resumes to IN_PROGRESS and clears sla_paused_at
    replied = await client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"content": "팀장 승인 완료했습니다!", "is_internal": False},
        headers=emp_headers,
    )
    assert replied.status_code == 201
    assert replied.json()["status"] == "IN_PROGRESS"
    assert replied.json()["sla_paused_at"] is None

    # Agent resolves -> Employee closes & rates CSAT 5
    resolved = await client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"status": "RESOLVED", "note": "권한 부여 완료"},
        headers=agent_headers,
    )
    assert resolved.status_code == 200

    closed = await client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"status": "CLOSED"},
        headers=emp_headers,
    )
    assert closed.status_code == 200

    csat = await client.post(
        f"/api/v1/tickets/{ticket_id}/csat",
        json={"csat_score": 5},
        headers=emp_headers,
    )
    assert csat.status_code == 200
    assert csat.json()["csat_score"] == 5


async def test_offboarding_auto_checklist_and_resolution_guard(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    agent_headers = await _auth_headers(client, "AGENT")

    # Target employee holds 2 hardware assets + 3 active SaaS licenses in demo seed
    employee = (
        await db_session.execute(select(User).where(User.email == "employee@assetdesk.demo"))
    ).scalar_one()

    create_res = await client.post(
        "/api/v1/tickets",
        json={
            "type": "OFFBOARDING",
            "category": "ACCOUNT",
            "priority": "P2",
            "title": "[퇴사 테스트] 김민수 님 자산 및 계정 회수",
            "target_user_id": employee.id,
        },
        headers=agent_headers,
    )
    assert create_res.status_code == 201
    ticket = create_res.json()
    ticket_id = ticket["id"]
    checklists = ticket["checklists"]
    # 2 hardware + 3 licenses + 1 account deactivation = 6 checklist items
    assert len(checklists) == 6
    assert sum(1 for c in checklists if c["item_type"] == "HARDWARE_RETURN") == 2
    assert sum(1 for c in checklists if c["item_type"] == "LICENSE_REVOKE") == 3

    # Start working
    await client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=agent_headers,
    )

    # Resolving while checklist items are incomplete -> 400 INCOMPLETE_CHECKLIST
    blocked = await client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"status": "RESOLVED"},
        headers=agent_headers,
    )
    assert blocked.status_code == 400
    assert blocked.json()["code"] == "INCOMPLETE_CHECKLIST"

    # Complete all items -> RESOLVED succeeds
    for item in checklists:
        toggle = await client.patch(
            f"/api/v1/tickets/{ticket_id}/checklists/{item['id']}",
            json={"is_completed": True},
            headers=agent_headers,
        )
        assert toggle.status_code == 200

    resolved = await client.patch(
        f"/api/v1/tickets/{ticket_id}/status",
        json={"status": "RESOLVED"},
        headers=agent_headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"


async def test_ticket_attachments_and_sla_admin_endpoints(
    client: AsyncClient, tmp_path: Path
) -> None:
    emp_headers = await _auth_headers(client, "EMPLOYEE")
    agent_headers = await _auth_headers(client, "AGENT")
    admin_headers = await _auth_headers(client, "ADMIN")

    # Override storage provider to isolated tmp_path
    app = client._transport.app  # type: ignore[attr-defined]
    app.dependency_overrides[get_storage_provider] = lambda: LocalDiskStorage(str(tmp_path))

    ticket_id = (
        await client.post(
            "/api/v1/tickets",
            json={
                "type": "INCIDENT",
                "category": "NETWORK",
                "priority": "P2",
                "title": "스크린샷 첨부 테스트",
            },
            headers=emp_headers,
        )
    ).json()["id"]

    upload_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/attachments",
        files={"file": ("error_log.txt", b"VPN timeout error log", "text/plain")},
        headers=emp_headers,
    )
    assert upload_res.status_code == 201
    att_id = upload_res.json()["id"]

    dl_res = await client.get(
        f"/api/v1/tickets/{ticket_id}/attachments/{att_id}/download",
        headers=emp_headers,
    )
    assert dl_res.status_code == 200
    assert dl_res.content == b"VPN timeout error log"

    # SLA Admin RBAC
    assert (
        await client.patch(
            "/api/v1/admin/sla-policies/P2",
            json={
                "first_response_minutes": 45,
                "resolution_minutes": 360,
                "business_hours_only": True,
            },
            headers=agent_headers,
        )
    ).status_code == 403

    sla_update = await client.patch(
        "/api/v1/admin/sla-policies/P2",
        json={
            "first_response_minutes": 45,
            "resolution_minutes": 360,
            "business_hours_only": True,
        },
        headers=admin_headers,
    )
    assert sla_update.status_code == 200
    assert sla_update.json()["resolution_minutes"] == 360

    hol_create = await client.post(
        "/api/v1/admin/holidays",
        json={"holiday_date": "2026-12-31", "name": "연말 특별 휴무"},
        headers=admin_headers,
    )
    assert hol_create.status_code == 201
    hol_del = await client.delete("/api/v1/admin/holidays/2026-12-31", headers=admin_headers)
    assert hol_del.status_code == 204
