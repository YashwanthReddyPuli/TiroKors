"""Run inside the disposable Compose backend to exercise real MCP stdio."""

import asyncio
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
        env={"DATABASE_URL": os.environ["DATABASE_URL"]},
    )
    async with (
        stdio_client(server) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        tools = await session.list_tools()
        assert {t.name for t in tools.tools} == {
            "internships",
            "application_counts",
            "due_followups",
        }
        for tool in tools.tools:
            result = await session.call_tool(tool.name, {})
            assert not result.isError
            if tool.name == "internships":
                assert "Synthetic CI" in str(result.content)


asyncio.run(check())
