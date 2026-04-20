"""Claude 기반 배치 요약기."""
from __future__ import annotations

import json
import logging
import re

from anthropic import Anthropic

from src.config import Config
from src.sources.base import TrendItem

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "너는 한국어 트렌드 요약 전문가다. "
    "주어진 제목과 본문(있다면)을 바탕으로 각 아이템을 1~2문장, "
    "공백 제외 100자 이내의 한국어로 요약한다. "
    "절대 제목을 그대로 반복하지 말고, 왜 사람들이 이 글에 주목하는지 혹은 핵심 메시지를 전달하라. "
    "본문이 없으면 제목만으로 합리적으로 추정한 한 줄 맥락을 쓴다. "
    "응답은 반드시 JSON 배열만 출력하며 다른 말/코드블록 금지. "
    '형식: [{"idx": 1, "summary": "..."}, ...]'
)


class Summarizer:
    def __init__(self, config: Config) -> None:
        self._client = Anthropic(api_key=config.anthropic_api_key)
        self._model = config.anthropic_model

    def summarize_batch(self, source_name: str, items: list[TrendItem]) -> None:
        """items의 summary를 채워 넣는다 (제자리 수정). 실패 시 원본 유지."""
        if not items:
            return

        # Claude 입력용 JSON 구성
        payload = [
            {
                "idx": i + 1,
                "title": it.title,
                "body": (it.raw_body or "")[:500],
            }
            for i, it in enumerate(items)
        ]
        user_msg = (
            f"소스: {source_name}\n"
            f"다음 {len(items)}개 아이템을 각각 1~2문장 한국어로 요약해줘.\n\n"
            f"{json.dumps(payload, ensure_ascii=False)}"
        )

        try:
            resp = self._client.messages.create(
                model=self._model,
                max_tokens=2000,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
            )
            text = "".join(
                block.text for block in resp.content if hasattr(block, "text")
            ).strip()
            parsed = _parse_json_array(text)
            if not parsed:
                logger.warning(
                    "요약 JSON 파싱 실패 (%s) — 빈 요약으로 fallback", source_name
                )
                for it in items:
                    it.summary = _fallback_summary(it)
                return

            by_idx = {row.get("idx"): row.get("summary", "") for row in parsed}
            for i, it in enumerate(items, start=1):
                s = (by_idx.get(i) or "").strip()
                it.summary = s or _fallback_summary(it)
        except Exception:
            logger.warning("%s 요약 중 예외 — fallback 사용", source_name, exc_info=True)
            for it in items:
                it.summary = _fallback_summary(it)


def _parse_json_array(text: str) -> list[dict] | None:
    """응답에서 JSON 배열만 추출해 파싱."""
    text = text.strip()
    # 코드블록이 섞이면 제거
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    # 첫 '[' 부터 마지막 ']' 까지 범위만 추출
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1 or end < start:
        return None
    try:
        data = json.loads(text[start : end + 1])
        if isinstance(data, list):
            return [d for d in data if isinstance(d, dict)]
    except Exception:
        return None
    return None


def _fallback_summary(item: TrendItem) -> str:
    """요약 실패 시 원본 본문 앞부분으로 대체."""
    base = (item.raw_body or "").strip() or item.title
    base = re.sub(r"\s+", " ", base)
    # 공백 제외 100자 제한 대략 맞춤
    if len(base) > 120:
        base = base[:120].rstrip() + "…"
    return base
