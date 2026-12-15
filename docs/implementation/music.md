# Music (termusic)

Files: `services/music/termusic.py` (player client), `library.py` (songs by name), `tui_input.py` + `console_input.py` (online search), `watcher.py` (downloads), `duck.py` (pause while talking); tools in `src/tools/music/`.

**Idea.** termusic already plays, queues, and searches and downloads from YouTube. Evie drives it rather than rebuilding any of that: the gRPC API for playback, and termusic's own search screen for downloads, typed into in the background so it is safe during a game.

## Player control (`termusic.py`)

**How it works.**
- gRPC client for termusic-server at `TERMUSIC_ADDR` (`[::1]:5101`), stubs from `proto/player.proto`. 3 s per call.
- **Window:** with `TERMUSIC_SHOW_UI` on (default), the first music command of the session opens the termusic TUI if it is not already running, in Windows Terminal so cover art renders. The TUI starts the server. After a launch, the process list is not asked again for 15 s (asking too soon opened duplicate windows).
- **Server down** (call fails as unavailable): start it once (the TUI, or headless `termusic-server` when the UI is off), wait up to 10 s, retry the call. If that fails: "The music player isn't running."
- **Play:** reads the state first, because `TogglePause` only flips it.
  - paused -> resume;
  - playing -> leave it;
  - stopped, or Evie just brought the player up -> play track 1 (termusic would otherwise resume a saved track).
- **Pause:** only if playing.
- **Volume:** the protocol only steps by 5. `set_volume(n)` reads the current volume and steps up or down the rounded difference; at most 20 steps per call.
- **Add:** a path or http(s) URL. termusic silently ignores tracks it cannot use, so Evie checks the queue grew and says so if not.
- **Stop player:** asks the server to quit, then force-kills `termusic*` (`taskkill`, argv list).

## Songs by name (`library.py`, `src/tools/music/songs.py`)

**Idea.** Files are named "Title - Artist.ext", so the file name is the index. No tags, no database.

**How it works.**
- `search(query)`: words of the query (one-letter words dropped) against words of each file name in `EVIE_MUSIC_DIR` (default `~/Music`, all subfolders, rescanned each call). A file counts if it has at least half the query's words. Ranked by share of query words found, then by how much of the name the query covers (tighter titles first). Top 5.
- `music_play_song`: exactly one file with all the words -> add it if not queued and play it. Several -> the model asks which. Only close ones -> the model offers them. None -> the model offers an online search.
- `correct(text)` (used on every transcript): every artist and song title of 5+ letters and up to 4 words becomes a key (lowercase letters and digits only). Each 3-, 2- and 1-word window of the transcript is compared to the keys (`difflib`, ratio >= 0.82). A hit is replaced by the library's spelling: "Anup Jain" and "Anubjain" -> "Anuv Jain". Names are cached for 1 minute.
- `vocab_hint()`: top 25 artists, then titles, up to 400 characters, for the Whisper prompt.

## Online search and download (`tui_input.py`, `console_input.py`, `watcher.py`)

**Idea.** Never press keys into whatever window is in front (it could be a game). Write keys straight into termusic's own console input, and read its screen text back.

**How it works.**
1. A short-lived child process (`python -m evie.services.music.console_input`) detaches from Evie's console, attaches to termusic's (`AttachConsole`), and writes key-down/key-up records into `CONIN$` (`WriteConsoleInputW`). A child, because attaching changes the caller's own console.
2. Reading: the same trick on `CONOUT$`, reading each visible row's characters.
3. `search(query)`: if an old result box is open, Esc. Then `s`, a 0.4 s pause for the box to open, the query, Enter. Poll the screen every second for up to 20 s.
4. Results are parsed from rows below the popup header ("switch pages") shaped like `│▶[3:45] Title│`; the `▶` marks the highlighted row.
5. `pick(n)`: arrow down or up from the highlighted row to row n, Enter. termusic downloads it.
6. `watcher` snapshots the music folder before the pick, then every 2 s looks for a new audio file whose size has stopped changing (checked twice, because the converter replaces files). It queues and plays it. Gives up after 5 minutes; a new watch cancels the old one.

**Limits.** The screen parser is pinned only by `services/brain/tests/fixtures/termusic_search_screen.txt`; a termusic redesign breaks it. Works only with the library pane focused. "Downloaded, now playing" is printed, not spoken. Not exposed to Hermes (its state lives in Evie's process).

## Pausing while the user talks (`duck.py`)

**Idea.** Music in the mic sounds like speech, and the user cannot hear Evie over it.

**How it works.** When speech starts, pause if termusic is playing and remember that. When the turn ends, resume, unless the user said a music word (pause, stop, play, next, song, volume, ...): then the command decides. Never starts the player just to check.

**Limits.** A word check, not the actual tool calls (Hermes runs those in another process). `EVIE_PAUSE_MUSIC=0` turns it off (music through speakers would trigger it over and over).
