"""포맷터 smoke test."""
from __future__ import annotations

from src.formatter import SourceResult, build_messages
from src.sources.base import TrendItem


def _items(n: int, source: str = "X") -> list[TrendItem]:
    return [
        TrendItem(
            source=source,
            title=f"제목 {i}",
            url=f"https://example.com/{i}",
            summary=f"요약 {i}",
            score=10 + i,
        )
        for i in range(n)
    ]


def test_build_messages_basic():
    results = [
        SourceResult(name="GeekNews", items=_items(3), emoji="🟢"),
        SourceResult(name="Reddit/programming", items=_items(2), emoji="🟠"),
    ]
    msgs = build_messages("2026-04-17 09:00 KST", results)
    # 메인 + 소스 2개 = 3
    assert len(msgs) == 3
    assert any(
        block.get("type") == "header"
        for block in msgs[0]["blocks"]
    )


def test_build_messages_failure_marker():
    results = [
        SourceResult(name="OKKY", items=[], failed=True, emoji="🔵"),
        SourceResult(name="HackerNews", items=_items(1), emoji="🟡"),
    ]
    msgs = build_messages("T", results)
    # 메인 메시지에 실패 안내가 담겨 있어야 함
    main_text = " ".join(
        b.get("text", {}).get("text", "") if b.get("text") else ""
        for b in msgs[0]["blocks"]
    )
    assert "수집 실패" in main_text


def test_source_section_contains_links():
    results = [SourceResult(name="HN", items=_items(2), emoji="🟡")]
    msgs = build_messages("T", results)
    source_block_text = msgs[1]["blocks"][0]["text"]["text"]
    assert "https://example.com/0" in source_block_text
    assert "제목 1" in source_block_text
