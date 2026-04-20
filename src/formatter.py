"""Slack Block Kit 메시지 조립."""
from __future__ import annotations

from dataclasses import dataclass

from src.sources.base import TrendItem

SLACK_SECTION_TEXT_LIMIT = 3000
SPLIT_THRESHOLD_CHARS = 3800


@dataclass
class SourceResult:
    name: str
    items: list[TrendItem]
    failed: bool = False
    emoji: str = "🔵"


def _header_block(text: str) -> dict:
    return {
        "type": "header",
        "text": {"type": "plain_text", "text": text, "emoji": True},
    }


def _section_block(text: str) -> dict:
    if len(text) > SLACK_SECTION_TEXT_LIMIT:
        text = text[: SLACK_SECTION_TEXT_LIMIT - 3] + "..."
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _divider() -> dict:
    return {"type": "divider"}


def _context_block(text: str) -> dict:
    return {"type": "context", "elements": [{"type": "mrkdwn", "text": text}]}


def _format_source_section(result: SourceResult) -> str:
    """한 소스의 블록 텍스트를 만든다."""
    if result.failed:
        return f"*{result.emoji} {result.name}* — ⚠️ 수집 실패"

    if not result.items:
        return f"*{result.emoji} {result.name}* (0) — 가져온 글이 없습니다"

    header = f"*{result.emoji} {result.name}* ({len(result.items)})"
    lines: list[str] = [header]
    for i, it in enumerate(result.items, start=1):
        score_str = f" · 👍{it.score}" if it.score is not None else ""
        summary = (it.summary or "").strip()
        title_link = f"<{it.url}|{_escape(it.title)}>"
        line = f"{i}. {title_link}"
        if summary:
            line += f" — {_escape(summary)}"
        line += score_str
        lines.append(line)
    return "\n".join(lines)


def _escape(text: str) -> str:
    """Slack mrkdwn 기본 이스케이프."""
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_messages(
    title: str,
    results: list[SourceResult],
) -> list[dict]:
    """메시지 리스트를 반환. 첫 번째는 메인 메시지, 나머지는 스레드 reply용.

    3800자 초과 시 소스별로 분할한다.
    """
    # 헤더 메시지
    main_blocks: list[dict] = [
        _header_block(f"📰 Trend Bot — {title}"),
        _divider(),
    ]
    failed_names = [r.name for r in results if r.failed]
    if failed_names:
        main_blocks.append(
            _section_block(f"⚠️ 수집 실패: {', '.join(failed_names)}")
        )
        main_blocks.append(_divider())

    messages: list[dict] = [
        {"blocks": main_blocks, "text": f"📰 Trend Bot — {title}"}
    ]

    # 소스별 메시지 (각각 분리 전송 — 스레드 답글로 붙임)
    for r in results:
        section_text = _format_source_section(r)
        if len(section_text) <= SPLIT_THRESHOLD_CHARS:
            blocks = [_section_block(section_text)]
        else:
            # 3800자 초과 — 헤더 + 각 아이템 단위로 쪼개기
            blocks = _split_long_section(r)
        messages.append(
            {
                "blocks": blocks,
                "text": f"{r.emoji} {r.name}",
            }
        )

    # 푸터는 메인 메시지에 덧붙이기
    main_blocks.append(_context_block("🤖 _Trend Bot_"))

    return messages


def _split_long_section(result: SourceResult) -> list[dict]:
    """소스 섹션이 길 때 여러 블록으로 쪼갠다."""
    blocks: list[dict] = [_section_block(f"*{result.emoji} {result.name}* ({len(result.items)})")]
    buf: list[str] = []
    buf_len = 0
    for i, it in enumerate(result.items, start=1):
        score_str = f" · 👍{it.score}" if it.score is not None else ""
        title_link = f"<{it.url}|{_escape(it.title)}>"
        summary = (it.summary or "").strip()
        line = f"{i}. {title_link}"
        if summary:
            line += f" — {_escape(summary)}"
        line += score_str
        if buf_len + len(line) + 1 > SPLIT_THRESHOLD_CHARS and buf:
            blocks.append(_section_block("\n".join(buf)))
            buf = []
            buf_len = 0
        buf.append(line)
        buf_len += len(line) + 1
    if buf:
        blocks.append(_section_block("\n".join(buf)))
    return blocks
