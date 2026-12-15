"""Reminders on the user's phone (ntfy), delivered even when this PC is off."""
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
        reminders.schedule(text, when)
    except reminders.ReminderError as e:
        return str(e)
    return f"reminder set for {when}"


@tool
def list_reminders() -> str:
    """List the reminders set in the last 3 days, numbered, so one can be cancelled."""
    items = reminders.pending()
    if not items:
        return "no reminders set"
    return "; ".join(f"{i}. {r['text']} ({r['when']})" for i, r in enumerate(items, 1))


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
