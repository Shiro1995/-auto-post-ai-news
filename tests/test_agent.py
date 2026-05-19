"""Tests for the auto-post-ai-news agent."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from auto_post_ai_news.config import Settings
from auto_post_ai_news.crawler import (
    CrawledArticle,
    _parse_rss_items,
    _strip_html,
    filter_by_keywords,
)
from auto_post_ai_news.models import Base, PostedArticle
from auto_post_ai_news.poster import FacebookPoster
from auto_post_ai_news.processor import format_post

# --- Crawler tests ---


def test_strip_html():
    assert _strip_html("<p>Hello <b>world</b></p>") == "Hello world"
    assert _strip_html("plain text") == "plain text"
    assert _strip_html("&amp; &lt;") == "& <"


def test_parse_rss_items_rss2():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <item>
          <title>AI Breakthrough</title>
          <link>https://example.com/ai-news</link>
          <description>Major AI advancement announced.</description>
          <pubDate>Mon, 01 Jan 2024 12:00:00 GMT</pubDate>
        </item>
        <item>
          <title>Other News</title>
          <link>https://example.com/other</link>
          <description>Not related.</description>
        </item>
      </channel>
    </rss>"""
    articles = _parse_rss_items(xml, "https://example.com/feed")
    assert len(articles) == 2
    assert articles[0].title == "AI Breakthrough"
    assert articles[0].url == "https://example.com/ai-news"
    assert articles[0].summary == "Major AI advancement announced."


def test_parse_rss_items_atom():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>AI Update</title>
        <link href="https://example.com/ai-update"/>
        <summary>New AI model released.</summary>
        <updated>2024-01-15T10:00:00Z</updated>
      </entry>
    </feed>"""
    articles = _parse_rss_items(xml, "https://example.com/atom")
    assert len(articles) == 1
    assert articles[0].title == "AI Update"
    assert articles[0].url == "https://example.com/ai-update"


def test_parse_rss_items_invalid():
    articles = _parse_rss_items("not valid xml", "https://example.com/bad")
    assert articles == []


def test_filter_by_keywords():
    articles = [
        CrawledArticle(title="AI Breakthrough in NLP", url="https://a.com"),
        CrawledArticle(title="New iPhone released", url="https://b.com"),
        CrawledArticle(
            title="Python update",
            url="https://c.com",
            summary="Machine Learning framework improved",
        ),
    ]
    filtered = filter_by_keywords(articles, ["ai", "machine learning"])
    assert len(filtered) == 2
    assert filtered[0].url == "https://a.com"
    assert filtered[1].url == "https://c.com"


def test_filter_by_keywords_empty():
    articles = [CrawledArticle(title="Test", url="https://a.com")]
    assert filter_by_keywords(articles, []) == articles


# --- Processor tests ---


def test_format_post_vi():
    article = CrawledArticle(
        title="GPT-5 Released",
        url="https://example.com/gpt5",
        summary="OpenAI releases GPT-5 with major improvements.",
        source_name="openai.com",
    )
    post = format_post(article, language="vi")
    assert "GPT-5 Released" in post
    assert "https://example.com/gpt5" in post
    assert "Nguồn: openai.com" in post
    assert "#TríTuệNhânTạo" in post


def test_format_post_en():
    article = CrawledArticle(
        title="GPT-5 Released",
        url="https://example.com/gpt5",
        summary="OpenAI releases GPT-5.",
        source_name="openai.com",
    )
    post = format_post(article, language="en")
    assert "Read more:" in post
    assert "Source: openai.com" in post
    assert "#ArtificialIntelligence" in post


# --- Poster tests ---


@pytest.mark.asyncio
async def test_poster_publish_text():
    poster = FacebookPoster(page_id="123", access_token="fake-token")
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"id": "123_456"}

    with patch("auto_post_ai_news.poster.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        result = await poster.publish_text("Hello World")
        assert result.success is True
        assert result.post_id == "123_456"


@pytest.mark.asyncio
async def test_poster_publish_failure():
    poster = FacebookPoster(page_id="123", access_token="bad-token")
    mock_response = MagicMock()
    mock_response.status_code = 400
    mock_response.json.return_value = {
        "error": {"message": "Invalid OAuth token"}
    }
    mock_response.text = "error"

    with patch("auto_post_ai_news.poster.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        result = await poster.publish_text("Hello World")
        assert result.success is False
        assert "Invalid OAuth" in result.error


# --- Model tests ---


@pytest.mark.asyncio
async def test_posted_article_model():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False
    )
    async with session_factory() as session:
        async with session.begin():
            record = PostedArticle(
                source_url="https://example.com/test",
                title="Test Article",
                summary="Test summary",
                fb_post_id="123_456",
                source_name="example.com",
            )
            session.add(record)
        result = await session.execute(
            select(PostedArticle).where(
                PostedArticle.source_url == "https://example.com/test"
            )
        )
        saved = result.scalar_one()
        assert saved.title == "Test Article"
        assert saved.fb_post_id == "123_456"
    await engine.dispose()


# --- Config tests ---


def test_config_defaults():
    settings = Settings(
        FB_PAGE_ACCESS_TOKEN="test-token",
        FB_PAGE_ID="12345",
    )
    assert settings.is_configured is True
    assert len(settings.rss_feed_list) > 0
    assert "ai" in settings.keyword_list


def test_config_not_configured():
    settings = Settings()
    assert settings.is_configured is False
