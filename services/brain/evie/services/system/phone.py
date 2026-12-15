"""Send a Telegram message to the owner, and to nobody else."""
from evie.utils import config


class PhoneError(Exception):
    """Message is safe to read aloud."""


def send(text: str) -> None:
    import httpx

    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        raise PhoneError("Telegram is not set up: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are needed.")
    try:
        r = httpx.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
                       json={"chat_id": config.TELEGRAM_CHAT_ID, "text": text}, timeout=10)
        r.raise_for_status()
    except Exception:  # `from None`: the error text holds the URL, and the URL holds the token
        raise PhoneError("I couldn't send it to your phone.") from None


def send_file(path) -> None:
    import httpx

    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        raise PhoneError("Telegram is not set up: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are needed.")
    if path.stat().st_size > 50_000_000:  # Telegram's limit for bots
        raise PhoneError("That file is too big to send on Telegram.")
    try:
        with open(path, "rb") as f:
            r = httpx.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendDocument",
                           data={"chat_id": config.TELEGRAM_CHAT_ID}, files={"document": (path.name, f)}, timeout=60)
        r.raise_for_status()
    except Exception:  # `from None`: the URL in the error holds the token
        raise PhoneError("I couldn't send it to your phone.") from None
