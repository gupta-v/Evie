import anyio
import mcp_types as types

from evie import mcp_server


def test_only_exposed_read_tools_are_listed_and_callable():
    listed = anyio.run(mcp_server.list_tools, None, None).tools
    assert {t.name for t in listed} == mcp_server.EXPOSED
    assert all(t.annotations.read_only_hint for t in listed)

    async def call(name):
        return await mcp_server.call_tool(None, types.CallToolRequestParams(name=name, arguments={}))

    assert not anyio.run(call, "get_time").is_error
    assert anyio.run(call, "music_clear_queue").is_error  # registered in Evie, but not offered to Hermes
    wrong = anyio.run(lambda: mcp_server.call_tool(None, types.CallToolRequestParams(name="get_weather", arguments={"place": "Pune"})))
    assert wrong.is_error and "location" in wrong.content[0].text  # not silently the default city
