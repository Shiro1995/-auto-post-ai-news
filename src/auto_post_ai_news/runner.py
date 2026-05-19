"""Agent runner – orchestrates crawling, filtering, and posting.

Usage:
    python -m auto_post_ai_news.runner          # one-shot: crawl + post once
    python -m auto_post_ai_news.runner --loop   # continuous loop on schedule
"""

from __future__ import annotations

import asyncio
import logging
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from auto_post_ai_news.config import Settings
from auto_post_ai_news.crawler import CrawledArticle, crawl_all_feeds
from auto_post_ai_news.models import Base, PostedArticle
from auto_post_ai_news.poster import FacebookPoster
from auto_post_ai_news.processor import format_post

logger = logging.getLogger(__name__)


def _ensure_sqlite_parent(db_url: str) -> None:
    if not db_url.startswith("sqlite"):
        return
    from sqlalchemy.engine import make_url

    database = make_url(db_url).database
    if not database or database == ":memory:":
        return
    Path(database).parent.mkdir(parents=True, exist_ok=True)


def _build_engine(settings: Settings) -> AsyncEngine:
    db_url = settings.database_url
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+asyncpg://", 1)
    _ensure_sqlite_parent(db_url)
    return create_async_engine(db_url, pool_pre_ping=True)


async def _ensure_tables(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _is_already_posted(session: AsyncSession, url: str) -> bool:
    result = await session.execute(
        select(PostedArticle).where(PostedArticle.source_url == url)
    )
    return result.scalar_one_or_none() is not None


async def _record_post(
    session: AsyncSession,
    article: CrawledArticle,
    fb_post_id: str,
) -> None:
    record = PostedArticle(
        source_url=article.url,
        title=article.title,
        summary=article.summary[:500],
        fb_post_id=fb_post_id,
        source_name=article.source_name,
    )
    session.add(record)
    await session.flush()


async def run_once(settings: Settings) -> int:
    """Crawl feeds, filter new articles, post to Facebook. Returns count of posts made."""
    if not settings.is_configured:
        logger.error("Not configured – set FB_PAGE_ACCESS_TOKEN and FB_PAGE_ID in .env")
        return 0

    engine = _build_engine(settings)
    await _ensure_tables(engine)
    session_factory = async_sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False
    )

    poster = FacebookPoster(
        page_id=settings.fb_page_id,
        access_token=settings.fb_page_access_token,
        api_version=settings.fb_api_version,
    )

    token_ok = await poster.verify_token()
    if not token_ok:
        logger.error("Facebook token invalid – check FB_PAGE_ACCESS_TOKEN")
        await engine.dispose()
        return 0

    articles = await crawl_all_feeds(settings.rss_feed_list, settings.keyword_list)
    logger.info("Found %d candidate articles", len(articles))

    posted_count = 0
    async with session_factory() as session:
        for article in articles:
            if posted_count >= settings.fb_agent_max_posts_per_run:
                break
            async with session.begin():
                if await _is_already_posted(session, article.url):
                    continue
                content = format_post(article, language=settings.fb_agent_language)
                if article.image_url:
                    result = await poster.publish_photo(content, article.image_url)
                else:
                    result = await poster.publish_link(content, article.url)
                if result.success:
                    await _record_post(session, article, result.post_id)
                    posted_count += 1
                    logger.info("Posted: %s (fb_id=%s)", article.title, result.post_id)
                else:
                    logger.warning("Failed: %s – %s", article.title, result.error)
                await asyncio.sleep(2)

    await engine.dispose()
    logger.info("Run complete – posted %d articles", posted_count)
    return posted_count


async def main_loop(settings: Settings) -> None:
    """Continuously crawl and post on schedule."""
    interval = timedelta(minutes=settings.fb_agent_interval_minutes)
    logger.info("Loop started – interval %d minutes", settings.fb_agent_interval_minutes)
    while True:
        next_run = datetime.now(tz=UTC) + interval
        try:
            count = await run_once(settings)
            logger.info("Cycle done – posted %d, next run at %s", count, next_run)
        except Exception:
            logger.exception("Cycle error")
        sleep_seconds = max(0, (next_run - datetime.now(tz=UTC)).total_seconds())
        await asyncio.sleep(sleep_seconds)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    settings = Settings()
    if "--loop" in sys.argv:
        await main_loop(settings)
    else:
        count = await run_once(settings)
        logger.info("One-shot done – posted %d articles", count)


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
