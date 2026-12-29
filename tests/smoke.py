"""Read-only MCP verification. Use environment variables, never command-line passwords."""

import asyncio
import base64
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def run():
    url = os.environ.get("MCP_URL", "http://127.0.0.1:8765/mcp")
    user, password = os.environ["XXL_USER"], os.environ["XXL_PASSWORD"]
    encoded = base64.b64encode(f"{user}:{password}".encode()).decode()
    for headers in (
        {"X-XXL-User": user, "X-XXL-Password": password},
        {"Authorization": f"Basic {encoded}"},
    ):
        async with (
            httpx.AsyncClient(
                headers=headers, follow_redirects=False, trust_env=False
            ) as client,
            streamable_http_client(url, http_client=client) as (
                read,
                write,
                _,
            ),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            tools = await session.list_tools()
            assert len(tools.tools) == 17
            for name in ("list_job_groups", "list_jobs", "monitor_job"):
                result = await session.call_tool(name, {})
                if result.isError:
                    raise RuntimeError(result.content[0].text)
                print(
                    name,
                    result.structuredContent.get(
                        "total", result.structuredContent.get("jobTotal")
                    ),
                )
                if name == "list_jobs" and result.structuredContent["records"]:
                    job_id = result.structuredContent["records"][0]["id"]
                    for detail, arg in (
                        ("get_job", "id"),
                        ("monitor_job_detail", "jobId"),
                    ):
                        res = await session.call_tool(detail, {arg: job_id})
                        if res.isError:
                            raise RuntimeError(res.content[0].text)
                        print(detail, "OK")


if __name__ == "__main__":
    asyncio.run(run())
