# One turn

Files: `core/main.py`, `core/agent.py`, `core/router.py`, `core/registry.py`, `core/pending.py`.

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
3. Next turn: `YES` regex: the reply starts with yes, yeah, yaa, yep, sure, ok, go ahead, do it, send (it), please do, confirm, haan or haa, as Whisper writes them, and has no "but", "don't", "not" or "wait" later ("yes but change day two" is a change, not a yes) runs it with `approved=True`; `NO` regex tells the model it was declined; anything else drops it.
4. If the model's reply does not end in a question while a write waits, Evie adds "That is not done yet: say yes to go ahead." (the model once claimed a message was sent).
5. Leftover requests are cleared at the start of each turn: only the current turn's write can be approved.
