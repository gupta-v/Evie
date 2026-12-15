# One turn

Files: `core/main.py`, `core/agent.py`, `core/router.py`, `src/registry.py`, `core/pending.py`.

**Idea.** Fixed commands ("next", "volume 40") must feel instant and work offline, so a regex router answers them before any model. Everything else goes to the brain, which streams so speech starts early. Anything that writes, sends or deletes waits for a spoken yes, and code (not the model) decides whether it ran.

```
mic -> gate -> STT -> "You: ..."            (voice mode; text mode reads a line)
  -> Agent.stream(text)
       pending write?  yes -> run it approved / no -> tell the model / else -> normal turn
       router.route(text) match -> registry.call(tool) -> reply is the tool result, no LLM
       else provider.stream(text) -> pieces printed and spoken as they arrive
  -> after the reply: a blocked write is kept as Agent.pending
```

## Main loop (`core/main.py`)
- `uv run evie` reads typed lines; `--voice` uses `listen()` (see [voice.md](voice.md)).
- Stage timers print `[speech-to-text]` and `[brain]` times.
- If the first reply text takes over 2.5 s, Evie says "One moment." (`FILLER`).
- **Kill switch** (`core/killswitch.py`): a Windows global hotkey, Ctrl+Alt+Shift+K, registered on its own thread (`RegisterHotKey` + message loop). It calls `os._exit(1)`: speech, the turn and any pending write end with the process. If another app holds the key, Evie says so at start and only Ctrl+C works.
- Voice mode wraps each turn in `Duck` so termusic pauses while the user talks and Evie answers.

## Fast router (`core/router.py`)
- Whole-sentence regexes, optional "please / hey evie" prefix and "please / now" suffix.
- Commands: pause, play/resume, next/skip, previous/back, volume N, set volume to N, louder/quieter, shuffle, what time is it.
- "play hola amigo" does not match (not whole sentence) and goes to the brain.
- Routed commands and their results (last 5) are kept in `Agent.routed` and put in front of the next message the brain gets, as "(Done without you since your last reply: ...)", so "what was that song" after "next" has context.
- Limit: English phrases only.

## Agent (`core/agent.py`)
- Picks the provider from `EVIE_PROVIDER`: `hermes`, `gemini` or `anthropic`.
- `stream()` yields reply pieces. A provider without `stream` (Anthropic) gives one piece.
- Brain errors (rate limit, network) yield "My brain is busy right now..." instead of crashing; an empty reply yields "I got stuck on that one."

## Approval (writes)
1. A `risk="write"` tool called without approval does not run. `registry` remembers it and returns `NEEDS_APPROVAL` to the model, which asks the user.
2. When Hermes is the brain the call happens in the MCP server process, so it is filed in `%TEMP%\evie-pending.json` (`core/pending.py`) and Evie's process picks it up.
3. Next turn: a plain yes runs it with `approved=True`. Plain means: no "no" word at all (no, not, don't, cancel, stop, wait, but, nahi, mat, ruko, band, ... checked exactly, first), **every word** is a yes word or a word that may sit around one ("Evie", "the reminder", "that one", "hai", "do"), close spellings allowed (`difflib` 0.75: Whisper wrote "set it" as "Seteh it"), and at least one real yes word. Yes words include English (yes, sure, ok, alright, go ahead, do it, send it, set it, absolutely, correct, ...) and Hindi (haan, ji, theek hai, bilkul, kar do, bhej do, chalo) (yes, yeah, yaa, yep, sure, ok, go ahead, do it, send it, set it, please, confirm, haan, now, thanks, as Whisper writes them): "Yeah, sure." runs it; "Yeah, set it to serve Amazon" does not, because it changes the request (2026-12-15). `NO` (no, nope, cancel, don't) tells the model it was declined. Anything else reaches the model as "Not approved, so nothing was done and nothing is waiting. If they still want it, call the tool again", so it redoes the call (with any change) and asks again.
4. If the model's reply does not end in a question while a write waits, Evie adds "That is not done yet: say yes to go ahead." (the model once claimed a message was sent).
5. Leftover requests are cleared at the start of each turn: only the current turn's write can be approved.
