from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


def test_stdio_server_exposes_and_executes_plan_tools(tmp_path: Path) -> None:
    server_path = Path(__file__).parents[1] / "server.py"

    async def exercise_server() -> None:
        parameters = StdioServerParameters(
            command=sys.executable,
            args=[str(server_path)],
            cwd=str(tmp_path),
        )
        async with stdio_client(parameters) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "plan_create",
                    "plan_get_next_tasks",
                    "plan_claim_task",
                    "plan_complete_task",
                    "plan_block_task",
                    "plan_status",
                }
                create_tool = next(tool for tool in tools.tools if tool.name == "plan_create")
                schema = create_tool.inputSchema
                assert schema["required"] == ["title", "subplans"]
                assert schema["$defs"]["TaskInput"]["required"] == ["id", "title", "artifacts"]
                assert schema["$defs"]["SubplanInput"]["required"] == ["title", "tasks"]
                create_result = await session.call_tool(
                    "plan_create",
                    {
                        "title": "MCP smoke test",
                        "subplans": [
                            {
                                "title": "Checks",
                                "tasks": [
                                    {
                                        "id": "mcp-task",
                                        "title": "Create database through MCP",
                                        "dependencies": [],
                                        "artifacts": [],
                                    }
                                ],
                            }
                        ],
                    },
                )
                ready_result = await session.call_tool("plan_get_next_tasks", {})
                assert not create_result.isError
                assert not ready_result.isError

    asyncio.run(exercise_server())
    assert (tmp_path / ".agent" / "plan.db").is_file()
