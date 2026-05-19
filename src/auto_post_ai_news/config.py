"""Configuration loaded from environment / .env."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Facebook Graph API
    fb_page_access_token: str = Field(default="", alias="FB_PAGE_ACCESS_TOKEN")
    fb_page_id: str = Field(default="", alias="FB_PAGE_ID")
    fb_api_version: str = Field(default="v21.0", alias="FB_API_VERSION")

    # Crawl schedule
    fb_agent_interval_minutes: int = Field(default=60, alias="FB_AGENT_INTERVAL_MINUTES")
    fb_agent_max_posts_per_run: int = Field(default=5, alias="FB_AGENT_MAX_POSTS_PER_RUN")

    # RSS feeds (comma-separated)
    fb_agent_rss_feeds: str = Field(
        default=(
            "https://feeds.feedburner.com/TheHackersNews,"
            "https://techcrunch.com/category/artificial-intelligence/feed/,"
            "https://www.artificialintelligence-news.com/feed/,"
            "https://news.mit.edu/topic/mitartificial-intelligence2-rss.xml,"
            "https://openai.com/blog/rss.xml,"
            "https://blog.google/technology/ai/rss/,"
            "https://vnexpress.net/rss/khoa-hoc-cong-nghe.rss"
        ),
        alias="FB_AGENT_RSS_FEEDS",
    )

    # Content keywords filter (comma-separated, case-insensitive)
    fb_agent_keywords: str = Field(
        default="AI,artificial intelligence,machine learning,deep learning,LLM,GPT,ChatGPT,"
        "generative AI,neural network,transformer,trí tuệ nhân tạo,học máy",
        alias="FB_AGENT_KEYWORDS",
    )

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/agent.db", alias="DATABASE_URL"
    )

    # Posting language hint
    fb_agent_language: str = Field(default="vi", alias="FB_AGENT_LANGUAGE")

    @property
    def rss_feed_list(self) -> list[str]:
        return [url.strip() for url in self.fb_agent_rss_feeds.split(",") if url.strip()]

    @property
    def keyword_list(self) -> list[str]:
        return [kw.strip().lower() for kw in self.fb_agent_keywords.split(",") if kw.strip()]

    @property
    def is_configured(self) -> bool:
        return bool(self.fb_page_access_token and self.fb_page_id)
