# To do

Open work as checklists. Details and done criteria: [plan.md](plan.md). Tick here and in `plan.md`.

## Next (suggested order)
- [x] Check STT accuracy on the user's voice (2026-12-14: Groq turbo stays first; "Eevee" -> Evie fixed)
- [x] STT: "Ege" and "Phrat." were real speech, not noise ("Ege" = "Evie", now snapped to Evie); no filter, it would drop real words (2026-12-15)
- [ ] STT: "Play Anuv Jain" heard as "Le Anuv Jain" once (check whether the brain still plays it)
- [x] Reminders by voice reach the phone (2026-12-14: ntfy scheduled delivery, works with the PC off; decision 31)
- [x] Reminders: live test (2026-12-14: "1m" arrived on time, set in 0.81 s, cancel accepted)
- [x] Reminders by voice through Hermes (2026-12-15: "in 30 seconds", approval by "set it", delivered)
- [ ] Reminders: live test of a clock time ("6pm", "tomorrow, 9am")
- [ ] Reminders over 3 days ahead: Calendar event as the backup, plus a local queue Evie checks at start that moves it to ntfy once inside 3 days and deletes the Calendar event (needs Calendar, step 6)
- [x] Cap conversation history; record routed turns in history (2026-12-14)
- [ ] Wake word "Hey Evie" in a Rust ear (decisions 9, 13): stock "hey jarvis" first, then a custom model; plus a mute switch
- [x] Kill switch: Ctrl+Alt+Shift+K force-quits Evie mid-work (2026-12-15, `core/killswitch.py`; live press not yet tried). The Rust ear must exit when Evie does.
- [ ] Gaming mode (1b.5): no window-opening tools, short replies
- [ ] Gmail and Calendar read-only via MCP: "any unread mail?" works (step 6)

## Hermes (step H)
- [ ] H.3 Spike: `/v1/runs` `approval.request` events, approve and deny from a script
- [ ] H.5 Finish MCP server (music and apps verified through Hermes, `readOnlyHint` from `risk`)
- [ ] H.9 Set `approvals.mode` to `manual`
- [ ] H.10 Spike: Hermes in Docker (MCP tool, memory, cron)
- [ ] H.7 Handbook: Hermes setup and settings
- [ ] Song download through Hermes
- [ ] Silent 5-14 s itinerary turns (2026-12-01)

## Pipecat voice loop (step P)
- [ ] P.1 Local audio transport (PyAudio) on the user's mics
- [ ] P.2 Pipeline: VAD, STT, router, Hermes, TTS; port filters, bias prompt, name snapping, fallbacks
- [ ] P.3 Barge-in (headset first)
- [ ] P.4 Compare latency with the current loop

## Mail, meetings, calendar
- [ ] Gmail read-only: unread count, read a mail aloud, summarize a thread
- [ ] Draft a reply to the clipboard or Gmail drafts (write: asks first); send always confirms
- [ ] Calendar: "what's next today", free slots, create an event (asks first)
- [ ] Meetings: join link from the calendar event (Meet, Zoom, Teams), spoken "meeting in 5 minutes" alert, phone ping
- [ ] Meeting notes: transcribe, summarize, action items to phone or mail (needs consent from others in the call)
- [ ] Morning brief: weather, calendar, unread mail, reminders

## Local models and offline mode
- [ ] Provider for any OpenAI-compatible local server (Ollama, vLLM, llama.cpp server, LM Studio); or point Hermes at it
- [ ] Rust inference option: Shimmy (single binary, OpenAI-compatible API, GGUF), mistral.rs or Candle; compare with Ollama on this GPU
- [ ] Pick models: latest Qwen, Inkling, others the user names; check names, sizes, tool calling and VRAM fit before choosing
- [ ] vLLM on Windows: check support (likely WSL or Linux only)
- [ ] Measure first-text latency and tool-call accuracy against Sonnet; record numbers
- [ ] Offline switch: by voice ("use local model") and automatic when the network or Hermes is down
- [ ] Fully offline stack: local STT (faster-whisper), Kokoro TTS, local brain; list which tools still need network

## Deployment and remote access
- [ ] Run Evie as a background service (tray icon, starts the gateway, survives logout)
- [ ] Web dashboard: login, status of Evie, Hermes, models, termusic; logs and stage timers; switch brain (cloud or local)
- [ ] Dashboard: start and watch Claude Code sessions, approve pending writes
- [ ] Remote access: SSH or Tailscale, no open ports on the router; dashboard only behind auth
- [ ] Secrets stay in `.env` on the PC; dashboard never shows keys
- [ ] Docker or install script for a second machine

## Smaller
- [ ] Router: "volume up N", mute, "open <app>"; live latency check
- [ ] Claude provider streaming
- [ ] Piper fallback TTS
- [ ] `TAVILY_API_KEY` for fast web search

## Docs cleanup
- [x] `decisions.md` open questions: Hermes model is resolved (Sonnet 5.5)
- [x] `roadmap.md` step 5: gateway autostart replaced by `hermes gateway ensure`
- [x] Test count: 216 (CLAUDE.md updated)
- [x] Commit `EVIE_MIC=` in `.env.example`

## Later (after MVP)
- [ ] React UI (HUD, chat, tasks, approvals)
- [ ] Go gateway (policy, signed approvals, scheduler)
- [ ] Rust body: OS tools, hotkey, wake word
- [ ] Persistent memory, morning brief, proactive reminders
- [ ] Email send with approval
- [ ] Gesture module, ESP32 body
