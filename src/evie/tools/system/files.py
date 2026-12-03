"""Find, open, read and send the user's own documents."""
import os
from typing import Annotated

from pydantic import Field

from evie.core.registry import tool
from evie.services.system import files, phone


@tool
def find_files(query: Annotated[str, Field(min_length=1, max_length=200)]) -> str:
    """Find the user's documents by name in their own folders (Documents, Downloads, Desktop, OneDrive,
    and their projects folder, searched with all subfolders),
    for example "resume version 12" or "electricity bill". Returns up to 5 matches, newest first, with
    their paths: pass a path to open_file, read_file or send_file_to_my_phone.

    Args:
        query: Words from the file name as the user said them.
    """
    hits = files.find(query)
    if not hits:
        return f"No file named like '{query}' in {files.where()}."
    return "\n".join(f"{i}. {p.name} ({p})" for i, p in enumerate(hits, 1))


@tool
def open_file(path: str) -> str:
    """Open one of the user's documents in its usual app (PDF reader, Word, photo viewer).

    Args:
        path: The full path from find_files.
    """
    try:
        p = files.checked(path)
    except files.FileError as e:
        return str(e)
    os.startfile(p)  # the file's own app; checked() allows documents only, never programs
    return f"opening {p.name}"


@tool
def read_file(path: str) -> str:
    """Read the text of one of the user's documents (text, PDF or Word) to answer questions about it.

    Args:
        path: The full path from find_files.
    """
    try:
        return files.read_text(files.checked(path))
    except files.FileError as e:
        return str(e)
    except Exception:
        return "I couldn't read that file."


@tool(risk="write")
def send_file_to_my_phone(path: str) -> str:
    """Send one of the user's documents to their own phone on Telegram. It waits for their yes, so then ask
    "Should I send it to your phone now?".

    Args:
        path: The full path from find_files.
    """
    try:
        phone.send_file(files.checked(path))
    except (files.FileError, phone.PhoneError) as e:
        return str(e)
    return "sent to your phone"
