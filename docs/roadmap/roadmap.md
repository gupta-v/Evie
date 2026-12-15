# Roadmap

## MVP goal

Say "Evie, add Blinding Lights to the queue, then volume up" and it happens in about 1-2 s. Then "any unread mail?" gets an answer. A finished background task buzzes the phone.

**In MVP:** Python, hands-free voice (own loop today, Pipecat later), Hermes as brain, termusic tools, fast router, two-speed brain, ntfy, Gmail/Calendar read-only via MCP.
**Not in MVP:** Go gateway, Rust body, React UI, wake word, memory, gesture, ESP32.

## MVP steps

Each step runs on its own. Tick when done.

- [x] **0. Spike / verify (partly).** Pipecat 1.16.0 installs and imports on Python 3.12 / Windows. Ships services for Groq (LLM, STT, TTS), Google (LLM, STT, TTS), Anthropic, Fish, Piper, Kokoro, Whisper, plus `smallwebrtc` and `local` transports and Silero VAD. No built-in Edge TTS: write a small custom TTS service. Still to verify: live latency, Fish free-tier limits, Hermes decision, local audio transport on this PC (PyAudio).
- [x] **1. Text brain.** `src/evie` package, `uv run evie`. Gemini (free) or Claude talker with own tool loop and `ToolRegistry`. Done when: type "what time is it", a tool answers.
- [x] **2. Termusic tools.** Copy `player.proto`, generate grpcio stubs. Tools: pause/play (check state first), next, previous, volume up/down, add to queue, clear, what's playing. Name to track via local search then `yt-dlp ytsearch1:`. Done when: type "add X, next, volume up" and music reacts.
- [x] **3. Fast router.** Local regex for music and volume, LLM fallback. Done when: "next" returns in <100 ms with no LLM call. (Built; "volume up N", mute and a live latency check are not done yet.)
- [~] **4. Voice.** Built (own simple loop, Pipecat not used): hands-free mic with a loudness gate, Groq Whisper STT with on-device backup (multilingual, Hinglish), Kokoro local TTS with Edge fallback, streamed print-and-speak replies, stage timers. Done when: step 3 works by voice (it does). Music pauses while listening (4.4, done). **Still open:** STT accuracy on the user's voice (run `services/brain/scripts/stt_compare.py`), wake word or hotkey and mute, barge-in, gaming mode, Rust ear.
- [x] **H. Hermes brain.** (Built 2026-11-30 to 12-03: Claude Sonnet in Hermes, 23 Evie tools over MCP, spoken approval, browser control via Playwright. Open: song download through Hermes.) Voice and router stay; Hermes answers the rest and calls Evie's tools over MCP (decisions 25, 27). Done when: a spoken question is answered by Hermes, a tool runs, and a write waits for a spoken "yes".
- [ ] **P. Pipecat voice loop.** After H (decision 26). Done when: same behaviour as today, plus interrupting Evie while it speaks.
- [~] **5. Cron, phone and heavy work.** Hermes cron and messaging (28), `run_claude_code` (29). Done: Telegram bot, "text me", `run_claude_code` with phone pings and `claude_code_status`. Reminders built on ntfy scheduled delivery (decision 31), verified live on the phone. Gateway: Evie starts it (`hermes gateway ensure`), no login item. Done when: a scheduled job reaches the phone.
- [ ] **6. MCP.** Gmail and Calendar, read-only. Done when: "any unread mail?" works.

**Done 2026-12-03 as `run_claude_code` (see usage). Original note:** "open Claude Code and ask it to plan X". Today `open_app` can't, because Claude Code is a CLI, not a Start menu app. Wanted: a `run_claude_code(task, folder)` tool that opens Windows Terminal in a folder and starts `claude` with the user's words as its first prompt, so heavy work happens in a real session. Design notes: it is a write action (asks for a yes); pass argv only, never a shell string; `wt` treats `;` as a command separator, so strip `;` from the task; never use `--dangerously-skip-permissions`; ask or default the folder; same runner interface as the planned heavy runner (decisions: Claude Code/Codex behind one interface).

## Detailed plan

Tasks, files and done criteria per step: [plan.md](plan.md). Open work as checklists: [todo.md](todo.md). Next: **H**, then **P**, then 5 and 6 (mail/calendar). See `.claude/CLAUDE.md` for the suggested order.

## After MVP

| Phase | Add |
|---|---|
| 2 | React UI: HUD, chat, task panel, approvals (look decided later) |
| 3 | Go gateway: auth, policy gate, approvals with signed tokens, scheduler, secrets |
| 4 | Rust body: Windows OS tools, hotkey, wake word. Exposed as local MCP server |
| 5 | Persistent memory (SQLite, then pgvector), morning brief, proactive reminders |
| 6 | Email send with approval, browser agent (Playwright MCP) |
| 7 | Optional: gesture module (from EDITH), Senku ESP32 body |

If Go in phase 3 feels like overhead, Python takes the gateway job back.

## Risks

- Voice latency on Windows is untested (Pipecat local audio).
- Hermes latency: first text 1.3-4.1 s on the free model, against ~0.8 s with Gemini today.
- Hermes has its own shell and file tools. Off for voice, cron and phone (decision 30), but the Hermes process is not sandboxed yet.
- Hermes keeps memory: with no wake word, overheard speech can be stored.
- Barge-in on speakers needs echo cancellation, or Evie interrupts itself.
- yt-dlp streaming from termusic queue is untested.
- Research and analysis workers in binoy's Jarvis were stubs. Ours must be real.
- API quotas and cost for the talker model.

## Needed from user

1. Which model Hermes should use, and the phone app (Telegram or ntfy).
2. Termusic server runs on this PC with the real library.
3. Later: UI vibe.
