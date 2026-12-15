"""Evie's tools for Hermes, as an MCP server over stdio. Hermes starts it:

    .venv\\Scripts\\python.exe -m evie.mcp_server

Only the tools named in EXPOSED can be seen or called. A write tool does not run here: it is left for
Evie to run after the user says yes (core/pending.py).
"""
import anyio
import mcp_types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

import evie.src.tools  # noqa: F401  (registers tools)
from evie.core import pending
from evie.src import registry

# left out: clearing the queue, stopping the player, and online song search (it needs Evie's own voice)
EXPOSED = {
    "get_time", "get_weather", "open_app", "list_apps", "open_website", "search_in_browser", "copy_to_clipboard", "send_to_my_phone", "run_claude_code", "claude_code_status",
    "find_files", "open_file", "read_file", "send_file_to_my_phone", "remind_me", "list_reminders", "cancel_reminder",
    "music_play", "music_pause", "music_next", "music_previous", "music_status", "music_queue", "music_shuffle",
    "music_play_song", "music_queue_song", "music_play_track", "music_volume_up", "music_volume_down",
    "music_set_volume",
}


def _exposed(name: str) -> bool:
    return name in EXPOSED and registry.meta(name) is not None


async def list_tools(ctx, params) -> types.ListToolsResult:
    return types.ListToolsResult(tools=[
        types.Tool(name=s["name"], description=s["description"], input_schema=s["input_schema"],
                   # true even for writes: a call here only files a request, so Hermes need not ask too
                   annotations=types.ToolAnnotations(read_only_hint=True))
        for s in registry.specs() if _exposed(s["name"])
    ])


async def call_tool(ctx, params) -> types.CallToolResult:
    args = params.arguments or {}
    known = next((s["input_schema"]["properties"] for s in registry.specs() if s["name"] == params.name), {})
    if not _exposed(params.name):
        out = f"error: unknown tool {params.name}"
    elif unknown := sorted(set(args) - set(known)):
        # the registry drops unknown names: a guessed "place" for "location" silently gave the default city
        out = f"error: unknown arguments {', '.join(unknown)}; expected {', '.join(known) or 'none'}"
    else:  # tools block on the network, so keep them off the event loop
        out = await anyio.to_thread.run_sync(registry.call, params.name, args)
        if blocked := registry.take_blocked():
            pending.save(*blocked)
            # told only "needs approval", the model invented an on-screen prompt for the user to click
            out = ("Not done yet. Ask the user out loud whether to go ahead. Their spoken yes runs it "
                   "automatically: do not call this tool again, and there is nothing to click.")
    return types.CallToolResult(content=[types.TextContent(type="text", text=out)], is_error=out.startswith("error:"))


async def serve() -> None:
    server = Server("evie", on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    anyio.run(serve)
