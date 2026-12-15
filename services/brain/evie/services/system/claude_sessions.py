"""Read what a Claude Code session is doing from the log it writes (~/.claude/projects/<folder>/*.jsonl).

Read-only: Evie never types into the terminal.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from evie.utils.text import shorten

LOGS = Path.home() / ".claude" / "projects"
_TAIL = 2_000_000  # bytes read from the end; a session log grows to many MB


def latest(folder: Path) -> Path | None:
    """The newest session log for a project folder (Claude Code names the log folder after the path)."""
    logs = LOGS / re.sub(r"[^A-Za-z0-9]", "-", str(folder))
    files = sorted(logs.glob("*.jsonl"), key=lambda p: p.stat().st_mtime) if logs.is_dir() else []
    return files[-1] if files else None


def _entries(path: Path) -> list[dict]:
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size - _TAIL))
        lines = f.read().decode("utf-8", errors="replace").splitlines()[1:]  # first line may be cut
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return [e for e in out if e.get("type") in ("user", "assistant") and not e.get("isSidechain")]


def _target(tool_input: dict) -> str:
    for key in ("description", "file_path", "path", "pattern", "url", "command"):
        if tool_input.get(key):
            return shorten(str(tool_input[key]), 60)
    return ""


def summary(path: Path, now: datetime | None = None) -> str:
    """One spoken-style line: how long ago, what it last said, and what it was last doing."""
    said, doing, when = "", "", None
    for e in reversed(_entries(path)):
        when = when or e.get("timestamp")
        content = (e.get("message") or {}).get("content")
        if e["type"] != "assistant" or not isinstance(content, list):
            continue
        for block in reversed(content):
            if block.get("type") == "tool_use" and not doing:
                target = _target(block.get("input") or {})
                doing = block.get("name", "a tool") + (f" ({target})" if target else "")
            elif block.get("type") == "text" and block.get("text", "").strip() and not said:
                said = shorten(block["text"], 220)
        if said and doing:
            break
    if not (said or doing):
        return "That Claude Code session has nothing to report yet."
    ago = ""
    if when:
        mins = int(((now or datetime.now(timezone.utc)) - datetime.fromisoformat(when.replace("Z", "+00:00"))).total_seconds() // 60)
        ago = "Active just now. " if mins < 1 else f"Last active {mins} minute{'s' * (mins != 1)} ago. "
    return ago + (f"Last step: {doing}. " if doing else "") + (f"Last message: {said}" if said else "")
