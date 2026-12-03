"""Open installed Windows apps by name, and web pages in the default browser."""
import os
import re
import subprocess
import webbrowser
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote_plus, urlparse

from pydantic import Field

from evie.core.registry import tool
from evie.services.system import apps
from evie.utils.text import words

NOT_A_URL = "That isn't a web address I can open."
_BARE_DOMAIN = re.compile(r"^(?:[\w-]+\.)+[a-z]{2,}(?::\d+)?(?:[/?#]\S*)?$", re.I)  # youtube.com, x.org/a?b=c
# usual install places; shortcut: no registry lookup, add a path if a browser is installed elsewhere
_BROWSERS = {
    "brave": [r"BraveSoftware\Brave-Browser\Application\brave.exe"],
    "chrome": [r"Google\Chrome\Application\chrome.exe"],
    "edge": [r"Microsoft\Edge\Application\msedge.exe"],
}
_SEARCH = {"brave": "https://search.brave.com/search?q=", "default": "https://www.google.com/search?q="}


def _browser_exe(name: str) -> str | None:
    roots = [os.environ.get(v) for v in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)")]
    for rel in _BROWSERS.get(name, []):
        for root in filter(None, roots):
            if (Path(root) / rel).is_file():
                return str(Path(root) / rel)
    return None


def _open(url: str, browser: str) -> str | None:
    """Open an already checked http(s) url; an error to speak, or None."""
    if browser == "default":
        webbrowser.open(url)
        return None
    exe = _browser_exe(browser)
    if not exe:
        return f"{browser.title()} isn't installed where I can find it."
    subprocess.Popen([exe, url])  # argv list: the url is one argument, never shell text
    return None


@tool
def open_app(name: Annotated[str, Field(min_length=1)]) -> str:
    """Open an installed Windows app by name, for example WhatsApp, Spotify, Discord, Notepad or Steam.
    Use this when the user says open, launch or start an app. For music, use the music tools instead.
    If it reports no match or several matches, tell the user and ask which one.

    Args:
        name: The app's name as the user said it.
    """
    try:
        hits = apps.find(name)
        exact = [a for a in hits if words(a.name) == words(name)]
        chosen = exact[0] if exact else hits[0] if len(hits) == 1 else None
        if chosen is None:
            if hits:
                options = "\n".join(f"{i}. {a.name}" for i, a in enumerate(hits[:5], 1))
                return f"Several apps match '{name}', ask the user which one:\n{options}"
            return f"No installed app matching '{name}'. Tell the user."
        apps.launch(chosen)
        return f"opening {chosen.name}"
    except apps.AppError as e:
        return str(e)


@tool
def open_website(url: Annotated[str, Field(min_length=4)],
                 browser: Literal["default", "brave", "chrome", "edge"] = "default") -> str:
    """Open a web page in the user's default browser. Use this for websites and web apps such as Gmail
    (https://mail.google.com), Google Calendar (https://calendar.google.com), YouTube or GitHub, only when
    the user asks to open or see a page. Never use it to answer a question or run a search: use web_search.
    Add https:// when the user gives only a name like youtube.com. Use open_app for installed desktop apps.

    Args:
        url: The full http or https address to open.
        browser: Only when the user names a browser, for example Brave. Otherwise default.
    """
    text = url.strip()
    if "://" not in text:
        if not _BARE_DOMAIN.match(text):  # "javascript:x" or "ms-settings:x" must not become https://...
            return NOT_A_URL
        text = "https://" + text
    try:
        u = urlparse(text)
        u.port  # raises ValueError on a malformed port
    except ValueError:
        return NOT_A_URL
    if u.scheme not in ("http", "https") or not u.hostname:  # model text must never launch other protocols
        return NOT_A_URL
    return _open(u.geturl(), browser) or f"opening {u.hostname}"


@tool
def search_in_browser(query: Annotated[str, Field(min_length=1, max_length=300)],
                      browser: Literal["default", "brave", "chrome", "edge"] = "default") -> str:
    """Open a search results page in a browser so the user can look at it, when they ask to search
    or find something in a browser, for example "search Panchayat on Brave". To answer a question
    yourself, use web_search instead.

    Args:
        query: What to search for, as the user said it.
        browser: Only when the user names a browser, for example Brave. Otherwise default.
    """
    url = _SEARCH.get(browser, _SEARCH["default"]) + quote_plus(query)
    return _open(url, browser) or f"searching {query}" + (f" in {browser.title()}" if browser != "default" else "")


@tool
def list_apps(contains: str = "") -> str:
    """List the apps and games installed on this PC (its Start menu), for questions like "which games do
    I have" or "do I have Photoshop". Steam and Epic games are marked. Pick out the games yourself by name.

    Args:
        contains: Only names containing this text. Leave empty for everything.
    """
    try:
        found = [a for a in apps.list_apps() if set(words(contains)) <= set(words(a.name)) or not contains.strip()]
    except apps.AppError as e:
        return str(e)
    if not found:
        return f"No installed app matching '{contains}'."
    tag = {"steam://": " (Steam game)", "com.epicgames.launcher://": " (Epic game)"}
    return ", ".join(a.name + next((t for k, t in tag.items() if a.app_id.startswith(k)), "") for a in found)
