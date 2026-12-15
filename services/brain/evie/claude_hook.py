"""Claude Code hook for sessions Evie started: tell the owner's phone when Claude finishes or needs them.

Claude Code runs it with the event as JSON on stdin (`run_claude_code` passes it in `--settings`).
It must never break the session, so every failure is swallowed.
"""
import json
import sys
from pathlib import Path


def message(event: dict) -> str | None:
    from evie.services.system import claude_sessions

    project = Path(event.get("cwd") or ".").name
    if event.get("hook_event_name") == "Notification":
        return f"Claude Code ({project}): {event.get('message') or 'needs you'}"
    if event.get("hook_event_name") == "Stop":
        log = Path(event["transcript_path"]) if event.get("transcript_path") else None
        return f"Claude Code finished in {project}. " + (claude_sessions.summary(log) if log and log.is_file() else "")
    return None


def main() -> None:
    try:
        text = message(json.load(sys.stdin))
        if text:
            from evie.services.system import phone

            phone.send(text)
    except Exception:
        pass


if __name__ == "__main__":
    main()
