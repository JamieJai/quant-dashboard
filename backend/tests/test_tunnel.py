from app.jobs import tunnel

BOTS = "AAA|1:ta,BBB|2:tb;CCC|3:tc"


def test_recipients_named_and_all():
    assert [p[0] for p in tunnel.recipients(BOTS, "BBB")] == ["BBB"]
    assert [p[0] for p in tunnel.recipients(BOTS, "all")] == ["AAA", "BBB", "CCC"]
    assert tunnel.recipients(BOTS, "") == []


def test_url_regex_and_message():
    line = "2026-12-22T11:00:00Z INF |  https://quiet-river-abc-12.trycloudflare.com  |"
    url = tunnel.URL_RE.search(line).group(0)
    assert url == "https://quiet-river-abc-12.trycloudflare.com"
    assert url in tunnel.message(url) and "매수·매도 추천이 아닙니다" in tunnel.message(url)
