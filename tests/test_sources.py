"""각 소스에 대한 smoke test — 네트워크는 모킹."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.sources.base import TrendItem
from src.sources.clien import ClienSource
from src.sources.disquiet import DisquietSource
from src.sources.geeknews import GeekNewsSource
from src.sources.hackernews import HackerNewsSource
from src.sources.okky import OKKYSource
from src.sources.reddit import RedditSource


def _mock_response(text: str = "", json_data=None, status: int = 200):
    m = MagicMock()
    m.status_code = status
    m.text = text
    m.json.return_value = json_data if json_data is not None else {}
    m.raise_for_status = MagicMock()
    return m


def test_trenditem_schema():
    it = TrendItem(source="X", title="t", url="https://x", summary="s")
    d = it.to_dict()
    assert d["source"] == "X"
    assert d["title"] == "t"
    assert d["score"] is None


def test_geeknews_empty_feed():
    with patch("src.sources.geeknews.feedparser.parse") as mock_parse:
        mock_parse.return_value = MagicMock(entries=[], bozo=False)
        items = GeekNewsSource().fetch()
        assert items == []


def test_reddit_empty_on_http_fail():
    with patch("src.sources.reddit.http_get", return_value=None):
        items = RedditSource(subreddit="programming").fetch()
        assert items == []


def test_hackernews_empty_on_fail():
    with patch("src.sources.hackernews.http_get", return_value=None):
        items = HackerNewsSource().fetch()
        assert items == []


def test_disquiet_empty_on_fail():
    with patch("src.sources.disquiet.http_get", return_value=None):
        items = DisquietSource().fetch()
        assert items == []


def test_okky_empty_on_fail():
    with patch("src.sources.okky.http_get", return_value=None):
        items = OKKYSource().fetch()
        assert items == []


def test_clien_empty_on_fail():
    with patch("src.sources.clien.http_get", return_value=None):
        items = ClienSource().fetch()
        assert items == []


def test_hackernews_happy_path():
    top_resp = _mock_response(json_data=[1, 2])
    item_resps = [
        _mock_response(
            json_data={
                "id": 1,
                "type": "story",
                "title": "Hello",
                "url": "https://example.com/1",
                "score": 42,
                "by": "alice",
                "time": 1_700_000_000,
            }
        ),
        _mock_response(
            json_data={
                "id": 2,
                "type": "story",
                "title": "World",
                "url": "https://example.com/2",
                "score": 7,
                "by": "bob",
                "time": 1_700_000_100,
            }
        ),
    ]
    with patch("src.sources.hackernews.http_get") as mock_get:
        mock_get.side_effect = [top_resp, *item_resps]
        items = HackerNewsSource().fetch(limit=2)
    assert len(items) == 2
    assert items[0].title == "Hello"
    assert items[0].score == 42
    assert items[1].author == "bob"
