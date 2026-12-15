"""Talker: picks a provider from config, owns the 'stuck' fallback. Heavy work goes to tasks later."""
import difflib
import re

import evie.src.tools  # noqa: F401  (registers tools)
from evie.utils import config
from evie.core import pending, router
from evie.src import registry

STUCK = "I got stuck on that one."
BUSY = "My brain is busy right now, try again in a moment."
NOT_YET = " That is not done yet: say yes to go ahead."
# A spoken yes, and nothing else: "yeah, set it to serve Amazon" changes the request, so it must not run
# the old one. Whisper misspells short words ("set it" came out "Seteh it"), so each word may be a close
# spelling (0.75: "seteh"~"set" passes, "not"~"now", "wait"~"it" and "seven"~"send" do not).
_YES_CORE = {"yes", "yeah", "yea", "ya", "yaa", "yaaa", "yah", "yep", "yup", "yus", "sure", "ok", "okay", "alright",
             "go", "do", "send", "set", "confirm", "proceed", "please", "absolutely", "definitely", "correct", "right",
             "fine", "perfect", "great", "cool", "done", "haan", "haa", "haanji", "ji", "theek", "thik", "bilkul",
             "kar", "karo", "bhej", "bhejo", "chalo"}
# fine around a yes, never a yes alone: "hey Evie, yes, send the message", "haan bhej do"
_YES_EXTRA = {"ahead", "it", "that", "this", "one", "the", "now", "thanks", "thank", "you", "hey", "evie", "for", "me",
              "and", "just", "go", "reminder", "message", "text", "hai", "de", "dena", "do", "ho"}

# any of these, as heard, means not a yes, before any close-spelling match ("band karo"~"and", "dont"~"done")
_NEVER = {"no", "nope", "nah", "not", "dont", "don", "never", "cancel", "stop", "wait", "hold", "later", "but",
          "nahi", "nahin", "na", "mat", "ruko", "band", "mana"}


def _yes_word(w: str, words: set) -> bool:
    return w in words or bool(difflib.get_close_matches(w, words, 1, 0.75))


def is_yes(text: str) -> bool:
    """True if every word of `text` is a yes word (or a close spelling of one) and at least one is a real yes."""
    words = re.findall(r"[a-z]+", text.lower().replace("'", ""))
    return (bool(words) and not _NEVER & set(words) and all(_yes_word(w, _YES_CORE | _YES_EXTRA) for w in words)
            and any(_yes_word(w, _YES_CORE) for w in words))
NO = re.compile(r"^\W*(no|nope|nah|cancel|don't|do not)\b", re.I)


class Agent:
    def __init__(self):
        if config.PROVIDER == "gemini":
            from evie.src.providers.gemini import GeminiProvider as P
        elif config.PROVIDER == "anthropic":
            from evie.src.providers.anthropic import AnthropicProvider as P
        elif config.PROVIDER == "hermes":
            from evie.src.providers.hermes import HermesProvider as P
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
            if is_yes(text):
                out = registry.call(name, args, approved=True)
                text = f"The user approved. Result of {name}: {out}. Tell them briefly."
            elif NO.match(text):
                text = "The user declined. Acknowledge briefly."
            else:  # not a plain yes: nothing runs; the model redoes the call with the change and asks again
                text = ("Not approved, so nothing was done and nothing is waiting. If they still want it, with any change "
                        f"they gave, call the tool again; it will ask them. The user replied: {text}")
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
