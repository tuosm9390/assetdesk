from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db
from app.main import create_app
from app.models import Base
from app.services.seed_service import seed_demo_data


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        await seed_demo_data(session, force_reset=False)
        yield session

    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


async def test_health_and_demo_accounts(client: AsyncClient) -> None:
    health_res = await client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "ok"

    accounts_res = await client.get("/api/v1/auth/demo-accounts")
    assert accounts_res.status_code == 200
    body = accounts_res.json()
    assert body["demo_mode"] is True
    assert [acc["role"] for acc in body["accounts"]] == ["EMPLOYEE", "AGENT", "ADMIN"]


async def test_demo_login_refresh_and_logout(client: AsyncClient) -> None:
    login_res = await client.post("/api/v1/auth/demo-login", json={"role": "EMPLOYEE"})
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert token_data["user"]["role"] == "EMPLOYEE"
    assert "assetdesk_refresh_token" in login_res.cookies

    me_res = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "employee@assetdesk.demo"

    # Refresh token rotation
    refresh_res = await client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    assert refresh_res.json()["access_token"]

    logout_res = await client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200


async def test_rbac_guards_and_scoped_overview(client: AsyncClient) -> None:
    emp_token = (await client.post("/api/v1/auth/demo-login", json={"role": "EMPLOYEE"})).json()[
        "access_token"
    ]
    agent_token = (await client.post("/api/v1/auth/demo-login", json={"role": "AGENT"})).json()[
        "access_token"
    ]
    admin_token = (await client.post("/api/v1/auth/demo-login", json={"role": "ADMIN"})).json()[
        "access_token"
    ]

    # EMPLOYEE cannot list all users or reset demo data
    assert (
        await client.get("/api/v1/users", headers={"Authorization": f"Bearer {emp_token}"})
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/admin/demo-reset", headers={"Authorization": f"Bearer {emp_token}"}
        )
    ).status_code == 403

    # EMPLOYEE overview only exposes personal counts (not org-wide totals)
    emp_overview = (
        await client.get(
            "/api/v1/workspace/overview", headers={"Authorization": f"Bearer {emp_token}"}
        )
    ).json()
    assert emp_overview["my_assets_count"] == 2
    assert emp_overview["total_assets_count"] is None

    # AGENT can list users & see org-wide overview, but cannot reset demo data
    agent_users_res = await client.get(
        "/api/v1/users", headers={"Authorization": f"Bearer {agent_token}"}
    )
    assert agent_users_res.status_code == 200
    assert len(agent_users_res.json()) == 7

    agent_overview = (
        await client.get(
            "/api/v1/workspace/overview", headers={"Authorization": f"Bearer {agent_token}"}
        )
    ).json()
    assert agent_overview["total_assets_count"] == 7
    assert agent_overview["open_tickets_count"] == 4

    assert (
        await client.post(
            "/api/v1/admin/demo-reset", headers={"Authorization": f"Bearer {agent_token}"}
        )
    ).status_code == 403

    # ADMIN can reset demo data
    reset_res = await client.post(
        "/api/v1/admin/demo-reset", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert reset_res.status_code == 200
    assert reset_res.json()["counts"]["hardware_assets"] == 7
