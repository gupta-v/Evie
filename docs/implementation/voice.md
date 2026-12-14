# Voice

Files: `services/voice/stt.py`, `services/voice/tts.py`, `core/main.py` (`listen`, `say`). Settings in `docs/handbook/settings.md`.

## Listening (`stt.py`)
- One mic stream stays open for the whole session (`_Mic`), so the room's noise level is remembered between turns. `EVIE_MIC` picks the device by name.
- `Gate`: 5-block average loudness; speech = 2.5x the rolling median of the last ~3 s of non-speech, floor 250 (or `EVIE_THRESHOLD`).
- 0.4 s pre-roll so soft starts are kept; stops after 0.7 s of quiet; under ~0.25 s of loud audio is a click or cough and ignored; flat steady noise ignored.
- A silent or stalled mic is detected and reopened.

## Speech to text
- Order from `EVIE_STT` (default `groq,local`).
- Groq Whisper `large-v3-turbo` (~0.4 s), keys `GROQ_API_KEY1..n` rotate on rate limit.
- Local `faster-whisper` `base`, multilingual, loaded and warmed at start.
- Prompt: example commands plus artist and song names from the music library, to bias spelling.
- Language: auto, limited to `EVIE_LANGS` (en, hi). A wrong guess (Whisper says Bulgarian for short Indian-accented English) is decoded again as English.
- After: phantom phrases ("thank you", "thanks for watching", ...) dropped; Whisper's spellings of the name ("Eevee", "Evee") become "Evie"; near-miss library names snapped to the library's spelling (`library.correct`).

## Text to speech (`tts.py`)
- Order from `EVIE_TTS` (default `kokoro,edge`); if one fails the next is tried.
- Kokoro-82M int8 ONNX, voice `af_sarah`, local, ~0.5 s per sentence. Edge neural voices need internet.
- `Speaker` speaks each finished sentence while the model is still writing; a long sentence starts from its first comma. Pieces are made in parallel and played in order.
- Pauses: 0.25 s after a sentence, 0.1 s after a comma. Speed `EVIE_TTS_SPEED`.
- Text is cleaned first (no emoji or markdown read out). Audio goes to a temp file played by Windows MCI.
- Limits: no barge-in (playback blocks), no Indian-English Kokoro voice.
