"""Start the real server over stdio and check it lists its tools."""

import json
import sys

import anyio
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

EXPECTED = {
    "auth_status", "get_my_channel", "update_channel_details", "set_channel_banner",
    "list_my_videos", "upload_video", "update_video", "set_video_thumbnail",
    "list_playlists", "create_playlist", "add_video_to_playlist", "upload_caption",
    "list_comments", "reply_to_comment", "get_analytics",
}


def test_server_lists_tools_and_reports_not_logged_in(tmp_path):
    async def go():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "youtube_mcp.cli"],
            env={"YOUTUBE_MCP_DIR": str(tmp_path), "PATH": ""})
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {t.name: t for t in (await session.list_tools()).tools}
                assert set(tools) == EXPECTED
                assert tools["list_my_videos"].annotations.read_only_hint is True
                assert tools["upload_video"].annotations.read_only_hint is False

                status = await session.call_tool("auth_status", {})
                info = json.loads(status.content[0].text)
                assert info["loggedIn"] is False and info["clientSecretFound"] is False

                res = await session.call_tool("get_my_channel", {})
                assert res.is_error
                assert "youtube-mcp auth" in res.content[0].text
    anyio.run(go)
