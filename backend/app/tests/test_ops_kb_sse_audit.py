from httpx import AsyncClient

from app.services.notification_service import notification_broker


async def _auth_headers(client: AsyncClient, role: str) -> dict[str, str]:
    res = await client.post("/api/v1/auth/demo-login", json={"role": role})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def test_kb_crud_suggestion_and_helpful_counter(client: AsyncClient) -> None:
    emp_headers = await _auth_headers(client, "EMPLOYEE")
    agent_headers = await _auth_headers(client, "AGENT")

    # Suggest KB articles while typing ticket title
    suggest_res = await client.get("/api/v1/kb/suggest?q=VPN+타임아웃+오류", headers=emp_headers)
    assert suggest_res.status_code == 200
    suggestions = suggest_res.json()
    assert len(suggestions) >= 1
    assert "VPN" in suggestions[0]["title"]

    # Employee cannot create KB article
    assert (
        await client.post(
            "/api/v1/kb/articles",
            json={
                "title": "미허용 작성",
                "category": "HARDWARE",
                "content": "임직원은 작성할 수 없습니다.",
            },
            headers=emp_headers,
        )
    ).status_code == 403

    # Agent creates, updates, employee views + marks helpful
    created = await client.post(
        "/api/v1/kb/articles",
        json={
            "title": "프린터 드라이버 설치 가이드",
            "category": "HARDWARE",
            "tags": "프린터,복합기,macOS",
            "content": "## 복합기 연결 방법\n사내 IP 프린터를 추가하세요.",
        },
        headers=agent_headers,
    )
    assert created.status_code == 201
    art_id = created.json()["id"]

    viewed = await client.get(f"/api/v1/kb/articles/{art_id}", headers=emp_headers)
    assert viewed.status_code == 200
    assert viewed.json()["view_count"] == 1

    helpful = await client.post(f"/api/v1/kb/articles/{art_id}/helpful", headers=emp_headers)
    assert helpful.status_code == 200
    assert helpful.json()["helpful_count"] == 1

    assert (
        await client.delete(f"/api/v1/kb/articles/{art_id}", headers=agent_headers)
    ).status_code == 204


async def test_dashboard_summary_and_audit_log_rbac(client: AsyncClient) -> None:
    emp_headers = await _auth_headers(client, "EMPLOYEE")
    agent_headers = await _auth_headers(client, "AGENT")
    admin_headers = await _auth_headers(client, "ADMIN")

    # Dashboard is AGENT/ADMIN only
    assert (await client.get("/api/v1/dashboard/summary", headers=emp_headers)).status_code == 403
    dash_res = await client.get("/api/v1/dashboard/summary", headers=agent_headers)
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["open_tickets"] == 4
    assert dash["monthly_saas_cost"] > 0
    assert len(dash["expiring_warranties"]) >= 1
    assert len(dash["expiring_licenses"]) >= 1
    assert len(dash["tickets_by_category"]) == 5

    # Audit logs are ADMIN only
    assert (await client.get("/api/v1/audit-logs", headers=agent_headers)).status_code == 403
    audit_res = await client.get("/api/v1/audit-logs", headers=admin_headers)
    assert audit_res.status_code == 200
    assert audit_res.json()["total"] >= 1


async def test_notifications_read_and_sse_broker_push(client: AsyncClient) -> None:
    emp_headers = await _auth_headers(client, "EMPLOYEE")
    agent_login = (await client.post("/api/v1/auth/demo-login", json={"role": "AGENT"})).json()
    agent_id = agent_login["user"]["id"]
    agent_headers = {"Authorization": f"Bearer {agent_login['access_token']}"}

    # Subscribe to SSE broker queue for agent before employee submits a P1 ticket
    queue = notification_broker.subscribe(agent_id)
    try:
        res = await client.post(
            "/api/v1/tickets",
            json={
                "type": "INCIDENT",
                "category": "NETWORK",
                "priority": "P1",
                "title": "[긴급] 전체 Wi-Fi 인증 장애",
            },
            headers=emp_headers,
        )
        assert res.status_code == 201
        assert not queue.empty()
        sse_chunk = queue.get_nowait()
        assert "event: notification" in sse_chunk
        assert "전체 Wi-Fi 인증 장애" in sse_chunk
    finally:
        notification_broker.unsubscribe(agent_id, queue)

    # Agent lists notifications and marks all read
    notifs = (await client.get("/api/v1/notifications", headers=agent_headers)).json()
    assert notifs["unread_count"] >= 1

    read_all = await client.post("/api/v1/notifications/read-all", headers=agent_headers)
    assert read_all.status_code == 200
    after = (await client.get("/api/v1/notifications", headers=agent_headers)).json()
    assert after["unread_count"] == 0
