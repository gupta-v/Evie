# Music (termusic)

Files: `services/music/termusic.py`, `library.py`, `tui_input.py`, `console_input.py`, `watcher.py`, `duck.py`; tools in `tools/music/`.

## Player control (`termusic.py`)
- gRPC client for termusic-server at `[::1]:5101`, stubs from `proto/player.proto` (`termusic_pb/`).
- Play and pause read the state first: `TogglePause` only flips it.
- Volume moves in steps of 5 (no absolute set in the protocol); `music_set_volume` steps to the target.
- The queue takes a path or URL; `add` checks the queue grew, since termusic silently ignores bad adds.
- Any music command opens the termusic TUI first (`TERMUSIC_SHOW_UI`), in Windows Terminal so cover art renders; the TUI starts the server. `play` starts at track 1 if Evie just opened the player.
- Stop: graceful quit, then force-kill termusic processes.

## Songs by name (`library.py`)
- Whole-word match on file names in `EVIE_MUSIC_DIR` (default `~/Music`), rescanned each call.
- `correct()` snaps misheard names to the library's spelling; the names also feed the Whisper prompt.

## Online search (`tui_input.py`, `console_input.py`, `watcher.py`)
- Uses termusic's own `s` YouTube search. Keys are written into the TUI's console input buffer by a short-lived child process: never the foreground window, safe during a game.
- Results are read back from the screen text and spoken; the user says a number, Evie presses it.
- `watcher` polls the music folder and plays the new file when the download lands.
- Limit: the screen parser is pinned only by `tests/fixtures/termusic_search_screen.txt`.

## Ducking (`duck.py`)
- In voice mode termusic pauses while the user talks and Evie answers, then resumes (music in the mic was heard as speech).
