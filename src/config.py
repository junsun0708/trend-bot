"""환경 변수 로딩 및 설정 상수."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _find_env_file() -> Path | None:
    current = Path.cwd()
    for parent in [current, *current.parents]:
        env_path = parent / ".env"
        if env_path.is_file():
            return env_path
    return None


@dataclass(frozen=True)
class Config:
    slack_bot_token: str
    slack_channel_id: str
    anthropic_api_key: str
    anthropic_model: str = "claude-sonnet-4-6"
    send_time: str = "09:00"
    timezone: str = "Asia/Seoul"
    reddit_subreddit: str = "programming"

    @property
    def send_hour(self) -> int:
        return int(self.send_time.split(":")[0])

    @property
    def send_minute(self) -> int:
        return int(self.send_time.split(":")[1])


def load_config() -> Config:
    env_file = _find_env_file()
    if env_file:
        load_dotenv(env_file)

    slack_bot_token = os.environ.get("SLACK_BOT_TOKEN", "")
    slack_channel_id = os.environ.get("SLACK_CHANNEL_ID", "")
    anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    missing: list[str] = []
    if not slack_bot_token:
        missing.append("SLACK_BOT_TOKEN")
    if not slack_channel_id:
        missing.append("SLACK_CHANNEL_ID")

    if missing:
        raise EnvironmentError(
            f"필수 환경 변수 누락: {', '.join(missing)}. "
            f".env.example을 .env로 복사한 뒤 값을 채워 주세요."
        )

    return Config(
        slack_bot_token=slack_bot_token,
        slack_channel_id=slack_channel_id,
        anthropic_api_key=anthropic_api_key,
        anthropic_model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
        send_time=os.environ.get("SEND_TIME", "09:00"),
        timezone=os.environ.get("TIMEZONE", "Asia/Seoul"),
        reddit_subreddit=os.environ.get("REDDIT_SUBREDDIT", "programming"),
    )


# User-Agent는 스크래핑 시 재사용
USER_AGENT = "trend-bot/0.1 (+https://github.com/jyh)"
REQUEST_TIMEOUT = 10
REQUEST_RETRIES = 2
SCRAPE_SLEEP_SECONDS = 1.0
ITEMS_PER_SOURCE = 10
