import json
from datetime import datetime, timezone
from pathlib import Path

from evie import claude_hook
from evie.src import registry
from evie.services.system import claude_sessions
from evie.src.tools.system import coding
from evie.utils import config


def test_claude_code_waits_for_yes_then_opens_in_the_named_project(monkeypatch, tmp_path):
    (tmp_path / "Evie").mkdir()
    (tmp_path / "termusic").mkdir()
    started = []
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    monkeypatch.setattr(coding.shutil, "which", lambda n: f"C:/bin/{n}.exe")
    monkeypatch.setattr(coding.subprocess, "Popen", lambda argv, **kw: started.append(argv))

    args = {"task": "plan a login page; then build it", "project": "the evie"}
    assert registry.call("run_claude_code", args) == registry.NEEDS_APPROVAL
    registry.take_blocked()
    assert started == []
    assert registry.call("run_claude_code", args, approved=True) == "started Claude Code in Evie with your request"
    argv = started[0]
    assert argv[:4] == ["C:/bin/wt.exe", "-d", str(tmp_path / "Evie"), "C:/bin/claude.exe"]
    assert argv[4] == "--settings" and argv[6] == "plan a login page, then build it"
    assert "evie.claude_hook" in Path(argv[5]).read_text()  # hooks only for this session


def test_unknown_or_outside_project_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    for name in ["nothing here", "..", "C:/Windows"]:
        assert "couldn't find" in registry.call("run_claude_code", {"project": name}, approved=True), name


def _log(tmp_path, entries):
    log = tmp_path / "session.jsonl"
    log.write_text("\n".join(["junk"] + [json.dumps(e) for e in entries]), encoding="utf-8")
    return log


def test_status_reads_last_message_and_step(tmp_path):
    log = _log(tmp_path, [
        {"type": "user", "timestamp": "2026-12-03T10:00:00Z", "message": {"content": "plan it"}},
        {"type": "assistant", "timestamp": "2026-12-03T10:01:00Z", "message": {"content": [{"type": "text", "text": "Plan ready."}]}},
        {"type": "assistant", "timestamp": "2026-12-03T10:02:00Z", "message": {"content": [
            {"type": "thinking", "thinking": "x"}, {"type": "tool_use", "name": "Edit", "input": {"file_path": "src/app.py"}}]}},
    ])
    out = claude_sessions.summary(log, now=datetime(2026, 12, 3, 10, 5, tzinfo=timezone.utc))
    assert out == "Last active 3 minutes ago. Last step: Edit (src/app.py). Last message: Plan ready."


def test_hook_messages(tmp_path):
    log = _log(tmp_path, [{"type": "assistant", "timestamp": "2026-12-03T10:00:00Z", "message": {"content": [{"type": "text", "text": "All done."}]}}])
    stop = claude_hook.message({"hook_event_name": "Stop", "cwd": "C:/Projects/Evie", "transcript_path": str(log)})
    assert stop.startswith("Claude Code finished in Evie.") and "All done." in stop
    ask = claude_hook.message({"hook_event_name": "Notification", "cwd": "C:/Projects/Evie", "message": "Claude needs your permission to use Bash"})
    assert ask == "Claude Code (Evie): Claude needs your permission to use Bash"
