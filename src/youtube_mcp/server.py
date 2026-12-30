"""MCP server exposing YouTube channel management tools."""

from __future__ import annotations

import json
from typing import Any, Callable

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import auth, youtube

mcp = MCPServer(
    name="youtube",
    instructions=(
        "Manage the signed-in user's own YouTube channel with the official YouTube APIs. "
        "Before any tool that changes the channel or posts publicly (anything not read-only), "
        "show the user the exact change and get their explicit approval. "
        "The API cannot change the channel name or profile picture: those are done in YouTube Studio. "
        "Videos uploaded from an unaudited Google Cloud project may be locked to private by YouTube."
    ),
)

READ = ToolAnnotations(read_only_hint=True, open_world_hint=True)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)
PUBLIC_WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True)

_clients: dict[str, Any] = {}


def _yt():
    if "yt" not in _clients:
        _clients["yt"] = build("youtube", "v3", credentials=auth.load_credentials(),
                               cache_discovery=False)
    return _clients["yt"]


def _ya():
    if "ya" not in _clients:
        _clients["ya"] = build("youtubeAnalytics", "v2", credentials=auth.load_credentials(),
                               cache_discovery=False)
    return _clients["ya"]


def _run(fn: Callable[[], Any]) -> str:
    """Run an API call and turn Google errors into readable tool errors."""
    try:
        return json.dumps(fn(), ensure_ascii=False, indent=2)
    except auth.NotLoggedInError as e:
        raise ToolError(str(e)) from e
    except HttpError as e:
        try:
            err = json.loads(e.content)["error"]
            reasons = ", ".join(x.get("reason", "") for x in err.get("errors", []))
            msg = f"YouTube API error {err.get('code')}: {err.get('message')}" + (f" ({reasons})" if reasons else "")
        except Exception:
            msg = f"YouTube API error: {e}"
        if "quotaExceeded" in msg:
            msg += " The daily quota (10,000 units) resets at midnight Pacific time."
        raise ToolError(msg) from e
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        raise ToolError(str(e)) from e


# ---------- account ----------

@mcp.tool(annotations=READ)
def auth_status() -> str:
    """Check whether the server is logged in to YouTube and where its credentials live."""
    def go():
        info: dict[str, Any] = {
            "configDir": str(auth.config_dir()),
            "clientSecretFound": auth.client_secret_path().exists(),
            "loggedIn": auth.token_path().exists(),
        }
        if info["loggedIn"]:
            ch = youtube.get_my_channel(_yt())
            info["channel"] = {"id": ch["id"], "title": ch["snippet"]["title"],
                               "handle": ch["snippet"].get("customUrl")}
        else:
            info["next"] = "Run `youtube-mcp auth` in a terminal to sign in."
        return info
    return _run(go)


# ---------- channel ----------

@mcp.tool(annotations=READ)
def get_my_channel() -> str:
    """Get your channel's details: title, handle, description, keywords, stats, banner and status."""
    return _run(lambda: youtube.get_my_channel(_yt()))


@mcp.tool(annotations=WRITE)
def update_channel_details(description: str | None = None, keywords: str | None = None,
                           country: str | None = None, default_language: str | None = None,
                           trailer_video_id: str | None = None) -> str:
    """Change your channel's description, keywords, country, default language or trailer.

    Only the fields you pass change. keywords is one space-separated string; put
    multi-word keywords in double quotes. country is a 2-letter code like "UZ".
    The channel name cannot be changed through the API. Quota: 50.
    """
    return _run(lambda: youtube.update_channel_details(
        _yt(), description=description, keywords=keywords, country=country,
        default_language=default_language, trailer_video_id=trailer_video_id))


@mcp.tool(annotations=WRITE)
def set_channel_banner(image_path: str) -> str:
    """Upload a local image as your channel banner.

    JPEG or PNG, 16:9, at least 2048x1152 (2560x1440 recommended), at most 6 MB.
    Quota: 100.
    """
    return _run(lambda: youtube.set_channel_banner(_yt(), image_path))


# ---------- videos ----------

@mcp.tool(annotations=READ)
def list_my_videos(max_results: int = 25) -> str:
    """List your most recent uploads (up to 50) with privacy, views, likes and comments."""
    return _run(lambda: youtube.list_my_videos(_yt(), max_results))


@mcp.tool(annotations=PUBLIC_WRITE)
def upload_video(file_path: str, title: str, description: str = "",
                 tags: list[str] | None = None, privacy: str = "private",
                 category_id: str = "22", publish_at: str | None = None,
                 made_for_kids: bool = False) -> str:
    """Upload a local video file to your channel.

    privacy: private (default), unlisted or public. To schedule, use privacy
    "private" and publish_at as a UTC ISO 8601 time, e.g. "2027-01-05T15:00:00Z".
    category_id: 22 People & Blogs, 27 Education, 28 Science & Technology,
    24 Entertainment, 20 Gaming, 10 Music. Quota: 1600 (about 6 uploads a day).
    Note: YouTube may lock uploads from an unaudited Google Cloud project to private.
    """
    return _run(lambda: youtube.upload_video(
        _yt(), file_path, title, description, tags, privacy, category_id, publish_at, made_for_kids))


@mcp.tool(annotations=PUBLIC_WRITE)
def update_video(video_id: str, title: str | None = None, description: str | None = None,
                 tags: list[str] | None = None, category_id: str | None = None,
                 privacy: str | None = None, publish_at: str | None = None,
                 made_for_kids: bool | None = None) -> str:
    """Change a video's title, description, tags, category, privacy or scheduled time.

    Only the fields you pass change. tags replaces the whole tag list. Quota: 50.
    """
    return _run(lambda: youtube.update_video(
        _yt(), video_id, title=title, description=description, tags=tags,
        category_id=category_id, privacy=privacy, publish_at=publish_at,
        made_for_kids=made_for_kids))


@mcp.tool(annotations=WRITE)
def set_video_thumbnail(video_id: str, image_path: str) -> str:
    """Set a custom thumbnail from a local JPEG or PNG (max 2 MB, 1280x720 recommended).

    The channel must be phone-verified for custom thumbnails. Quota: 50.
    """
    return _run(lambda: youtube.set_video_thumbnail(_yt(), video_id, image_path))


# ---------- playlists ----------

@mcp.tool(annotations=READ)
def list_playlists(max_results: int = 25) -> str:
    """List your playlists."""
    return _run(lambda: youtube.list_playlists(_yt(), max_results))


@mcp.tool(annotations=WRITE)
def create_playlist(title: str, description: str = "", privacy: str = "public") -> str:
    """Create a playlist. Quota: 50."""
    return _run(lambda: youtube.create_playlist(_yt(), title, description, privacy))


@mcp.tool(annotations=WRITE)
def add_video_to_playlist(playlist_id: str, video_id: str) -> str:
    """Add a video to one of your playlists. Quota: 50."""
    return _run(lambda: youtube.add_video_to_playlist(_yt(), playlist_id, video_id))


# ---------- captions ----------

@mcp.tool(annotations=WRITE)
def upload_caption(video_id: str, file_path: str, language: str, name: str = "") -> str:
    """Upload a subtitle file (.srt, .vtt or .sbv) to a video.

    language is a code like "uz", "en" or "ru". Quota: 400.
    """
    return _run(lambda: youtube.upload_caption(_yt(), video_id, file_path, language, name))


# ---------- comments ----------

@mcp.tool(annotations=READ)
def list_comments(video_id: str, max_results: int = 20) -> str:
    """List the newest top-level comments on a video."""
    return _run(lambda: youtube.list_comments(_yt(), video_id, max_results))


@mcp.tool(annotations=PUBLIC_WRITE)
def reply_to_comment(parent_comment_id: str, text: str) -> str:
    """Post a public reply to a comment, as your channel. Quota: 50."""
    return _run(lambda: youtube.reply_to_comment(_yt(), parent_comment_id, text))


# ---------- analytics ----------

@mcp.tool(annotations=READ)
def get_analytics(start_date: str, end_date: str,
                  metrics: str = "views,estimatedMinutesWatched,averageViewDuration,subscribersGained,subscribersLost,likes,comments",
                  dimensions: str | None = None, video_id: str | None = None,
                  max_results: int | None = None, sort: str | None = None) -> str:
    """Query YouTube Analytics for your channel, or one video with video_id.

    Dates are YYYY-MM-DD. Useful dimensions: "day", "video" (with sort "-views"
    and max_results), "country", "insightTrafficSourceType", "ageGroup,gender".
    Data usually lags by 1-3 days.
    """
    return _run(lambda: youtube.get_analytics(_ya(), start_date, end_date, metrics,
                                              dimensions, video_id, max_results, sort))
