"""Multi-source AI content crawler.

Fetches articles from RSS feeds and filters by AI-related keywords.
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html import unescape
from re import sub as re_sub
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

RSS_FETCH_TIMEOUT = 15.0
MAX_ARTICLES_PER_FEED = 20


@dataclass
class CrawledArticle:
    title: str
    url: str
    summary: str = ""
    source_name: str = ""
    published_at: datetime = field(default_factory=lambda: datetime.now(tz=UTC))
    image_url: str = ""


def _strip_html(html: str) -> str:
    text = re_sub(r"<[^>]+>", "", html)
    return unescape(text).strip()


def _extract_source_name(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    for prefix in ("www.", "feeds.", "blog.", "news."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    return host


def _parse_rss_date(date_str: str) -> datetime:
    from email.utils import parsedate_to_datetime

    try:
        return parsedate_to_datetime(date_str)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_str, fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    return datetime.now(tz=UTC)


def _parse_rss_items(xml_text: str, feed_url: str) -> list[CrawledArticle]:
    articles: list[CrawledArticle] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        logger.warning("RSS parse error for %s", feed_url)
        return []

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "media": "http://search.yahoo.com/mrss/",
        "content": "http://purl.org/rss/1.0/modules/content/",
    }

    # RSS 2.0
    for item in root.iter("item"):
        title_el = item.find("title")
        link_el = item.find("link")
        desc_el = item.find("description")
        pub_el = item.find("pubDate")
        if title_el is None or link_el is None:
            continue
        title = _strip_html(title_el.text or "")
        link = (link_el.text or "").strip()
        summary = _strip_html(desc_el.text or "") if desc_el is not None else ""
        if pub_el is not None:
            pub_date = _parse_rss_date(pub_el.text or "")
        else:
            pub_date = datetime.now(tz=UTC)

        image_url = ""
        media_content = item.find("media:content", ns)
        if media_content is not None:
            image_url = media_content.get("url", "")
        enclosure = item.find("enclosure")
        if not image_url and enclosure is not None:
            enc_type = enclosure.get("type", "")
            if "image" in enc_type:
                image_url = enclosure.get("url", "")

        if title and link:
            articles.append(
                CrawledArticle(
                    title=title,
                    url=link,
                    summary=summary[:500],
                    source_name=_extract_source_name(feed_url),
                    published_at=pub_date,
                    image_url=image_url,
                )
            )

    # Atom
    for entry in root.iter("{http://www.w3.org/2005/Atom}entry"):
        title_el = entry.find("{http://www.w3.org/2005/Atom}title")
        link_el = entry.find("{http://www.w3.org/2005/Atom}link")
        summary_el = entry.find("{http://www.w3.org/2005/Atom}summary")
        content_el = entry.find("{http://www.w3.org/2005/Atom}content")
        updated_el = entry.find("{http://www.w3.org/2005/Atom}updated")

        if title_el is None or link_el is None:
            continue
        title = _strip_html(title_el.text or "")
        link = link_el.get("href", "").strip()
        raw_summary = ""
        if summary_el is not None and summary_el.text:
            raw_summary = summary_el.text
        elif content_el is not None and content_el.text:
            raw_summary = content_el.text
        summary = _strip_html(raw_summary)[:500]
        if updated_el is not None:
            pub_date = _parse_rss_date(updated_el.text or "")
        else:
            pub_date = datetime.now(tz=UTC)
        if title and link:
            articles.append(
                CrawledArticle(
                    title=title,
                    url=link,
                    summary=summary,
                    source_name=_extract_source_name(feed_url),
                    published_at=pub_date,
                )
            )

    return articles[:MAX_ARTICLES_PER_FEED]


async def fetch_rss_feed(client: httpx.AsyncClient, feed_url: str) -> list[CrawledArticle]:
    try:
        resp = await client.get(
            feed_url,
            timeout=RSS_FETCH_TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": "AutoPostAINews/1.0"},
        )
        resp.raise_for_status()
        return _parse_rss_items(resp.text, feed_url)
    except Exception as exc:
        logger.warning("Feed fetch failed: %s – %s", feed_url, exc)
        return []


def filter_by_keywords(
    articles: list[CrawledArticle], keywords: list[str]
) -> list[CrawledArticle]:
    if not keywords:
        return articles
    result: list[CrawledArticle] = []
    for article in articles:
        text = f"{article.title} {article.summary}".lower()
        if any(kw in text for kw in keywords):
            result.append(article)
    return result


async def crawl_all_feeds(
    feed_urls: list[str], keywords: list[str]
) -> list[CrawledArticle]:
    all_articles: list[CrawledArticle] = []
    async with httpx.AsyncClient() as client:
        for feed_url in feed_urls:
            articles = await fetch_rss_feed(client, feed_url)
            logger.info("Fetched %d articles from %s", len(articles), feed_url)
            all_articles.extend(articles)

    filtered = filter_by_keywords(all_articles, keywords)
    filtered.sort(key=lambda a: a.published_at, reverse=True)

    seen_urls: set[str] = set()
    deduped: list[CrawledArticle] = []
    for article in filtered:
        if article.url not in seen_urls:
            seen_urls.add(article.url)
            deduped.append(article)

    logger.info(
        "Crawl complete: %d raw → %d filtered → %d deduped",
        len(all_articles),
        len(filtered),
        len(deduped),
    )
    return deduped
