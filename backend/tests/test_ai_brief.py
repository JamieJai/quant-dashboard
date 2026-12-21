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
