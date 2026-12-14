# System tools

Files: `tools/system/*.py`, `services/system/*.py`, `claude_hook.py`.

## Apps (`apps.py`)
- Reads Windows' Start menu list (`Get-StartApps`) once per session; launches by AppID with `explorer shell:AppsFolder\<AppID>`. Store apps and classic installs alike, no per-app code.
- Misheard names matched with stdlib `difflib`, cutoff 0.85 ("valorent" -> Valorant, "photoshop" does not open Photos).
- `list_apps` lists installed apps and games. Opening an app steals focus.

## Browser
- `open_website(url, browser)`: http(s) only; bare domains get `https://`; `javascript:`, `file:`, `ms-settings:` refused.
- `search_in_browser(query, browser)`: opens a search page.

## Files (`files.py`)
- Every path from the model goes through `checked()` against `roots()` (the user's own folders). `is_system()` refuses Windows, Program Files, ProgramData, AppData and drive roots whatever the settings say.
- `find_files` scores file names against the query; `open_file` opens documents only, never programs or scripts; `read_file` reads text and PDF (`pypdf`), capped at 6000 chars.

## Clipboard
- `copy_to_clipboard(text)`, up to 2000 chars.

## Phone (`phone.py`)
- Telegram Bot API to the owner's chat id only. `send_to_my_phone` and `send_file_to_my_phone` are writes: they ask first.

## Reminders (`reminders.py`)
- `remind_me(text, when)` POSTs the text to `NTFY_URL/NTFY_TOPIC` at once with headers `At: <when>`, `Timezone: EVIE_TIMEZONE`, `X-Sequence-ID: evie-<random>`, title "Reminder", high priority. ntfy's server holds it and the phone app shows it at that time: nothing on the PC has to run then.
- `when` is passed as the user said it ("6pm", "20m", "tomorrow, 9am"); ntfy parses it. Must be ASCII (HTTP header). ntfy.sh takes 10 s to 3 days; a 400 is spoken as "I can't set that time".
- Evie records each reminder in `~/.evie/reminders.json` for `list_reminders`; entries drop 3 days after being set. `cancel_reminder(n)` sends `DELETE /<topic>/<sequence id>`.
- Now vs later: messages for now go by Telegram (`send_to_my_phone`), anything later by ntfy (`remind_me`); the tool descriptions tell the model which. ntfy is send only: Evie never reads or subscribes to the topic, so nothing posted there reaches Evie.
- Setting and cancelling are writes (ask first). The topic is never put in error messages (it works like a password).

## Claude Code (`tools/system/coding.py`, `claude_sessions.py`, `claude_hook.py`)
- `run_claude_code(task, project)` (write): picks a folder directly inside `PROJECTS_DIR` by spoken name ("the evie project"), refuses system folders, opens Windows Terminal running `claude` with the task. Argv only, never `--dangerously-skip-permissions`.
- Passes a per-session settings file (`%TEMP%\evie-claude-hooks.json`) with `Stop` and `Notification` hooks that run `python -m evie.claude_hook`, which texts the phone when Claude finishes or needs the user. Hook failures are swallowed so the session never breaks.
- `claude_code_status(project)`: reads the session's log in `~/.claude/projects/<folder>/*.jsonl`. Read-only: Evie never types into the terminal.
