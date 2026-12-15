import time

import httpx

from evie.core import registry
from evie.services.system import reminders
from evie.utils import config


def fake_ntfy(monkeypatch, tmp_path, lead):
    """ntfy that schedules every message `lead` seconds from now and records the calls."""
    calls = []

    def request(method, url, headers, timeout, **kw):
        calls.append((method, url, headers, kw.get("content")))
        body = {"time": time.time() + lead} if method == "POST" else {}
        return httpx.Response(200, json=body, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "request", request)
    monkeypatch.setattr(reminders, "FILE", tmp_path / "reminders.json")
    monkeypatch.setattr(config, "NTFY_TOPIC", "secret-topic")
    return calls


def test_schedule_list_cancel(monkeypatch, tmp_path):
    """A reminder waits for approval, goes to ntfy with the time, is listed, and is cancelled on ntfy."""
    calls = fake_ntfy(monkeypatch, tmp_path, lead=600)

    args = {"text": "call mom", "when": "10m"}
    assert registry.call("remind_me", args) == registry.NEEDS_APPROVAL and not calls
    registry.take_blocked()
    assert registry.call("remind_me", args, approved=True).startswith("reminder set for ")
    method, url, headers, body = calls[0]
    assert (method, url, body) == ("POST", "https://ntfy.sh/secret-topic", b"call mom")
    assert headers["At"] == "10m" and headers["Timezone"] == "Asia/Kolkata"

    assert registry.call("list_reminders", {}).startswith("1. call mom (")
    assert registry.call("cancel_reminder", {"number": 1}, approved=True) == "cancelled the reminder: call mom"
    assert calls[1][:2] == ("DELETE", f"https://ntfy.sh/secret-topic/{headers['X-Sequence-ID']}")
    assert registry.call("list_reminders", {}) == "no reminders set"


def test_too_soon_is_cancelled(monkeypatch, tmp_path):
    """Under 20 s away per ntfy's reply: code deletes it from ntfy again (not left to the model)."""
    calls = fake_ntfy(monkeypatch, tmp_path, lead=reminders.MIN_LEAD - 5)
    out = registry.call("remind_me", {"text": "x", "when": "15s"}, approved=True)
    assert "less than 20 seconds" in out
    sid = calls[0][2]["X-Sequence-ID"]
    assert calls[1][:2] == ("DELETE", f"https://ntfy.sh/secret-topic/{sid}")  # removed from ntfy again
    assert registry.call("list_reminders", {}) == "no reminders set"


def test_no_topic(monkeypatch):
    """Without NTFY_TOPIC Evie says what is missing."""
    monkeypatch.setattr(config, "NTFY_TOPIC", None)
    assert "NTFY_TOPIC" in registry.call("remind_me", {"text": "x", "when": "6pm"}, approved=True)


def test_min_lead_counts_from_send(monkeypatch, tmp_path):
    """"20s" is allowed: the lead counts from sending, though the reply comes 0.8 s later and ntfy rounds down."""
    clock = [1_000_000.6]
    monkeypatch.setattr(time, "time", lambda: clock[0])

    def request(method, url, headers, timeout, **kw):
        at = int(clock[0]) + reminders.MIN_LEAD  # ntfy: whole seconds from when it got the message
        clock[0] += 0.8  # the reply arrives 0.8 s later
        return httpx.Response(200, json={"time": at}, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "request", request)
    monkeypatch.setattr(reminders, "FILE", tmp_path / "reminders.json")
    monkeypatch.setattr(config, "NTFY_TOPIC", "secret-topic")
    assert reminders.schedule("x", "20s") == 1_000_000 + reminders.MIN_LEAD
