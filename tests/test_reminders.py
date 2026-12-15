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


def test_reminder_is_scheduled_on_ntfy_after_approval_and_can_be_cancelled(monkeypatch, tmp_path):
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


def test_a_reminder_under_the_minimum_is_cancelled_by_code_not_left_to_the_model(monkeypatch, tmp_path):
    calls = fake_ntfy(monkeypatch, tmp_path, lead=reminders.MIN_LEAD - 5)
    out = registry.call("remind_me", {"text": "x", "when": "15s"}, approved=True)
    assert "less than 20 seconds" in out
    sid = calls[0][2]["X-Sequence-ID"]
    assert calls[1][:2] == ("DELETE", f"https://ntfy.sh/secret-topic/{sid}")  # removed from ntfy again
    assert registry.call("list_reminders", {}) == "no reminders set"


def test_without_a_topic_evie_says_what_is_missing(monkeypatch):
    monkeypatch.setattr(config, "NTFY_TOPIC", None)
    assert "NTFY_TOPIC" in registry.call("remind_me", {"text": "x", "when": "6pm"}, approved=True)
