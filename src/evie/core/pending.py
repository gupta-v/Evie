"""A write the MCP server (Hermes' process) was asked for, handed to Evie's process to ask about.

Hermes can only request it: the call runs in Evie, after the user says yes.
"""
import json
import tempfile
from pathlib import Path

from evie.core import registry

PATH = Path(tempfile.gettempdir()) / "evie-pending.json"


def save(name: str, args: dict) -> None:
    PATH.write_text(json.dumps({"name": name, "args": args}), encoding="utf-8")


def take() -> tuple[str, dict] | None:
    """The waiting write, if any (cleared on read)."""
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        PATH.unlink()
        name, args = data["name"], data["args"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    meta = registry.meta(name)
    return (name, args) if meta and meta.risk == "write" else None
