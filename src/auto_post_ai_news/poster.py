"""Facebook Graph API poster – publish content to a Facebook Page."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com"


@dataclass
class PostResult:
    success: bool
    post_id: str = ""
    error: str = ""


class FacebookPoster:
    def __init__(
        self, page_id: str, access_token: str, api_version: str = "v21.0"
    ) -> None:
        self._page_id = page_id
        self._access_token = access_token
        self._api_version = api_version

    @property
    def _base_url(self) -> str:
        return f"{GRAPH_API_BASE}/{self._api_version}/{self._page_id}"

    async def publish_text(self, message: str) -> PostResult:
        url = f"{self._base_url}/feed"
        payload = {
            "message": message,
            "access_token": self._access_token,
        }
        return await self._do_post(url, payload)

    async def publish_link(self, message: str, link: str) -> PostResult:
        url = f"{self._base_url}/feed"
        payload = {
            "message": message,
            "link": link,
            "access_token": self._access_token,
        }
        return await self._do_post(url, payload)

    async def publish_photo(self, message: str, image_url: str) -> PostResult:
        url = f"{self._base_url}/photos"
        payload = {
            "caption": message,
            "url": image_url,
            "access_token": self._access_token,
        }
        return await self._do_post(url, payload)

    async def verify_token(self) -> bool:
        url = f"{GRAPH_API_BASE}/{self._api_version}/me"
        params = {"access_token": self._access_token, "fields": "id,name"}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, params=params, timeout=10.0)
                if resp.status_code == 200:
                    data = resp.json()
                    logger.info("Token verified for page: %s", data.get("name", ""))
                    return True
                logger.warning("Token invalid: %d %s", resp.status_code, resp.text)
                return False
        except Exception as exc:
            logger.error("Token verify error: %s", exc)
            return False

    async def _do_post(self, url: str, payload: dict[str, str]) -> PostResult:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, data=payload, timeout=30.0)
                data = resp.json()
                if resp.status_code == 200 and "id" in data:
                    post_id = data["id"]
                    logger.info("Published post %s", post_id)
                    return PostResult(success=True, post_id=post_id)
                error_msg = data.get("error", {}).get("message", resp.text)
                logger.error("Publish failed: %d – %s", resp.status_code, error_msg)
                return PostResult(success=False, error=error_msg)
        except Exception as exc:
            logger.error("Request error: %s", exc)
            return PostResult(success=False, error=str(exc))
