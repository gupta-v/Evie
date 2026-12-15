"""Hermes Agent as the brain, through its local API server. Hermes keeps the history and runs its own tools.

Evie's tools reach Hermes over MCP (`evie.mcp_server`); the fast router still runs fixed commands directly.
"""
import datetime
import json
import shutil
import subprocess
import urllib.error
import urllib.request
import uuid

from evie.core import prompts
from evie.utils import config

# shortcut: /v1/toolsets omits MCP servers, so an added MCP server goes unseen; check Hermes config when more than ours exists.
# Anything else (terminal, file, browser, computer_use, ...) would let a misheard sentence control the PC.
ALLOWED_TOOLSETS = {"web", "memory", "todo", "session_search"}


class HermesProvider:
    def __init__(self, model: str):  # Hermes picks the model (`hermes model`)
        if not config.HERMES_API_KEY:
            raise RuntimeError("EVIE_PROVIDER=hermes needs HERMES_API_KEY in .env (see docs/handbook/setup.md)")
        self.session = f"evie-{uuid.uuid4().hex}"
        try:
            toolsets = self._toolsets()
        except urllib.error.URLError:
            _start_gateway()
            toolsets = self._toolsets()
        extra = sorted({t["name"] for t in toolsets if t["enabled"]} - ALLOWED_TOOLSETS)
        if extra:
            raise RuntimeError(f"refusing to use Hermes: turn these off first: "
                               f"hermes tools disable --platform api_server {' '.join(extra)}")

    def _toolsets(self) -> list[dict]:
        with self._open("/v1/toolsets") as r:
            return json.load(r)["data"]

    def _open(self, path: str, body: dict | None = None):
        headers = {"Authorization": f"Bearer {config.HERMES_API_KEY}", "Content-Type": "application/json",
                   "X-Hermes-Session-Id": self.session}
        data = json.dumps(body).encode() if body else None
        return urllib.request.urlopen(urllib.request.Request(config.HERMES_URL + path, data, headers), timeout=60)

    def _prompt(self) -> str:
        """How to speak, plus what Hermes cannot know. Date, not time: a changing prompt is not cached."""
        today = datetime.date.today().strftime("%A %d %B %Y")
        return (f"{prompts.HERMES_PROMPT} Today is {today}. The user lives in {config.DEFAULT_LOCATION}, India "
                "(India Standard Time); read place names as Indian unless they say otherwise.")

    def stream(self, text: str):
        """Yields reply text as it arrives. Only the new message is sent: Hermes loads the session's history."""
        body = {"stream": True, "messages": [{"role": "system", "content": self._prompt()},
                                             {"role": "user", "content": text}]}
        said = False
        with self._open("/v1/chat/completions", body) as r:
            for raw in r:
                line = raw.decode("utf-8").strip()
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                for choice in json.loads(line[5:]).get("choices") or []:  # tool progress events have none
                    if choice.get("finish_reason") == "error":
                        raise RuntimeError("Hermes reported a failed turn")
                    piece = (choice.get("delta") or {}).get("content")
                    if piece and not said:
                        piece = piece.lstrip()  # after a tool call the reply starts with blank lines
                    if piece:
                        said = True
                        yield piece

    def respond(self, text: str) -> str | None:
        return "".join(self.stream(text)) or None


def _start_gateway() -> None:
    """Evie starts Hermes itself when it is not running; `ensure` returns once it can take a turn."""
    hermes = shutil.which("hermes")
    if not hermes:
        raise RuntimeError("Hermes is not installed (see docs/handbook/setup.md), or set EVIE_PROVIDER=gemini.")
    print("[starting Hermes...]", flush=True)
    try:
        done = subprocess.run([hermes, "gateway", "ensure", "--timeout", "90"], capture_output=True, timeout=120,
                              env=config.child_env())
    except subprocess.TimeoutExpired:
        done = None
    if done is None or done.returncode != 0:
        raise RuntimeError("Hermes did not start. Try `hermes gateway run` to see why.")
