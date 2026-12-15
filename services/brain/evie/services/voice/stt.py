"""Listen and transcribe: record the mic until you stop talking, then Groq Whisper (on-device Whisper as backup).

Recording is a simple loudness gate (no model): it learns the room's noise (first 0.3 s, then keeps
updating), waits for you to start, and stops after 0.7 s of quiet. Groq keys rotate if one is rate limited.
How it works in detail: docs/implementation/voice.md.

shortcut: the loudness gate misjudges noisy rooms or music playing through speakers; swap in Silero VAD
(Pipecat ships it) when that bites. One utterance at a time, hands-free, no wake word.
"""
import io
import re
import threading
import time
import wave

from evie.utils import config

RATE = 16000
_BLOCK = 480  # 30 ms
STEADY_SECONDS, STEADY_VARIATION = 5, 0.2  # speech rises and falls; a hum, fan or music bed stays flat
PREROLL_BLOCKS = 12  # about 0.4 s kept from before the level crossed the threshold: soft starts ("hey") would be cut
MIN_LOUD_BLOCKS = 8  # about 0.25 s of real speech: shorter is a click or a cough, not a command
_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
_MODEL = config.GROQ_STT_MODEL
_COOLDOWN = 300  # seconds a rejected or rate-limited key is skipped
_dead: dict[str, float] = {}
last_levels = {"loudest": 0.0, "needed": 0.0}  # from the latest recording, to explain 'heard nothing'


class SttError(Exception):
    """Message is safe to read aloud (or print)."""


class Gate:
    """Decides when an utterance starts and ends from block loudness.

    Loudness is a running average of 5 blocks (0.15 s), so one click or noise spike does not count. The
    speech level is 2.5x the room's typical level (median of the last ~3 s of non-speech), never below 250:
    a noisy PC mic (level 100-400 all the time) stays under it, and a mic that opens loud and settles
    over a second (Bluetooth headsets) adjusts within a few seconds."""

    def __init__(self, quiet_blocks: int, noise=None):
        from collections import deque

        self.quiet_blocks = quiet_blocks
        # `noise` is shared between recordings so the room is learned once, not at every "listening"
        self._recent, self._noise = deque(maxlen=5), noise if noise is not None else deque(maxlen=100)
        self.spoke, self.quiet, self.loud_blocks = False, 0, 0

    @property
    def threshold(self) -> float:
        if config.THRESHOLD:
            return config.THRESHOLD
        noise = sorted(self._noise)
        return max(250.0, 2.5 * noise[len(noise) // 2]) if noise else 250.0

    def update(self, rms: float) -> bool:
        """Feed one block; True when the utterance is over."""
        self._recent.append(rms)
        level = sum(self._recent) / len(self._recent)
        loud = len(self._noise) >= 10 and level > self.threshold  # the first 0.3 s only teaches the room
        if not loud:
            self._noise.append(level)
        if loud:
            self.spoke, self.quiet = True, 0
            self.loud_blocks += 1
        elif self.spoke:
            self.quiet += 1
        return self.spoke and self.quiet >= self.quiet_blocks


def mic_device(setting, devices=None):
    """Input device index for EVIE_MIC: a number as is, a name part matched to the first input with it
    (the same mic is listed once per audio API, so a bare name is ambiguous), None for the default."""
    if setting is None or isinstance(setting, int):
        return setting
    import sounddevice as sd

    for i, d in enumerate(devices if devices is not None else sd.query_devices()):
        if d["max_input_channels"] > 0 and setting.lower() in d["name"].lower():
            return i
    raise SttError(f"No microphone matching '{setting}'.")


def mic_choices(setting, devices=None) -> list:
    """Inputs to try, in order, for EVIE_MIC: every input whose name contains it (the same mic is listed once per
    audio API, and some entries do not open, like the 8 kHz Bluetooth hands-free one), then the default (None)."""
    if setting is None:
        return [None]
    if isinstance(setting, int):
        return [setting, None]
    import sounddevice as sd

    found = [i for i, d in enumerate(devices if devices is not None else sd.query_devices())
             if d["max_input_channels"] > 0 and setting.lower() in d["name"].lower()]
    return found + [None]


class _Mic:
    """One input stream kept open for the whole session. Reopening it at every "listening" made the mic
    click, restarted Bluetooth headsets, and forgot the room's noise level, so speech in the first
    seconds was missed. A callback feeds a queue so waiting can be interrupted with Ctrl+C and a stalled
    device is noticed after 3 s."""

    def __init__(self):
        from collections import deque

        self.stream, self.queue, self.noise, self.warned = None, None, deque(maxlen=100), False

    def _open(self) -> None:
        import queue

        import sounddevice as sd

        q: queue.Queue = queue.Queue()
        for device in mic_choices(config.MIC):
            try:
                self.stream = sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=_BLOCK, device=device,
                                             callback=lambda data, frames, time_info, status: q.put(data.copy()))
                self.stream.start()
                break
            except Exception:  # PortAudioError, or a device that vanished: try the next one
                self.close()
        else:
            time.sleep(2)  # the loop retries: wait for a mic to be plugged in rather than spin
            raise SttError("I can't open any microphone. Is one connected?")
        if device is None and config.MIC is not None and not self.warned:
            print(f"[voice] the '{config.MIC}' mic did not open (not connected?); using the default mic.", flush=True)
            self.warned = True
        self.queue = q

    def close(self) -> None:
        if self.stream is not None:
            try:
                self.stream.close()
            except Exception:
                pass
        self.stream = self.queue = None

    def blocks(self):
        import queue

        if self.stream is None:
            self._open()
        while not self.queue.empty():  # audio from while Evie was thinking or speaking is not for us
            self.queue.get_nowait()
        while True:
            try:
                yield self.queue.get(timeout=3)
            except queue.Empty:
                self.close()  # the next recording opens a fresh stream
                raise SttError("The microphone stopped responding.") from None


_mic = _Mic()


def _mic_blocks():
    return _mic.blocks()


def record(max_seconds: float = 20, wait_seconds: float | None = 8, quiet_seconds: float = 0.7, blocks=None,
           on_speech=None) -> bytes:
    """Raw 16 kHz mono int16 PCM of one utterance (at most `max_seconds` long); b'' if nobody spoke or
    it was only a blip. Waits `wait_seconds` for speech to start (None = forever).
    Raises SttError if the mic stalls or gives only silence for 5 s (a muted or mis-switched Bluetooth
    headset does this): the caller reopens it. `blocks` is an iterable of int16 arrays (tests).
    `on_speech()` is called when speech starts (Evie pauses music then)."""
    from collections import deque

    import numpy as np

    recent = deque(maxlen=int(STEADY_SECONDS * RATE / _BLOCK))  # loudness while 'speaking'
    preroll = deque(maxlen=PREROLL_BLOCKS)
    gate, chunks, peak, waited, dead = Gate(int(quiet_seconds * RATE / _BLOCK), None if blocks is not None else _mic.noise), [], 0.0, 0, 0
    for block in (blocks if blocks is not None else _mic_blocks()):
        rms = float(np.sqrt(np.mean(block.astype("float32") ** 2)))
        peak = max(peak, rms)
        dead = dead + 1 if rms <= 1 else 0
        if dead > 5 * RATE / _BLOCK:
            raise SttError("The microphone is giving only silence. Is it muted? (A Bluetooth headset may need EVIE_MIC set to another mic.)")
        was_speaking = gate.spoke
        done = gate.update(rms)
        last_levels.update(loudest=peak, needed=gate.threshold)
        if gate.spoke:
            if not was_speaking:
                chunks.extend(preroll)
                if on_speech:
                    on_speech()
            chunks.append(block.tobytes())
            recent.append(rms)
            if len(recent) == recent.maxlen and np.std(recent) < STEADY_VARIATION * np.mean(recent):
                return b""  # loud but not changing for 5 s: noise, not a person talking
            if done and gate.loud_blocks < MIN_LOUD_BLOCKS:  # a click (mics make one when they open), not speech: keep waiting
                gate.spoke, gate.quiet, gate.loud_blocks, chunks = False, 0, 0, []
                recent.clear()
            elif done or len(chunks) >= max_seconds * RATE / _BLOCK:
                break
        else:
            preroll.append(block.tobytes())
            waited += 1
            if wait_seconds is not None and waited > wait_seconds * RATE / _BLOCK:
                return b""
    return b"".join(chunks)


def _wav(pcm: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return buf.getvalue()


_PHANTOMS = {"thank you", "thanks for watching", "thank you for watching", "thanks", "you", "bye", "okay"}  # what Whisper invents from near-silence


# Whisper's spellings of "Evie" heard on the user's voice (stt_compare, 2026-12-14): "Eevee" 2 times in 3, and
# "Ege" for "Evie" said alone. Not "Eid": a real word the user may say.
_EVIE = re.compile(r"\b(?:eevee|evee|eevie|evey|ege)\b", re.I)


def is_phantom(text: str) -> bool:
    return re.sub(r"[^a-z ]", "", text.lower()).strip() in _PHANTOMS


_local = None
_local_lock = threading.Lock()
_hint_cache: list[str] = []
_STYLE = "Hey Evie. What's the weather in Kolhapur? Play Anuv Jain. Search something. Next song. Volume up. Yes, set it. "  # shows Whisper the kind of sentences to expect


def _prompt() -> str:
    """Whisper's prompt: the name Evie plus the library's artist and song names (spelled as the files are)."""
    if not _hint_cache:
        try:
            from evie.services.music import library

            _hint_cache.append(_STYLE + library.vocab_hint())
        except Exception:
            _hint_cache.append(_STYLE)  # no library is not a reason to fail
    return _hint_cache[0]


def _language():
    return None if config.STT_LANGUAGE == "auto" else config.STT_LANGUAGE


def _load_local():
    """faster-whisper (CTranslate2, int8, CPU), loaded once; files live in models/whisper/."""
    global _local
    with _local_lock:
        if _local is None:
            from faster_whisper import WhisperModel

            _local = WhisperModel(config.STT_MODEL, device="cpu", compute_type="int8", cpu_threads=8,
                                  download_root=str(config.MODELS_DIR / "whisper"))
    return _local


def warm_up() -> None:
    """Load the on-device model in the background so the first sentence does not wait for it."""
    if config.STT_ORDER and config.STT_ORDER[0] == "local":
        threading.Thread(target=lambda: _quiet(_load_local), daemon=True).start()


def _quiet(fn) -> None:
    try:
        fn()
    except Exception:
        pass  # transcribe() reports problems; warming up is best effort


def _transcribe_local(pcm: bytes) -> str:
    import numpy as np

    audio = np.frombuffer(pcm, dtype="int16").astype("float32") / 32768
    segments, info = _load_local().transcribe(audio, language=_language(), beam_size=1,
                                              condition_on_previous_text=False, initial_prompt=_prompt())
    text = " ".join(s.text.strip() for s in segments).strip()
    if _language() is None and info.language not in config.STT_LANGS:
        # Whisper's guess is often wrong for short Indian-accented English ("Bulgarian", "Croatian"):
        # decode again as English instead of throwing the sentence away. Noise comes back empty or as a phantom.
        segments, _ = _load_local().transcribe(audio, language="en", beam_size=1,
                                               condition_on_previous_text=False, initial_prompt=_prompt())
        text = " ".join(s.text.strip() for s in segments).strip()
    return text


def _snap_names(text: str) -> str:
    try:
        from evie.services.music import library

        return library.correct(text)
    except Exception:
        return text  # no library is not a reason to lose the sentence


def transcribe(pcm: bytes, post=None) -> str:
    """Text for `pcm`, from the first backend in EVIE_STT that works ("local" = on this PC, "groq" = cloud).
    Phantom phrases come back as ''. Raises SttError if every backend fails."""
    error = SttError("No speech backend is configured.")
    for name in config.STT_ORDER:
        try:
            text = _transcribe_local(pcm) if name == "local" else _transcribe_groq(pcm, post)
        except SttError as e:
            error = e
            continue
        except Exception as e:
            if name != "local":
                raise
            error = SttError("The on-device speech model failed.")
            error.__cause__ = e
            continue
        return "" if is_phantom(text) else _snap_names(_EVIE.sub("Evie", text))
    raise error


def _transcribe_groq(pcm: bytes, post=None) -> str:
    """Text for `pcm` via Groq Whisper. Tries each configured key; raises SttError if none work."""
    import httpx

    if not config.GROQ_API_KEYS:
        raise SttError("No Groq key is set.")
    wav = _wav(pcm)
    for key in config.GROQ_API_KEYS:
        if _dead.get(key, 0) > time.monotonic():
            continue
        try:
            r = (post or httpx.post)(
                _URL, headers={"Authorization": f"Bearer {key}"}, timeout=15,
                files={"file": ("speech.wav", wav, "audio/wav")}, data={"model": _MODEL, "response_format": "text", "prompt": _prompt(), **({"language": _language()} if _language() else {})},
            )
        except httpx.HTTPError as e:
            raise SttError("I couldn't reach the speech service.") from e
        if r.status_code in (401, 429):  # bad or rate-limited key: try the next
            _dead[key] = time.monotonic() + _COOLDOWN
            continue
        if r.status_code != 200:
            raise SttError(f"The speech service failed ({r.status_code}).")
        return r.text.strip()
    raise SttError("All Groq keys were rejected or rate limited.")
