"""Hermes Agent as the brain, through its local API server. Hermes keeps the history and runs its own tools.

Evie's tools are not connected to Hermes yet (plan H.5); the fast router still runs them directly.
"""
import json
import urllib.error
import urllib.request
import uuid

from evie.core import prompts
from evie.utils import config

# Anything else (terminal, file, browser, computer_use, ...) would let a misheard sentence control the PC.
ALLOWED_TOOLSETS = {"web", "memory", "todo", "session_search"}


class HermesProvider:
    def __init__(self, model: str):  # Hermes picks the model (`hermes model`)
        if not config.HERMES_API_KEY:
            raise RuntimeError("EVIE_PROVIDER=hermes needs HERMES_API_KEY in .env (see docs/handbook/setup.md)")
        self.session = f"evie-{uuid.uuid4().hex}"
        try:
            with self._open("/v1/toolsets") as r:
                toolsets = json.load(r)["data"]
        except urllib.error.URLError as e:
            raise RuntimeError(f"cannot use Hermes at {config.HERMES_URL} ({e}). Is `hermes gateway run` up?") from e
        extra = sorted({t["name"] for t in toolsets if t["enabled"]} - ALLOWED_TOOLSETS)
        if extra:
            raise RuntimeError(f"refusing to use Hermes: turn these off first: "
                               f"hermes tools disable --platform api_server {' '.join(extra)}")

    def _open(self, path: str, body: dict | None = None):
        headers = {"Authorization": f"Bearer {config.HERMES_API_KEY}", "Content-Type": "application/json",
                   "X-Hermes-Session-Id": self.session}
        data = json.dumps(body).encode() if body else None
        return urllib.request.urlopen(urllib.request.Request(config.HERMES_URL + path, data, headers), timeout=60)

    def stream(self, text: str):
        """Yields reply text as it arrives. Only the new message is sent: Hermes loads the session's history."""
        body = {"stream": True, "messages": [{"role": "system", "content": prompts.HERMES_PROMPT},
                                             {"role": "user", "content": text}]}
        with self._open("/v1/chat/completions", body) as r:
            for raw in r:
                line = raw.decode("utf-8").strip()
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                for choice in json.loads(line[5:]).get("choices") or []:  # tool progress events have none
                    if choice.get("finish_reason") == "error":
                        raise RuntimeError("Hermes reported a failed turn")
                    piece = (choice.get("delta") or {}).get("content")
                    if piece:
                        yield piece

    def respond(self, text: str) -> str | None:
        return "".join(self.stream(text)) or None
