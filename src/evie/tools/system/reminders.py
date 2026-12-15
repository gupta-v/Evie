"""Reminders on the user's phone (ntfy), delivered even when this PC is off."""
from datetime import datetime
from typing import Annotated

from pydantic import Field

from evie.core.registry import tool
from evie.services.system import reminders


@tool(risk="write")
def remind_me(text: Annotated[str, Field(min_length=1, max_length=1000)],
              when: Annotated[str, Field(min_length=2, max_length=60)]) -> str:
    """Set a reminder that pops up on the user's phone at a later time, even if this PC is off then.
    Only for later: to send something now use send_to_my_phone. Works from 20 seconds to 3 days ahead. It waits for the user's yes, so then ask "Set it?".

    Args:
        text: What to remind them of, as it should appear on the phone.
        when: In English: a duration like "30s", "20m" or "2h", a time like "6pm", or a day and time like "tomorrow, 9am" or "Friday, 7:30am".
    """
    try:
        at = reminders.schedule(text, when)
    except reminders.ReminderError as e:
        return str(e)
    return f"reminder set for {_spoken(at)}"


def _spoken(at: float) -> str:
    """"6:00 PM today", "9:00 AM tomorrow", "7:30 AM Fri 19 Dec": the time ntfy will deliver, not the words the model sent."""
    t, today = datetime.fromtimestamp(at), datetime.now().date()
    day = {0: "today", 1: "tomorrow"}.get((t.date() - today).days, t.strftime("%a %d %b"))
    return f"{t.strftime('%I:%M %p').lstrip('0')} {day}"


@tool
def list_reminders() -> str:
    """List the reminders that have not gone off yet, numbered, so one can be cancelled."""
    items = reminders.pending()
    if not items:
        return "no reminders set"
    return "; ".join(f"{i}. {r['text']} ({_spoken(r['at'])})" for i, r in enumerate(items, 1))


@tool(risk="write")
def cancel_reminder(number: Annotated[int, Field(ge=1)]) -> str:
    """Cancel a reminder before it goes off. Call list_reminders first to get its number.

    Args:
        number: The reminder's number from list_reminders.
    """
    try:
        item = reminders.cancel(number)
    except reminders.ReminderError as e:
        return str(e)
    return f"cancelled the reminder: {item['text']}"
