"""GeekNews — RSS 수집."""
from __future__ import annotations

import logging

import feedparser

from src.config import USER_AGENT
from src.sources.base import BaseSource, TrendItem

logger = logging.getLogger(__name__)

# 메인 + 백업 피드
FEED_URLS = [
    "https://feeds.feedburner.com/geeknews-feed",
    "https://news.hada.io/rss/news",
]


class GeekNewsSource(BaseSource):
    name = "GeekNews"

    def fetch(self, limit: int = 10) -> list[TrendItem]:
        items: list[TrendItem] = []
        for url in FEED_URLS:
            try:
                feed = feedparser.parse(url, request_headers={"User-Agent": USER_AGENT})
                if feed.bozo and not feed.entries:
                    logger.debug("GeekNews 피드 파싱 경고: %s", url)
                if not feed.entries:
                    continue
                for entry in feed.entries[:limit]:
                    title = entry.get("title", "").strip()
                    link = entry.get("link", "").strip()
                    if not title or not link:
                        continue
                    summary_raw = entry.get("summary", "") or entry.get("description", "")
                    author = entry.get("author") if entry.get("author") else None
                    posted = entry.get("published") or entry.get("updated")
                    items.append(
                        TrendItem(
                            source=self.name,
                            title=title,
                            url=link,
                            summary="",  # Claude가 채움
                            author=author,
                            posted_at=posted,
                            raw_body=_strip_html(summary_raw)[:600],
                        )
                    )
                if items:
                    break  # 첫 번째로 성공한 피드만 사용
            except Exception:
                logger.warning("GeekNews 피드 실패: %s", url, exc_info=True)
        logger.info("GeekNews: %d개 수집", len(items))
        return items[:limit]


def _strip_html(text: str) -> str:
    import re

    return re.sub(r"<[^>]+>", "", text or "").strip()
