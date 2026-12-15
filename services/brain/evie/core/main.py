import sys
import threading
import time

from evie.utils import config
from evie.core import killswitch
from evie.core.agent import Agent
from evie.services.voice import tts


_last_error: list[str | None] = [None]
FILLER = "One moment."
FILLER_SECONDS = 2.5  # silence longer than this felt broken (tool turns took 5-14 s)


def listen(on_speech=None) -> str:
    """Wait (no key press) until speech starts, record it, return what was said ('' if it was noise).
    Prints each stage as it happens: listening, listening done, how long speech-to-text took, then the words."""
    from evie.services.voice import stt

    print("[listening...]", flush=True)
    try:
        pcm = stt.record(wait_seconds=None, on_speech=on_speech)
        if not pcm:
            return ""
        print("[listening done]", flush=True)
        started = time.monotonic()
        text = stt.transcribe(pcm)
    except stt.SttError as e:
        if str(e) != _last_error[0]:  # the loop retries (reopening the mic): say each problem once
            print(f"[voice] {e}", flush=True)
        _last_error[0] = str(e)
        return ""
    _last_error[0] = None
    print(f"  [speech-to-text {time.monotonic() - started:.2f}s]", flush=True)
    if text:
        print(f"You: {text}", flush=True)
    return text


def say(agent: Agent, line: str, timed: bool = False) -> None:
    """Send `line` to the brain and show and speak the reply while it is still being written.
    `timed` prints how long the brain took to start answering."""
    speaker = tts.Speaker() if config.SPEAK else None
    started, first = time.monotonic(), True
    filler = threading.Timer(FILLER_SECONDS, speaker.interject, [FILLER]) if speaker else None
    if filler:
        filler.start()
    try:
        pieces = agent.stream(line)
        for piece in pieces:
            if filler:
                filler.cancel()
            if first:
                if timed:
                    print(f"  [brain {time.monotonic() - started:.2f}s]", flush=True)
                print("Evie: ", end="", flush=True)
                first = False
            print(piece, end="", flush=True)
            if speaker:
                speaker.feed(piece)
    finally:
        if filler:
            filler.cancel()
    print(flush=True)
    if speaker:
        try:
            speaker.finish()
        except tts.TtsError as e:
            print(f"[voice] {e}", flush=True)


def main():
    for stream in (sys.stdout, sys.stderr):  # the Windows console defaults to cp1252 and crashes on e.g. "ə"
        stream.reconfigure(encoding="utf-8", errors="replace")
    agent = Agent()
    voice = "--voice" in sys.argv
    config.SPEAK = config.SPEAK or voice
    if config.SPEAK:
        tts.warm_up()
    if voice:
        from evie.services.voice import stt

        stt.warm_up()
    print("Evie voice mode: just talk. Ctrl+C to quit." if voice else "Evie text mode. Ctrl+C to quit.")
    if killswitch.start():
        print(f"Kill switch: {killswitch.KEYS} force-quits Evie from any window.")
    else:
        print(f"[kill switch] {killswitch.KEYS} is taken by another app; only Ctrl+C will stop Evie.")
    duck = None
    if voice and config.PAUSE_MUSIC:
        from evie.services.music.duck import Duck

        duck = Duck()
    while True:
        try:
            line = listen(duck.hold if duck else None) if voice else input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if line:
            try:
                say(agent, line, timed=voice)
            except KeyboardInterrupt:  # Ctrl+C while waiting for a reply quits quietly too
                break
        if duck:
            duck.release(line)


if __name__ == "__main__":
    main()
