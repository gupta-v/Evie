"""Reminders delivered by ntfy: the message is sent now with a delivery time, ntfy's server holds it and
pushes it to the phone app then. Neither Evie, Hermes nor the PC has to be running at that time.

ntfy facts (docs.ntfy.sh/publish, checked 2026-12-14): the `At` header takes "6pm", "tomorrow, 10am",
"30m" or a timestamp, read in the `Timezone` header's zone; 10 seconds to 3 days ahead on ntfy.sh; a
scheduled message is cancelled with DELETE /<topic>/<sequence id>, and Evie picks that id itself.

Send only: Evie never reads or subscribes to the topic, so nothing posted there can command Evie.
Messages for now go by Telegram (`phone.py`); ntfy is only for later.

Limits are checked in code, not left to the model: ntfy's reply gives the delivery time it parsed, and
a reminder under MIN_LEAD seconds away is cancelled at once. The spoken confirmation comes from that time,
so a misread "6pm" shows up as the wrong time instead of a silent mistake.
"""
import json
import secrets
import time
from pathlib import Path

from evie.utils import config

FILE = Path.home() / ".evie" / "reminders.json"
HOLD = 3 * 24 * 3600  # ntfy.sh keeps a message at most 3 days ahead
MIN_LEAD = 20  # seconds; ntfy itself allows 10 (user's choice, 2026-12-15)


TOO_FAR = "I can't set that time. Reminders work from 20 seconds to 3 days ahead, like 6pm or tomorrow 9am."


class ReminderError(Exception):
    """Message is safe to read aloud."""


def _request(method: str, path: str, **kw):
    import httpx

    if not config.NTFY_TOPIC:
        raise ReminderError("Reminders are not set up: NTFY_TOPIC is needed in Evie's .env.")
    headers = kw.pop("headers", {})
    if config.NTFY_TOKEN:
        headers["Authorization"] = f"Bearer {config.NTFY_TOKEN}"
    try:
        return httpx.request(method, f"{config.NTFY_URL}/{config.NTFY_TOPIC}{path}", headers=headers, timeout=10, **kw)
    except httpx.HTTPError:  # `from None`: the URL holds the topic, which works like a password
        raise ReminderError("I couldn't reach the reminder service.") from None


def _load() -> list[dict]:
    try:
        items = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [r for r in items if r.get("at", 0) > time.time()]  # delivered ones drop out


def _save(items: list[dict]) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(items), encoding="utf-8")


def schedule(text: str, when: str) -> float:
    """Schedule `text` on ntfy at `when`; returns the delivery time (Unix seconds) ntfy reports."""
    if not when.isascii():  # HTTP headers are ASCII only
        raise ReminderError("Say the time in English, like 6pm or tomorrow 9am.")
    sid = "evie-" + secrets.token_hex(6)
    sent = time.time()  # "20s" counts from here; ntfy's time is whole seconds, rounded down
    r = _request("POST", "", content=text.encode("utf-8"), headers={
        "Title": "Reminder", "Tags": "alarm_clock", "Priority": "high",
        "At": when, "Timezone": config.TIMEZONE, "X-Sequence-ID": sid})
    if r.status_code == 400:
        raise ReminderError(TOO_FAR)
    if r.status_code != 200:
        raise ReminderError(f"The reminder service failed ({r.status_code}).")
    try:
        at = float(r.json()["time"])
    except (ValueError, KeyError, TypeError):
        _request("DELETE", f"/{sid}")
        raise ReminderError("The reminder service gave no time back, so I cancelled it.") from None
    if at - int(sent) < MIN_LEAD:
        _request("DELETE", f"/{sid}")
        raise ReminderError(f"That is less than {MIN_LEAD} seconds away, so I didn't set it.")
    _save(_load() + [{"id": sid, "text": text, "at": at}])
    return at


def pending() -> list[dict]:
    return _load()


def cancel(number: int) -> dict:
    """Cancel the `number`-th reminder (1-based, in the order `pending()` gives)."""
    items = _load()
    if not 1 <= number <= len(items):
        raise ReminderError("There is no such reminder.")
    item = items.pop(number - 1)
    r = _request("DELETE", f"/{item['id']}")
    if r.status_code not in (200, 404):  # 404: already delivered or gone
        raise ReminderError(f"The reminder service failed ({r.status_code}).")
    _save(items)
    return item
