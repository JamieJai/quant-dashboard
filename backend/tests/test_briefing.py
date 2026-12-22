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


def _ch(key="normal", mid=100.0, lo1=95.0, lo2=90.0, hi1=105.0):
    return {"zone": {"key": key}, "mid": mid, "lower1": lo1, "lower2": lo2, "upper1": hi1}


def test_plan_champion_uses_contract():
    p = briefing.plan(50.0, None, {"take_profit": 0.08, "stop_loss": 0.04, "hold_days": 7})
    assert p["kind"] == "champion" and p["status"] == "now"
    assert abs(p["stop"] - 48.0) < 1e-9 and abs(p["target"] - 54.0) < 1e-9 and p["rr"] == 2.0


def test_plan_channel_now_and_wait():
    now = briefing.plan(98.0, _ch())
    assert now["kind"] == "channel" and now["status"] == "now" and now["buy1"] == 98.0 and now["buy2"] == 95.0
    assert now["stop"] < 90.0 and now["target"] == 105.0 and now["rr"] > 0
    wait = briefing.plan(103.0, _ch())
    assert wait["status"] == "wait" and wait["buy1"] == 100.0


def test_plan_holds_in_downtrend_and_break():
    assert briefing.plan(98.0, _ch("downtrend"))["kind"] == "none"
    assert briefing.plan(85.0, _ch("broken"))["kind"] == "none"
    assert briefing.plan(None, _ch())["kind"] == "none"


def test_champion_track():
    fwd = {"trade_level": {"net_return": {"n": 10, "mean": -0.01, "hit_rate": 0.4}, "excess_vs_spy": {"mean": 0.003}},
           "dates": [{"signal_date": "2026-08-04"}, {"signal_date": "2026-08-03"}]}
    t = briefing.champion_track(fwd)
    assert t == {"n": 10, "net_mean": -0.01, "win_rate": 0.4, "excess_spy_mean": 0.003, "since": "2026-08-03"}
    assert briefing.champion_track({}) is None
