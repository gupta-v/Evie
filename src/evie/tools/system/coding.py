"""Start Claude Code in a new Windows Terminal, in one of the user's project folders."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Annotated

from pydantic import Field

from evie.core.registry import tool
from evie.services.system import claude_sessions, files
from evie.utils import config
from evie.utils.text import words


def _project(name: str):
    """A folder directly inside PROJECTS_DIR matching `name` (spoken: "the evie project"), or None."""
    if files.is_system(config.PROJECTS_DIR):  # never a terminal in Windows or Program Files
        return None
    if not name.strip():
        return config.PROJECTS_DIR
    wanted = [w for w in words(name) if w not in ("the", "my", "project", "folder", "repo")]
    dirs = [d for d in config.PROJECTS_DIR.iterdir() if d.is_dir()] if config.PROJECTS_DIR.is_dir() else []
    exact = [d for d in dirs if words(d.name) == wanted]
    loose = [d for d in dirs if wanted and set(wanted) <= set(words(d.name))]
    return (exact or loose or [None])[0]


def _hooks_file() -> str:
    """Settings for only the sessions Evie starts: ping the phone when Claude finishes or needs the user."""
    cmd = f'"{Path(sys.executable).as_posix()}" -m evie.claude_hook'
    hook = [{"hooks": [{"type": "command", "command": cmd}]}]
    path = Path(tempfile.gettempdir()) / "evie-claude-hooks.json"
    path.write_text(json.dumps({"hooks": {"Stop": hook, "Notification": hook}}), encoding="utf-8")
    return str(path)


@tool(risk="write")
def run_claude_code(task: Annotated[str, Field(max_length=2000)] = "", project: str = "") -> str:
    """Open a new terminal running Claude Code, the coding assistant, in one of the user's project folders,
    optionally with a first request, for example "plan a login page". Use it when the user asks to start
    or run Claude or Claude Code, or to have it work on a project. It waits for their yes.

    Args:
        task: What Claude Code should do first, in the user's words. Leave empty to just open it.
        project: The project folder name as the user said it, for example Evie. Leave empty for all projects.
    """
    folder = _project(project)
    if folder is None:
        return f"I couldn't find a project called {project} in {config.PROJECTS_DIR}."
    wt, claude = shutil.which("wt"), shutil.which("claude")
    if not (wt and claude):
        return "Windows Terminal or Claude Code isn't installed where I can find it."
    # argv list, never a shell string; wt still splits its own command line at ';', so none may pass
    argv = [wt, "-d", str(folder), claude, "--settings", _hooks_file()] + ([task.replace(";", ",")] if task.strip() else [])
    subprocess.Popen(argv, env=config.child_env())
    return f"started Claude Code in {folder.name}" + (" with your request" if task.strip() else "")


@tool
def claude_code_status(project: str = "") -> str:
    """Say what Claude Code is doing or last did in one of the user's projects, read from its session log.
    Use it for questions like "what's Claude doing" or "is Claude done in Evie".

    Args:
        project: The project folder name as the user said it, for example Evie. Leave empty for all projects.
    """
    folder = _project(project)
    if folder is None:
        return f"I couldn't find a project called {project} in {config.PROJECTS_DIR}."
    log = claude_sessions.latest(folder)
    return claude_sessions.summary(log) if log else f"No Claude Code session found for {folder.name}."
