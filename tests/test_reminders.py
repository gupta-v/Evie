import httpx

from evie.core import registry
from evie.services.system import reminders
from evie.utils import config


def test_reminder_is_scheduled_on_ntfy_after_approval_and_can_be_cancelled(monkeypatch, tmp_path):
    calls = []

    def request(method, url, headers, timeout, **kw):
        calls.append((method, url, headers, kw.get("content")))
        return httpx.Response(200, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "request", request)
    monkeypatch.setattr(reminders, "FILE", tmp_path / "reminders.json")
    monkeypatch.setattr(config, "NTFY_TOPIC", "secret-topic")

    args = {"text": "call mom", "when": "6pm"}
    assert registry.call("remind_me", args) == registry.NEEDS_APPROVAL and not calls
    registry.take_blocked()
    assert registry.call("remind_me", args, approved=True) == "reminder set for 6pm"
    method, url, headers, body = calls[0]
    assert (method, url, body) == ("POST", "https://ntfy.sh/secret-topic", b"call mom")
    assert headers["At"] == "6pm" and headers["Timezone"] == "Asia/Kolkata"

    assert registry.call("list_reminders", {}) == "1. call mom (6pm)"
    assert registry.call("cancel_reminder", {"number": 1}, approved=True) == "cancelled the reminder: call mom"
    assert calls[1][:2] == ("DELETE", f"https://ntfy.sh/secret-topic/{headers['X-Sequence-ID']}")
    assert registry.call("list_reminders", {}) == "no reminders set"


def test_without_a_topic_evie_says_what_is_missing(monkeypatch):
    monkeypatch.setattr(config, "NTFY_TOPIC", None)
    assert "NTFY_TOPIC" in registry.call("remind_me", {"text": "x", "when": "6pm"}, approved=True)
