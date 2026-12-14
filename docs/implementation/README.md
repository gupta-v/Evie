# Implementation

How the built parts work, as they are in the code today. Plans live in `docs/roadmap/` (roadmap, plan, todo). Each part has an **Idea** (why it is built this way), **How it works** (the steps, with the real numbers from the code) and **Limits**. Update a page here when the code it describes changes.

| Page | Covers |
|---|---|
| [orchestration.md](orchestration.md) | Processes, who starts whom, how they talk, failure handling |
| [harness.md](harness.md) | Hermes as the harness: toolsets per platform, MCP servers, approvals, lifecycle |
| [turn.md](turn.md) | One turn end to end: input, router, agent, approval, reply |
| [tools.md](tools.md) | Tool contract, registry, every tool with its risk, MCP server for Hermes |
| [brain.md](brain.md) | Providers: Hermes, Gemini, Anthropic |
| [voice.md](voice.md) | Mic, loudness gate, speech-to-text, text-to-speech |
| [music.md](music.md) | termusic over gRPC, library, online search, ducking |
| [web.md](web.md) | Web search, weather, Wikipedia, time |
| [system.md](system.md) | Apps, browser, files, clipboard, phone, Claude Code |
