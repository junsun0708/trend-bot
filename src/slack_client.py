"""Slack WebClient 래퍼 — 스레드 지원."""
from __future__ import annotations

import logging

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from src.config import Config

logger = logging.getLogger(__name__)


class SlackTrendClient:
    def __init__(self, config: Config) -> None:
        self._client = WebClient(token=config.slack_bot_token)
        self._channel_id = config.slack_channel_id

    def send_message(
        self,
        payload: dict,
        thread_ts: str | None = None,
    ) -> str | None:
        """Block Kit 메시지를 채널(또는 스레드)에 발송. 성공 시 ts 반환."""
        try:
            kwargs = dict(
                channel=self._channel_id,
                blocks=payload["blocks"],
                text=payload.get("text", "Trend Bot"),
                unfurl_links=False,
                unfurl_media=False,
            )
            if thread_ts:
                kwargs["thread_ts"] = thread_ts
            response = self._client.chat_postMessage(**kwargs)
            ts = response.get("ts")
            logger.info(
                "Slack 전송 완료 (channel=%s, ts=%s, thread=%s)",
                self._channel_id,
                ts,
                thread_ts,
            )
            return ts
        except SlackApiError as e:
            logger.error(
                "Slack API 오류: %s (response=%s)", e.response["error"], e.response
            )
            return None
        except Exception:
            logger.exception("Slack 전송 중 예기치 못한 오류")
            return None

    def test_connection(self) -> bool:
        try:
            r = self._client.auth_test()
            logger.info(
                "Slack auth OK — bot=%s team=%s", r.get("user"), r.get("team")
            )
            return True
        except SlackApiError as e:
            logger.error("Slack auth 실패: %s", e.response["error"])
            return False
