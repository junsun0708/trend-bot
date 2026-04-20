"""Trend Bot 엔트리포인트 — 수집 → 요약 → Slack 발송."""
from __future__ import annotations

import argparse
import logging
import signal
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from src.config import ITEMS_PER_SOURCE, Config, load_config
from src.formatter import SourceResult, build_messages
from src.slack_client import SlackTrendClient
from src.sources.base import BaseSource, TrendItem
from src.sources.clien import ClienSource
from src.sources.disquiet import DisquietSource
from src.sources.geeknews import GeekNewsSource
from src.sources.hackernews import HackerNewsSource
from src.sources.okky import OKKYSource
from src.sources.reddit import RedditSource
from src.summarizer import Summarizer

logger = logging.getLogger("trend-bot")


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("anthropic").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


SOURCE_EMOJI = {
    "GeekNews": "🟢",
    "Reddit": "🟠",
    "Disquiet": "🟣",
    "OKKY": "🔵",
    "HackerNews": "🟡",
    "Clien": "🔴",
}


def _build_sources(config: Config) -> list[BaseSource]:
    return [
        GeekNewsSource(),
        RedditSource(subreddit=config.reddit_subreddit),
        DisquietSource(),
        OKKYSource(),
        HackerNewsSource(),
        ClienSource(),
    ]


def _fetch_one(source: BaseSource) -> tuple[str, list[TrendItem], bool]:
    """한 소스에서 수집. 성공=False failed, 실패=True failed."""
    try:
        items = source.fetch(limit=ITEMS_PER_SOURCE)
        return source.name, items, False
    except Exception:
        logger.exception("소스 %s 수집 실패", source.name)
        return source.name, [], True


def collect_all(config: Config) -> list[SourceResult]:
    """모든 소스를 병렬 수집."""
    sources = _build_sources(config)
    results_by_name: dict[str, SourceResult] = {}

    # 이름 → Reddit의 경우 "Reddit/sub" 으로 바뀌므로 별도 매핑
    source_display_name = {s.name: s.name for s in sources}
    # Reddit은 수집 후 이름이 "Reddit/<sub>"이 된다 — 표시용은 그걸 사용
    with ThreadPoolExecutor(max_workers=6) as ex:
        futures = {ex.submit(_fetch_one, s): s for s in sources}
        for fut in as_completed(futures):
            name, items, failed = fut.result()
            display = name
            if items and name == "Reddit":
                display = items[0].source  # "Reddit/programming" 등
            results_by_name[name] = SourceResult(
                name=display,
                items=items,
                failed=failed,
                emoji=SOURCE_EMOJI.get(name, "⚪"),
            )

    # 고정 순서로 정렬
    order = ["GeekNews", "Reddit", "Disquiet", "OKKY", "HackerNews", "Clien"]
    return [results_by_name[n] for n in order if n in results_by_name]


def run_cycle(config: Config, dry_run: bool = False) -> bool:
    logger.info("=== Trend Bot 시작 %s===", "(DRY RUN) " if dry_run else "")

    try:
        results = collect_all(config)

        # Claude 요약 (소스별 배치)
        summarizer = Summarizer(config)
        for r in results:
            if r.failed or not r.items:
                continue
            logger.info("요약 중: %s (%d개)", r.name, len(r.items))
            summarizer.summarize_batch(r.name, r.items)

        # 메시지 구성
        now = datetime.now(ZoneInfo(config.timezone))
        title = now.strftime("%Y-%m-%d %H:%M KST")
        messages = build_messages(title, results)

        if dry_run:
            import json

            print("\n" + "=" * 60)
            print(f"DRY RUN — 메시지 {len(messages)}건")
            print("=" * 60)
            for idx, msg in enumerate(messages):
                print(f"\n--- 메시지 {idx+1} ---")
                for block in msg["blocks"]:
                    if block["type"] == "header":
                        print(f"# {block['text']['text']}")
                    elif block["type"] == "section":
                        print(block["text"]["text"])
                    elif block["type"] == "divider":
                        print("-" * 40)
                    elif block["type"] == "context":
                        print(f"  {block['elements'][0]['text']}")
            print("=" * 60)
            return True

        client = SlackTrendClient(config)
        if not client.test_connection():
            logger.error("Slack 연결 실패 — 중단")
            return False

        # 첫 메시지 → 이후 스레드 답글
        first_ts = client.send_message(messages[0])
        if not first_ts:
            logger.error("첫 메시지 전송 실패 — 중단")
            return False
        for msg in messages[1:]:
            client.send_message(msg, thread_ts=first_ts)

        logger.info("=== Trend Bot 완료 ===")
        return True

    except Exception:
        logger.exception("Trend Bot 사이클 실패")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trend Bot — 6개 소스의 화제 글을 수집해 Slack에 발송"
    )
    parser.add_argument("--once", action="store_true", help="즉시 1회 실행")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="수집·요약 후 Slack 발송 없이 콘솔 출력",
    )
    parser.add_argument(
        "--test", action="store_true", help="Slack 연결 테스트만 실행"
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="DEBUG 로그")
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)

    try:
        config = load_config()
    except EnvironmentError as e:
        logger.error(str(e))
        sys.exit(1)

    logger.info(
        "설정 로드 — send_time=%s, tz=%s, model=%s, subreddit=%s",
        config.send_time,
        config.timezone,
        config.anthropic_model,
        config.reddit_subreddit,
    )

    if args.test:
        client = SlackTrendClient(config)
        sys.exit(0 if client.test_connection() else 1)

    if args.dry_run:
        sys.exit(0 if run_cycle(config, dry_run=True) else 1)

    if args.once:
        sys.exit(0 if run_cycle(config) else 1)

    # 스케줄러
    logger.info("스케줄러 시작 — 매일 %s %s", config.send_time, config.timezone)
    scheduler = BlockingScheduler(timezone=ZoneInfo(config.timezone))
    scheduler.add_job(
        run_cycle,
        trigger=CronTrigger(
            hour=config.send_hour,
            minute=config.send_minute,
            timezone=ZoneInfo(config.timezone),
        ),
        args=[config],
        id="trend_bot",
        name="Trend Bot Daily",
        misfire_grace_time=3600,
    )

    def shutdown(signum, frame):
        logger.info("종료 신호 수신 — 스케줄러 정지")
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot 종료")


if __name__ == "__main__":
    main()
