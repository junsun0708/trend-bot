"""Hacker News — 공식 Firebase API."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from src.sources.base import BaseSource, TrendItem, http_get

logger = logging.getLogger(__name__)

HN_TOP = "https://hacker-news.firebaseio.com/v0/topstories.json"
HN_ITEM = "https://hacker-news.firebaseio.com/v0/item/{}.json"


class HackerNewsSource(BaseSource):
    name = "HackerNews"

    def fetch(self, limit: int = 10) -> list[TrendItem]:
        resp = http_get(HN_TOP)
        if resp is None:
            logger.warning("HackerNews: topstories 실패")
            return []

        try:
            ids = resp.json()[: limit * 2]  # 일부는 job 등이라 제거됨 → 여유 있게
        except Exception:
            logger.warning("HackerNews: topstories JSON 파싱 실패", exc_info=True)
            return []

        items: list[TrendItem] = []
        for sid in ids:
            if len(items) >= limit:
                break
            item_resp = http_get(HN_ITEM.format(sid))
            if item_resp is None:
                continue
            try:
                data = item_resp.json()
            except Exception:
                continue
            if not data or data.get("type") != "story":
                continue
            title = data.get("title", "").strip()
            if not title:
                continue
            story_id = data.get("id")
            url_ = data.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
            posted = None
            if data.get("time"):
                posted = datetime.fromtimestamp(
                    data["time"], tz=timezone.utc
                ).isoformat()
            items.append(
                TrendItem(
                    source=self.name,
                    title=title,
                    url=url_,
                    summary="",
                    score=int(data.get("score", 0) or 0),
                    author=data.get("by"),
                    posted_at=posted,
                    raw_body=(data.get("text") or "")[:600],
                )
            )

        logger.info("HackerNews: %d개 수집", len(items))
        return items
