"""Local MCP server for the çətir.az TikTok account.

Official Login Kit v2, Display API and Content Posting API. Local MP4 files go
straight to TikTok; photos require public URLs owned by the developer app.
"""

from __future__ import annotations

import asyncio
import functools
import ipaddress
import json
import logging
import math
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, quote_plus, urlsplit

import httpx
from dotenv import load_dotenv, set_key
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_PATH)

# Upload URLs contain temporary credentials. Never log requests or response bodies.
logging.getLogger("httpx").setLevel(logging.CRITICAL)
logging.getLogger("httpcore").setLevel(logging.CRITICAL)

API_BASE = "https://open.tiktokapis.com"
TOKEN_URL = f"{API_BASE}/v2/oauth/token/"
SCOPES = "user.info.basic,user.info.stats,video.list,video.upload,video.publish"
SETUP_HELP = "TikTok is not configured. In tiktok-mcp run `uv run python setup.py` (see README.md)."
MB = 1024 * 1024
MAX_VIDEO_SIZE = 4 * 1024**3
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
PUBLISH = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True)
UPDATE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True)

mcp = MCPServer(
    "tiktok",
    instructions=(
        "Tools for the user's TikTok account. Before publish_* show the exact media, "
        "caption, creator nickname, allowed privacy choices and selected privacy; get explicit "
        "user confirmation. Unaudited apps can only direct-post SELF_ONLY (private). "
        "Draft uploads are completed by the user in TikTok, where they can add trending sound."
    ),
)

_refresh_lock = asyncio.Lock()
_secrets: set[str] = set()
_SECRET_KEY = re.compile(r"token|secret|authorization|code_verifier|client_key|upload_url", re.I)


# ---------------------------------------------------------------------------
# Error handling / secret protection
# ---------------------------------------------------------------------------

def remember_secrets(*values: str) -> None:
    _secrets.update(value for value in values if value)


def redact(value: str) -> str:
    secrets = _secrets | {
        v for k, v in os.environ.items() if k.startswith("TIKTOK_") and _SECRET_KEY.search(k) and v
    }
    for secret in sorted(secrets, key=len, reverse=True):
        for encoded in {secret, quote(secret, safe=""), quote_plus(secret)}:
            value = value.replace(encoded, "[REDACTED]")
    value = re.sub(r"(?i)Bearer\s+[^\s\"'<>]+", "Bearer [REDACTED]", value)
    value = re.sub(
        r"(?i)((?:access_token|refresh_token|client_secret|client_key|upload_token|code_verifier)"
        r"[\"']?\s*[:=]\s*[\"']?)[^\s&,\"'<>]+", r"\1[REDACTED]", value,
    )
    return value


def _clean(value):
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items() if not _SECRET_KEY.search(k)}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return redact(value) if isinstance(value, str) else value


def _remember_body(value) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if _SECRET_KEY.search(key) and isinstance(item, str):
                remember_secrets(item)
            else:
                _remember_body(item)
    elif isinstance(value, list):
        for item in value:
            _remember_body(item)


def _safe_tool(function):
    """Keep both successful outputs and unexpected exceptions free of credentials."""
    @functools.wraps(function)
    async def wrapped(*args, **kwargs):
        try:
            return _clean(await function(*args, **kwargs))
        except RuntimeError as exc:
            raise RuntimeError(redact(str(exc))) from None
        except Exception:
            raise RuntimeError("TikTok operation failed locally. Check configuration and media; run setup.py if needed.") from None
    return wrapped


def _raise_for_tiktok_error(resp: httpx.Response) -> dict:
    try:
        body = resp.json()
    except ValueError:
        raise RuntimeError(f"TikTok returned an invalid JSON response (HTTP {resp.status_code}).") from None
    if not isinstance(body, dict):
        raise RuntimeError("TikTok returned an unexpected response format.")
    _remember_body(body)
    error = body.get("error")
    if isinstance(error, dict):
        code = error.get("code", "ok")
        message = error.get("message", "Request rejected")
        log_id = error.get("log_id") or error.get("logid") or body.get("log_id", "")
    else:  # OAuth v2 uses a string error + error_description at the top level.
        code = error or "ok"
        message = body.get("error_description", "Request rejected")
        log_id = body.get("log_id", "")
    if resp.is_error or code != "ok":
        hints = {
            "access_token_invalid": "Run refresh_access_token or setup.py again.",
            "invalid_grant": "Authorization expired/revoked; run setup.py again.",
            "scope_not_authorized": "Grant the required scopes through setup.py.",
            "url_ownership_unverified": "Verify the photo URL domain/prefix in TikTok Developer Portal.",
            "unaudited_client_can_only_post_to_private_accounts": "Unaudited apps require a private account and SELF_ONLY privacy.",
            "rate_limit_exceeded": "TikTok rate limit reached; wait before retrying.",
        }
        raise RuntimeError(redact(
            f"TikTok API error ({code}, HTTP {resp.status_code}): {message}. "
            f"log_id={log_id or 'unavailable'}. {hints.get(str(code), '')}"
        )) from None
    return body


async def _request(method: str, url: str, **kwargs) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=120, follow_redirects=False) as client:
            return await client.request(method, url, **kwargs)
    except httpx.HTTPError:
        # httpx exception text may contain signed upload URLs or a request body.
        raise RuntimeError("Could not reach TikTok (network/timeout error). Try again later.") from None


# ---------------------------------------------------------------------------
# Token maintenance and atomic .env persistence (shared with setup.py)
# ---------------------------------------------------------------------------

def save_env(values: dict[str, str]) -> None:
    """Replace .env atomically using a private temporary file in the same directory."""
    temporary: Path | None = None
    try:
        fd, name = tempfile.mkstemp(prefix=".env-", dir=ENV_PATH.parent)
        temporary = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(ENV_PATH.read_text() if ENV_PATH.exists() else "")
        for key, value in values.items():
            set_key(str(temporary), key, str(value))
        os.chmod(temporary, 0o600)
        with temporary.open("rb") as fh:
            os.fsync(fh.fileno())
        os.replace(temporary, ENV_PATH)
    except (OSError, ValueError):
        raise RuntimeError("Could not save TikTok credentials to .env. Check folder permissions; run setup.py again.") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    os.environ.update(values)


def save_tokens(body: dict, extra: dict[str, str] | None = None) -> dict:
    _remember_body(body)
    try:
        access = body["access_token"]
        refresh = body["refresh_token"]
        access_lifetime = int(body["expires_in"])
        refresh_lifetime = int(body["refresh_expires_in"])
        if not isinstance(access, str) or not isinstance(refresh, str) or not access or not refresh:
            raise ValueError
        if access_lifetime <= 0 or refresh_lifetime <= 0:
            raise ValueError
    except (KeyError, TypeError, ValueError, OverflowError):
        raise RuntimeError("TikTok token response is incomplete; run setup.py again.") from None
    now = int(time.time())
    values = {
        **(extra or {}),
        "TIKTOK_ACCESS_TOKEN": access,
        "TIKTOK_REFRESH_TOKEN": refresh,
        "TIKTOK_ACCESS_TOKEN_EXPIRES_AT": str(now + access_lifetime),
        "TIKTOK_REFRESH_TOKEN_EXPIRES_AT": str(now + refresh_lifetime),
        "TIKTOK_OPEN_ID": str(body.get("open_id", os.getenv("TIKTOK_OPEN_ID", ""))),
        "TIKTOK_SCOPE": str(body.get("scope", os.getenv("TIKTOK_SCOPE", ""))),
    }
    save_env(values)
    return {"refreshed": True, "access_expires_at": now + access_lifetime,
            "refresh_expires_at": now + refresh_lifetime}


def _expiry(key: str) -> float:
    try:
        value = float(os.getenv(key, "0") or "0")
        return value if math.isfinite(value) else 0
    except ValueError:
        return 0


async def _refresh() -> dict:
    key = os.getenv("TIKTOK_CLIENT_KEY", "").strip()
    secret = os.getenv("TIKTOK_CLIENT_SECRET", "").strip()
    refresh = os.getenv("TIKTOK_REFRESH_TOKEN", "").strip()
    if not (key and secret and refresh):
        raise RuntimeError(SETUP_HELP)
    expiry = _expiry("TIKTOK_REFRESH_TOKEN_EXPIRES_AT")
    if expiry and expiry <= time.time():
        raise RuntimeError("TikTok refresh token expired. Run `uv run python setup.py` again.")
    resp = await _request("POST", TOKEN_URL, data={
        "client_key": key, "client_secret": secret, "grant_type": "refresh_token", "refresh_token": refresh,
    })
    return save_tokens(_raise_for_tiktok_error(resp))


async def _token() -> str:
    async with _refresh_lock:
        token = os.getenv("TIKTOK_ACCESS_TOKEN", "").strip()
        if not token or _expiry("TIKTOK_ACCESS_TOKEN_EXPIRES_AT") <= time.time() + 120:
            await _refresh()
        return os.environ["TIKTOK_ACCESS_TOKEN"]


async def _api(method: str, path: str, *, params: dict | None = None, payload: dict | None = None) -> dict:
    token = await _token()
    resp = await _request(method, f"{API_BASE}{path}", params=params,
                          json=payload, headers={"Authorization": f"Bearer {token}"})
    return _clean(_raise_for_tiktok_error(resp).get("data", {}))


# ---------------------------------------------------------------------------
# Media validation / upload / polling
# ---------------------------------------------------------------------------

def _chunk_plan(size: int) -> tuple[int, list[tuple[int, int]]]:
    """Return advertised chunk size and inclusive byte ranges; merge the remainder."""
    if not 0 < size <= MAX_VIDEO_SIZE:
        raise RuntimeError("Video must be non-empty and no larger than 4 GiB.")
    chunk_size = size if size <= 64 * MB else 32 * MB
    count = max(1, size // chunk_size)
    ranges = [(i * chunk_size, (i + 1) * chunk_size - 1) for i in range(count)]
    ranges[-1] = (ranges[-1][0], size - 1)
    return chunk_size, ranges


def _video_path(video: str) -> Path:
    path = Path(video).expanduser().resolve()
    if not path.is_file():
        raise RuntimeError("Video file not found. Pass an existing local MP4 path.")
    if path.suffix.lower() != ".mp4":
        raise RuntimeError("Video must be a local .mp4 file.")
    _chunk_plan(path.stat().st_size)
    return path


async def _check_duration(path: Path, maximum: float) -> None:
    probe = next((str(p) for p in (Path("/opt/homebrew/bin/ffprobe"), Path.home() / ".local/bin/ffprobe")
                  if p.is_file() and os.access(p, os.X_OK)), None) or shutil.which("ffprobe")
    if probe is None:
        return
    process = await asyncio.create_subprocess_exec(
        probe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=30)
    except (TimeoutError, asyncio.CancelledError):
        process.kill()
        await process.wait()
        raise RuntimeError("ffprobe timed out while checking video duration.") from None
    try:
        duration = float(json.loads(stdout)["format"]["duration"])
        if process.returncode != 0 or not math.isfinite(duration) or duration <= 0:
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise RuntimeError("ffprobe could not read this MP4. Check the video file.") from None
    if duration > maximum:
        raise RuntimeError(f"Video duration {duration:.2f}s exceeds TikTok's {maximum:g}s limit.")


def _privacy(creator: dict, requested: str) -> str:
    options = creator.get("privacy_level_options") or []
    if not options:
        raise RuntimeError("TikTok returned no allowed privacy levels; posting is unavailable.")
    if not requested:
        requested = next((p for p in ("SELF_ONLY", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR") if p in options), options[0])
    if requested not in options:
        raise RuntimeError(f"Invalid privacy_level. Allowed: {', '.join(options)}. Unaudited apps require SELF_ONLY.")
    return requested


def _public_photo_url(value: str) -> None:
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        if parsed.scheme != "https" or not host or parsed.username or parsed.password or parsed.fragment:
            raise ValueError
        if parsed.port not in (None, 443) or "." not in host or host.endswith((".localhost", ".local")):
            raise ValueError
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError
    except ValueError:
        raise RuntimeError("Photos require public https URLs on an app-verified domain, without credentials or fragments.") from None


async def _upload_video(path: Path, endpoint: str, post_info: dict | None = None) -> dict:
    size = path.stat().st_size
    chunk_size, ranges = _chunk_plan(size)
    payload = {"source_info": {"source": "FILE_UPLOAD", "video_size": size,
                              "chunk_size": chunk_size, "total_chunk_count": len(ranges)}}
    if post_info is not None:
        payload["post_info"] = post_info
    # Init includes a signed upload URL, so keep it private instead of using _api's cleaned output.
    token = await _token()
    resp = await _request("POST", f"{API_BASE}{endpoint}", json=payload,
                          headers={"Authorization": f"Bearer {token}"})
    data = _raise_for_tiktok_error(resp).get("data", {})
    publish_id = data.get("publish_id")
    upload_url = data.get("upload_url", "")
    if not publish_id or not upload_url:
        raise RuntimeError("TikTok upload initialization did not return publish_id and upload_url.")
    remember_secrets(upload_url, *parse_qs(urlsplit(upload_url).query).get("upload_token", []))
    parsed = urlsplit(upload_url)
    if parsed.scheme != "https" or not (parsed.hostname or "").endswith(".tiktokapis.com") or parsed.username or parsed.password:
        raise RuntimeError("TikTok returned an unexpected upload host; upload stopped.")
    try:
        with path.open("rb") as fh:
            for start, end in ranges:
                content = fh.read(end - start + 1)
                if len(content) != end - start + 1 or path.stat().st_size != size:
                    raise RuntimeError("Video changed during upload. Start again with a stable file.")
                resp = await _request("PUT", upload_url, content=content, headers={
                    "Content-Type": "video/mp4", "Content-Length": str(len(content)),
                    "Content-Range": f"bytes {start}-{end}/{size}",
                })
                expected = 201 if end == size - 1 else 206
                if resp.status_code != expected:
                    if resp.is_error:
                        _raise_for_tiktok_error(resp)
                    raise RuntimeError(f"TikTok chunk upload failed (HTTP {resp.status_code}); publish_id={publish_id}.")
    except OSError:
        raise RuntimeError(f"Could not read video during upload; publish_id={publish_id}.") from None
    return await _wait_for_status(str(publish_id))


async def _wait_for_status(publish_id: str, timeout_s: float = 600) -> dict:
    deadline = time.monotonic() + timeout_s
    while True:
        data = await get_post_status(publish_id)
        status = data.get("status")
        if status in {"PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "FAILED"}:
            # FAILED is returned explicitly, with fail_reason, so callers retain publish_id.
            return data
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError(f"Timed out waiting for TikTok; publish_id={publish_id}, last status={status}. Use get_post_status; do not repost automatically.")
        await asyncio.sleep(min(5, remaining))


# ---------------------------------------------------------------------------
# Read-only tools
# ---------------------------------------------------------------------------

@mcp.tool(annotations=READ_ONLY)
@_safe_tool
async def get_account_info() -> dict:
    """Show the connected TikTok account: display name, followers, likes and video count."""
    data = await _api("GET", "/v2/user/info/", params={
        "fields": "open_id,display_name,avatar_url,follower_count,following_count,likes_count,video_count",
    })
    return data.get("user", {})


@mcp.tool(annotations=READ_ONLY)
@_safe_tool
async def list_recent_videos(limit: int = 10) -> list[dict]:
    """List recent public videos with captions, links and engagement counts, paging up to limit (1–1000)."""
    if not 1 <= limit <= 1000:
        raise RuntimeError("limit must be between 1 and 1000.")
    videos: list[dict] = []
    cursor = None
    seen = set()
    while len(videos) < limit:
        payload = {"max_count": min(20, limit - len(videos))}
        if cursor is not None:
            payload["cursor"] = cursor
        data = await _api("POST", "/v2/video/list/", params={
            "fields": "id,title,create_time,share_url,view_count,like_count,comment_count,share_count",
        }, payload=payload)
        videos.extend(data.get("videos", []))
        cursor = data.get("cursor")
        if not data.get("has_more") or cursor is None or cursor in seen:
            break
        seen.add(cursor)
    return videos[:limit]


@mcp.tool(annotations=READ_ONLY)
@_safe_tool
async def get_creator_info() -> dict:
    """Show allowed privacy levels, max video duration and disabled comment/duet/stitch flags.

    Unaudited apps can only direct-post SELF_ONLY to a private account.
    """
    return await _api("POST", "/v2/post/publish/creator_info/query/", payload={})


@mcp.tool(annotations=READ_ONLY)
@_safe_tool
async def get_post_status(publish_id: str) -> dict:
    """Get a TikTok publish/upload status and fail reason or post IDs when available."""
    if not publish_id.strip():
        raise RuntimeError("publish_id must not be empty.")
    data = await _api("POST", "/v2/post/publish/status/fetch/", payload={"publish_id": publish_id})
    result = {**data, "publish_id": publish_id}
    # TikTok's documented field is intentionally misspelled 'publicaly'.
    ids = data.get("publicaly_available_post_id") or data.get("publicly_available_post_id") or []
    if ids:
        result["post_ids"] = ids
        result["post_id"] = ids[0]
    return result


# ---------------------------------------------------------------------------
# Upload / publish tools
# ---------------------------------------------------------------------------

@mcp.tool(annotations=PUBLISH)
@_safe_tool
async def publish_video(
    video: str, caption: str = "", privacy_level: str = "", disable_comment: bool = False,
    disable_duet: bool = False, disable_stitch: bool = False, cover_timestamp_ms: int = 0,
) -> dict:
    """PUBLICLY post a local MP4 to TikTok. Confirm with the user first.

    Unaudited apps can only use SELF_ONLY (private). Empty privacy selects the most
    restrictive allowed level. Show creator info and selected privacy before consent.
    Waits up to 10 minutes; on timeout use get_post_status rather than posting again.
    """
    path = _video_path(video)
    if cover_timestamp_ms < 0:
        raise RuntimeError("cover_timestamp_ms must be non-negative.")
    if len(caption.encode("utf-16-le")) // 2 > 2200:
        raise RuntimeError("Video caption exceeds 2200 UTF-16 units.")
    creator = await get_creator_info()
    maximum = creator.get("max_video_post_duration_sec")
    if not isinstance(maximum, (int, float)) or maximum <= 0:
        raise RuntimeError("TikTok did not return a valid creator video duration limit.")
    await _check_duration(path, maximum)
    info = {"title": caption, "privacy_level": _privacy(creator, privacy_level),
            "disable_comment": disable_comment or bool(creator.get("comment_disabled")),
            "disable_duet": disable_duet or bool(creator.get("duet_disabled")),
            "disable_stitch": disable_stitch or bool(creator.get("stitch_disabled")),
            "video_cover_timestamp_ms": cover_timestamp_ms}
    return await _upload_video(path, "/v2/post/publish/video/init/", info)


@mcp.tool(annotations=UPDATE)
@_safe_tool
async def upload_video_draft(video: str) -> dict:
    """Upload a local MP4 to the TikTok inbox without publishing it.

    The user finishes posting in the TikTok app and can add trending sound there.
    Waits for SEND_TO_USER_INBOX, PUBLISH_COMPLETE or FAILED.
    """
    path = _video_path(video)
    await _check_duration(path, 600)
    return await _upload_video(path, "/v2/post/publish/inbox/video/init/")


@mcp.tool(annotations=PUBLISH)
@_safe_tool
async def publish_photos(images: list[str], caption: str = "", title: str = "", privacy_level: str = "") -> dict:
    """PUBLICLY post 1–35 photos to TikTok. Confirm with the user first.

    Images must be public https URLs from an app-verified domain or URL prefix.
    Unaudited apps can only use SELF_ONLY (private). Empty privacy selects the most
    restrictive allowed level. Show creator info and selected privacy before consent.
    """
    if not 1 <= len(images) <= 35:
        raise RuntimeError("A photo post needs between 1 and 35 image URLs.")
    for image in images:
        _public_photo_url(image)
    if len(title.encode("utf-16-le")) // 2 > 90 or len(caption.encode("utf-16-le")) // 2 > 4000:
        raise RuntimeError("Photo title/caption exceeds 90/4000 UTF-16 units.")
    creator = await get_creator_info()
    data = await _api("POST", "/v2/post/publish/content/init/", payload={
        "media_type": "PHOTO", "post_mode": "DIRECT_POST",
        "post_info": {"title": title, "description": caption,
                      "privacy_level": _privacy(creator, privacy_level),
                      "disable_comment": bool(creator.get("comment_disabled")), "auto_add_music": False},
        "source_info": {"source": "PULL_FROM_URL", "photo_images": images, "photo_cover_index": 0},
    })
    if not data.get("publish_id"):
        raise RuntimeError("TikTok photo initialization did not return publish_id.")
    return await _wait_for_status(data["publish_id"])


@mcp.tool(annotations=UPDATE)
@_safe_tool
async def refresh_access_token() -> dict:
    """Force an OAuth token refresh and save rotated tokens/expiry times to .env.

    Returns expiry timestamps only, never token values. API calls also refresh
    automatically when the access token is missing or within 120 seconds of expiry.
    """
    async with _refresh_lock:
        return await _refresh()


if __name__ == "__main__":
    mcp.run()
