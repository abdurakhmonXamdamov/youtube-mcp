"""YouTube Data API v3 and YouTube Analytics API v2 operations.

Every function takes the API client(s) as arguments so they can be tested with fakes.
Quota costs (from Google's docs) are noted on calls that write.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from googleapiclient.http import MediaFileUpload

PRIVACY = {"public", "unlisted", "private"}
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
VIDEO_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".m4v": "video/x-m4v",
               ".webm": "video/webm", ".mkv": "video/x-matroska", ".avi": "video/x-msvideo"}
CAPTION_TYPES = {".srt": "application/octet-stream", ".vtt": "text/vtt", ".sbv": "text/plain"}

BANNER_MAX_BYTES = 6 * 1024 * 1024
THUMBNAIL_MAX_BYTES = 2 * 1024 * 1024


# ---------- helpers ----------

def _file(path: str, allowed: dict[str, str], max_bytes: int | None = None) -> tuple[Path, str]:
    p = Path(path).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    mime = allowed.get(p.suffix.lower())
    if mime is None:
        raise ValueError(f"{p.name}: unsupported type. Allowed: {', '.join(sorted(allowed))}")
    if max_bytes is not None and p.stat().st_size > max_bytes:
        raise ValueError(f"{p.name} is {p.stat().st_size / 1e6:.1f} MB; the limit is {max_bytes / 1e6:.0f} MB.")
    return p, mime


def _check_privacy(privacy: str | None) -> None:
    if privacy is not None and privacy not in PRIVACY:
        raise ValueError(f"privacy must be one of {sorted(PRIVACY)}")


def merge_channel_branding(current: dict[str, Any], *, description: str | None = None,
                           keywords: str | None = None, country: str | None = None,
                           default_language: str | None = None,
                           trailer_video_id: str | None = None) -> dict[str, Any]:
    """Return a brandingSettings body with only the given fields changed.

    The API rejects changes to brandingSettings.channel.title, so the current
    title is always sent back unchanged.
    """
    channel = dict(current.get("channel", {}))
    for key, value in (("description", description), ("keywords", keywords),
                       ("country", country), ("defaultLanguage", default_language),
                       ("unsubscribedTrailer", trailer_video_id)):
        if value is not None:
            channel[key] = value
    return {"channel": channel}


def merge_video(current: dict[str, Any], *, title: str | None = None,
                description: str | None = None, tags: list[str] | None = None,
                category_id: str | None = None, privacy: str | None = None,
                publish_at: str | None = None, made_for_kids: bool | None = None) -> dict[str, Any]:
    """Build a videos.update body from the current video, changing only given fields."""
    _check_privacy(privacy)
    snippet = current["snippet"]
    body_snippet = {
        "title": title if title is not None else snippet["title"],
        "description": description if description is not None else snippet.get("description", ""),
        "categoryId": category_id or snippet["categoryId"],
        "tags": tags if tags is not None else snippet.get("tags", []),
    }
    for key in ("defaultLanguage", "defaultAudioLanguage"):
        if key in snippet:
            body_snippet[key] = snippet[key]

    status = current.get("status", {})
    body_status: dict[str, Any] = {
        "privacyStatus": privacy or status.get("privacyStatus", "private"),
        "selfDeclaredMadeForKids": made_for_kids if made_for_kids is not None
        else status.get("selfDeclaredMadeForKids", status.get("madeForKids", False)),
    }
    if publish_at:
        if body_status["privacyStatus"] != "private":
            raise ValueError("To schedule with publish_at, privacy must be 'private'.")
        body_status["publishAt"] = publish_at
    elif status.get("publishAt") and privacy in (None, "private"):
        body_status["publishAt"] = status["publishAt"]
    return {"id": current["id"], "snippet": body_snippet, "status": body_status}


# ---------- channel ----------

def get_my_channel(yt) -> dict[str, Any]:
    resp = yt.channels().list(
        part="snippet,statistics,brandingSettings,contentDetails,status", mine=True
    ).execute()
    items = resp.get("items", [])
    if not items:
        raise RuntimeError("This Google account has no YouTube channel.")
    return items[0]


def update_channel_details(yt, **changes) -> dict[str, Any]:
    """channels.update on brandingSettings (quota: 50)."""
    channel = get_my_channel(yt)
    body = {"id": channel["id"],
            "brandingSettings": merge_channel_branding(channel.get("brandingSettings", {}), **changes)}
    return yt.channels().update(part="brandingSettings", body=body).execute()


def set_channel_banner(yt, image_path: str) -> dict[str, Any]:
    """Upload a banner (channelBanners.insert, quota 50) and apply it (channels.update, quota 50).

    Google requires 16:9, at least 2048x1152 (2560x1440 recommended), at most 6 MB.
    """
    p, mime = _file(image_path, IMAGE_TYPES, BANNER_MAX_BYTES)
    banner = yt.channelBanners().insert(media_body=MediaFileUpload(str(p), mimetype=mime)).execute()
    channel = get_my_channel(yt)
    branding = merge_channel_branding(channel.get("brandingSettings", {}))
    branding["image"] = {"bannerExternalUrl": banner["url"]}
    yt.channels().update(part="brandingSettings",
                         body={"id": channel["id"], "brandingSettings": branding}).execute()
    return {"bannerUrl": banner["url"], "channelId": channel["id"]}


# ---------- videos ----------

def list_my_videos(yt, max_results: int = 25) -> list[dict[str, Any]]:
    uploads = get_my_channel(yt)["contentDetails"]["relatedPlaylists"]["uploads"]
    items = yt.playlistItems().list(part="contentDetails", playlistId=uploads,
                                    maxResults=min(max_results, 50)).execute().get("items", [])
    ids = [i["contentDetails"]["videoId"] for i in items]
    if not ids:
        return []
    videos = yt.videos().list(part="snippet,statistics,status,contentDetails",
                              id=",".join(ids)).execute().get("items", [])
    return [{
        "id": v["id"],
        "title": v["snippet"]["title"],
        "publishedAt": v["snippet"].get("publishedAt"),
        "privacy": v["status"].get("privacyStatus"),
        "publishAt": v["status"].get("publishAt"),
        "duration": v["contentDetails"].get("duration"),
        "views": v.get("statistics", {}).get("viewCount"),
        "likes": v.get("statistics", {}).get("likeCount"),
        "comments": v.get("statistics", {}).get("commentCount"),
        "url": f"https://youtu.be/{v['id']}",
    } for v in videos]


def upload_video(yt, file_path: str, title: str, description: str = "",
                 tags: list[str] | None = None, privacy: str = "private",
                 category_id: str = "22", publish_at: str | None = None,
                 made_for_kids: bool = False) -> dict[str, Any]:
    """videos.insert with a resumable upload (quota: 1600, so about 6 uploads a day)."""
    _check_privacy(privacy)
    if publish_at and privacy != "private":
        raise ValueError("To schedule with publish_at, privacy must be 'private'.")
    p, mime = _file(file_path, VIDEO_TYPES)
    status: dict[str, Any] = {"privacyStatus": privacy, "selfDeclaredMadeForKids": made_for_kids}
    if publish_at:
        status["publishAt"] = publish_at
    body = {"snippet": {"title": title, "description": description, "tags": tags or [],
                        "categoryId": category_id},
            "status": status}
    media = MediaFileUpload(str(p), mimetype=mime, chunksize=8 * 1024 * 1024, resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    return {"id": response["id"], "url": f"https://youtu.be/{response['id']}",
            "privacy": response["status"]["privacyStatus"]}


def update_video(yt, video_id: str, **changes) -> dict[str, Any]:
    """videos.update on snippet and status (quota: 50)."""
    items = yt.videos().list(part="snippet,status", id=video_id).execute().get("items", [])
    if not items:
        raise RuntimeError(f"No video {video_id} on this channel.")
    body = merge_video(items[0], **changes)
    resp = yt.videos().update(part="snippet,status", body=body).execute()
    return {"id": resp["id"], "title": resp["snippet"]["title"],
            "privacy": resp["status"]["privacyStatus"], "publishAt": resp["status"].get("publishAt")}


def set_video_thumbnail(yt, video_id: str, image_path: str) -> dict[str, Any]:
    """thumbnails.set (quota: 50). The channel must be phone-verified for custom thumbnails."""
    p, mime = _file(image_path, IMAGE_TYPES, THUMBNAIL_MAX_BYTES)
    resp = yt.thumbnails().set(videoId=video_id,
                               media_body=MediaFileUpload(str(p), mimetype=mime)).execute()
    return {"videoId": video_id, "thumbnails": resp.get("items", [{}])[0]}


# ---------- playlists ----------

def list_playlists(yt, max_results: int = 25) -> list[dict[str, Any]]:
    items = yt.playlists().list(part="snippet,status,contentDetails", mine=True,
                                maxResults=min(max_results, 50)).execute().get("items", [])
    return [{"id": p["id"], "title": p["snippet"]["title"],
             "privacy": p["status"]["privacyStatus"],
             "videos": p["contentDetails"]["itemCount"]} for p in items]


def create_playlist(yt, title: str, description: str = "", privacy: str = "public") -> dict[str, Any]:
    """playlists.insert (quota: 50)."""
    _check_privacy(privacy)
    resp = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": title, "description": description},
        "status": {"privacyStatus": privacy}}).execute()
    return {"id": resp["id"], "title": resp["snippet"]["title"]}


def add_video_to_playlist(yt, playlist_id: str, video_id: str) -> dict[str, Any]:
    """playlistItems.insert (quota: 50)."""
    resp = yt.playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": playlist_id,
        "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
    return {"playlistItemId": resp["id"], "playlistId": playlist_id, "videoId": video_id}


# ---------- captions ----------

def upload_caption(yt, video_id: str, file_path: str, language: str, name: str = "") -> dict[str, Any]:
    """captions.insert (quota: 400)."""
    p, mime = _file(file_path, CAPTION_TYPES)
    resp = yt.captions().insert(
        part="snippet",
        body={"snippet": {"videoId": video_id, "language": language, "name": name, "isDraft": False}},
        media_body=MediaFileUpload(str(p), mimetype=mime)).execute()
    return {"captionId": resp["id"], "language": language}


# ---------- comments ----------

def list_comments(yt, video_id: str, max_results: int = 20) -> list[dict[str, Any]]:
    items = yt.commentThreads().list(part="snippet", videoId=video_id, order="time",
                                     maxResults=min(max_results, 100),
                                     textFormat="plainText").execute().get("items", [])
    out = []
    for t in items:
        top = t["snippet"]["topLevelComment"]
        s = top["snippet"]
        out.append({"commentId": top["id"], "author": s.get("authorDisplayName"),
                    "text": s.get("textDisplay"), "likes": s.get("likeCount"),
                    "publishedAt": s.get("publishedAt"),
                    "replies": t["snippet"].get("totalReplyCount", 0)})
    return out


def reply_to_comment(yt, parent_comment_id: str, text: str) -> dict[str, Any]:
    """comments.insert (quota: 50). Posts publicly."""
    resp = yt.comments().insert(part="snippet", body={
        "snippet": {"parentId": parent_comment_id, "textOriginal": text}}).execute()
    return {"replyId": resp["id"]}


# ---------- analytics ----------

def get_analytics(ya, start_date: str, end_date: str,
                  metrics: str = "views,estimatedMinutesWatched,averageViewDuration,subscribersGained,subscribersLost,likes,comments",
                  dimensions: str | None = None, video_id: str | None = None,
                  max_results: int | None = None, sort: str | None = None) -> dict[str, Any]:
    """YouTube Analytics reports.query for your own channel (or one of its videos)."""
    params: dict[str, Any] = {"ids": "channel==MINE", "startDate": start_date,
                              "endDate": end_date, "metrics": metrics}
    if dimensions:
        params["dimensions"] = dimensions
    if video_id:
        params["filters"] = f"video=={video_id}"
    if max_results:
        params["maxResults"] = max_results
    if sort:
        params["sort"] = sort
    resp = ya.reports().query(**params).execute()
    headers = [h["name"] for h in resp.get("columnHeaders", [])]
    return {"columns": headers, "rows": resp.get("rows", [])}
