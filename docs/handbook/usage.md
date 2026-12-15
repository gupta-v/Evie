# Using Evie

Start voice mode with the **Evie** shortcut (Desktop or Start menu; it runs `uv run evie --voice` in Windows Terminal) or type the command yourself. Evie starts the Hermes gateway (brain and Telegram) itself when needed; Telegram answers only after Evie has started it once since you signed in.

Talk or type naturally. Short fixed commands are handled instantly without the AI; everything else goes to the AI (Hermes with Claude, or Gemini; see setup), which picks a tool.

## Instant commands (no AI, no delay)
"next", "previous", "pause", "resume", "volume 40", "louder", "quieter", "shuffle", "what's the time". Only these whole phrases. "play hola amigo" or "next song by X" go to the AI.

## Music
- "Play <song>" or "queue <song>": looks in your music folder first (`EVIE_MUSIC_DIR`, default `~/Music`).
- Not in the library: Evie offers to search online. She reads the first few results aloud, you say a number, termusic downloads it, then it plays.
- "What's playing", "what's in the queue", "clear the queue", "stop termusic".
- Music pauses while you talk and Evie answers, then resumes (unless you asked to pause or stop). Turn off with `EVIE_PAUSE_MUSIC=0` if music plays through speakers.

## Answers
- Weather: "what's the weather", "will it rain in Pune tonight". Default city is `EVIE_LOCATION` (Mumbai).
- Facts: "what is kubernetes", "who is ..." (Wikipedia).
- Anything current: "who won the match yesterday" (web search).

## Doing things on the PC
- "Open WhatsApp", "open Spotify": opens any installed app by its Start menu name.
- "Which games do I have?": lists installed apps and games from the Start menu (Steam and Epic games are marked).
- "Open gmail.com": opens a link in your default browser. "Open YouTube in Brave" picks a browser.
- "Search Panchayat on Brave": opens a search results page.
- "In the browser, go to Wikipedia and search X" (Hermes with browser control only): Evie drives a separate Brave window with no saved logins: opens pages, clicks, types, reads, closes. It cannot see your own Brave tabs.
- "Text me a Goa itinerary": Evie writes it, asks "Should I text it to you now?", and sends it to your own Telegram after you say yes. It can only reach you.
- "Find my resume version 12": searches file names in Documents, Downloads, Desktop, OneDrive and your projects folder (with subfolders). Then "open it", "what's on it?" (reads text, PDF and Word; the text goes to the AI in the cloud), or "send it to my phone" (asks first). Programs and scripts are never opened.
- **Kill switch: Ctrl+Alt+Shift+K** force-quits Evie from any window, even mid-sentence (Ctrl+C works only in Evie's own window). Nothing waiting for your yes can run after. Hermes, Claude Code and termusic keep running.
- "Remind me to call mom at 6pm" / "in 20 minutes" / "tomorrow at 9": asks "Set it?", then the ntfy app on your phone shows it at that time, even if the PC is off. From 20 seconds to 3 days ahead. "What reminders do I have?" and "cancel the mom reminder" work too.
- "Start Claude Code in the Evie project and plan a login page": asks first, then opens Windows Terminal in that folder (`EVIE_PROJECTS_DIR`) running Claude Code. Your phone gets a Telegram message when it finishes or needs your permission. "What's Claude doing in Evie?" reads its progress. Approve its prompts in the terminal.
- "Text my friend that it will be cold tonight": Evie drafts the message, puts it on your **clipboard**, and tells you. You paste and send it yourself. Evie never types into other windows and never sends messages.

## Safety
- Evie is read-only by default. Anything that writes, sends or deletes asks first; answer "yes" or "no".
- Opening apps and browsers takes focus. Do not use them while in a full-screen game (a gaming mode is planned, not built).
- Tool arguments are never put into shell strings, and Evie never runs with permission checks disabled.

## Not built yet
Wake word (voice mode listens all the time and answers anything it hears, including noise), mail and calendar, reminders to your phone, interrupting Evie while she speaks, downloading songs through Hermes. See the roadmap in `docs/roadmap/`.
