from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token_pair,
    hash_token,
    verify_password,
)
from app.models.user import RefreshToken, User, UserRole, UserStatus
from app.schemas.auth import (
    DemoAccountInfo,
    DemoAccountsResponse,
    DemoLoginRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserSummary,
)
from app.services.seed_service import DEMO_EMAIL_BY_ROLE

router = APIRouter(prefix="/auth", tags=["Auth"])

REFRESH_COOKIE_NAME = "assetdesk_refresh_token"


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1/auth",
    )


async def _issue_tokens(db: AsyncSession, response: Response, user: User) -> TokenResponse:
    settings = get_settings()
    access_token = create_access_token(user)
    raw_refresh, token_hash, expires_at = create_refresh_token_pair()

    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            revoked=False,
        )
    )
    await db.commit()
    _set_refresh_cookie(response, raw_refresh)

    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserSummary.model_validate(user),
    )


@router.get("/demo-accounts", response_model=DemoAccountsResponse)
async def list_demo_accounts() -> DemoAccountsResponse:
    settings = get_settings()
    if not settings.demo_mode:
        return DemoAccountsResponse(demo_mode=False, accounts=[])

    return DemoAccountsResponse(
        demo_mode=True,
        accounts=[
            DemoAccountInfo(
                role=UserRole.EMPLOYEE,
                label="일반 임직원",
                description="내 보유 장비·SaaS 확인, IT 장애/요청 티켓 등록 및 FAQ 검색",
                email=DEMO_EMAIL_BY_ROLE[UserRole.EMPLOYEE],
                name="김민수",
                department="프로덕트개발팀",
            ),
            DemoAccountInfo(
                role=UserRole.AGENT,
                label="IT 담당자",
                description="전체 티켓 처리, 내부 메모, 하드웨어 지급·회수, SaaS 시트 관리",
                email=DEMO_EMAIL_BY_ROLE[UserRole.AGENT],
                name="이지현",
                department="IT운영팀",
            ),
            DemoAccountInfo(
                role=UserRole.ADMIN,
                label="관리자",
                description="SLA 정책·공휴일 설정, 권한 관리, 감사 로그, 데모 시드 초기화",
                email=DEMO_EMAIL_BY_ROLE[UserRole.ADMIN],
                name="박서준",
                department="IT운영팀",
            ),
        ],
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    stmt = (
        select(User)
        .options(selectinload(User.department))
        .where(User.email == payload.email.lower())
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError(
            "이메일 또는 비밀번호가 올바르지 않습니다.", code="INVALID_CREDENTIALS"
        )
    if user.status == UserStatus.INACTIVE.value:
        raise ForbiddenError("비활성화된 계정입니다.", code="USER_INACTIVE")

    return await _issue_tokens(db, response, user)


@router.post("/demo-login", response_model=TokenResponse)
async def demo_login(
    payload: DemoLoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    settings = get_settings()
    if not settings.demo_mode:
        raise ForbiddenError("데모 모드가 비활성화되어 있습니다.", code="DEMO_DISABLED")

    email = DEMO_EMAIL_BY_ROLE[payload.role]
    stmt = select(User).options(selectinload(User.department)).where(User.email == email)
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None:
        raise UnauthorizedError("데모 계정이 초기화되지 않았습니다.", code="DEMO_NOT_SEEDED")

    return await _issue_tokens(db, response, user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    response: Response,
    payload: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    raw_token = cookie_token or (payload.refresh_token if payload else None)
    if not raw_token:
        raise UnauthorizedError("리프레시 토큰이 없습니다.", code="REFRESH_MISSING")

    token_hash = hash_token(raw_token)
    stmt = (
        select(RefreshToken)
        .options(selectinload(RefreshToken.user).selectinload(User.department))
        .where(RefreshToken.token_hash == token_hash)
    )
    record = (await db.execute(stmt)).scalar_one_or_none()

    now = datetime.now(UTC)
    if record is None or record.revoked:
        _clear_refresh_cookie(response)
        raise UnauthorizedError("유효하지 않은 리프레시 토큰입니다.", code="REFRESH_INVALID")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        record.revoked = True
        await db.commit()
        _clear_refresh_cookie(response)
        raise UnauthorizedError("만료된 리프레시 토큰입니다.", code="REFRESH_EXPIRED")

    # Refresh Token Rotation
    record.revoked = True
    await db.flush()
    return await _issue_tokens(db, response, record.user)


@router.post("/logout")
async def logout(
    response: Response,
    cookie_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    if cookie_token:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == hash_token(cookie_token))
        record = (await db.execute(stmt)).scalar_one_or_none()
        if record is not None:
            record.revoked = True
            await db.commit()
    _clear_refresh_cookie(response)
    return {"status": "ok", "message": "로그아웃되었습니다."}
