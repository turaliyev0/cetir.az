"""Offline MCP handshake/tools-list smoke check; launches the configured stdio command."""
import asyncio
import json
import os
from pathlib import Path
import shutil

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

EXPECTED = {
    "get_account_info", "list_recent_videos", "get_creator_info", "publish_video",
    "upload_video_draft", "publish_photos", "get_post_status", "refresh_access_token",
}


async def main():
    folder = Path(__file__).resolve().parents[1]
    env = {key: value for key, value in os.environ.items() if not key.startswith("TIKTOK_")}
    params = StdioServerParameters(
        command=shutil.which("uv") or "uv",
        args=["run", "--directory", str(folder), "python", "server.py"],
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=20) as session:
            await session.initialize()
            result = await session.list_tools()
            tools = sorted(tool.name for tool in result.tools)
            assert set(tools) == EXPECTED, tools
            print(json.dumps({"tool_count": len(tools), "tools": tools}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
