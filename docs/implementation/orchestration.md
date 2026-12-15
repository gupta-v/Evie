# Orchestration

Which processes run, who starts whom, and how they talk. For one turn's logic see [turn.md](turn.md).

## Processes
```
evie (uv run evie --voice)                          one Python process, one thread for the loop
 |- mic stream, STT (Groq HTTP or local faster-whisper), TTS (Kokoro in-process or Edge HTTP)
 |- router -> registry -> tool calls in-process
 |- HTTP -> hermes gateway (127.0.0.1:8642)          started by `hermes gateway ensure` if down
 |            |- model (Claude, Anthropic API)
 |            |- evie MCP server (stdio child)  ---- %TEMP%\evie-pending.json ----> back to evie
 |            |- playwright MCP (npx child) -> Brave, separate profile
 |            |- Telegram bot, cron
 |- gRPC -> termusic-server ([::1]:5101)             started by the termusic TUI, opened in Windows Terminal
 |- child: python -m evie.services.music.console_input PID   (keys into termusic's console, then exits)
 |- wt -> claude (Claude Code)                        detached; its hooks run python -m evie.claude_hook
                                                      which texts the phone via Telegram
```

## Links between them
| From | To | How | Notes |
|---|---|---|---|
| Evie | Hermes | HTTP SSE, `/v1/chat/completions`, session id header | one session per Evie run |
| Hermes | Evie tools | MCP over stdio (`evie.mcp_server`) | separate process: no shared memory with Evie |
| MCP server | Evie | JSON file `%TEMP%\evie-pending.json` | write requests only; Evie reads it after each reply |
| Evie | termusic | gRPC (`proto/player.proto`) | play state read before toggling |
| Evie | termusic TUI | console input buffer via a child process | never the foreground window |
| Evie | Claude Code | `wt` argv + per-session `--settings` hooks file | Evie reads the session log for status |
| Claude Code hooks | phone | Telegram Bot API | owner's chat only |
| Hermes cron/Telegram | phone | Telegram | no Evie tools there |
| Evie | phone | ntfy (HTTP POST with `At`) | reminders; ntfy delivers later, PC may be off |

## Environment
- Evie loads its `.env` into its own environment. Programs it starts (Hermes gateway via `hermes gateway ensure`, Claude Code via `wt`) get `config.child_env()`: the environment without any key from Evie's `.env`. Before this, the gateway inherited `NTFY_TOPIC`, switched on Hermes' own ntfy platform, read Evie's reminders as messages from a stranger and answered with a pairing code (2026-12-15).

## Concurrency
- The voice loop is sequential: listen, think, speak, then listen again. No barge-in.
- While a reply streams, TTS makes sentences in parallel and plays them in order.
- MCP tool calls run in a worker thread inside the MCP server process.
- Music is paused for the turn (`Duck`) and resumed after.

## Failure handling
- Hermes down: started once; if that fails, Evie says why (or use `EVIE_PROVIDER=gemini`).
- Brain error mid-turn: "My brain is busy..." and the loop continues.
- Groq fails or is rate limited: next key, then local Whisper. Kokoro fails: Edge.
- Mic silent or stalled: reopened.
- termusic server down: the music command opens the TUI, which starts it.

## Known gaps
- Two copies of the tool registry (Evie and the MCP server process): tool state such as the online search results is not shared, which is why online song search is not exposed to Hermes.
- No supervisor: if Evie crashes, nothing restarts it (todo: background service).
