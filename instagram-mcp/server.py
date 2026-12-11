"""Local MCP server for publishing to and reading from an Instagram professional account.

Works with both token types Meta hands out:
- Instagram user tokens ("IG..."), served from graph.instagram.com
- Facebook user/page tokens ("EAA..."), served from graph.facebook.com, where the
  Instagram account is found through the linked Facebook Page.
Local files are uploaded to Cloudinary first, because Instagram only accepts media
from public URLs.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv, set_key
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_PATH)

# httpx logs full request URLs at INFO, which would include the access token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

API_VERSION = os.getenv("IG_API_VERSION", "v23.0")

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif", ".bmp", ".tiff"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".avi", ".webm"}

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
PUBLISH = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True)

mcp = MCPServer(
    "instagram",
    instructions=(
        "Tools for the user's Instagram business account. publish_* tools post publicly: "
        "always show the user the exact caption and media and get an explicit yes first."
    ),
)

_user_id_cache: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _token() -> str:
    token = os.getenv("IG_ACCESS_TOKEN", "").strip()
    if not token:
        raise ToolError(
            "IG_ACCESS_TOKEN is not set. In the instagram-mcp folder run "
            "`uv run python setup.py` to add it (see README.md)."
        )
    return token


def _is_facebook_token(token: str) -> bool:
    return not token.startswith("IG")


def _graph() -> str:
    host = "graph.facebook.com" if _is_facebook_token(_token()) else "graph.instagram.com"
    return f"https://{host}/{API_VERSION}"


def _raise_for_graph_error(resp: httpx.Response) -> dict:
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.is_error or "error" in body:
        err = body.get("error", {})
        msg = err.get("error_user_msg") or err.get("message") or resp.text[:300]
        code = err.get("code", resp.status_code)
        raise ToolError(f"Instagram API error ({code}): {msg}")
    return body


async def _graph_get(path: str, params: dict | None = None) -> dict:
    params = {**(params or {}), "access_token": _token()}
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(f"{_graph()}/{path.lstrip('/')}", params=params)
    return _raise_for_graph_error(resp)


async def _graph_post(path: str, data: dict) -> dict:
    data = {**data, "access_token": _token()}
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(f"{_graph()}/{path.lstrip('/')}", data=data)
    return _raise_for_graph_error(resp)


async def _user_id() -> str:
    """The Instagram professional account ID used in publishing endpoints."""
    global _user_id_cache
    if _user_id_cache:
        return _user_id_cache
    env_id = os.getenv("IG_USER_ID", "").strip()
    if env_id:
        _user_id_cache = env_id
        return env_id
    if _is_facebook_token(_token()):
        pages = await _graph_get(
            "me/accounts", {"fields": "name,instagram_business_account{id,username}"}
        )
        for page in pages.get("data", []):
            ig = page.get("instagram_business_account")
            if ig:
                _user_id_cache = str(ig["id"])
                return _user_id_cache
        raise ToolError(
            "This Facebook token can't see an Instagram business account. Link the "
            "Instagram account to a Facebook Page and grant that Page when creating the token."
        )
    me = await _graph_get("me", {"fields": "user_id"})
    _user_id_cache = str(me.get("user_id") or me["id"])
    return _user_id_cache


def _is_url(value: str) -> bool:
    return value.startswith("https://") or value.startswith("http://")


async def _cloudinary_upload(path: Path) -> tuple[str, str]:
    """Upload a local file to Cloudinary. Returns (public_url, 'image'|'video')."""
    cloud = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    key = os.getenv("CLOUDINARY_API_KEY", "").strip()
    secret = os.getenv("CLOUDINARY_API_SECRET", "").strip()
    if not (cloud and key and secret):
        raise ToolError(
            "Local files need Cloudinary to get a public URL. Set CLOUDINARY_CLOUD_NAME, "
            "CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET in .env, or pass an https:// URL."
        )

    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        kind = "image"
    elif ext in VIDEO_EXTS:
        kind = "video"
    else:
        raise ToolError(f"Unsupported file type: {ext}")

    folder = os.getenv("CLOUDINARY_FOLDER", "umbrella").strip()
    timestamp = str(int(time.time()))
    to_sign = f"folder={folder}&timestamp={timestamp}{secret}"
    signature = hashlib.sha1(to_sign.encode()).hexdigest()

    async with httpx.AsyncClient(timeout=600) as client:
        with path.open("rb") as fh:
            resp = await client.post(
                f"https://api.cloudinary.com/v1_1/{cloud}/{kind}/upload",
                data={
                    "api_key": key,
                    "timestamp": timestamp,
                    "folder": folder,
                    "signature": signature,
                },
                files={"file": (path.name, fh)},
            )
    body = resp.json()
    if resp.is_error or "error" in body:
        raise ToolError(f"Cloudinary upload failed: {body.get('error', {}).get('message', resp.text[:300])}")

    url: str = body["secure_url"]
    # Files that are already JPEG / MP4 are served as the original upload, untouched,
    # so Instagram gets full quality. Other formats are converted on delivery by
    # changing the extension; images are converted at maximum JPEG quality.
    if ext in {".jpg", ".jpeg", ".mp4"}:
        return url, kind
    base, _, _ = url.rpartition(".")
    if kind == "image":
        return f"{base.replace('/upload/', '/upload/q_100/', 1)}.jpg", kind
    return f"{base.replace('/upload/', '/upload/q_auto:best/', 1)}.mp4", kind


async def _resolve_media(source: str) -> tuple[str, str]:
    """Turn a local path or URL into (public_url, 'image'|'video')."""
    if _is_url(source):
        ext = Path(source.split("?")[0]).suffix.lower()
        return source, "video" if ext in VIDEO_EXTS else "image"
    path = Path(source).expanduser()
    if not path.is_file():
        raise ToolError(f"File not found: {path}")
    return await _cloudinary_upload(path)


async def _wait_until_ready(container_id: str, timeout_s: int = 600) -> None:
    """Poll a media container until Instagram finishes processing it."""
    deadline = time.monotonic() + timeout_s
    delay = 2.0
    while True:
        info = await _graph_get(container_id, {"fields": "status_code,status"})
        status = info.get("status_code")
        if status in ("FINISHED", "PUBLISHED"):
            return
        if status in ("ERROR", "EXPIRED"):
            raise ToolError(f"Instagram could not process the media: {info.get('status', status)}")
        if time.monotonic() > deadline:
            raise ToolError(f"Timed out waiting for media container {container_id} (last status: {status})")
        await asyncio.sleep(delay)
        delay = min(delay * 1.5, 15)


async def _publish_container(container_id: str) -> dict:
    uid = await _user_id()
    await _wait_until_ready(container_id)
    published = await _graph_post(f"{uid}/media_publish", {"creation_id": container_id})
    media_id = published["id"]
    info = await _graph_get(media_id, {"fields": "id,permalink,timestamp,media_type"})
    return info


# ---------------------------------------------------------------------------
# Read-only tools
# ---------------------------------------------------------------------------

@mcp.tool(annotations=READ_ONLY)
async def get_account_info() -> dict:
    """Show the connected Instagram account: username, type, followers, post count."""
    if _is_facebook_token(_token()):
        uid = await _user_id()
        return await _graph_get(
            uid,
            {"fields": "id,username,name,followers_count,follows_count,media_count,profile_picture_url"},
        )
    return await _graph_get(
        "me",
        {
            "fields": "user_id,username,name,account_type,followers_count,follows_count,media_count,profile_picture_url",
        },
    )


@mcp.tool(annotations=READ_ONLY)
async def list_recent_posts(limit: int = 10) -> list[dict]:
    """List the account's most recent posts with captions, links, likes and comment counts."""
    uid = await _user_id()
    data = await _graph_get(
        f"{uid}/media",
        {
            "fields": "id,caption,media_type,permalink,timestamp,like_count,comments_count",
            "limit": max(1, min(limit, 50)),
        },
    )
    return data.get("data", [])


@mcp.tool(annotations=READ_ONLY)
async def get_post_insights(
    media_id: str,
    metrics: str = "views,reach,likes,comments,shares,saved,total_interactions",
) -> dict:
    """Get performance numbers for one post (use an id from list_recent_posts).

    metrics: comma-separated Instagram media insight metrics.
    """
    data = await _graph_get(f"{media_id}/insights", {"metric": metrics})
    return {m["name"]: (m.get("values") or [{}])[0].get("value", m.get("total_value", {}).get("value"))
            for m in data.get("data", [])}


@mcp.tool(annotations=READ_ONLY)
async def get_account_insights(
    days: int = 7,
    metrics: str = "reach,views,accounts_engaged,total_interactions",
) -> dict:
    """Get account-level totals (reach, views, engagement) for the last N days (max 30)."""
    uid = await _user_id()
    days = max(1, min(days, 30))
    until = int(time.time())
    since = until - days * 86400
    data = await _graph_get(
        f"{uid}/insights",
        {
            "metric": metrics,
            "period": "day",
            "metric_type": "total_value",
            "since": since,
            "until": until,
        },
    )
    return {
        "days": days,
        **{m["name"]: m.get("total_value", {}).get("value") for m in data.get("data", [])},
    }


@mcp.tool(annotations=READ_ONLY)
async def get_publishing_limit() -> dict:
    """Show how many API posts were published in the last 24 hours and the daily limit."""
    uid = await _user_id()
    data = await _graph_get(f"{uid}/content_publishing_limit", {"fields": "config,quota_usage"})
    return (data.get("data") or [{}])[0]


# ---------------------------------------------------------------------------
# Upload / publish tools
# ---------------------------------------------------------------------------

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True))
async def upload_media(file_path: str) -> dict:
    """Upload a local image or video to Cloudinary and return its public URL.

    Does not post anything to Instagram. Useful to preview the converted file first.
    """
    url, kind = await _cloudinary_upload(Path(file_path).expanduser())
    return {"url": url, "type": kind}


@mcp.tool(annotations=PUBLISH)
async def publish_photo(image: str, caption: str = "") -> dict:
    """PUBLICLY post a single photo to Instagram. Confirm caption and image with the user first.

    image: local file path or public https URL (JPEG preferred).
    """
    url, kind = await _resolve_media(image)
    if kind != "image":
        raise ToolError("publish_photo needs an image. Use publish_reel for video.")
    uid = await _user_id()
    container = await _graph_post(f"{uid}/media", {"image_url": url, "caption": caption})
    return await _publish_container(container["id"])


@mcp.tool(annotations=PUBLISH)
async def publish_carousel(items: list[str], caption: str = "") -> dict:
    """PUBLICLY post a carousel (2–10 photos/videos) to Instagram. Confirm with the user first.

    items: local file paths or public https URLs, in display order.
    """
    if not 2 <= len(items) <= 10:
        raise ToolError("A carousel needs between 2 and 10 items.")
    uid = await _user_id()
    child_ids: list[str] = []
    for item in items:
        url, kind = await _resolve_media(item)
        payload = {"is_carousel_item": "true"}
        if kind == "video":
            payload.update(media_type="VIDEO", video_url=url)
        else:
            payload["image_url"] = url
        child = await _graph_post(f"{uid}/media", payload)
        await _wait_until_ready(child["id"])
        child_ids.append(child["id"])

    parent = await _graph_post(
        f"{uid}/media",
        {"media_type": "CAROUSEL", "children": ",".join(child_ids), "caption": caption},
    )
    return await _publish_container(parent["id"])


@mcp.tool(annotations=PUBLISH)
async def publish_reel(video: str, caption: str = "", share_to_feed: bool = True) -> dict:
    """PUBLICLY post a Reel to Instagram. Confirm with the user first.

    video: local file path or public https URL (MP4, H.264, 3–90 seconds, 9:16 recommended).
    Processing can take a few minutes.
    """
    url, kind = await _resolve_media(video)
    if kind != "video":
        raise ToolError("publish_reel needs a video file.")
    uid = await _user_id()
    container = await _graph_post(
        f"{uid}/media",
        {
            "media_type": "REELS",
            "video_url": url,
            "caption": caption,
            "share_to_feed": "true" if share_to_feed else "false",
        },
    )
    return await _publish_container(container["id"])


@mcp.tool(annotations=PUBLISH)
async def publish_story(media: str) -> dict:
    """PUBLICLY post a photo or video to the account's Story (visible 24 hours). Confirm with the user first.

    media: local file path or public https URL. Image (JPEG) or video (MP4, up to 60 seconds,
    9:16 recommended). Stories have no caption.
    """
    url, kind = await _resolve_media(media)
    uid = await _user_id()
    payload = {"media_type": "STORIES"}
    if kind == "video":
        payload["video_url"] = url
    else:
        payload["image_url"] = url
    container = await _graph_post(f"{uid}/media", payload)
    return await _publish_container(container["id"])


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True))
async def delete_post(media_id: str) -> dict:
    """PERMANENTLY delete one of the account's posts (use an id from list_recent_posts).

    This cannot be undone. Confirm with the user first, naming the exact post.
    """
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.delete(f"{_graph()}/{media_id}", params={"access_token": _token()})
    body = _raise_for_graph_error(resp)
    return {"deleted": bool(body.get("success", True)), "media_id": media_id}


# ---------------------------------------------------------------------------
# Token maintenance
# ---------------------------------------------------------------------------

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True))
async def refresh_access_token() -> dict:
    """Extend the long-lived access token by ~60 days and save it to .env.

    The token must be at least 24 hours old and not yet expired.
    """
    if _is_facebook_token(_token()):
        raise ToolError(
            "This is a Facebook token; it can't be refreshed here. Generate a new one in the "
            "Meta app dashboard and run setup.py again."
        )
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(
            "https://graph.instagram.com/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": _token()},
        )
    body = _raise_for_graph_error(resp)
    new_token = body["access_token"]
    if not ENV_PATH.exists():
        ENV_PATH.touch(mode=0o600)
    set_key(str(ENV_PATH), "IG_ACCESS_TOKEN", new_token)
    os.environ["IG_ACCESS_TOKEN"] = new_token
    return {"refreshed": True, "expires_in_days": round(body.get("expires_in", 0) / 86400)}


if __name__ == "__main__":
    mcp.run()
