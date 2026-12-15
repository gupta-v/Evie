"""Keep a provider's conversation history bounded (Gemini, Anthropic; Hermes compresses its own)."""


def trim(history: list, starts_turn, keep: int) -> None:
    """Drop the oldest whole turns so at most `keep` remain. A turn starts at a message the user typed or
    said (`starts_turn`), so a tool result is never left without the call that asked for it."""
    starts = [i for i, m in enumerate(history) if starts_turn(m)]
    if keep > 0 and len(starts) > keep:
        del history[:starts[-keep]]
