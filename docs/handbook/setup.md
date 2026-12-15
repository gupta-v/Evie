# Setup

Windows 10/11 only. About 10 minutes plus the voice download (about 120 MB).

## 1. What you need first
- **uv** (Python project manager): https://docs.astral.sh/uv/ . It installs Python 3.12 for you.
- **git**, to clone the repo.
- **termusic** on your PATH, if you want the music tools. Evie controls it through its server, so `termusic` and `termusic-server` must both run. Its online song search and download is termusic's own feature; Evie only drives it.
- A **microphone** and speakers or headphones, for voice. Text mode needs neither.

## 2. Get the code and dependencies
```
git clone https://github.com/gupta-v/Evie.git
cd Evie
git checkout dev   # until the dev branch is merged into main
uv sync
```
Close any running Evie before you run `uv sync` again later: Windows will not replace `evie.exe` while it runs.

## 3. Keys
Copy `.env.example` to `.env` and fill it in. `.env` is ignored by git and must never be shared or pasted anywhere.

| Key | Needed for | Where to get it |
|---|---|---|
| `GEMINI_API_KEY` | The brain (default model) | https://aistudio.google.com/apikey (free tier) |
| `GROQ_API_KEY` (and optional `GROQ_API_KEY1`, `GROQ_API_KEY2`) | Speech input (Whisper) | https://console.groq.com . With several keys Evie moves to the next when one is rate limited. |
| `TAVILY_API_KEY` | Fast, reliable web search (optional) | https://tavily.com . Without it, web search uses a slower, flakier free fallback. |
| `ANTHROPIC_API_KEY` | Only if you set `EVIE_PROVIDER=anthropic` | https://console.anthropic.com (needs API credit) |

## 4. Voice files and a health check
```
uv run python services/brain/scripts/voice_setup.py
```
This downloads the Kokoro voice model into `models/kokoro/` (git ignores it), then checks your keys (names only, it never prints values), microphone, termusic, Windows Terminal and the clipboard tool. Run it again any time: it skips what is already there. Anything marked `MISSING` tells you what to fix.

## 5. First run
Text mode (type, no mic needed):
```
uv run evie
```
Voice mode (no key press: just talk and Evie answers aloud; it listens all the time):
```
uv run evie --voice
```
Try "what time is it", then "play <a song you have>".

## 6. Check your microphone (voice mode)
```
uv run python services/brain/scripts/mic_check.py
```
Speak while it runs: the bar should jump well past the "speech above" number. If it does not, pick another microphone with `EVIE_MIC` (see [settings.md](settings.md)). Hear the voices with `uv run python services/brain/scripts/voices_demo.py` and choose one with `EVIE_KOKORO_VOICE`.

## Not covered by the script
It does not install uv, Python, git or termusic. It only reports what is missing.

## Hermes as the brain (optional, early)

1. Install [Hermes Agent](https://hermes-agent.nousresearch.com/docs/) and pick a model: `hermes model`.
2. Lock its tools: `hermes tools disable --platform api_server terminal file code_execution browser delegation connections cronjob skills computer_use vision image_gen`. Evie refuses to start otherwise.
3. `hermes config set API_SERVER_ENABLED true` and `hermes config set API_SERVER_KEY <long random text>`.
4. Put `HERMES_API_KEY=<same text>` in Evie's `.env`.
5. Nothing to start by hand: Evie runs `hermes gateway ensure` when Hermes is not up (a few seconds, once). It keeps running after Evie closes, until you sign out or run `hermes gateway stop`. If you start it yourself with `hermes gateway run`, wait about 30 seconds (earlier requests fail with `runtime_draining`), then in PowerShell: `$env:EVIE_PROVIDER='hermes'; uv run evie --voice`.

Evie's tools (weather, clock, music, apps, websites, clipboard, "text me"): `hermes mcp add evie --command <Evie folder>\.venv\Scripts\python.exe --args -m evie.mcp_server`, then `hermes config set mcp_servers.evie.trust untrusted`, `hermes config set tools.tool_search.enabled off`, and restart the gateway.

Browser control (optional): `hermes mcp add playwright --command npx --args -y @playwright/mcp@0.0.86 --isolated --executable-path <path to brave.exe>`, then allow only safe tools with `hermes config set mcp_servers.playwright.tools.include '["browser_navigate","browser_navigate_back","browser_snapshot","browser_find","browser_click","browser_type","browser_press_key","browser_select_option","browser_hover","browser_tabs","browser_wait_for","browser_handle_dialog","browser_close"]'`.

Keep these tools off the phone and scheduled jobs: add `no_mcp` to `platform_toolsets.telegram` and `platform_toolsets.cron` in Hermes' config. (`hermes tools list` still shows `evie` there.)

Reminders need the ntfy app on your phone (Android or iOS) subscribed to a topic, and the same topic as `NTFY_TOPIC` in `.env`. Pick a long random name: on ntfy.sh the topic is the only thing that keeps others out. After adding the tools, `hermes gateway restart`.

"Text me" needs `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` (your own chat id) in `.env`. Evie asks first and sends after you say yes. Do not add other MCP servers to this Hermes: Evie's safety check cannot see them.
