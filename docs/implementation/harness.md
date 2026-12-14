# Harness (Hermes)

How Hermes Agent is set up around Evie: what it may do, which tools it sees, where it runs. Setup commands: `docs/handbook/setup.md`. Decisions 25-30.

## What Hermes is here
- Agent harness that runs the model (Claude Sonnet 5.5, user's Claude Pro login), keeps sessions and memory, and runs tools.
- Serves Evie through its API server (`127.0.0.1:8642`, bearer key `API_SERVER_KEY` = Evie's `HERMES_API_KEY`).
- Same gateway process also runs the Telegram bot and cron.

## Tools Hermes has, per platform
| Platform | Built-in toolsets | MCP servers |
|---|---|---|
| `api_server` (Evie's voice) | web, memory, todo, session_search | `evie`, `playwright` |
| `telegram` (phone bot) | web, memory, todo, session_search, clarify | none (`no_mcp`) |
| `cron` | web, memory, todo, session_search, clarify | none (`no_mcp`) |

Off everywhere (checked with `hermes tools list --platform <p>`, 2026-12-14): terminal, file, code_execution, browser, delegation, connections, cronjob, skills, computer_use, vision, video, image_gen, kanban, a2a and others. `hermes tools list` still shows `evie` and `playwright` under telegram and cron; `no_mcp` keeps them off there. Evie checks `/v1/toolsets` at start and refuses to run if anything else is on ([brain.md](brain.md)).

## MCP servers
- `evie`: `.venv\Scripts\python.exe -m evie.mcp_server`, stdio, started by Hermes. Only the `EXPOSED` tools ([tools.md](tools.md)). Marked `trust untrusted`; `tool_search` off so all tools are listed.
- `playwright`: `npx @playwright/mcp@0.0.86 --isolated` driving a separate Brave profile. Only 13 tools allowed (navigate, back, snapshot, find, click, type, press key, select option, hover, tabs, wait for, handle dialog, close). No file upload, no JS eval.
- Limit: `/v1/toolsets` does not list MCP servers, so Evie's safety check cannot see a newly added one. Do not add others.
- Differs from decision 27 (local HTTP served by the running Evie): built as stdio started by Hermes, so writes cross processes through `core/pending.py` ([orchestration.md](orchestration.md)).

## Approvals
- Writes never run inside Hermes. The MCP server files the request; Evie asks out loud and runs it after a spoken yes.
- Hermes' own `approvals.mode` is still `smart` (plan H.9: set `manual`).

## Lifecycle
- Evie runs `hermes gateway ensure` when the API does not answer; the gateway keeps running after Evie closes (until sign-out or `hermes gateway stop`).
- After changing Evie's tools: `hermes gateway restart` (the MCP server is a child of the gateway).
- First ~30 s after a manual `hermes gateway run`, requests fail with `runtime_draining`.

## Not sandboxed
- Hermes runs as the user, not in a container (plan H.10). Safety rests on the toolset allowlist, `no_mcp` on phone and cron, and writes going through Evie.
- Hermes memory can store overheard speech (no wake word yet).
