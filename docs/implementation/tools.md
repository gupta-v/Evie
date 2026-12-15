# Tools

Files: `src/registry.py`, `src/tools/<domain>/*.py` (thin wrappers), `services/<domain>/*.py` (the real work), `mcp_server.py`.

**Idea.** One registry for every tool, so the router, the approval gate, Gemini, Anthropic and the MCP server for Hermes all read the same list. A tool is a plain function; risk and speed are flags on it, so adding a tool never touches the brain. Tools return short spoken-style text, and errors come back as text too, so the model can say what went wrong.

## Contract
A tool is a function with `@tool` (from `evie.core.registry`), type hints and a Google-style docstring with an `Args:` line per parameter. It returns a short string meant to be spoken.

```python
@tool(fast=True)
def music_set_volume(level: Annotated[int, Field(ge=0, le=100)]) -> str:
    """Set music volume, rounded to steps of 5.

    Args:
        level: Target volume, 0-100.
    """
```

- Built on LangChain's `@tool` (`parse_docstring=True`): name, description and JSON schema come from the function; pydantic validates arguments.
- Evie adds `risk` (`"read"` default, or `"write"`) and `fast` (router may call it). Stored in `Meta` and `tool.metadata`.
- `registry.call(name, args)`: unknown tool, invalid arguments and exceptions come back as `"error: ..."` strings to the model, never a crash. A write without `approved=True` returns `NEEDS_APPROVAL` (see [turn.md](turn.md)).
- `EVIE_DEBUG=1` prints every call and result.
- To add a tool: put it in the right `src/tools/<domain>/` file and import that file in the folder's `__init__.py`. For Hermes, also add its name to `EXPOSED` in `mcp_server.py` and run `hermes gateway restart`.

## Tool list
| Domain | Tool | Risk | Fast | Notes |
|---|---|---|---|---|
| info | `get_time` | read | | local clock |
| info | `get_weather(location)` | read | | Open-Meteo, default `EVIE_LOCATION` |
| web | `web_search(query)` | read | | Tavily if key, else ddgs with one retry |
| web | `wikipedia(topic)` | read | | LangChain wrapper, two spoken sentences |
| music | `music_start`, `music_stop_player` | read | yes | open TUI / quit server |
| music | `music_play`, `music_pause`, `music_next`, `music_previous`, `music_play_track(n)` | read | yes | |
| music | `music_volume_up(times)`, `music_volume_down(times)`, `music_set_volume(level)` | read | yes | steps of 5 |
| music | `music_status`, `music_queue`, `music_shuffle`, `music_clear_queue` | read | | |
| music | `music_play_song(name)` | read | yes | local library by name |
| music | `music_queue_song(name)`, `music_add(source)` | read | | |
| music | `music_search_online(query)`, `music_pick_result(n)` | read | | termusic's own YouTube search |
| system | `open_app(name)`, `list_apps(contains)` | read | | Start menu list, fuzzy names |
| system | `open_website(url, browser)`, `search_in_browser(query, browser)` | read | | http(s) only |
| system | `copy_to_clipboard(text)` | read | | |
| system | `find_files`, `open_file`, `read_file` | read | | user folders only |
| system | `send_to_my_phone(text)`, `send_file_to_my_phone(path)` | write | | owner's Telegram only |
| system | `remind_me(text, when)`, `cancel_reminder(number)` | write | | ntfy scheduled delivery |
| system | `list_reminders` | read | | kept in `~/.evie/reminders.json` |
| system | `run_claude_code(task, project)` | write | | new Windows Terminal |
| system | `claude_code_status(project)` | read | | reads the session log |

## MCP server for Hermes (`mcp_server.py`)
- Hermes starts it over stdio: `.venv\Scripts\python.exe -m evie.mcp_server`.
- Only names in `EXPOSED` are listed or callable. Left out: clear queue, stop player, online song search (needs Evie's own voice loop).
- Unknown argument names are rejected (a guessed `place` instead of `location` used to give the default city silently).
- Tools run in a worker thread (they block on network).
- A write is not run here: it is saved with `pending.save()` and Hermes is told to ask the user out loud. All tools are marked `read_only_hint=True` so Hermes does not add its own approval prompt.
