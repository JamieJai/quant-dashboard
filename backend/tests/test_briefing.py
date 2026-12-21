import math

from app.jobs import briefing


def _bars(prices):
    return [{"date": f"2026-01-{i + 1:02d}", "close": p} for i, p in enumerate(prices)]


def test_channel_on_clean_uptrend_sits_on_the_line():
    prices = [100 * math.exp(0.01 * i) * (1 + 0.01 * (-1) ** i) for i in range(60)]
    ch = briefing.channel(_bars(prices))
    assert ch is not None
    assert abs(ch["trend_20d"] - (math.exp(0.2) - 1)) < 0.01
    assert ch["lower2"] < ch["lower1"] < ch["mid"] < ch["upper1"] < ch["upper2"]
    assert ch["zone"]["key"] == "normal"
    assert len(ch["series"]) == 60


def test_channel_needs_30_bars():
    assert briefing.channel(_bars([100.0] * 29)) is None


def test_zones():
    assert briefing.zone(2.5, 0.01)["key"] == "overheated"
    assert briefing.zone(1.5, 0.01)["key"] == "extended"
    assert briefing.zone(-1.5, 0.01)["key"] == "pullback"
    assert briefing.zone(-2.5, 0.01)["key"] == "broken"
    assert briefing.zone(1.5, -0.01)["key"] == "downtrend_bounce"
    assert briefing.zone(0.0, -0.01)["key"] == "downtrend"


def test_composite_weights():
    assert briefing.composite(100, [True, True, True]) == 100
    assert briefing.composite(50, [False, False, False]) == 30
    assert briefing.composite(150, [True, False, False]) == 73


def test_rss_drops_non_http_links(monkeypatch):
    xml = b"""<rss><channel>
      <item><title>Good - Src</title><link>https://a.example/1</link><pubDate>Mon, 21 Dec 2026 10:00:00 GMT</pubDate></item>
      <item><title>Bad</title><link>javascript:alert(1)</link></item>
    </channel></rss>"""
    monkeypatch.setattr(briefing, "_get", lambda url, timeout=10: xml)
    items = briefing.rss("https://feed.example")
    assert [i["title"] for i in items] == ["Good"]
    assert items[0]["source"] == "Src"
