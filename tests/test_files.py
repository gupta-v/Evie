import zipfile
from pathlib import Path

import httpx
import pytest

from evie.core import registry
from evie.services.system import files, phone
from evie.utils import config


@pytest.fixture
def home(monkeypatch, tmp_path):
    docs = tmp_path / "Downloads"
    docs.mkdir()
    monkeypatch.setattr(config, "FILE_DIRS", [docs])
    return docs


def test_spoken_version_finds_the_file(home):
    for n in ["Vaibhav_Gupta_Resume_v12.docx", "Vaibhav_Gupta_Resume_v1.docx", "Resume_v12.exe", "notes.txt"]:
        (home / n).write_bytes(b"x")
    assert [p.name for p in files.find("my resume version 12")] == ["Vaibhav_Gupta_Resume_v12.docx"]
    (home / "Vaibhav_CV_v2.pdf").write_bytes(b"x")
    assert files.find("resume version 2")[0].name == "Vaibhav_CV_v2.pdf"


def test_word_and_text_files_are_read(home):
    doc = home / "cv.docx"
    with zipfile.ZipFile(doc, "w") as z:
        z.writestr("word/document.xml", "<w:p><w:t>Vaibhav</w:t></w:p><w:p><w:t>Python</w:t></w:p>")
    assert registry.call("read_file", {"path": str(doc)}) == "Vaibhav\nPython"


def test_paths_outside_the_users_folders_or_programs_are_refused(home, tmp_path):
    outside = tmp_path / "secret.txt"
    outside.write_text("x")
    program = home / "setup.exe"
    program.write_bytes(b"x")
    assert "only use files in Downloads" in registry.call("read_file", {"path": str(outside)})
    assert "only use files" in registry.call("open_file", {"path": str(home / ".." / "secret.txt")})
    assert "not programs" in registry.call("open_file", {"path": str(program)})


def test_sending_a_file_waits_for_yes(home, monkeypatch):
    sent = []
    (home / "cv.pdf").write_bytes(b"%PDF")
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "t")
    monkeypatch.setattr(config, "TELEGRAM_CHAT_ID", "42")
    monkeypatch.setattr(httpx, "post", lambda url, **k: sent.append(k) or httpx.Response(200, request=httpx.Request("POST", url)))
    args = {"path": str(home / "cv.pdf")}
    assert registry.call("send_file_to_my_phone", args) == registry.NEEDS_APPROVAL
    registry.take_blocked()
    assert sent == []
    assert registry.call("send_file_to_my_phone", args, approved=True) == "sent to your phone"
    assert sent[0]["data"] == {"chat_id": "42"} and sent[0]["files"]["document"][0] == "cv.pdf"


def test_system_folders_are_never_used_even_if_configured(monkeypatch):
    import os

    windows = Path(os.environ.get("SystemRoot", "C:/Windows"))
    monkeypatch.setattr(config, "FILE_DIRS", [Path("C:/"), windows, Path(os.environ["ProgramFiles"])])
    assert files.roots() == []
    assert "only use files" in registry.call("read_file", {"path": str(windows / "win.ini")})
    monkeypatch.setattr(config, "PROJECTS_DIR", Path("C:/"))
    assert "couldn't find" in registry.call("run_claude_code", {}, approved=True)
