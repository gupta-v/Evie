# Evie

Windows voice assistant (Evie / Ev, name from Spider-Man: Brand New Day). Voice first. Windows only for v1. One user, one PC.

## The idea
You talk, it acts: controls music (termusic), answers questions (weather, Wikipedia, web), opens apps and sites, drafts messages to the clipboard. Planned: mail and calendar, background tasks, phone alerts. Think JARVIS / EDITH, built to be used daily.

Why it exists: the user's earlier attempts (Eva, EDITH, Senku) are hardcoded command chains or text-only. Evie combines a real voice pipeline, an instant path for fixed commands, an LLM brain for the rest, and a safety gate on anything that writes, sends or deletes.

## Status (2026-12-03): Hermes is the brain, voice loop and tools working
Repo: github.com/gupta-v/Evie. Work happens on **`dev`** (PR #1 `dev` -> `main` is open; `main` holds only an empty README until it is merged). Local `master` is stale, ignore it. 227 tests pass.

Built and verified live:
- **Text and voice REPL** (`uv run evie`, `uv run evie --voice`). Voice is hands-free: the mic stays open, no key press, no wake word yet.
- **Voice turn:** mic -> loudness gate -> speech-to-text -> print "You:" -> router or brain -> reply streams out printed **and spoken at the same time**. Timers are printed per stage.
- **STT:** Groq cloud Whisper (`large-v3-turbo`, ~0.4 s, keys rotate on rate limit) first, on-device `faster-whisper` `base` as backup (decision 20: chosen from `services/brain/scripts/stt_compare.py` on the user's voice; local base was clearly worse). A prompt of example commands plus library names biases Whisper, and `library.correct()` snaps near-miss names ("Anubjain") to the library's spelling. Hinglish works (language auto).
- **TTS:** local Kokoro (`af_sarah`, int8 ONNX) first, Edge neural voices as fallback. Reply is spoken sentence by sentence (long sentences from the first comma) while still being written.
- **Brain:** `EVIE_PROVIDER=hermes` (set in `.env`): Hermes Agent's local API server (`127.0.0.1:8642`), running Claude Sonnet 5.5 on the user's own Claude Pro login (their choice, personal use; billing unchecked). Evie starts the gateway itself (`hermes gateway ensure` in `src/providers/hermes.py`) when it is down; no login item (user's choice). `hermes gateway restart` after changing Evie's tools. Gemini (`EVIE_PROVIDER=gemini`) stays as fallback. See decisions 25-30 and `docs/handbook/setup.md`.
- **Hermes:** gets Evie's tools from `services/brain/evie/mcp_server.py` (stdio, explicit `EXPOSED` list) and Playwright MCP for a separate Brave window (13 allowed tools). Hermes' own terminal/file/code/browser toolsets are off for `api_server`, `telegram`, `cron`; MCP servers are off for `telegram` and `cron` (`no_mcp`). The phone bot (Telegram) and cron have web, memory, todo, session_search, clarify. Write tools never run in Hermes' process: `core/pending.py` hands them to Evie, which asks and runs them after a spoken yes.
- **Tools:** music (termusic over gRPC: playback, volume, songs by name, online search/download through termusic's own `s` UI), weather, web search, Wikipedia, open app, open website (browser choice), search in browser, time, clipboard, `send_to_my_phone` (owner's Telegram only, asks first), `remind_me`/`list_reminders`/`cancel_reminder` (ntfy scheduled delivery, works with the PC off, asks first), `run_claude_code` (asks first; per-session hooks text the phone), `claude_code_status`. Music pauses while the user talks (`services/music/duck.py`).
- **Fast router** (`core/router.py`): exact short commands ("next", "pause", "volume 40", "louder") run the tool with no LLM.
- **Safety:** read-only by default; write tools return NEEDS_APPROVAL and the next "yes" runs them.

Not built: wake word, gaming mode, Gmail/Calendar MCP (step 6), Pipecat loop (decision 26), song download through Hermes, Rust "ear", Piper fallback. See Next steps.

## Read first
- `docs/handbook/`: setup, usage, settings (every env var), troubleshooting. Written for a new user, accurate to the code.
- `docs/decisions/decisions.md`: decision log and open questions. Check before changing direction.
- `docs/roadmap/roadmap.md` (steps, status), `docs/roadmap/plan.md` (tasks per step, newest-first status log at the bottom) and `docs/roadmap/todo.md` (open work as checklists). Keep them updated as work lands.
- `docs/implementation/`: how the built parts work (orchestration, harness, turn, tools, brain, voice, music, web, system): idea, how it works, limits. Update with the code.
- `docs/architecture/overview.md` and `flow.md`: design notes (partly aspirational: Rust/Go/React layers are later phases).
- `docs/references/prior-art.md`: what to take from Eva, EDITH, Senku, the two Jarvis repos, termusic.

## Run
```
uv sync                                   # close any running Evie first (Windows locks evie.exe)
uv run python services/brain/scripts/voice_setup.py      # downloads Kokoro + Whisper models into models/, checks keys, mic, tools
uv run evie            # text      uv run evie --voice   # talk
uv run pytest          # 227 tests, no network, no real windows or processes
```
Scripts: `voice_setup.py`, `mic_check.py` (live level meter + verdict), `voices_demo.py`, `stt_compare.py` (compare speech engines on the user's voice). Settings are env vars read in `utils/config.py`, listed in `docs/handbook/settings.md`. Debug: `EVIE_DEBUG=1` prints each tool call and brain errors.

## Layout (decision 32)
```
services/                 one folder per running program
  brain/                  Python, package `evie` (pyproject.toml stays at the repo root)
    evie/
      core/       orchestration: main.py (REPL, voice loop, timers), agent.py (turns, approval), router.py,
                  pending.py (writes from Hermes), killswitch.py
      src/        the app layer: providers/ (hermes, gemini, anthropic), tools/ (what the model can call, one
                  folder per domain: music, web, system, info), registry.py (ToolRegistry), prompts.py
      services/   the real work behind tools, same domains: music/, web/, system/, voice/ (stt.py, tts.py)
      utils/      config.py, history.py, text.py
      mcp_server.py (Evie's tools for Hermes), claude_hook.py
    tests/  scripts/
  ear/                    Rust (in progress): mic, wake word
docs/  proto/  models/ (gitignored, shared: Kokoro, Whisper, wake word)  .env (repo root)
```
**Layer rule (enforced by `tests/test_layers.py`):** core -> src -> services, never upward; utils from any layer.
Tools know nothing about the agent or voice code. A new tool = a function with `@tool(risk=, fast=)` and a Google-style docstring with an `Args:` entry per parameter, in the right `src/tools/<domain>/` file, imported in that folder's `__init__`.

## Rules
- Tools: MCP for third-party (Gmail, Calendar, Drive, browser). Native functions for own tools. One `ToolRegistry`.
- Fast router (local regex) before the LLM for music and volume. LLM only on no match.
- Read-only by default. Writes, sends, deletes need approval. Email send always confirms.
- **Rules and limits live in code, never only in a prompt or tool description** (the model can ignore or invent them). A description may explain a limit; code must enforce it and say so.
- Programs Evie starts (Hermes gateway, Claude Code) get `config.child_env()`: never Evie's own `.env` values.
- Never touch system folders: Windows, Program Files, ProgramData, AppData or a drive root (`files.is_system`), whatever the settings say. File tools only open documents, never programs or scripts.
- Never pass LLM text into a shell string. Pass argv lists. Never use `--dangerously-skip-permissions`.
- Secrets only in `.env` (gitignored). **Never read, print, `cat`, `od` or `grep -v` the `.env` file.** To check keys, list names only (`sed -E 's/=.*/=<set>/'`) or use `services/brain/scripts/voice_setup.py`. Never in prompts, logs, docs, commits or push bodies.
- Termusic is controlled over its gRPC server (`[::1]:5101`, `proto/player.proto`). Read play state before `TogglePause`.
- Tests must never launch real windows, processes or browsers (autouse guard in `services/brain/tests/conftest.py`). Fake the player (`FakePlayer`), the clock and the network.
- Evie never types into windows by focus; keys go only into termusic's own console process (`services/music/console_input.py`).
- Reference repos (`C:\Projects\Eva`, `EDITH`, `Senku`, `termusic`) are read-only; their `.env` files hold keys: do not read or copy them.

## Working style (the user's preferences)
- **Design for a voice assistant, not by convention.** If a pattern from other assistants is slow or unnatural to speak, do not copy it. Answer, do not dump; few clean results; nothing that sends the user to a screen they cannot look at; never make the user touch the keyboard.
- Fast matters: the user notices every second. Measure before and after (stage timers exist), and report numbers.
- Smallest change that fully solves the task. No unrequested features. New non-trivial logic gets one small test.
- Unverified facts (APIs, model names, limits) must be checked against current docs or measured. Record decisions in `docs/decisions/decisions.md`.
- Keep docs short and update them when a decision changes. Commits end with the `Co-Authored-By` trailer the harness gives. Do not push unless asked.

## Hard-won gotchas
- **Gemini free tier:** ~5 requests/min *per model*; a tool question costs 2. The SDK silently retried for 9-16 s and then crashed. Now `attempts=1`, a comma list in `EVIE_MODEL` is the fallback chain, and a spoken "brain is busy" replaces the crash.
- **Microphones (user's PC):** default input is a Bluetooth headset (WH-CH520). Its mic only works in call mode and sometimes returns pure silence (levels 0-1); `EVIE_MIC=Headset` worked once something else held the call link. The Realtek PC mic works but is quiet and noisy (100-400 level), so the gate threshold comes from a rolling median of the room, not the quietest moment. Check with `services/brain/scripts/mic_check.py`.
- **Whisper invents text from noise** ("Thank you", "ご視聴ありがとうございました"): handled by phantom phrases, a 0.25 s minimum, a steady-noise cut, and by re-decoding a wrong language guess (Whisper says Bulgarian for short Indian-accented English) as English.
- **Privacy:** hands-free with no wake word means anything above the threshold is transcribed, and with the default `EVIE_STT=groq,local` that audio goes to Groq. `EVIE_STT=local,groq` keeps it on the PC at lower accuracy. A wake word is the real fix.
- **Windows:** console is cp1252 (output is forced to UTF-8). `uv sync` fails while `evie.exe` runs; never run `uv sync --no-install-project` (it uninstalls Evie from the venv). Bash heredocs that write `b"\0"` can produce real NUL bytes in files: check with a byte count, use `bytes(2)`.
- **Bluetooth headset audio** drops to low quality while its mic is open (call mode). Cannot be fixed in code.
- **termusic:** `s` search only works with the library pane focused; the screen-scraping parser is pinned only by `services/brain/tests/fixtures/termusic_search_screen.txt`. Opening apps/browsers steals focus (a gaming mode must disable that).
- `models/` (Kokoro, Whisper) is gitignored; `voice_setup.py` fetches it. protobuf must stay 6.x (Pipecat pin).

## Next steps (suggested order)
1. STT follow-up: "Play" heard as "Le" once (check by voice). The odd single words ("Ege") were real speech ("Evie"), so no noise filter.
2. Reminders (ntfy, decision 31): verified live with "1m"; still try "6pm" and by voice through Hermes (`hermes gateway restart` first).
3. Wake word or a hotkey (decision 9 and 13: Rust ear with openWakeWord), plus a mute switch.
4. Gaming mode (1b.5): no window-opening tools, short replies.
5. Step 5 (TaskManager, notify/ntfy) and step 6 (Gmail/Calendar MCP).
6. Smaller: router patterns ("volume up N", mute, "open <app>"), Claude provider streaming, Piper fallback TTS, TAVILY key for fast web search.
