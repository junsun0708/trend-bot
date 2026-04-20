"""Reddit — JSON API 수집 (서브레딧 top/day)."""
from __future__ import annotations

import logging
import os

from src.sources.base import BaseSource, TrendItem, http_get

logger = logging.getLogger(__name__)

REDDIT_TOP_URL = "https://www.reddit.com/r/{sub}/top.json?t=day&limit={limit}"


class RedditSource(BaseSource):
    name = "Reddit"

    def __init__(self, subreddit: str | None = None) -> None:
        self.subreddit = (
            subreddit
            or os.environ.get("REDDIT_SUBREDDIT", "").strip()
            or "programming"
        )
        # 쉼표 구분 시 첫 번째만 (간단화)
        if "," in self.subreddit:
            self.subreddit = self.subreddit.split(",")[0].strip()

    def fetch(self, limit: int = 10) -> list[TrendItem]:
        url = REDDIT_TOP_URL.format(sub=self.subreddit, limit=limit)
        # Reddit은 전용 User-Agent를 엄격히 요구 — 별도 헤더 사용
        resp = http_get(url, headers={"User-Agent": "trend-bot/1.0"})
        if resp is None:
            logger.warning("Reddit/%s: HTTP 실패", self.subreddit)
            return []

        items: list[TrendItem] = []
        try:
            data = resp.json()
            children = data.get("data", {}).get("children", [])
            for post in children[:limit]:
                d = post.get("data", {})
                title = d.get("title", "").strip()
                if not title:
                    continue
                permalink = d.get("permalink", "")
                url_ = (
                    f"https://www.reddit.com{permalink}"
                    if permalink
                    else d.get("url", "")
                )
                body = d.get("selftext", "") or ""
                items.append(
                    TrendItem(
                        source=f"Reddit/{self.subreddit}",
                        title=title,
                        url=url_,
                        summary="",
                        score=int(d.get("score", 0) or 0),
                        author=d.get("author"),
                        posted_at=str(d.get("created_utc", "")) or None,
                        raw_body=body[:600],
                    )
                )
        except Exception:
            logger.warning("Reddit/%s: 파싱 실패", self.subreddit, exc_info=True)
            return []

        logger.info("Reddit/%s: %d개 수집", self.subreddit, len(items))
        return items
