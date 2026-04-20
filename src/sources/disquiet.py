"""Disquiet — HTML 스크래핑 (메인 트렌딩)."""
from __future__ import annotations

import logging
import time

from bs4 import BeautifulSoup

from src.config import SCRAPE_SLEEP_SECONDS
from src.sources.base import BaseSource, TrendItem, http_get

logger = logging.getLogger(__name__)

DISQUIET_URL = "https://disquiet.io/"

# 구조가 자주 바뀔 수 있어 여러 셀렉터를 순서대로 시도
CANDIDATE_SELECTORS = [
    "a[href*='/product/']",
    "a[href*='/makerlog/']",
    "a[href*='/posts/']",
    "article a",
    "li a",
]


class DisquietSource(BaseSource):
    name = "Disquiet"

    def fetch(self, limit: int = 10) -> list[TrendItem]:
        time.sleep(SCRAPE_SLEEP_SECONDS)
        resp = http_get(DISQUIET_URL)
        if resp is None:
            logger.warning("Disquiet: HTTP 실패")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        items: list[TrendItem] = []
        seen_urls: set[str] = set()

        tried = []
        for selector in CANDIDATE_SELECTORS:
            tried.append(selector)
            nodes = soup.select(selector)
            if not nodes:
                continue
            for a in nodes:
                href = a.get("href", "").strip()
                text = a.get_text(strip=True)
                if not href or not text or len(text) < 5:
                    continue
                if href.startswith("/"):
                    href = "https://disquiet.io" + href
                if href in seen_urls:
                    continue
                seen_urls.add(href)
                items.append(
                    TrendItem(
                        source=self.name,
                        title=text[:200],
                        url=href,
                        summary="",
                        raw_body="",
                    )
                )
                if len(items) >= limit:
                    break
            if items:
                break

        logger.info(
            "Disquiet: %d개 수집 (시도 셀렉터: %s)",
            len(items),
            tried,
        )
        return items[:limit]
