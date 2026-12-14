"""Text the user's own phone."""
from typing import Annotated

from pydantic import Field

from evie.core.registry import tool
from evie.services.system import phone


@tool(risk="write")
def send_to_my_phone(text: Annotated[str, Field(min_length=1, max_length=4000)]) -> str:
    """Send a message to the user's own phone on Telegram now, for example an itinerary, a list or a note.
    For anything at a later time use remind_me instead. It can reach only the user. Call it with the full message; it will wait for their yes, so then ask
    "Should I text it to you now?".

    Args:
        text: The complete message, plain text, as it should appear on the phone.
    """
    try:
        phone.send(text)
    except phone.PhoneError as e:
        return str(e)
    return "sent to your phone"
