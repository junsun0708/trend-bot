"""클리앙 — HTML 스크래핑 (모두의공원 / 개발새글)."""
from __future__ import annotations

import logging
import time

from bs4 import BeautifulSoup

from src.config import SCRAPE_SLEEP_SECONDS
from src.sources.base import BaseSource, TrendItem, http_get

logger = logging.getLogger(__name__)

CANDIDATE_URLS = [
    "https://www.clien.net/service/group/community",
    "https://www.clien.net/service/board/cm_app",
]
CANDIDATE_SELECTORS = [
    "a.list_subject",
    "div.list_title a",
    "span.subject_fixed",
    "a[href*='/service/board/']",
]


class ClienSource(BaseSource):
    name = "Clien"

    def fetch(self, limit: int = 10) -> list[TrendItem]:
        items: list[TrendItem] = []
        tried: list[str] = []

        for url in CANDIDATE_URLS:
            time.sleep(SCRAPE_SLEEP_SECONDS)
            resp = http_get(
                url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0 Safari/537.36"
                    )
                },
            )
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
                    href = a.get("href", "")
                    if not href:
                        parent_a = a.find_parent("a")
                        if parent_a:
                            href = parent_a.get("href", "")
                    href = (href or "").strip()
                    text = a.get_text(strip=True)
                    if not href or not text or len(text) < 3:
                        continue
                    if href.startswith("/"):
                        href = "https://www.clien.net" + href
                    if "clien.net" not in href:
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
            "Clien: %d개 수집 (시도: %s)",
            len(items),
            tried,
        )
        return items[:limit]
