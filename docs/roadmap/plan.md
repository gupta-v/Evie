# Implementation plan

Detailed, step by step. High-level view and phases: [roadmap.md](roadmap.md). Tick boxes as work lands. Update the status log at the bottom.

Conventions: package `evie` in `services/brain/evie` (decision 32), run `uv run evie`, test `uv run pytest`. A new tool is a file in `src/tools/` plus an import in `src/tools/__init__.py`. Services (clients, background jobs) live in `services/`. Tools never import the agent or voice code.

---

## Step 0: Verify (done)
- [x] Pipecat 1.16.0 installs on Python 3.12 / Windows. Python capped `<3.14`.
- [x] Pipecat ships Groq STT, Google, Anthropic, Fish, Piper, Kokoro services, local and smallwebrtc transports, Silero VAD. No Edge TTS built in.
- [ ] Still open: PyAudio / local audio on this PC, live latency, Fish free-tier limits. (Hermes: yes, decision 25.)

## Step 1: Text brain (done)
- [x] `utils/config.py`, `src/registry.py`, `core/agent.py`, `core/main.py`, `src/providers/{gemini,anthropic}.py`, `src/tools/info/basic.py`. (Files were later regrouped into domain folders; see CLAUDE.md for the layout.)
- [x] Verified live: Gemini `gemini-3.5-flash-lite`, "what time is it" calls `get_time`.
- [ ] Add a test that fakes the provider and checks the tool loop (no network).

## Step 1b: Foundation (before tools multiply)
| # | Task | Files | Done when |
|---|---|---|---|
| 1b.1 | [x] Tool metadata: `risk` (read or write), `fast` (fast-path eligible) on `@tool`; `registry.meta(name)` | `src/registry.py` | Test reads metadata |
| 1b.2 | [x] Policy hook: write-risk tools return "needs approval" unless approved | `src/registry.py` | Test: write tool blocked |
| 1b.3 | Lazy tool loading: tool modules import on first use, not at startup | `src/tools/__init__.py` | Startup does not import heavy deps |
| 1b.4 | SQLite state store (sessions, reminders, tasks) | `services/store.py` | Roundtrip test |
| 1b.5 | Modes in config (`normal`, `gaming`) read by agent and tools | `config.py` | Gaming mode shortens replies |


Prereqs: `termusic`, `termusic-server`, `yt-dlp`, `ffmpeg` on PATH (scoop). Server must be running, default `[::1]:5101`.

| # | Task | Files | Done when |
|---|---|---|---|
| 2.1 | [x] Copy `player.proto`, generate stubs with a protoc matching protobuf 6.x | `proto/player.proto`, `services/brain/evie/services/termusic_pb/` | `import` of generated modules works |
| 2.2 | [x] gRPC client: connect, helpful error if server down, optional auto-start | `services/termusic.py` | `get_progress()` returns volume and status against a live server |
| 2.3 | [x] Music tools: play, pause (read status first), next, previous, volume up/down N times, now playing, queue list, clear, shuffle | `src/tools/music.py` | Typing each command makes termusic react |
| 2.4 | [x] Name to track: local library search, else `yt-dlp ytsearch1:`, then `AddToPlaylist` | `services/music_search.py` | "add Blinding Lights" lands in the queue |
| 2.5 | Tests with a fake gRPC server | `services/brain/tests/test_music.py` | `uv run pytest` green |

Regenerate stubs (protobuf must stay 6.x to match Pipecat's pin, so use grpcio-tools 1.74-1.78, not latest):
`uv run --no-project --with "grpcio-tools==1.74.0" python -m grpc_tools.protoc -Iproto --python_out=services/brain/evie/services/termusic_pb --grpc_python_out=services/brain/evie/services/termusic_pb proto/player.proto`, then change `import player_pb2` in `player_pb2_grpc.py` to `from evie.services.music.termusic_pb import player_pb2`.

Needs from user: music folder path, auto-start preference.
Unknown: whether termusic plays a YouTube URL from the queue. Test early in 2.4.
Rules: volume step is 5 (server `VOLUME_STEP`). No absolute volume: read `GetProgress.volume`, then call N times. Never pass LLM text to a shell: `yt-dlp` gets an argv list.

## Step 3: Fast router
| # | Task | Files |
|---|---|---|
| 3.1 | [x] Normalize text, regex map for pause, play, next, previous, volume up/down, set volume, shuffle. (Missing: "volume up N", mute) | `core/router.py` |
| 3.2 | [x] Router runs before the LLM. Match runs the tool and returns the tool's own text. No match goes to the agent | `core/agent.py` |
| 3.3 | [x] (2026-12-14) Record routed turns in history so follow-ups keep context | `core/agent.py` |
| 3.4 | [x] Tests: phrases to actions, near-misses fall through | `services/brain/tests/test_router.py` |

Done when: "next" returns in under 100 ms with no LLM call.

## Step 4: Voice (Python gateway, then Rust ear)
**Status 2026-11-16:** the Python side is built as one in-process loop, no WebSocket and no Pipecat yet: `services/voice/stt.py` (always-open mic via sounddevice callback, `Gate` loudness detector with rolling-median threshold, 0.4 s pre-roll, blip/steady-noise filters, on-device faster-whisper `base` with Groq backup, library names as Whisper prompt), `services/voice/tts.py` (Kokoro int8 local, Edge fallback, `Speaker` streams sentence by sentence), `core/main.py` (loop and stage timers), `src/providers/gemini.py` (streaming, model fallback chain). Open: 4.4 duck music, 4.5-4.6 Rust ear and wake word, 4.7 gaming mode, protocol doc (only needed if the Rust ear is built), STT accuracy decision from `services/brain/scripts/stt_compare.py`.

Design: a small always-on Rust "ear" detects the wake word and records the utterance, then sends audio to the Python brain over a local WebSocket (127.0.0.1). Python does STT, router, agent, TTS and plays the reply. See decisions 8 and 13.

**Protocol (define first, in `docs/architecture/protocol.md`):**
- Ear to brain: `wake`, `audio` (pcm16 mono 16 kHz, binary frames), `end_of_speech`.
- Brain to ear: `speaking_start`, `speaking_end` (ear ignores the mic or wake word meanwhile), `mode` (`normal` or `gaming`), `shutdown`.

| # | Task | Files |
|---|---|---|
| 4.1 | Write the protocol doc | `docs/architecture/protocol.md` |
| 4.2 | Python voice gateway: WebSocket server, Groq Whisper STT (`GROQ_API_KEY`), router then agent, TTS (custom Edge service, Piper fallback), plays reply | `voice/gateway.py`, `voice/stt.py`, `voice/tts.py` |
| 4.3 | Test client: push-to-talk script that speaks the same protocol (proves the brain by voice with no Rust) | `services/brain/scripts/ptt_client.py` |
| 4.4 | [x] (pause, 2026-12-03: `services/music/duck.py`) Duck or pause termusic while listening and speaking | `services/termusic.py` |
| 4.5 | Rust ear: cpal mic, openWakeWord via `ort`, Silero VAD, record utterance, WebSocket client | `ear/` (Rust crate) |
| 4.6 | Tray icon, autostart at login, single instance; ear launches the Python brain on demand and stops it when idle (optional) | `ear/` |
| 4.7 | Gaming mode: short replies, no automation tools, no windows or focus steal | `config.py` |
| 4.8 | Custom "Evie" wake word (train with openWakeWord); stock "hey jarvis" first | `models/` |
| 4.9 | Measure idle CPU and RAM of ear and brain, set a budget | |

Done when: with the ear running and a game open, "hey Jarvis, next song" works by voice with no window appearing.
Test early: mic shared with Discord, output device (headset vs speakers), Python cold-start time if the brain launches on demand.
Licensing: write our own Rust against the openWakeWord spec (Apache-2.0 code). binoy's repo has no license, so use it as a design reference only. Pretrained model license unverified.

## Step H: Hermes as brain (next)
| # | Task | Files | Done when |
|---|---|---|---|
| H.1 | [x] Spike (one free model only): enable the API server (`API_SERVER_ENABLED`, `API_SERVER_KEY`), measure time to first text with 2-3 models | `services/brain/scripts/hermes_spike.py` | Numbers recorded next to Gemini (~0.8 s first text) |
| H.2 | [x] Limit the toolsets for `api_server`, `cron`, `telegram`; checked with `GET /v1/toolsets` and `hermes tools list` | Hermes config | No terminal or file tools listed |
| H.3 | [ ] Spike (text streams: `message.delta`; approvals untested): does `/v1/runs` stream text and `approval.request` events? | script | A write is approved and denied from a script |
| H.4 | [x] Provider: stream replies, keep one Hermes session id | `src/providers/hermes.py`, `core/agent.py`, `utils/config.py` | `EVIE_PROVIDER=hermes` answers by voice |
| H.5 | [ ] (read-only `get_time`, `get_weather` work over stdio; music and apps open) MCP server over the registry (local HTTP, token, `readOnlyHint` from `risk`) | `services/mcp_server.py`, `pyproject.toml` | Hermes runs `music_play_song`; a write asks first |
| H.6 | [x] (done through `core/pending.py`, not the Runs API) Spoken approval wired to the Runs approval endpoint | `core/agent.py` | "yes" runs it, "no" blocks it, silence does not run it |
| H.8 | [x] Startup check: refuse Hermes if `/v1/toolsets` has a toolset outside the allowlist (decision 30) | `src/providers/hermes.py` | Test: `terminal` enabled means Evie will not use it |
| H.9 | [ ] Set `approvals.mode` to `manual` (now `smart`) | Hermes config | Write asks every time |
| H.10 | [ ] Spike: Hermes in Docker | | Voice turn, MCP tool and cron work from a container |
| H.7 | [ ] Handbook: Hermes setup and new settings | `docs/handbook/` | A new user can follow it |

Router stays in front, so "next" never reaches Hermes. Routed turns are passed to the next brain turn as a note (2026-12-14).

## Step P: Pipecat voice loop (after H)
| # | Task | Done when |
|---|---|---|
| P.1 | [ ] Add local audio transport (`pipecat-ai[local]`, PyAudio) and check it with the user's mics | Audio in and out on this PC |
| P.2 | [ ] Pipeline: VAD, STT, router, Hermes, TTS; port the filters, bias prompt, name snapping and fallbacks from `services/voice/` | Same behaviour as today, stage timers kept |
| P.3 | [ ] Barge-in (headset first) | Speaking over Evie stops it |
| P.4 | [ ] Compare latency with the current loop before deleting it | Numbers in the status log |

## Step 5: Cron, phone, heavy work
Replaces the TaskManager and `notify()` plan for scheduled and phone work (decision 28).
| # | Task | Done when |
|---|---|---|
| 5.1 | [x] (2026-11-30: Telegram paired, round trip works; 2026-12-03: Evie starts the gateway itself, no login item) `hermes gateway` running; connect the phone platform | A test message arrives |
| 5.2 | [x] (2026-12-14, ntfy scheduled delivery, not cron: decision 31; live: arrived on time) Reminder by voice ("remind me at 6") | It reaches the phone |
| 5.3 | [x] (2026-12-03, `src/tools/system/coding.py`) `run_claude_code(task, folder)`: write risk, argv only, no `--dangerously-skip-permissions` (decision 29) | A task starts after a "yes" |

## Old step 5 (superseded, kept for reference)
| # | Task | Files |
|---|---|---|
| 5.1 | TaskManager: record, JSON state, detached worker, cancel, list | `services/tasks.py` |
| 5.2 | Heavy worker via Claude Agent SDK behind a policy gate (needs terms check on Pro login, or API credits) | `services/workers.py` |
| 5.3 | `notify()`: Windows toast, ntfy phone push (long random topic) | `services/notify.py` |
| 5.4 | Tools: spawn, list, cancel task | `src/tools/tasks.py` |

Done when: a long task finishes and the phone buzzes.

## Step 6: MCP (Gmail, Calendar)
| # | Task |
|---|---|
| 6.1 | MCP client in the registry: load servers, expose their tools as registry tools |
| 6.2 | Gmail and Calendar read-only servers, OAuth tokens kept in `.env` or a gitignored file |
| 6.3 | Approval gate for any write (policy hook in the registry) |

Done when: "any unread mail?" works.

---

## Cross-cutting
- Docs: update `roadmap.md`, `decisions.md` when a decision changes, and this file's boxes.
- Commit after each step. No secrets in git (`.env` ignored).
- One small test per non-trivial module.

## Status log
- 2026-12-15: layers (decision 32): `tools/`, `providers/`, `registry.py`, `prompts.py` moved into `evie/src/`; rule core -> src -> services, utils anywhere, enforced by `test_layers.py` (checked: an upward import fails it). Rust ear started in `services/ear/` (wake word port of openWakeWord; build waits on the Windows SDK for linking). 227 tests.
- 2026-12-15: layout (decision 32): `src/evie` -> `services/brain/evie` (flat), tests and scripts under `services/brain/`, `prompts.py` from core to providers; pyproject stays at the root (`packages = ["services/brain/evie"]`, pytest `testpaths`). `uv sync` re-installed Evie (and dropped hand-installed `speechrecognition`, put back with `uv pip`). 226 tests.
- 2026-12-15: kill switch: Ctrl+Alt+Shift+K (Windows global hotkey) force-quits Evie from any window with `os._exit`; registration checked on this PC. Wake word decided: "Hey Evie", Rust ear next (decisions 9, 13). 226 tests.
- 2026-12-15: Evie crashed at start with "Invalid device": `EVIE_MIC=Headset` matched only the 8 kHz Bluetooth hands-free entry while the WH-CH520 was not connected as a mic. Now every matching input is tried, then the default mic (with a notice); no mic at all is an error and a retry, not a crash. 225 tests.
- 2026-12-15: any affirmative approves (user: there is no wake word, so "yes do it", "send it", "set it", "hey Evie yes", "haan bhej do", "theek hai" must all work); a "no" word anywhere (no, don't, cancel, wait, nahi, mat, band) blocks it, checked before close-spelling matches ("band karo" had matched "and").
- 2026-12-15: Whisper heard "set it" as "Seteh it", so the strict yes refused it; and after a non-yes reply the model told the user to repeat yes although nothing was waiting. Now a yes may be a close spelling of a yes word (`is_yes`, difflib 0.75), the model is told nothing is waiting and to call the tool again, and "Yes, set it." is in the Whisper hint. 224 tests.
- 2026-12-15: voice test found two bugs. (1) "in 20 seconds" was refused after the yes: the check measured from ntfy's reply (0.8 s later) against a time ntfy rounds down; now it counts from sending. (2) "Yeah, set it to serve Amazon" counted as a yes and would have run the old text; now only a reply made entirely of yes words approves, anything else goes back to the model as not approved. 224 tests.
- 2026-12-15: Hermes' ntfy platform was listening on Evie's reminder topic (the gateway, started by Evie, inherited `NTFY_TOPIC`) and replied to a reminder with a pairing code. Fixed: Hermes and Claude Code start with `config.child_env()` (no `.env` values); gateway restarted clean (platforms: api_server, telegram), pending pairing cleared. Reminder limits now in code: under 20 s is deleted from ntfy again; the confirmation speaks ntfy's own delivery time. "20s" verified live. 223 tests.
- 2026-12-14: reminders live: "1m" reminder set in 0.81 s and arrived on the phone on time (ntfy, priority high, with `NTFY_TOKEN`); a 10-minute one was cancelled at once (DELETE accepted). Clock times and voice through Hermes not tried yet.
- 2026-12-14: reminders: `remind_me`, `list_reminders`, `cancel_reminder` (`services/system/reminders.py`). ntfy holds the message until the time (`At` header, IST), so the PC can be off; 10 s to 3 days ahead; cancel by our own sequence id. Setting and cancelling ask first. Exposed to Hermes. Not run live yet (no `NTFY_TOPIC`). 221 tests.
- 2026-12-14: `stt_compare.py` on the user's voice, 8 clips: Groq turbo 0.40-0.55 s and most accurate, stays first; large-v3 no better; local base 0.55-0.7 s, close on clear speech; small 2 s (once 32 s), wrong languages; Google misses names. Fixed: "Eevee"/"Evee" -> "Evie". Open: invented single words on near-silent clips, "Play" heard as "Le" once. 219 tests.
- 2026-12-14: history capped for Gemini and Anthropic (`EVIE_HISTORY_TURNS`, default 20, whole exchanges dropped); Hermes already compresses its own (50% threshold, last 20 messages). Routed commands (last 5) are passed to the next brain turn as a note. 218 tests.
- 2026-12-14: `docs/implementation/` added (how the built parts work, from the code). `docs/roadmap/todo.md` added (open work as checklists, plus mail/meetings, local models and offline mode, deployment and remote access). Stale docs fixed: Hermes model and gateway autostart resolved, test count 216.
- 2026-12-03: login item removed at the user's request; Evie now starts the Hermes gateway itself (`hermes gateway ensure`, ~1.5 s when already up). Desktop and Start menu shortcut "Evie" opens voice mode.
- 2026-12-03: fuzzy app names (stdlib `difflib`, like Eva's fuzzywuzzy): misheard "gost of tsushima", "valorent", "what s app", "discort" open the right app; cutoff 0.85 so "photoshop" does not open Photos.
- 2026-12-03: Hermes gateway starts at login (Startup folder item `Hermes_Gateway.vbs`, no admin). Evie says "One moment." when a reply takes over 2.5 s. `list_apps` lists installed apps and games. 214 tests.
- 2026-12-03: file tools (find, open, read, send to phone). `pypdf` added.
- 2026-12-03: `search_in_browser` and a browser choice for `open_website`; music pauses while the user talks (`services/music/duck.py`); `run_claude_code` (asks first, opens Windows Terminal) with per-session hooks that text the phone on finish or permission requests (`evie/claude_hook.py`) and `claude_code_status` (reads the session log). Playwright MCP added to Hermes for browser control (13 safe tools, separate Brave profile, voice only), verified on Wikipedia. Fixed: config now loads Evie's own `.env` from any folder. 207 tests.
- 2026-12-01: user sent several messages to their phone by voice. Found: the model said a message was sent while it was still waiting for approval; Evie now says it is not done unless the reply asks. Wider spoken yes. Itinerary turns took 5-14 s with no sound (open).
- 2026-11-30: Hermes gets 19 of Evie's tools (voice only; off for Telegram and cron). `send_to_my_phone` asks first: verified up to the question and a "no" (5.2 s to answer). A real send, and apps and music through Hermes, not yet run. 197 tests.
- 2026-11-30: Hermes now gets context each turn (date, home city, India, input is speech so words may be misheard). Goa is pinned in `weather.py` (the geocoder gave Genoa, Italy). Leading blank lines dropped. 195 tests.
- 2026-11-30: Hermes calls Evie's `get_weather` over MCP (Kolhapur, Pune, London): first text 5.0, 4.2, 4.2 s including the tool. `mcp` 2.3.0 added, protobuf still 6.33.6. 194 tests.
- 2026-11-30: Hermes default set to `claude-sonnet-5-5` (Anthropic provider, `agent.reasoning_effort` medium) at the user's request. Through Evie, 3 short turns: first text 1.7, 0.9, 1.0 s; ~5.4k tokens per call, 99% cached after the first. Router now answers the time locally (a model without a clock tool took 45 s). 193 tests.
- 2026-11-30: `EVIE_PROVIDER=hermes` built (`providers/hermes.py`) with the toolset check. Text mode verified, memory holds across turns; voice mode not yet tried. First text 12.7, 5.3, 3.0 s on `solar-mini4:free`; prompt ~3.4k tokens per call. Requests in the first ~30 s after gateway start fail with `runtime_draining`. STT and TTS unchanged (Evie's). 192 tests.
- 2026-11-30: `scripts/hermes_spike.py` (model `upstage/solar-mini4:free`, 3 short prompts, once): gateway up 9.0 s; first text 4.1, 3.1, 1.3 s (Gemini today ~0.8 s); `/v1/runs` events `message.delta`, `run.completed`. Locked `api_server`, `cron`, `telegram` to web, memory, todo, session_search.
- 2026-11-30: decided Hermes as brain, Pipecat for the voice loop, Hermes cron and messaging (decisions 25-29). Docs only, no code. Checked on this PC: Hermes v0.23.0 installed, gateway stopped, model `upstage/solar-mini4:free`, no cron jobs; `openai` present (via Pipecat), no PyAudio, no `mcp` package.
- 2026-11-16: reply streaming. `agent.stream()` and `GeminiProvider.stream()` yield text as it is written; `tts.Speaker` speaks each finished sentence (or the first clause of a long one) while the model continues, and `core/main.py` prints and speaks together. First sound ~1.8 s on a long answer, first text ~0.8 s. Stage timers `[speech-to-text]` and `[brain]` print in voice mode.
- 2026-11-16: Gemini free tier is ~5 requests/min per model; the SDK retried silently for 9-16 s then crashed. Now `attempts=1`, `EVIE_MODEL` is a comma fallback chain (429 sidelines a model for the time Google gives), and a failed turn is spoken as "My brain is busy" and removed from history.
- 2026-11-16: speech in. On-device faster-whisper (`base`, multilingual, `EVIE_LANG=auto` limited to `EVIE_LANGS=en,hi`) first, Groq backup. Measured on a 1.9 s clip: base 0.3-0.7 s, small ~1-2 s (and writes Hindi in Devanagari), Groq ~0.4 s. Library artist/song names go to Whisper as a prompt. `scripts/stt_compare.py` compares engines on the user's own voice.
- 2026-11-16: hands-free listening, no Enter. `Gate`: 5-block average, threshold = 2.5x rolling median of the room (floor 250, or `EVIE_THRESHOLD`), room remembered across turns by one persistent mic stream, 0.4 s pre-roll, clicks and flat noise ignored, Whisper phantom phrases dropped, stalled or silent mic detected and reopened. Ctrl+C works (callback + queue, not a blocking read).
- 2026-11-16: TTS. Local Kokoro (`kokoro-onnx` int8, 8 threads, `af_sarah`) first, Edge fallback, order from `EVIE_TTS`. Per-piece pauses restored (0.25 s after a sentence, 0.1 s after a comma); `EVIE_TTS_SPEED`.
- 2026-11-16: repo regrouped into domain folders (tools/ and services/ by music, web, system, info, voice; core/ holds agent, router, registry, prompts, main; utils/ holds config and text). `scripts/` added. Handbook in `docs/handbook/`. Pushed `dev`; PR #1 to `main`.
- 2026-11-15: `wikipedia(topic)` tool via LangChain WikipediaAPIWrapper; shared `text.shorten` (sentence-aware); REPL output forced to UTF-8 (a non-ASCII answer crashed the Windows cp1252 console). Verified live: facts -> Wikipedia, recent events -> web_search. 125 tests. Still no TAVILY_API_KEY: keyless search failed intermittently again.
- 2026-11-15: `get_weather(location=Mumbai)` in tools/basic.py, services/weather.py: Open-Meteo (free, no key), place lookup cached per session, one spoken-style line. Default city from `EVIE_LOCATION` (tool description still says Mumbai). Verified live (Mumbai, Pune, London); ~3-4 s per answered turn, mostly the two model calls. 119 tests.
- 2026-11-15: `web_search` (services/websearch.py, tools/web.py): answers instead of opening a browser. Tavily when `TAVILY_API_KEY` is set (not yet verified live), keyless ddgs fallback with one retry (verified: ~5 s for a full answered turn, flaky). Ads filtered, one result per site, short snippets. 113 tests. Principle recorded: design for voice, do not copy conventions.
- 2026-11-15: `open_website(url)`: opens http(s) links in the user's default browser (Thorium here) via `webbrowser`. Only http/https; bare domains like youtube.com get https://; anything else (javascript:, ms-settings:, file:, ftp:) is refused. Tests cannot open a real browser. Verified live with Gmail. 106 tests.
- 2026-11-15: `open_app` (services/apps.py): reads Windows' own Start menu list (`Get-StartApps`) and launches by AppID via `explorer shell:AppsFolder`, so Store apps and classic installs both work with no per-app code (Eva needed one function per app). Verified live with WhatsApp. List cached per session. Opening apps steals focus: must be off in gaming mode. 98 tests.
- 2026-11-15: voice-driven online add works end to end (verified live: 'play hola amigo' -> options 1-5 -> 'the first one' -> termusic downloads -> Evie plays it). Background keys + screen reading via console_input (no pyautogui, removed); `tui_input.search/pick` + tools `music_search_online`, `music_pick_result`; `watcher` plays the new file; `services/text.py` cleans titles for speech. Found why 3 TUIs opened: my tests launched real windows; autouse guard added. 91 tests.
- 2026-11-15: REPLACED own downloader with termusic's own `s` (YouTube search) feature, per user: deleted `services/online.py` and `music_download`; new `services/tui_input.py` (pyautogui + pygetwindow) types `s`, the query and Enter into the termusic window, only after verifying that window is in front (never types otherwise). `music_search_online(query)` opens that search; the user picks the result in the window. If it fails Evie reports the error; fixing termusic is the user's job. The TUI now opens in Windows Terminal (`wt`) so cover art (sixel/kitty/iterm2) renders; plain console is fallback. Fixed duplicate TUI windows: launch race (one launch function + 15 s grace). 60 tests. Never use tui_input while a game runs (gaming mode must disable it).
- 2026-11-15: step 2.4 done. Songs by name: `services/library.py` (whole-word match on file names in `EVIE_MUSIC_DIR`, default ~/Music; one-letter words ignored), `services/online.py` (yt-dlp search/download, argv only, YouTube hosts only), tools `music_play_song`, `music_queue_song`, `music_search_online`, `music_download` (risk=write). Flow: library miss -> say so -> offer online search -> options -> user picks -> approval (Agent remembers the blocked write, user's yes runs it) -> download to library, queue, play. Bug found and fixed: termusic silently ignores adds it cannot use, so `Termusic.add` now verifies the queue grew and `music_add` rejects non-paths. 56 tests. Download not run live yet.
- 2026-11-15: any music command now opens the termusic TUI window first (`TERMUSIC_SHOW_UI`, default on; the TUI starts the server; headless server only if off, for gaming). `play` starts at track 1 when Evie just opened the player or it was stopped (termusic otherwise resumes the saved track); new `music_play_track(n)`; `EVIE_DEBUG=1` prints tool calls. 37 tests. Verified: TUI visible, track 1 plays. Known: after a force-kill termusic may not remember the last track, so the saved-position restart branch is covered by unit tests, not seen live.
- 2026-11-15: tools rebuilt on LangChain `@tool` + pydantic validation (30 tests). Fixed: headless server launch showed a blank console (DETACHED_PROCESS + scoop shim); now hidden console. `music_start` now opens the termusic TUI (which starts the server) and does not auto-play.
- 2026-11-15: verified live against real termusic: "start terminal music" auto-starts the server and plays, "what is playing" works, "stop termusic" quits gracefully then force-kills termusic* (native equivalent of the PowerShell `termusic-kill-server` profile function). `music_start` and `music_stop_player` tools added, `TERMUSIC_AUTOSTART` config, 23 tests. Known gap: status gives track number, not title (protocol has no title).
- 2026-11-15: step 2.3 done: `tools/music.py` (12 tools; transport and volume marked fast), registry gained `optional` args, 17 tests green, Gemini accepts schemas and relays the server-down message. Real termusic-server not tested yet.
- 2026-11-15: step 2.1 (proto stubs, protobuf 6.31 gencode) and 2.2 (`services/termusic.py` client + fake-server tests, 10 tests green) done. Not yet run against the real termusic-server.
- 2026-11-15: foundation decisions added (daemon, wake word, tool contract, game safety). Step 1b added.
- 2026-11-15: docs created. Step 0 verified. Step 1 done: `src/evie` package, Gemini talker verified live.
