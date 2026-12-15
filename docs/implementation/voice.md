# Voice

Files: `services/voice/stt.py` (listening, speech-to-text), `services/voice/tts.py` (speaking), `core/main.py` (`listen`, `say`, the loop). Settings: `docs/handbook/settings.md`.

## Listening: the loudness gate (`stt.py`: `Gate`, `record`, `_Mic`)

**Idea.** Hands-free, no key, no wake word yet. A speech model (VAD) was not needed for one user in one room: a loudness gate that learns the room is enough and costs nothing. The hard part is the user's mics: the PC mic hisses at level 100-400 all the time, and the Bluetooth headset opens loud and settles over a second.

**How it works.**
1. **Which mic:** every input whose name contains `EVIE_MIC` is tried in order (the same mic is listed once per audio API, and some entries do not open, like the 8 kHz Bluetooth hands-free one), then the default mic, with a one-time notice. No mic at all: a spoken-style error, 2 s pause, retry; never a crash (2026-12-15: a disconnected headset crashed Evie with "Invalid device").
2. One mic stream stays open for the whole session (`_Mic`). Reopening it at every turn made the mic click, restarted the headset and forgot the room. Blocks of 30 ms (480 samples at 16 kHz) go from the audio callback into a queue; audio queued while Evie was thinking or speaking is thrown away before listening.
3. Each block's loudness is its RMS. The gate averages the last 5 blocks (0.15 s), so one click or spike does not count.
4. **Threshold** = 2.5 x the median loudness of the room, never below 250 (or a fixed `EVIE_THRESHOLD`). "The room" is the last 100 non-speech blocks (~3 s), shared across turns. A median, not the quietest moment: on the noisy PC mic the quietest moment was far below the usual hiss, so hiss counted as speech.
5. The first 10 blocks (0.3 s) only teach the room. After that, a block above the threshold is speech; below it, it is added to the room.
6. **Start:** the first loud block. The 12 blocks before it (0.4 s pre-roll) are kept, so a soft "hey" is not cut. `on_speech` fires here (music pauses).
7. **End:** 0.7 s of quiet after speech (`quiet_seconds`), or 20 s total.
8. **Rejects:**
   - fewer than 8 loud blocks (~0.25 s): a click or cough; the gate resets and keeps waiting;
   - 5 s of speech whose loudness barely changes (std < 0.2 x mean): a fan, hum or music bed, not a person;
   - 5 s of level <= 1: a muted or mis-switched mic, raised as an error and the stream reopened;
   - no audio for 3 s: a stalled device, reopened.

**Limits.** Music through speakers or loud talk nearby still opens the gate. No wake word, so anything loud enough is transcribed (and sent to Groq by default).

## Speech to text (`stt.py`: `transcribe`)

**Idea.** Accuracy on the user's Indian-accented English and Hinglish matters more than staying offline, so cloud first, on-device as backup (decision 20, re-measured 2026-12-14).

**How it works.**
1. Backends in `EVIE_STT` order (default `groq,local`); the first that works wins.
2. **Groq:** `whisper-large-v3-turbo` (~0.4-0.55 s). Keys `GROQ_API_KEY`, `GROQ_API_KEY1`, `GROQ_API_KEY2` are tried in turn; a 401 or 429 benches a key for 5 minutes.
3. **Local:** `faster-whisper` `base`, int8 on CPU, 8 threads, loaded in the background at start. If it guesses a language outside `EVIE_LANGS` (en, hi), the clip is decoded again as English: Whisper called short Indian-accented English "Bulgarian" or "Croatian".
4. **Prompt** (both): example commands ("Hey Evie. What's the weather in Kolhapur? Play Anuv Jain. ...") plus up to 400 characters of the library's top 25 artists and song titles, so Whisper spells names the way the files do.
5. **After:**
   - phantom phrases Whisper invents from near-silence ("thank you", "thanks for watching", "bye", "okay", ...) become '';
   - "Eevee", "Evee", "Eevie", "Evey", "Ege" become "Evie";
   - near-miss library names are snapped to the library's spelling (`library.correct`, see [music.md](music.md)).

**Limits.** Turbo once heard "Play" as "Le" (todo). Short single words can come out as odd words ("Phrat."); they are real speech, so they are not filtered. Names not in the library are still guesses.

## Speaking (`tts.py`: `Speaker`)

**Idea.** First sound as early as possible: speak the first sentence while the model is still writing the rest.

**How it works.**
1. `feed(piece)` adds streamed text to a buffer. Every finished sentence (ends in `.`, `!`, `?` and a space) is sent off at once.
2. A long unfinished sentence (50+ characters) is cut at its first comma, semicolon or colon after character 20, so a long first sentence starts early.
3. Each piece is cleaned (emoji and markdown marks removed), then made into audio by up to 3 threads in parallel and played strictly in order by one player thread.
4. Backends in `EVIE_TTS` order (default `kokoro,edge`), per piece. Kokoro-82M int8 ONNX, voice `af_sarah`, 8 threads (measured fastest on this PC), loaded in the background at start. Edge neural voices (`EVIE_VOICE`) need internet.
5. Kokoro loses the natural pause between separately made pieces, so silence is added back: 0.25 s after a sentence, 0.1 s after a clause. Speed `EVIE_TTS_SPEED`.
6. Audio goes to a temp file played by Windows MCI (no audio package). If a piece fails, later pieces still play and the first error is printed after.
7. If no reply text has arrived after 2.5 s, "One moment." is spoken (`core/main.py`); tool turns took 5-14 s of silence before.

**Limits.** No barge-in: playback blocks until the reply is done. No Indian-English Kokoro voice.
