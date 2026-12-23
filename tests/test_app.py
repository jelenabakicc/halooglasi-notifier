import pytest

from halooglasi_notifier import app


class FakeMonitor:
    def __init__(self, ok):
        self.check = lambda: ok


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "DATABASE_URL"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("RUN_ONCE", "1")


def test_exit_code_shows_failed_check(monkeypatch):
    monkeypatch.setattr(app, "build_monitor", lambda settings: FakeMonitor(ok=False))
    with pytest.raises(SystemExit) as error:
        app.main()
    assert error.value.code == 1

    monkeypatch.setattr(app, "build_monitor", lambda settings: FakeMonitor(ok=True))
    app.main()
