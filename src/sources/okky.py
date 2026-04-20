"""OKKY — HTML 스크래핑 (인기/기술 글)."""
from __future__ import annotations

import logging
import time

from bs4 import BeautifulSoup

from src.config import SCRAPE_SLEEP_SECONDS
from src.sources.base import BaseSource, TrendItem, http_get

logger = logging.getLogger(__name__)

# 구조 변경 가능 — 여러 URL·셀렉터를 순서대로 시도
CANDIDATE_URLS = [
    "https://okky.kr/articles/tech",
    "https://okky.kr/",
]
CANDIDATE_SELECTORS = [
    "a[href*='/articles/']",
    "article a",
    "li a[href*='/articles/']",
]


class OKKYSource(BaseSource):
    name = "OKKY"

    def fetch(self, limit: int = 10) -> list[TrendItem]:
        items: list[TrendItem] = []
        tried: list[str] = []

        for url in CANDIDATE_URLS:
            time.sleep(SCRAPE_SLEEP_SECONDS)
            resp = http_get(url)
            if resp is None:
                tried.append(f"{url} [HTTP실패]")
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            seen: set[str] = set()
            for selector in CANDIDATE_SELECTORS:
                tried.append(f"{url} -> {selector}")
                nodes = soup.select(selector)
                if not nodes:
                    continue
                for a in nodes:
                    href = a.get("href", "").strip()
                    text = a.get_text(strip=True)
                    if not href or not text or len(text) < 5:
                        continue
                    if href.startswith("/"):
                        href = "https://okky.kr" + href
                    if "/articles/" not in href:
                        continue
                    if href in seen:
                        continue
                    seen.add(href)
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
            if items:
                break

        logger.info(
            "OKKY: %d개 수집 (시도: %s)",
            len(items),
            tried,
        )
        return items[:limit]
