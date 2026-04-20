"""공통 데이터 스키마 및 소스 추상 베이스."""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import requests

from src.config import REQUEST_RETRIES, REQUEST_TIMEOUT, USER_AGENT

logger = logging.getLogger(__name__)


@dataclass
class TrendItem:
    """하나의 화제 글 아이템 — 모든 소스 공통 스키마."""

    source: str
    title: str
    url: str
    summary: str = ""
    score: int | None = None
    author: str | None = None
    posted_at: str | None = None
    raw_body: str = field(default="", repr=False)  # Claude 요약에 쓸 원본 본문

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "title": self.title,
            "url": self.url,
            "summary": self.summary,
            "score": self.score,
            "author": self.author,
            "posted_at": self.posted_at,
        }


class BaseSource(ABC):
    """모든 수집 소스의 추상 베이스 클래스."""

    name: str = "BaseSource"

    @abstractmethod
    def fetch(self, limit: int = 10) -> list[TrendItem]:
        """아이템을 최대 limit개 수집해 반환한다. 실패 시 빈 리스트."""


def http_get(
    url: str,
    *,
    headers: dict | None = None,
    timeout: int = REQUEST_TIMEOUT,
    retries: int = REQUEST_RETRIES,
) -> requests.Response | None:
    """재시도 포함 GET. 403/429는 즉시 포기. 실패 시 None."""
    default_headers = {"User-Agent": USER_AGENT}
    if headers:
        default_headers.update(headers)

    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, headers=default_headers, timeout=timeout)
            if resp.status_code in (403, 429):
                logger.warning(
                    "HTTP %s on %s — 차단된 듯. 해당 소스 스킵.",
                    resp.status_code,
                    url,
                )
                return None
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            last_exc = e
            if attempt < retries:
                logger.debug(
                    "요청 실패 (%d/%d): %s — 재시도",
                    attempt + 1,
                    retries,
                    url,
                )
                time.sleep(0.5 * (attempt + 1))
            else:
                logger.warning("요청 최종 실패: %s (%s)", url, e)
    if last_exc:
        logger.debug("마지막 예외: %s", last_exc)
    return None
