from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.ticket import TicketCategory
from app.models.user import User, UserRole
from app.schemas.ops import KbArticleCreate, KbArticleOut, KbArticleUpdate, KbSuggestItem
from app.services import kb_service

router = APIRouter(prefix="/kb", tags=["Knowledge Base (KB)"])


@router.get("/suggest", response_model=list[KbSuggestItem])
async def suggest_articles(
    q: str = Query(default="", max_length=200),
    limit: int = Query(default=3, ge=1, le=10),
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[KbSuggestItem]:
    return await kb_service.suggest_kb_articles(db, q, limit=limit)


@router.get("/articles", response_model=list[KbArticleOut])
async def list_articles(
    category: TicketCategory | None = Query(default=None),
    keyword: str | None = Query(default=None, max_length=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[KbArticleOut]:
    return await kb_service.list_kb_articles(
        db,
        current_user,
        category=category.value if category else None,
        keyword=keyword,
    )


@router.post("/articles", response_model=KbArticleOut, status_code=status.HTTP_201_CREATED)
async def create_article(
    payload: KbArticleCreate,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> KbArticleOut:
    return await kb_service.create_kb_article(db, payload, actor)


@router.get("/articles/{article_id}", response_model=KbArticleOut)
async def get_article(
    article_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbArticleOut:
    return await kb_service.get_kb_article(db, article_id, current_user)


@router.patch("/articles/{article_id}", response_model=KbArticleOut)
async def update_article(
    article_id: int,
    payload: KbArticleUpdate,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> KbArticleOut:
    return await kb_service.update_kb_article(db, article_id, payload, actor)


@router.delete("/articles/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_article(
    article_id: int,
    actor: User = Depends(require_roles(UserRole.AGENT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await kb_service.delete_kb_article(db, article_id, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/articles/{article_id}/helpful", response_model=KbArticleOut)
async def mark_helpful(
    article_id: int,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbArticleOut:
    return await kb_service.mark_kb_helpful(db, article_id)
