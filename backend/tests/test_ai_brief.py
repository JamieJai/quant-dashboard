import pytest

from app.jobs import ai_brief


def test_parse_strips_fences_and_clamps():
    raw = '```json\n{"us": {"headline": "h", "flow": ["a","b","c","d","e","f"], "watch": [{"name":"X","why":"y","caution":"c"},{},{},{}]}, "kr": null}\n```'
    d = ai_brief.parse(raw)
    assert d["us"]["flow"] == ["a", "b", "c", "d", "e"]
    assert len(d["us"]["watch"]) == 3 and d["us"]["watch"][0]["name"] == "X"
    assert d["us"]["risks"] == [] and d["kr"] is None


def test_parse_rejects_bad_block():
    with pytest.raises(ValueError):
        ai_brief.parse('{"us": {"flow": []}}')


def test_compact_handles_missing_market():
    assert ai_brief.compact(None) is None


def test_compact_includes_plan_and_track():
    from app.jobs.ai_brief import compact

    b = {"candidates": [{"ticker": "X", "composite": 70, "model_score": 80.4, "checks": {}, "news": [],
                         "plan": {"kind": "channel", "buy1": 10.123456, "buy2": None, "rr": 0.5}},
                        {"ticker": "Y", "composite": 60, "model_score": 50, "checks": {}, "news": [],
                         "plan": {"kind": "none", "reason": "하락 추세 · 매수 보류", "buy1": 1.0}}],
         "track": {"n": 3}}
    c = compact(b)
    assert c["top_candidates"][0]["plan"] == {"kind": "channel", "buy1": 10.1235, "rr": 0.5}
    assert c["top_candidates"][1]["plan"] == {"kind": "none", "reason": "하락 추세 · 매수 보류"}
    assert c["champion_track"] == {"n": 3}
