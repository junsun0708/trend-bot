# Trend Bot

6개 소스의 화제 글을 매일 수집·요약해 Slack으로 발송하는 봇.

각 소스에서 10개씩 가져와 Claude로 1~2문장씩 한국어로 요약한 뒤 Block Kit 메시지로 전송합니다.

## 수집 소스

| 소스 | 방식 | 비고 |
|------|------|------|
| 🟢 GeekNews | RSS | `feeds.feedburner.com/geeknews-feed` (실패 시 `news.hada.io/rss/news`) |
| 🟠 Reddit | JSON API | `REDDIT_SUBREDDIT` env로 서브레딧 지정 (기본 `programming`) |
| 🟣 Disquiet | HTML 스크래핑 | 메인 트렌딩. DOM 변경 시 셀렉터 확인 필요 |
| 🔵 OKKY | HTML 스크래핑 | `okky.kr/articles/tech`. DOM 변경 시 셀렉터 확인 필요 |
| 🟡 Hacker News | 공식 Firebase API | `topstories` 상위 10개 |
| 🔴 클리앙 | HTML 스크래핑 | 모두의공원/개발새글. DOM 변경 시 셀렉터 확인 필요 |

각 소스는 독립적으로 실행되므로 한 소스가 실패해도 나머지는 계속 진행되고, 실패한 소스는 Slack 메시지에 "⚠️ 수집 실패"로 표시됩니다.

## 설치

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 설정

```bash
cp .env.example .env
```

`daily-brief-bot`과 Slack 변수명(`SLACK_BOT_TOKEN`, `SLACK_CHANNEL_ID`)을 공유하므로, 이미 `daily-brief-bot/.env`가 있다면 그대로 복사해서 사용할 수 있습니다.

| 변수 | 설명 | 기본값 |
|------|------|-------|
| `SLACK_BOT_TOKEN` | Slack Bot OAuth Token (`xoxb-...`) | - |
| `SLACK_CHANNEL_ID` | 채널 ID (`C0XXXXX`) | - |
| `ANTHROPIC_API_KEY` | Anthropic API Key | - |
| `ANTHROPIC_MODEL` | 모델명 | `claude-sonnet-4-6` |
| `SEND_TIME` | 발송 시각 (HH:MM) | `09:00` |
| `TIMEZONE` | 타임존 | `Asia/Seoul` |
| `REDDIT_SUBREDDIT` | Reddit 서브레딧 | `programming` |

## 실행

```bash
source .venv/bin/activate

# Slack 연결 테스트
python -m src.main --test

# 수집·요약만 (Slack 미발송, 콘솔 출력)
python -m src.main --dry-run

# 즉시 1회 실행 후 종료
python -m src.main --once

# 스케줄러 (매일 SEND_TIME에 자동 발송)
python -m src.main
```

## Docker

```bash
docker compose up -d
```

## 아키텍처

```
6개 소스 병렬 수집 → Claude 배치 요약 (소스별 1회 호출) → Block Kit 메시지
  → 메인 메시지(헤더 + 실패안내) → 스레드 답글(각 소스별 1개 메시지)
```

- HTTP 요청: 10초 타임아웃, 최대 2회 재시도. 403/429는 즉시 포기 후 해당 소스 스킵
- HTML 소스는 요청 간 1초 sleep, 브라우저 User-Agent 사용
- 스크래핑이 막혀 있어 셀렉터가 동작하지 않아도 에러 없이 빈 배열을 반환 (로그에 시도한 셀렉터 목록이 남음)

## 주의

- Disquiet / OKKY / 클리앙은 DOM 구조가 바뀌면 셀렉터를 재조정해야 합니다. 로그에서 `시도 셀렉터: [...]` 라인을 확인하세요.
- Reddit User-Agent는 `trend-bot/1.0`으로 고정되어 있어 차단될 가능성이 낮지만, 너무 자주 호출하면 일시 차단될 수 있습니다.

## 테스트

```bash
pip install pytest
python -m pytest tests/ -v
```
