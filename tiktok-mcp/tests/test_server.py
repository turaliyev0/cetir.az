"""Offline contract tests: every HTTP request must pass through MockTransport."""
import asyncio
import importlib.util
import json
import os
import stat
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from dotenv import dotenv_values

import server

spec = importlib.util.spec_from_file_location("tiktok_setup", Path(server.__file__).with_name("setup.py"))
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

TOOLS = {
    "get_account_info", "list_recent_videos", "get_creator_info", "publish_video",
    "upload_video_draft", "publish_photos", "get_post_status", "refresh_access_token",
}


def run(awaitable):
    return asyncio.run(awaitable)


def ok(data):
    return httpx.Response(200, json={"data": data, "error": {"code": "ok", "message": "", "log_id": "test-log"}})


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for key in list(os.environ):
        if key.startswith("TIKTOK_"):
            monkeypatch.delenv(key)
    monkeypatch.setattr(server, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(setup, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(server, "_refresh_lock", asyncio.Lock())
    monkeypatch.setattr(server, "_secrets", set())
    # Record absent keys before save_env writes directly to os.environ.
    for key in dotenv_values(Path(server.__file__).with_name(".env.example")):
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("TIKTOK_ACCESS_TOKEN", "fake-access-secret")
    monkeypatch.setenv("TIKTOK_ACCESS_TOKEN_EXPIRES_AT", str(int(server.time.time()) + 3600))
    original = httpx.AsyncClient

    def install(handler):
        def factory(**kwargs):
            return original(transport=httpx.MockTransport(handler), **kwargs)
        monkeypatch.setattr(server.httpx, "AsyncClient", factory)

    def no_network(request):
        pytest.fail(f"Unexpected HTTP request: {request.method} {request.url.path}")

    install(no_network)
    return install


@pytest.fixture
def video(tmp_path, monkeypatch):
    path = tmp_path / "video.mp4"
    path.write_bytes(b"fake mp4")
    async def duration(*args):
        pass
    monkeypatch.setattr(server, "_check_duration", duration)
    return path


def test_empty_config_has_setup_message(monkeypatch):
    monkeypatch.setenv("TIKTOK_ACCESS_TOKEN", "")
    with pytest.raises(RuntimeError, match="run.*setup.py"):
        run(server.get_account_info())


def token_body():
    return {"access_token": "new-access-secret", "refresh_token": "new-refresh-secret",
            "expires_in": 7200, "refresh_expires_in": 15552000, "scope": server.SCOPES, "open_id": "fake-user"}


def credentials(monkeypatch):
    for key, value in {"CLIENT_KEY": "fake-client-key", "CLIENT_SECRET": "fake-client-secret",
                       "REFRESH_TOKEN": "old-refresh-secret"}.items():
        monkeypatch.setenv("TIKTOK_" + key, value)


def test_auto_refresh_rotates_and_persists_atomically(isolated, monkeypatch):
    credentials(monkeypatch)
    monkeypatch.setenv("TIKTOK_ACCESS_TOKEN_EXPIRES_AT", "1001")
    monkeypatch.setattr(server.time, "time", lambda: 1000)
    server.ENV_PATH.write_text("# keep this comment\nCUSTOM='keep'\nTIKTOK_ACCESS_TOKEN='old'\n")
    old_inode = server.ENV_PATH.stat().st_ino
    requests = []
    def handler(request):
        requests.append(request)
        if request.url.path == "/v2/oauth/token/":
            assert request.headers["content-type"].startswith("application/x-www-form-urlencoded")
            form = parse_qs(request.content.decode())
            assert form["grant_type"] == ["refresh_token"]
            assert form["refresh_token"] == ["old-refresh-secret"]
            return httpx.Response(200, json=token_body())
        assert request.headers["authorization"] == "Bearer new-access-secret"
        return ok({"user": {"display_name": "çətir.az", "follower_count": 12}})
    isolated(handler)
    assert run(server.get_account_info())["display_name"] == "çətir.az"
    env = dotenv_values(server.ENV_PATH)
    assert env["TIKTOK_ACCESS_TOKEN"] == "new-access-secret"
    assert env["TIKTOK_REFRESH_TOKEN"] == "new-refresh-secret"
    assert env["TIKTOK_ACCESS_TOKEN_EXPIRES_AT"] == "8200"
    assert env["TIKTOK_REFRESH_TOKEN_EXPIRES_AT"] == str(1000 + 15552000)
    assert env["CUSTOM"] == "keep"
    assert server.ENV_PATH.read_text().startswith("# keep this comment")
    assert server.ENV_PATH.stat().st_ino != old_inode
    assert stat.S_IMODE(server.ENV_PATH.stat().st_mode) == 0o600
    assert len(requests) == 2
    run(server.get_account_info())
    assert len(requests) == 3  # no redundant refresh


def test_force_refresh_returns_no_secrets(isolated, monkeypatch):
    credentials(monkeypatch)
    isolated(lambda request: httpx.Response(200, json=token_body()))
    result = run(server.refresh_access_token())
    assert result["refreshed"] is True
    assert "token" not in json.dumps(result)
    assert "secret" not in json.dumps(result)


def test_expired_refresh_never_calls_network(monkeypatch):
    credentials(monkeypatch)
    monkeypatch.setenv("TIKTOK_REFRESH_TOKEN_EXPIRES_AT", "1")
    with pytest.raises(RuntimeError, match="refresh token expired.*setup.py"):
        run(server.refresh_access_token())


def test_failed_atomic_save_keeps_old_file(monkeypatch):
    server.ENV_PATH.write_text("CUSTOM=original\n")
    def fail_replace(*args):
        raise PermissionError("fake-client-secret")
    monkeypatch.setattr(server.os, "replace", fail_replace)
    with pytest.raises(RuntimeError, match="Could not save"):
        server.save_tokens(token_body())
    assert server.ENV_PATH.read_text() == "CUSTOM=original\n"
    assert os.environ["TIKTOK_ACCESS_TOKEN"] == "fake-access-secret"
    assert not list(server.ENV_PATH.parent.glob(".env-*"))


@pytest.mark.parametrize("size", [1, 4*server.MB, 5*server.MB, 64*server.MB,
                                  64*server.MB+1, 95*server.MB, 100*server.MB+123, server.MAX_VIDEO_SIZE])
def test_chunk_math(size):
    chunk_size, ranges = server._chunk_plan(size)
    assert len(ranges) == size // chunk_size
    assert 1 <= len(ranges) <= 1000
    assert ranges[0][0] == 0 and ranges[-1][1] == size - 1
    assert sum(end-start+1 for start, end in ranges) == size
    for previous, current in zip(ranges, ranges[1:]):
        assert previous[1] + 1 == current[0]
    if size <= 64*server.MB:
        assert chunk_size == size and len(ranges) == 1
    else:
        assert len(ranges) >= 2
        assert 5*server.MB <= chunk_size <= 64*server.MB
        assert ranges[-1][1] - ranges[-1][0] + 1 <= 128*server.MB
        assert all(end-start+1 == chunk_size for start, end in ranges[:-1])


@pytest.mark.parametrize("size", [0, -1, server.MAX_VIDEO_SIZE+1])
def test_invalid_video_sizes(size):
    with pytest.raises(RuntimeError, match="4 GiB"):
        server._chunk_plan(size)


def test_direct_init_upload_status_flow(isolated, video):
    stages = []
    def handler(request):
        path = request.url.path
        stages.append((request.method, path))
        if path.endswith("creator_info/query/"):
            return ok({"privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"],
                       "max_video_post_duration_sec": 60, "comment_disabled": True,
                       "duet_disabled": True, "stitch_disabled": True})
        if path.endswith("video/init/"):
            payload = json.loads(request.content)
            assert payload["source_info"] == {"source": "FILE_UPLOAD", "video_size": 8, "chunk_size": 8, "total_chunk_count": 1}
            assert payload["post_info"] == {"title": "caption", "privacy_level": "SELF_ONLY",
                 "disable_comment": True, "disable_duet": True, "disable_stitch": True, "video_cover_timestamp_ms": 1000}
            return ok({"publish_id": "video-pub", "upload_url": "https://open-upload.tiktokapis.com/video/?upload_token=private-upload"})
        if request.method == "PUT":
            assert request.headers["content-range"] == "bytes 0-7/8"
            assert request.headers["content-type"] == "video/mp4"
            assert request.headers["content-length"] == "8"
            assert "authorization" not in request.headers
            assert request.content == b"fake mp4"
            return httpx.Response(201)
        assert path.endswith("status/fetch/")
        assert json.loads(request.content) == {"publish_id": "video-pub"}
        return ok({"status": "PUBLISH_COMPLETE", "publicaly_available_post_id": [12345]})
    isolated(handler)
    result = run(server.publish_video(str(video), "caption", cover_timestamp_ms=1000))
    assert result["publish_id"] == "video-pub" and result["post_id"] == 12345
    assert len(stages) == 4
    assert "private-upload" not in json.dumps(result)


def test_multiple_chunks_merge_tail(isolated, video):
    size = 65*server.MB + 17
    with video.open("r+b") as fh:
        fh.truncate(size)
    seen = []
    def handler(request):
        if request.method == "PUT":
            seen.append((request.headers["content-range"], len(request.content)))
            return httpx.Response(201 if len(seen) == 2 else 206)
        if request.url.path.endswith("video/init/"):
            source = json.loads(request.content)["source_info"]
            assert source["chunk_size"] == 32*server.MB and source["total_chunk_count"] == 2
            return ok({"publish_id": "draft", "upload_url": "https://upload.us.tiktokapis.com/video/?upload_token=upload-secret"})
        return ok({"status": "SEND_TO_USER_INBOX"})
    isolated(handler)
    result = run(server.upload_video_draft(str(video)))
    assert result == {"publish_id": "draft", "status": "SEND_TO_USER_INBOX"}
    assert seen == [(f"bytes 0-{32*server.MB-1}/{size}", 32*server.MB),
                    (f"bytes {32*server.MB}-{size-1}/{size}", 33*server.MB+17)]


def test_draft_uses_inbox_only(isolated, video):
    def handler(request):
        if request.method == "PUT":
            return httpx.Response(201)
        if request.url.path.endswith("video/init/"):
            assert request.url.path == "/v2/post/publish/inbox/video/init/"
            assert "post_info" not in json.loads(request.content)
            return ok({"publish_id": "draft", "upload_url": "https://open-upload.tiktokapis.com/video/"})
        return ok({"status": "SEND_TO_USER_INBOX"})
    isolated(handler)
    assert run(server.upload_video_draft(str(video)))["status"] == "SEND_TO_USER_INBOX"


def test_poll_pending_failed_timeout(isolated, monkeypatch):
    statuses = iter(["PROCESSING_UPLOAD", "FAILED"])
    sleeps = []
    async def sleep(delay):
        sleeps.append(delay)
    monkeypatch.setattr(server.asyncio, "sleep", sleep)
    isolated(lambda request: ok({"status": next(statuses), "fail_reason": "invalid_file"}))
    result = run(server._wait_for_status("pub"))
    assert result["status"] == "FAILED" and result["fail_reason"] == "invalid_file"
    assert sleeps == [5]
    isolated(lambda request: ok({"status": "PROCESSING_UPLOAD"}))
    with pytest.raises(RuntimeError, match="publish_id=pub.*get_post_status"):
        run(server._wait_for_status("pub", timeout_s=0))


def test_photos_payload(isolated):
    def handler(request):
        payload = json.loads(request.content)
        if request.url.path.endswith("creator_info/query/"):
            return ok({"privacy_level_options": ["SELF_ONLY"], "comment_disabled": True})
        if request.url.path.endswith("content/init/"):
            assert payload == {"media_type": "PHOTO", "post_mode": "DIRECT_POST",
                "post_info": {"title": "title", "description": "caption", "privacy_level": "SELF_ONLY", "disable_comment": True, "auto_add_music": False},
                "source_info": {"source": "PULL_FROM_URL", "photo_images": ["https://media.example.com/1.jpg"], "photo_cover_index": 0}}
            return ok({"publish_id": "photo"})
        return ok({"status": "PUBLISH_COMPLETE"})
    isolated(handler)
    assert run(server.publish_photos(["https://media.example.com/1.jpg"], "caption", "title"))["publish_id"] == "photo"


@pytest.mark.parametrize("url", ["/tmp/image.jpg", "http://example.com/1.jpg", "https://localhost/1.jpg",
                                 "https://127.0.0.1/1.jpg", "https://192.168.1.1/1.jpg", "https://user:password@example.com/1.jpg",
                                 "https://example.com/1.jpg#fragment", "https://host.local/a.jpg"])
def test_photos_reject_nonpublic_urls(url):
    with pytest.raises(RuntimeError, match="public https URLs"):
        run(server.publish_photos([url]))


def test_privacy_choices():
    creator = {"privacy_level_options": ["PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"]}
    assert server._privacy(creator, "") == "SELF_ONLY"
    assert server._privacy(creator, "PUBLIC_TO_EVERYONE") == "PUBLIC_TO_EVERYONE"
    with pytest.raises(RuntimeError, match="Allowed"):
        server._privacy(creator, "INVALID")
    with pytest.raises(RuntimeError, match="no allowed"):
        server._privacy({}, "")


def test_video_pagination(isolated):
    seen = []
    def handler(request):
        payload = json.loads(request.content)
        seen.append(payload)
        assert request.url.path == "/v2/video/list/"
        assert "view_count" in request.url.params["fields"]
        if len(seen) == 1:
            return ok({"videos": [{"id": str(n)} for n in range(20)], "cursor": 123, "has_more": True})
        return ok({"videos": [{"id": str(n)} for n in range(20, 25)], "has_more": False})
    isolated(handler)
    assert len(run(server.list_recent_videos(25))) == 25
    assert seen == [{"max_count": 20}, {"max_count": 5, "cursor": 123}]


@pytest.mark.parametrize("body,status,match", [
    ({"error": {"code": "scope_not_authorized", "message": "grant video.publish", "log_id": "log123"}}, 200, "scope_not_authorized.*log123.*scopes"),
    ({"error": "invalid_grant", "error_description": "expired", "log_id": "log456"}, 400, "invalid_grant.*log456.*setup.py"),
    ({"error": {"code": "url_ownership_unverified", "message": "verify", "log_id": "xyz"}}, 403, "Verify the photo URL domain"),
])
def test_error_mapping(body, status, match):
    with pytest.raises(RuntimeError, match=match):
        server._raise_for_tiktok_error(httpx.Response(status, json=body))


def test_secret_redaction_error_output_and_transport(isolated, monkeypatch):
    credentials(monkeypatch)
    secret = "fake-client-secret"
    response = httpx.Response(400, json={"error": {"code": "bad", "message":
        f"echo {secret} fake-access-secret old-refresh-secret Bearer unrelated-secret upload_token=unknown-secret",
        "log_id": secret}})
    isolated(lambda request: response)
    with pytest.raises(RuntimeError) as caught:
        run(server.get_account_info())
    for value in (secret, "fake-access-secret", "old-refresh-secret", "unrelated-secret", "unknown-secret"):
        assert value not in str(caught.value)
    isolated(lambda request: ok({"user": {"display_name": secret, "access_token": "api-returned-secret"}}))
    result = run(server.get_account_info())
    assert result == {"display_name": "[REDACTED]"}
    def broken(request):
        raise httpx.ConnectError("https://upload.tiktokapis.com/?upload_token=very-secret", request=request)
    isolated(broken)
    with pytest.raises(RuntimeError, match="network/timeout") as caught:
        run(server.get_account_info())
    assert "very-secret" not in str(caught.value)


def test_invalid_json_does_not_echo_secrets():
    with pytest.raises(RuntimeError) as caught:
        server._raise_for_tiktok_error(httpx.Response(502, text="upstream fake-access-secret"))
    assert "fake-access-secret" not in str(caught.value)


def test_duration_ffprobe_over_limit(monkeypatch, tmp_path):
    async def create(*args, **kwargs):
        class Process:
            returncode = 0
            async def communicate(self):
                return b'{"format":{"duration":"61"}}', b""
        return Process()
    monkeypatch.setattr(server.asyncio, "create_subprocess_exec", create)
    monkeypatch.setattr(server.shutil, "which", lambda name: "/fake/ffprobe")
    with pytest.raises(RuntimeError, match="exceeds TikTok's 60s"):
        run(server._check_duration(tmp_path / "x.mp4", 60))


def test_missing_ffprobe_skips_duration(monkeypatch, tmp_path):
    monkeypatch.setattr(server.Path, "is_file", lambda path: False)
    monkeypatch.setattr(server.shutil, "which", lambda name: None)
    run(server._check_duration(tmp_path / "x.mp4", 60))


def test_setup_pkce_state_and_exchange(isolated):
    uri = "http://localhost:3455/callback/"
    url = setup.authorization_url("key", uri, "state", "verifier")
    params = parse_qs(urlsplit(url).query)
    assert params["scope"] == [server.SCOPES]
    assert params["code_challenge_method"] == ["S256"]
    assert params["code_challenge"] == [setup.hashlib.sha256(b"verifier").hexdigest()]
    assert setup.parse_callback(uri + "?state=state&code=a%2Bb", "state", uri) == "a+b"
    assert setup.parse_callback("code", "state", uri, "state") == "code"
    for callback in (uri + "?state=wrong&code=x", uri + "?code=x", uri + "?state=state&state=state&code=x",
                     "http://localhost:3455/other/?state=state&code=x", uri + "?state=state&error=denied"):
        with pytest.raises(RuntimeError):
            setup.parse_callback(callback, "state", uri)
    with pytest.raises(RuntimeError, match="state"):
        setup.parse_callback("code", "state", uri)
    def handler(request):
        assert request.url == server.TOKEN_URL
        form = parse_qs(request.content.decode())
        assert form["code_verifier"] == ["verifier"]
        assert form["code"] == ["a+b"] and form["redirect_uri"] == [uri]
        assert form["grant_type"] == ["authorization_code"]
        return httpx.Response(200, json=token_body())
    isolated(handler)
    assert run(setup.exchange_code("key", "secret", uri, "a+b", "verifier"))["scope"] == server.SCOPES


def test_setup_interactive_flow(isolated, monkeypatch, capsys):
    answers = iter(["fake-key", "fake-secret", "http://localhost:3455/callback/", "just-code", "state"])
    monkeypatch.setattr(setup, "ask", lambda *args, **kwargs: next(answers))
    values = iter(["state", "verifier"])
    monkeypatch.setattr(setup.secrets, "token_urlsafe", lambda size: next(values))
    isolated(lambda request: httpx.Response(200, json=token_body()) if request.url.path.endswith("oauth/token/")
             else ok({"user": {"display_name": "çətir.az"}}))
    assert run(setup.configure()) == 0
    output = capsys.readouterr().out
    assert "çətir.az" in output
    for secret in ("fake-secret", "just-code", "new-access-secret", "new-refresh-secret", "verifier"):
        assert secret not in output
    assert dotenv_values(server.ENV_PATH)["TIKTOK_CLIENT_SECRET"] == "fake-secret"


def test_tools_names_and_annotations():
    tools = run(server.mcp.list_tools())
    assert {tool.name for tool in tools} == TOOLS
    for tool in tools:
        if tool.name.startswith("publish_"):
            assert "PUBLICLY post" in tool.description and "Confirm with the user first." in tool.description
        if tool.name in {"get_account_info", "list_recent_videos", "get_creator_info", "get_post_status"}:
            assert tool.annotations.read_only_hint is True
        if tool.name == "upload_video_draft":
            assert tool.annotations.read_only_hint is False
            assert tool.annotations.destructive_hint is False and tool.annotations.open_world_hint is True


def test_concurrent_calls_refresh_once(isolated, monkeypatch):
    credentials(monkeypatch)
    monkeypatch.setenv("TIKTOK_ACCESS_TOKEN_EXPIRES_AT", "1")
    refreshes = []
    def handler(request):
        if request.url.path.endswith("oauth/token/"):
            refreshes.append(1)
            return httpx.Response(200, json=token_body())
        return ok({"user": {"display_name": "çətir.az"}})
    isolated(handler)
    async def concurrent():
        return await asyncio.gather(server.get_account_info(), server.get_account_info())
    assert len(run(concurrent())) == 2
    assert refreshes == [1]


def test_failed_refresh_does_not_overwrite_tokens(isolated, monkeypatch):
    credentials(monkeypatch)
    server.ENV_PATH.write_text("CUSTOM=original\n")
    isolated(lambda request: httpx.Response(400, json={"error": "invalid_grant", "error_description": "revoked"}))
    with pytest.raises(RuntimeError, match="invalid_grant"):
        run(server.refresh_access_token())
    assert server.ENV_PATH.read_text() == "CUSTOM=original\n"
    assert os.environ["TIKTOK_ACCESS_TOKEN"] == "fake-access-secret"


def test_invalid_privacy_stops_before_init(isolated, video):
    calls = []
    def handler(request):
        calls.append(request.url.path)
        assert request.url.path.endswith("creator_info/query/")
        return ok({"privacy_level_options": ["SELF_ONLY"], "max_video_post_duration_sec": 60})
    isolated(handler)
    with pytest.raises(RuntimeError, match="Invalid privacy_level"):
        run(server.publish_video(str(video), privacy_level="PUBLIC_TO_EVERYONE"))
    assert len(calls) == 1


def test_upload_rejects_non_tiktok_host(isolated, video):
    isolated(lambda request: ok({"publish_id": "pub", "upload_url": "https://example.com/?upload_token=private"}))
    with pytest.raises(RuntimeError, match="unexpected upload host"):
        run(server.upload_video_draft(str(video)))


def test_import_with_empty_env(tmp_path):
    import shutil
    import subprocess
    import sys
    shutil.copyfile(server.__file__, tmp_path / "server.py")
    (tmp_path / ".env").write_text("")
    clean = {k: v for k, v in os.environ.items() if not k.startswith("TIKTOK_")}
    result = subprocess.run([sys.executable, "-c", "import server"], cwd=tmp_path, env=clean,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
