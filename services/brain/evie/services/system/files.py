"""Find, open and read the user's documents, only inside their own folders.

Every path from the model is checked against ROOTS: it can never reach system or program folders.
"""
import os
import re
import time
import zipfile
from pathlib import Path

from evie.utils import config
from evie.utils.text import words

# never executables, scripts or shortcuts: opening one would run it
DOCUMENTS = {".pdf", ".docx", ".doc", ".odt", ".rtf", ".txt", ".md", ".csv", ".xlsx", ".xls", ".pptx", ".ppt",
             ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".mkv", ".mp3", ".zip"}
_SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "__pycache__", "AppData", ".cache", "site-packages", "dist", "build"}
_FILLER = {"my", "the", "a", "file", "files", "document", "version", "ver", "v", "of", "latest"}
_SEARCH_SECONDS = 4.0
_SAME = {"resume": {"cv"}, "cv": {"resume"}}  # people say one and save the other


def _system_dirs() -> list[Path]:
    env = [os.environ.get(v) for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData")]
    return [Path(p).resolve() for p in env if p] + [Path("C:/Windows").resolve(), Path.home().resolve() / "AppData"]


def is_system(p: Path) -> bool:
    """Windows, program and app-data folders, a drive root, or any folder holding one: never touched,
    whatever the settings say."""
    p = p.resolve()
    if p == Path(p.anchor):
        return True
    return any(p == s or p.is_relative_to(s) or s.is_relative_to(p) for s in _system_dirs())


class FileError(Exception):
    """Message is safe to read aloud."""


def _readable(p: Path) -> bool:
    try:
        next(os.scandir(p), None)  # OneDrive can exist yet refuse listing
        return True
    except OSError:
        return False


def roots() -> list[Path]:
    return [p for p in config.FILE_DIRS if p.is_dir() and not is_system(p) and _readable(p)]


def where() -> str:
    """The searchable folders, for messages."""
    names = [r.name for r in roots()]
    return ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + (names[-1] if names else "none")


def checked(path: str) -> Path:
    """The real file behind `path` if it is a document inside the user's folders, else FileError."""
    p = Path(path).expanduser().resolve()
    if is_system(p) or not any(p.is_relative_to(r.resolve()) for r in roots()):
        raise FileError(f"I can only use files in {where()}.")
    if not p.is_file():
        raise FileError("That file isn't there any more.")
    if p.suffix.lower() not in DOCUMENTS:
        raise FileError("I only open documents, pictures and media, not programs or scripts.")
    return p


def _score(query: list[str], name: str) -> int:
    tokens = words(name)
    hits = 0
    for q in query:
        # "resume 12" finds Resume_v12: a spoken number matches inside a token
        if q in tokens or _SAME.get(q, set()) & set(tokens) or (q.isdigit() and any(re.fullmatch(rf"[a-z]*0*{q}", t) for t in tokens)):
            hits += 1
    return hits


def find(query: str, limit: int = 5) -> list[Path]:
    """Documents whose names contain all the query's words, newest first."""
    wanted = [w for w in words(query) if w not in _FILLER]
    if not wanted:
        return []
    found, deadline = [], time.monotonic() + _SEARCH_SECONDS
    for root in roots():
        for folder, dirs, names in os.walk(root, onerror=lambda e: None):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
            for n in names:
                if Path(n).suffix.lower() in DOCUMENTS and _score(wanted, Path(n).stem) == len(wanted):
                    found.append(Path(folder) / n)
            if time.monotonic() > deadline:  # shortcut: a time cap, not an index; use Windows Search if folders are huge
                break
    found = list(dict.fromkeys(found))  # Documents may sit inside OneDrive too
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)[:limit]


def read_text(p: Path, limit: int = 6000) -> str:
    suffix = p.suffix.lower()
    if suffix in (".txt", ".md", ".csv"):
        text = p.read_text(encoding="utf-8", errors="replace")
    elif suffix == ".pdf":
        from pypdf import PdfReader

        text = "\n".join(page.extract_text() or "" for page in PdfReader(p).pages[:20])
    elif suffix == ".docx":
        with zipfile.ZipFile(p) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        text = re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml))
    else:
        raise FileError(f"I can't read {suffix} files, only text, PDF and Word.")
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text[:limit] + (" [cut]" if len(text) > limit else "")
