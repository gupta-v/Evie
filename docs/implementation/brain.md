# Brain (providers)

Files: `src/providers/hermes.py`, `src/providers/gemini.py`, `src/providers/anthropic.py`, `src/prompts.py`. Chosen by `EVIE_PROVIDER`.

**Idea.** Evie owns voice, the fast router and its tools; the brain is swappable behind one `stream(text)` interface. Hermes is the default because it brings sessions, memory, the phone bot and cron for free (decision 25); Gemini stays as a free fallback.

## Hermes (default, `EVIE_PROVIDER=hermes`)
- Talks to Hermes Agent's local API server (`HERMES_URL`, default `http://127.0.0.1:8642`) with `HERMES_API_KEY`.
- Model is set in Hermes (`hermes model`): Claude Sonnet 5.5 on the user's Claude Pro login.
- One session id per Evie run (`X-Hermes-Session-Id`); Hermes keeps the history, Evie sends only the new message.
- Each turn's system prompt: `prompts.HERMES_PROMPT` + today's date + home city (`EVIE_LOCATION`, India, IST). Date only, not time, so the prompt stays cached.
- Streams `/v1/chat/completions`; leading blank lines after a tool call are stripped; `finish_reason: error` raises (spoken as "brain is busy").
- Gateway down: runs `hermes gateway ensure --timeout 90` (argv list), then retries. No login item.
- Startup safety check: reads `/v1/toolsets` and refuses to run if any toolset outside `web`, `memory`, `todo`, `session_search` is on (terminal, file, browser would let a misheard sentence control the PC). Limit: MCP servers are not listed there.
- Evie's tools reach Hermes through `mcp_server.py` (see [tools.md](tools.md)); Playwright MCP for a separate Brave window is configured in Hermes, not in Evie.

## Gemini (`EVIE_PROVIDER=gemini`, fallback)
- Own tool loop over the registry specs, streaming.
- `EVIE_MODEL` is a comma list = fallback chain. `attempts=1`: a 429 sidelines that model for the time Google gives and moves to the next (free tier is ~5 requests/min per model).

## Anthropic (`EVIE_PROVIDER=anthropic`)
- Direct Claude API with the registry tools. No streaming: the reply comes as one piece.

## History length
- Gemini and Anthropic keep their history in Evie and keep the last `EVIE_HISTORY_TURNS` exchanges (default 20). Whole exchanges are dropped, so a tool result never loses its call (`utils/history.py`).
- Hermes keeps history on its side and compresses it itself (on at 50% of the context window, last 20 messages kept; `hermes config show`).
