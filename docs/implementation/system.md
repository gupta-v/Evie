# System tools

Files: `src/tools/system/*.py`, `services/system/*.py`, `claude_hook.py`.

## Apps (`services/system/apps.py`, `src/tools/system/apps.py`)

**Idea.** Windows already keeps a list of every startable app (Start menu): Store apps, classic installs, shortcuts, Steam and Epic games. Use it, so no per-app code (the old Eva needed a function per app).

**How it works.**
1. `Get-StartApps` (PowerShell, argv list) gives name and AppID; read once per session. Web links are skipped.
2. **Exact words first:** filler words ("windows", "microsoft", "app", "the") and one-letter words are dropped from what was said. An app matches if its name contains every remaining word. Fewer extra words rank first ("Steam" before "Steam Support").
3. **Fuzzy if none:** for misheard names, each app gets two scores (`difflib` ratio):
   - per word: the worst of the best match of each spoken word to a word in the name;
   - whole: all spoken words joined vs the name joined ("what s app" vs "whatsapp").
   It keeps apps scoring >= 0.85 (0.8 let "photoshop" open Photos), at most 3.
4. One clear hit (or a name equal word for word) -> launch with `explorer shell:AppsFolder\<AppID>`. Several -> the model asks which.
5. `list_apps` marks Steam and Epic games by their AppID prefix.

**Limits.** A newly installed app needs an Evie restart. Opening an app takes focus (a gaming mode must turn this off).

## Browser (`src/tools/system/apps.py`)

**Idea.** Model text must never launch anything but a web page.

**How it works.**
- `open_website(url, browser)`: no scheme -> must look like a domain (`youtube.com`, `x.org/a?b=c`) to get `https://`; that stops `javascript:` and `ms-settings:` from becoming `https://javascript:...`. Then only `http`/`https` with a host pass; a bad port is refused.
- `browser`: `default` uses Windows' default browser. `brave`, `chrome` or `edge` are looked up in the usual install folders and started with the URL as one argv item.
- `search_in_browser`: Google results page, or Brave Search for `brave`.

## Files (`services/system/files.py`, `src/tools/system/files.py`)

**Idea.** Let voice reach the user's documents, never the system or programs.

**How it works.**
1. **Roots:** `EVIE_FILE_DIRS`, default Documents, Downloads, Desktop, OneDrive and `EVIE_PROJECTS_DIR`. A root is dropped if it is a system folder or cannot be listed.
2. **System folders:** Windows, Program Files (both), ProgramData, `~/AppData`, a drive root, or any folder that contains one of these. Never used, whatever the settings say.
3. **Every path from the model** goes through `checked()`: resolved (so `..` and links cannot escape), inside a root, not a system folder, an existing file, and a document type (pdf, Office, text, md, csv, images, mp3/mp4/mkv, zip). Never exe, scripts or shortcuts: opening one would run it.
4. **`find_files(query)`:**
   - filler words ("my", "the", "file", "version", "latest", ...) dropped;
   - a file matches only if every remaining word matches a word of its name;
   - "resume" and "cv" count as the same;
   - a spoken number matches inside a word ("resume 12" finds `Resume_v12`);
   - walks all subfolders, skipping `node_modules`, `.git`, `.venv`, `AppData`, build and hidden folders;
   - stops after 4 s; up to 5 results, newest first.
5. `open_file`: the file's own app (`os.startfile`). `read_file`: text, markdown and csv as they are; PDF first 20 pages (`pypdf`); `.docx` text from its XML; capped at 6000 characters.

**Limits.** A time cap, not an index: a huge folder may be searched only partly.

## Clipboard and phone (`clipboard.py`, `phone.py`)
- `copy_to_clipboard(text)`, up to 2000 characters. The prompt drafts messages there instead of sending them.
- **Now -> Telegram:** `send_to_my_phone(text)` and `send_file_to_my_phone(path)` post to the Telegram Bot API, only to `TELEGRAM_CHAT_ID`. Both are writes (ask first). Files up to 50 MB (Telegram's bot limit). Errors never include the URL, which contains the bot token.

## Reminders (`services/system/reminders.py`, `src/tools/system/reminders.py`)

**Idea.** A reminder must arrive even if the PC, Evie and Hermes are all off at that time. ntfy's server can hold a message and deliver it later, so the schedule lives there, not on the PC (decision 31).

**How it works.**
1. **Now vs later:** messages for now go by Telegram, anything later by ntfy. The two tool descriptions tell the model which.
2. **Setting** (`remind_me(text, when)`, a write): one POST to `NTFY_URL/NTFY_TOPIC` right away, with these headers:
   - `At: <when>`: as the user said it ("6pm", "20m", "tomorrow, 9am"); ntfy parses it;
   - `Timezone: EVIE_TIMEZONE` (Asia/Kolkata);
   - `X-Sequence-ID: evie-<random>`, an id Evie chooses so it can cancel later;
   - title "Reminder", tag alarm clock, priority high;
   - a Bearer token if `NTFY_TOKEN` is set.
3. **Limits checked:** `when` must be ASCII (HTTP headers). Limits are enforced in code: ntfy refuses over 3 days (a 400, spoken as "I can't set that time"); for the minimum, Evie reads the delivery time from ntfy's reply and, if it is under 20 s away (`MIN_LEAD`, user's choice; ntfy itself allows 10 s), deletes the message again and says so.
   - The spoken confirmation ("reminder set for 6:00 PM today") is made from ntfy's delivery time, not the words the model sent, so a misread time is heard.
4. **Listing:** each reminder is recorded in `~/.evie/reminders.json`; `list_reminders` numbers them. Entries drop once their delivery time has passed.
5. **Cancelling** (`cancel_reminder(n)`, a write): `DELETE /<topic>/<sequence id>`; a 404 (already delivered) is fine.
6. **Send only:** Evie never reads or subscribes to the topic, so nothing posted there reaches Evie. The topic never appears in errors (on ntfy.sh it works like a password).

**Limits.** Up to 3 days ahead (longer ones: todo, Calendar).

## Claude Code (`src/tools/system/coding.py`, `services/system/claude_sessions.py`, `claude_hook.py`)

**Idea.** Heavy coding work runs in the real, unmodified Claude Code in a terminal the user can watch (decision 29). Evie only starts it, reports on it, and pings the phone.

**How it works.**
1. **Project:** the spoken name, minus "the", "my", "project", "folder", "repo", is matched against folders directly inside `EVIE_PROJECTS_DIR` (default `C:/Projects`): same words first, else a folder whose name contains all the words. Empty = the projects folder itself. Refused if that is a system folder.
2. **Start** (`run_claude_code`, a write): `wt -d <folder> claude --settings <hooks file> <task>` as an argv list. `;` in the task becomes `,` because Windows Terminal splits its own command line at `;`. Never `--dangerously-skip-permissions`.
3. **Hooks:** the settings file (`%TEMP%\evie-claude-hooks.json`) adds `Stop` and `Notification` hooks for only these sessions. They run `python -m evie.claude_hook`, which texts the phone "Claude Code finished in X" with a summary, or what it needs. Any failure is swallowed so the session never breaks.
4. **Status** (`claude_code_status`): the newest log in `~/.claude/projects/<folder with non-letters as ->/*.jsonl`. It reads the last 2 MB and walks back to find the last tool used (with its file, command or description) and the last text. Spoken as "Last active N minutes ago. Last step: ... Last message: ...". Read-only: Evie never types into the terminal.
