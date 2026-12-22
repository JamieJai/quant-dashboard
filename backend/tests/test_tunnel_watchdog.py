from app.jobs.tunnel_watchdog import FAILS_BEFORE_RESTART, decide


def test_restart_only_after_consecutive_failures():
    fails = 0
    for _ in range(FAILS_BEFORE_RESTART - 1):
        fails, restart = decide(False, fails)
        assert not restart
    fails, restart = decide(False, fails)
    assert restart and fails == 0
    assert decide(True, 2) == (0, False)
