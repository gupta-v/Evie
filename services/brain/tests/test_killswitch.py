from evie.core import killswitch


def test_kill_exits_at_once(monkeypatch):
    """The kill switch ends the process with os._exit, not an exception a loop could catch."""
    codes = []
    monkeypatch.setattr(killswitch.os, "_exit", codes.append)
    killswitch.kill()
    assert codes == [1]
