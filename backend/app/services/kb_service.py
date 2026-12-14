import re

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.models.ops import KbArticle
from app.models.user import User, UserRole
from app.schemas.ops import KbArticleCreate, KbArticleOut, KbArticleUpdate, KbSuggestItem
from app.services.audit_service import record_audit_log


async def _load_article(db: AsyncSession, article_id: int) -> KbArticle:
    stmt = (
        select(KbArticle)
        .options(selectinload(KbArticle.author).selectinload(User.department))
        .where(KbArticle.id == article_id)
    )
    article = (await db.execute(stmt)).scalar_one_or_none()
    if article is None:
        raise NotFoundError("지식베이스 문서를 찾을 수 없습니다.", code="KB_NOT_FOUND")
    return article


async def list_kb_articles(
    db: AsyncSession,
    actor: User,
    *,
    category: str | None = None,
    keyword: str | None = None,
) -> list[KbArticleOut]:
    stmt = (
        select(KbArticle)
        .options(selectinload(KbArticle.author).selectinload(User.department))
        .order_by(KbArticle.helpful_count.desc(), KbArticle.view_count.desc())
    )
    if actor.role == UserRole.EMPLOYEE.value:
        stmt = stmt.where(KbArticle.is_published.is_(True))
    if category:
        stmt = stmt.where(KbArticle.category == category)
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                KbArticle.title.ilike(pattern),
                KbArticle.tags.ilike(pattern),
                KbArticle.content.ilike(pattern),
            )
        )

    rows = (await db.execute(stmt)).scalars().all()
    return [KbArticleOut.model_validate(r) for r in rows]


async def suggest_kb_articles(
    db: AsyncSession, query: str, *, limit: int = 3
) -> list[KbSuggestItem]:
    """티켓 제목 입력 시 관련 지식베이스 문서를 토큰 가중치 기반으로 실시간 추천합니다."""
    tokens = [t.lower() for t in re.split(r"[\s,/()\[\]\-_]+", query.strip()) if len(t) >= 2]
    if not tokens:
        return []

    articles = (
        (await db.execute(select(KbArticle).where(KbArticle.is_published.is_(True))))
        .scalars()
        .all()
    )

    scored: list[tuple[int, KbArticle]] = []
    for art in articles:
        title_l = art.title.lower()
        tags_l = art.tags.lower()
        content_l = art.content.lower()
        score = 0
        for tok in tokens:
            if tok in title_l:
                score += 4
            if tok in tags_l:
                score += 3
            if tok in content_l:
                score += 1
        if score > 0:
            scored.append((score, art))

    scored.sort(key=lambda pair: (pair[0], pair[1].helpful_count, pair[1].view_count), reverse=True)
    result: list[KbSuggestItem] = []
    for _, art in scored[:limit]:
        plain = re.sub(r"[#*_`]+", "", art.content).replace("\n", " ").strip()
        result.append(
            KbSuggestItem(
                id=art.id,
                title=art.title,
                category=art.category,
                tags=art.tags,
                snippet=plain[:110] + ("..." if len(plain) > 110 else ""),
                view_count=art.view_count,
                helpful_count=art.helpful_count,
            )
        )
    return result


async def get_kb_article(db: AsyncSession, article_id: int, actor: User) -> KbArticleOut:
    article = await _load_article(db, article_id)
    if actor.role == UserRole.EMPLOYEE.value and not article.is_published:
        raise NotFoundError("지식베이스 문서를 찾을 수 없습니다.", code="KB_NOT_FOUND")
    article.view_count += 1
    await db.commit()
    return KbArticleOut.model_validate(await _load_article(db, article.id))


async def mark_kb_helpful(db: AsyncSession, article_id: int) -> KbArticleOut:
    article = await _load_article(db, article_id)
    article.helpful_count += 1
    await db.commit()
    return KbArticleOut.model_validate(await _load_article(db, article.id))


async def create_kb_article(
    db: AsyncSession, payload: KbArticleCreate, actor: User
) -> KbArticleOut:
    article = KbArticle(
        title=payload.title.strip(),
        category=payload.category.value,
        tags=payload.tags.strip(),
        content=payload.content.strip(),
        author_id=actor.id,
        is_published=payload.is_published,
    )
    db.add(article)
    await db.flush()
    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="KB_ARTICLE",
        target_id=article.id,
        action="CREATE",
        before_state=None,
        after_state={"title": article.title, "category": article.category},
    )
    await db.commit()
    return KbArticleOut.model_validate(await _load_article(db, article.id))


async def update_kb_article(
    db: AsyncSession, article_id: int, payload: KbArticleUpdate, actor: User
) -> KbArticleOut:
    article = await _load_article(db, article_id)
    before = {
        "title": article.title,
        "category": article.category,
        "is_published": article.is_published,
    }
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if hasattr(value, "value"):
            setattr(article, field, value.value)
        elif isinstance(value, str):
            setattr(article, field, value.strip())
        else:
            setattr(article, field, value)

    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="KB_ARTICLE",
        target_id=article.id,
        action="UPDATE",
        before_state=before,
        after_state={
            "title": article.title,
            "category": article.category,
            "is_published": article.is_published,
        },
    )
    await db.commit()
    return KbArticleOut.model_validate(await _load_article(db, article.id))


async def delete_kb_article(db: AsyncSession, article_id: int, actor: User) -> None:
    article = await _load_article(db, article_id)
    before = {"title": article.title, "category": article.category}
    await db.delete(article)
    await record_audit_log(
        db,
        actor_id=actor.id,
        target_type="KB_ARTICLE",
        target_id=article_id,
        action="DELETE",
        before_state=before,
        after_state=None,
    )
    await db.commit()
