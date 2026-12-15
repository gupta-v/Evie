"""Settings from environment (.env). One place, no scattered os.getenv."""
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

# Evie's own .env, also when started from another folder (Claude Code hooks run in the project's)
ROOT = Path(__file__).resolve().parents[4]  # the repo: services/brain/evie/utils/config.py
ENV_FILE = ROOT / ".env"
load_dotenv(ENV_FILE)


def child_env() -> dict:
    """The environment for programs Evie starts (Hermes, Claude Code), without Evie's own .env values:
    Hermes switched on its ntfy platform from an inherited NTFY_TOPIC and answered Evie's reminders."""
    own = {k.upper() for k in dotenv_values(ENV_FILE)}  # Windows names ignore case
    return {k: v for k, v in os.environ.items() if k.upper() not in own}

PROVIDER = os.getenv("EVIE_PROVIDER", "gemini").lower()
# Gemini free tier allows ~5 requests a minute per model; a comma list lets Evie move to the next model when one is limited
_DEFAULT_MODEL = {"gemini": "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.5-flash,gemini-2.5-flash", "anthropic": "claude-haiku-5-5"}
MODEL = os.getenv("EVIE_MODEL") or _DEFAULT_MODEL.get(PROVIDER, "")

HERMES_URL = os.getenv("EVIE_HERMES_URL") or "http://127.0.0.1:8642"  # Hermes API server (EVIE_PROVIDER=hermes)
HERMES_API_KEY = os.getenv("HERMES_API_KEY") or None  # same value as API_SERVER_KEY in Hermes
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN") or None
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID") or None  # the owner's chat: the only place Evie sends to
# reminders: ntfy's server holds the message and delivers it at the time, so the PC can be off then.
# On public ntfy.sh anyone who knows the topic can read it: use a long random name and keep it secret.
NTFY_URL = (os.getenv("NTFY_URL") or "https://ntfy.sh").rstrip("/")
NTFY_TOPIC = os.getenv("NTFY_TOPIC") or None
NTFY_TOKEN = os.getenv("NTFY_TOKEN") or None  # only for a server with accounts
TIMEZONE = os.getenv("EVIE_TIMEZONE") or "Asia/Kolkata"  # how ntfy reads "6pm"
# pause termusic while the user talks and Evie answers; turn off when music plays through speakers
# (the music itself then starts a turn, pausing and resuming over and over)
PAUSE_MUSIC = os.getenv("EVIE_PAUSE_MUSIC", "1") == "1"
PROJECTS_DIR = Path(os.getenv("EVIE_PROJECTS_DIR") or "C:/Projects")  # where run_claude_code looks for projects
# folders the file tools may search, open and read; nothing outside them
FILE_DIRS = [Path(p) for p in (os.getenv("EVIE_FILE_DIRS") or "").split(";") if p.strip()] or [
    *(Path.home() / n for n in ("Documents", "Downloads", "Desktop", "OneDrive")), PROJECTS_DIR]
MAX_TOOL_TURNS = 5
HISTORY_TURNS = int(os.getenv("EVIE_HISTORY_TURNS") or 20)  # past exchanges the Gemini/Anthropic brain sees; Hermes compresses its own
TERMUSIC_ADDR = os.getenv("TERMUSIC_ADDR", "[::1]:5101")
TERMUSIC_AUTOSTART = os.getenv("TERMUSIC_AUTOSTART", "1") == "1"
# Open the termusic TUI window whenever Evie uses music (the TUI also starts the server). Turn off for gaming.
TERMUSIC_SHOW_UI = os.getenv("TERMUSIC_SHOW_UI", "1") == "1"
GROQ_API_KEYS = [k for k in (os.getenv(n) for n in ("GROQ_API_KEY", "GROQ_API_KEY1", "GROQ_API_KEY2")) if k]  # rotated on rate limits
_mic = os.getenv("EVIE_MIC") or None  # input device: index or name part; default is the system default
MIC = int(_mic) if _mic and _mic.isdigit() else _mic
STT_ORDER = [n.strip() for n in (os.getenv("EVIE_STT") or "groq,local").split(",") if n.strip()]  # speech-to-text backends, tried in order. groq = cloud, most accurate on the user's voice (0.4 s); local = on this PC
GROQ_STT_MODEL = os.getenv("EVIE_GROQ_MODEL") or "whisper-large-v3-turbo"  # or whisper-large-v3
STT_MODEL = os.getenv("EVIE_STT_MODEL") or "base"  # on-device Whisper. base = Hindi+English (Hinglish), ~0.7 s; base.en = English only; small = ~2 s and writes Hindi in Devanagari
STT_LANGS = tuple(x.strip() for x in (os.getenv("EVIE_LANGS") or "en,hi").split(",") if x.strip())  # with EVIE_LANG=auto: speech detected as any other language is treated as noise
MODELS_DIR = ROOT / "models"  # shared with the Rust ear
STT_LANGUAGE = os.getenv("EVIE_LANG") or "auto"  # "auto" detects (Hinglish); "en" or "hi" forces one language, which stops guesses from noise but breaks Hinglish
THRESHOLD = float(os.getenv("EVIE_THRESHOLD") or 0) or None  # fixed speech level; unset = learn the room
SPEAK = os.getenv("EVIE_SPEAK", "0") == "1"  # read replies aloud
VOICE = os.getenv("EVIE_VOICE") or "en-IN-NeerjaNeural"  # any Edge voice name
TTS_ORDER = [n.strip() for n in (os.getenv("EVIE_TTS") or "kokoro,edge").split(",") if n.strip()]  # tried in order
KOKORO_VOICE = os.getenv("EVIE_KOKORO_VOICE") or "af_sarah"  # e.g. af_heart, af_bella, bf_emma
KOKORO_DIR = MODELS_DIR / "kokoro"
TTS_SPEED = float(os.getenv("EVIE_TTS_SPEED") or 1.0)  # Kokoro speaking speed: 0.8 slower, 1.2 faster
DEBUG = os.getenv("EVIE_DEBUG", "0") == "1"
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY") or None  # fast web search; keyless fallback is slow
DEFAULT_LOCATION = os.getenv("EVIE_LOCATION") or "Mumbai"  # used when the user does not name a place
MUSIC_DIR = Path(os.getenv("EVIE_MUSIC_DIR") or Path.home() / "Music")
