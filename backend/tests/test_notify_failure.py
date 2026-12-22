from app.jobs import notify_failure as nf


def test_pick_profile_only_named_recipient():
    bots = "AAA|111:tok-a, BBB|222:tok:b;CCC|333:tok-c"
    assert nf.pick_profile(bots, "BBB") == ("222", "tok:b")
    assert nf.pick_profile(bots, "ZZZ") is None
    assert nf.pick_profile("", "AAA") is None


def test_cooldown():
    state = {"x.service": 1000.0}
    assert not nf.should_send("x.service", 1000.0 + 60, state)
    assert nf.should_send("x.service", 1000.0 + nf.COOLDOWN_S, state)
    assert nf.should_send("y.service", 1_800_000_000.0, state)


def test_text_is_tail_and_bounded():
    logs = "\n".join(f"line {i}" for i in range(100)) + "\n" + "x" * 10000
    t = nf.build_text("a.service", logs)
    assert "작업 실패: a.service" in t and "line 0" not in t and len(t) <= nf.MAX_CHARS


def test_no_recipient_sends_nothing(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('TELEGRAM_BOTS="AAA|1:t"\n')
    monkeypatch.setenv("QD_ALERT_ENV", str(env))
    monkeypatch.delenv("QD_ALERT_PROFILE", raising=False)
    monkeypatch.setattr(nf, "send", lambda *a: (_ for _ in ()).throw(AssertionError("sent")))
    assert nf.main(["x", "a.service"]) == 0
    assert nf.read_env(env)["TELEGRAM_BOTS"] == "AAA|1:t"
