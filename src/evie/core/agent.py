"""Talker: picks a provider from config, owns the 'stuck' fallback. Heavy work goes to tasks later."""
import re

import evie.tools  # noqa: F401  (registers tools)
from evie.utils import config
from evie.core import pending, registry, router

STUCK = "I got stuck on that one."
BUSY = "My brain is busy right now, try again in a moment."
NOT_YET = " That is not done yet: say yes to go ahead."
# a spoken yes as Whisper writes it, and nothing else: "yeah, set it to serve Amazon" changes the request,
# so it must not run the old one (2026-12-15). Every word of the reply has to be one of these.
_OK = (r"(?:yes|yeah|yea|yaa+|ya|yah|yep|yup|sure|ok|okay|go ahead|do it|send it|send|set it|please do|please"
       r"|confirm|haan|haa|now|thanks|thank you)")
YES = re.compile(rf"^\W*{_OK}(?:\W+{_OK})*\W*$", re.I)
NO = re.compile(r"^\W*(no|nope|nah|cancel|don't|do not)\b", re.I)


class Agent:
    def __init__(self):
        if config.PROVIDER == "gemini":
            from evie.providers.gemini import GeminiProvider as P
        elif config.PROVIDER == "anthropic":
            from evie.providers.anthropic import AnthropicProvider as P
        elif config.PROVIDER == "hermes":
            from evie.providers.hermes import HermesProvider as P
        else:
            raise ValueError(f"unknown EVIE_PROVIDER: {config.PROVIDER}")
        self.provider = P(config.MODEL)
        self.pending: tuple[str, dict] | None = None  # a write call waiting for the user's yes
        self.routed: list[str] = []  # fixed commands since the last brain turn, so the brain knows about them

    def stream(self, text: str):
        """Yields the reply in pieces as the model produces them. A blocked write tool is remembered;
        the user's next 'yes' runs it with approval."""
        if self.pending:
            name, args = self.pending
            self.pending = None
            if YES.match(text):
                out = registry.call(name, args, approved=True)
                text = f"The user approved. Result of {name}: {out}. Tell them briefly."
            elif NO.match(text):
                text = "The user declined. Acknowledge briefly."
            else:  # not a plain yes: nothing runs; the model redoes the call with the change and asks again
                text = f"Not approved, nothing was done. The user replied: {text}"
        else:
            fast = router.route(text)
            if fast:  # fixed command: run the tool, speak its result, skip the LLM
                out = registry.call(*fast)
                self.routed = (self.routed + [f'"{text}" -> {out}'])[-5:]
                yield out
                return
        if self.routed:
            text = f"(Done without you since your last reply: {'; '.join(self.routed)})\n{text}"
            self.routed = []
        registry.take_blocked()
        pending.take()  # drop anything left over: only this turn's request may be asked about
        # providers without streaming (Claude, for now) give the whole reply as one piece
        pieces = self.provider.stream(text) if hasattr(self.provider, "stream") else [self.provider.respond(text) or ""]
        said, reply = False, ""
        try:
            for piece in pieces:
                if piece:
                    said = True
                    reply += piece
                    yield piece
        except Exception as e:  # a rate limit or network failure must not end the conversation
            if config.DEBUG:
                print(f"[brain error] {type(e).__name__}: {str(e)[:160]}")
            yield BUSY if not said else " ..."
            said = True
        if not said:
            yield STUCK
        self.pending = registry.take_blocked() or pending.take()
        # the model has claimed "done" while the write was still waiting, so code says so unless it asked
        if self.pending and "?" not in reply[-40:]:
            yield NOT_YET

    def respond(self, text: str) -> str:
        return "".join(self.stream(text))
