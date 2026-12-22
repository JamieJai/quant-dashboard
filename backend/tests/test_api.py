from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.sources import systemd

client = TestClient(app)


def _no_units(monkeypatch):
    monkeypatch.setattr(systemd, "units", lambda: [])
    monkeypatch.setattr(systemd, "active_cron_lines", lambda needle: [])
    monkeypatch.setattr(systemd, "unit_enabled", lambda unit: False)


def test_health():
    assert client.get("/api/health").json()["ok"] is True


def test_overview_findings_and_board(monkeypatch):
    _no_units(monkeypatch)
    d = client.get("/api/overview").json()
    titles = [f["title"] for f in d["findings"]]
    assert any("≠" in t for t in titles), "alignment FAIL must surface"
    assert any("절대수익은 마이너스" in t for t in titles)
    sev = [f["severity"] for f in d["findings"]]
    order = {"critical": 0, "serious": 1, "warning": 2, "info": 3}
    assert sev == sorted(sev, key=order.get), "findings sorted by severity"
    verdicts = {v["id"]: v["verdict"] for v in d["validation"]}
    assert verdicts["kr_surge"] == "rejected"
    assert verdicts["kr_pre_breakout"] == "failed"
    assert verdicts["us_champion_7d"] == "no_edge"
    assert verdicts["challenger_C1_HEDGED_SPY"] == "accumulating"
    assert any(f["id"] == "surge" and f["severity"] == "info" for f in d["findings"]), "retired surge model is info only"


def test_us_curve_uses_non_overlapping_windows():
    d = client.get("/api/us").json()
    curve = d["champion"]["curve"]
    # 08-04 overlaps the 08-03 window (ends 08-11) and must be skipped; 08-12 starts after it.
    assert [p["date"] for p in curve] == ["2026-08-03", "2026-08-12"]
    assert abs(curve[-1]["strategy"] - (1.02 * 0.99 - 1)) < 1e-9
    assert [r["Ticker"] for r in d["ranking"]["rows"]] == ["ACMR", "STX"]


def test_kr_bundle():
    d = client.get("/api/kr").json()
    nav = d["etf"]["nav_series"]
    assert nav[-1]["069500"] == -0.1 and abs(nav[-1]["360750"] - 0.1) < 1e-9
    trades = d["paper"]["trades"]
    assert trades[-1]["cum_pnl_krw"] == 20000
    assert [m["month"] for m in d["paper"]["monthly"]] == ["2026-08", "2026-09"]
    assert d["screening"]["investors"][0]["top"][0]["streak_days"] == 14
    inv = {i["investor"]: i for i in d["screening"]["investors"]}
    assert inv["연기금"]["data_ok"] is True  # has matches
    assert inv["금융투자"]["data_ok"] is True and inv["금융투자"]["matches"] == 0  # fetched, genuinely empty
    assert inv["외국인"]["data_ok"] is False  # empty and never fetched -> fetch failure
    r = {i["id"]: i for i in d["research"]["items"]}
    assert r["H11"]["verdict"] == "DEVELOPMENT_REJECTED" and r["H11"]["period"] == "2014–2022"
    assert r["H11"]["ablations"] == {"value": -0.005}
    assert r["H12"]["metrics"]["t_clustered"] == 0.03


def test_unknown_api_is_404_and_spa_needs_build():
    assert client.get("/api/nope").status_code == 404
    assert client.get("/").status_code == 503


def test_systemd_parser(monkeypatch):
    out = {
        "list": "x.service enabled\nx.timer enabled\n",
        "show": (
            "Id=x.service\nDescription=X\nActiveState=failed\nSubState=failed\nResult=exit-code\nExecMainStatus=1\n\n"
            "Id=x.timer\nUnitFileState=enabled\nNextElapseUSecRealtime=Tue 2026-12-22 08:35:00 KST\n"
        ),
    }

    def fake_run(args):
        if "list-unit-files" in args:
            return out["list"] if "--user" in args and "phoenix-*" in args else ""
        return out["show"] if "--user" in args else ""

    monkeypatch.setattr(systemd, "_run", fake_run)
    rows = systemd.units()
    assert len(rows) == 1 and rows[0]["health"] == "failed" and rows[0]["next_run"].startswith("Tue")


def test_alignment_downgraded_when_champion_telegram_is_on(monkeypatch):
    _no_units(monkeypatch)
    monkeypatch.setattr(systemd, "unit_enabled", lambda unit: True)
    from app import main

    main.overview.cache_clear()
    d = client.get("/api/overview").json()
    f = next(f for f in d["findings"] if f["id"] == "alignment")
    assert f["severity"] == "info" and "챔피언 픽" in f["title"]


def test_champion_picks():
    d = client.get("/api/us").json()["picks"]
    assert d["market_date"] == "2026-12-18"
    assert [(s["ticker"], s["selected"]) for s in d["slots"]] == [("COHR", False), ("UUUU", True)]


def test_today_tracks_positions(monkeypatch):
    _no_units(monkeypatch)
    r = client.get("/api/today")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"us", "kr"}
    assert body["us"]["rule"]["hold_days"] == 7
    assert body["kr"]["etf"]["action"] in {"HOLD", "REBALANCE", "BAND_BREACHED"}


def test_track_rule_matches_scorer():
    from datetime import date

    from app.services.today import nyse_trading_days, track

    bars = [
        {"date": "2026-12-17", "open": 10, "high": 10, "low": 10, "close": 10},
        {"date": "2026-12-18", "open": 10, "high": 10.9, "low": 9.5, "close": 10.5},  # stop touches first
    ]
    assert track(bars, "2026-12-18", 0.08, 0.04, 7)["reason"] == "SL"
    assert track(bars, "2026-12-21", 0.08, 0.04, 7)["state"] == "PENDING_ENTRY"
    assert track(bars[:1] + [{**bars[1], "low": 9.9}], "2026-12-18", 0.08, 0.04, 7)["reason"] == "TP"
    days = nyse_trading_days(date(2026, 12, 21), 7)
    assert date(2026, 12, 25) not in days and days[-1] == date(2026, 12, 30)


def test_public_exposure_hardening():
    assert client.get("/api/docs").status_code == 404
    assert client.get("/api/openapi.json").status_code == 404
    r = client.get("/robots.txt")
    assert r.text.startswith("User-agent: *") and "Disallow: /" in r.text
    assert client.get("/api/health").headers["X-Robots-Tag"] == "noindex, nofollow"
    assert "/home/" not in client.get("/api/kr").text


def test_scrub_home():
    from app.util import scrub_home

    d = {"a": "/h/u/x/y.json", "b": ["/h/u", 3], "c": {"d": "plain"}}
    assert scrub_home(d, "/h/u") == {"a": "x/y.json", "b": ["~", 3], "c": {"d": "plain"}}


def test_screening_hides_dropped_investor():
    from app.sources.kr import latest_only

    rows = [{"investor": "연기금", "date": "2026-12-23"}, {"investor": "외국인", "date": "2026-12-22"}]
    assert [r["investor"] for r in latest_only(rows)] == ["연기금"]
    assert latest_only([]) == []
