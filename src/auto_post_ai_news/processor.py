"""Content processor – format crawled articles into Facebook post content."""

from __future__ import annotations

from auto_post_ai_news.crawler import CrawledArticle

HASHTAGS_VI = "#AI #TríTuệNhânTạo #CôngNghệ #MachineLearning #DeepLearning #TinTứcAI"
HASHTAGS_EN = "#AI #ArtificialIntelligence #Tech #MachineLearning #DeepLearning #AINews"

MAX_SUMMARY_LENGTH = 280


def _truncate(text: str, max_length: int) -> str:
    if len(text) <= max_length:
        return text
    return text[: max_length - 3].rsplit(" ", 1)[0] + "..."


def format_post_vi(article: CrawledArticle) -> str:
    parts: list[str] = []
    parts.append(f"🤖 {article.title}")
    parts.append("")
    if article.summary:
        parts.append(_truncate(article.summary, MAX_SUMMARY_LENGTH))
        parts.append("")
    parts.append(f"🔗 Đọc thêm: {article.url}")
    parts.append("")
    if article.source_name:
        parts.append(f"📰 Nguồn: {article.source_name}")
    parts.append("")
    parts.append(HASHTAGS_VI)
    return "\n".join(parts)


def format_post_en(article: CrawledArticle) -> str:
    parts: list[str] = []
    parts.append(f"🤖 {article.title}")
    parts.append("")
    if article.summary:
        parts.append(_truncate(article.summary, MAX_SUMMARY_LENGTH))
        parts.append("")
    parts.append(f"🔗 Read more: {article.url}")
    parts.append("")
    if article.source_name:
        parts.append(f"📰 Source: {article.source_name}")
    parts.append("")
    parts.append(HASHTAGS_EN)
    return "\n".join(parts)


def format_post(article: CrawledArticle, language: str = "vi") -> str:
    if language == "vi":
        return format_post_vi(article)
    return format_post_en(article)
