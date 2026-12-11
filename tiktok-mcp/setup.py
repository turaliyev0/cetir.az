"""Interactive TikTok Login Kit setup: validate OAuth state, save tokens, check account.

Run: uv run python setup.py. Secret input is hidden and never printed.
"""

from __future__ import annotations

import asyncio
import getpass
import hashlib
import secrets
import sys
from urllib.parse import parse_qs, urlencode, urlsplit

from dotenv import dotenv_values

import server

ENV_PATH = server.ENV_PATH
EXAMPLE_PATH = ENV_PATH.with_name(".env.example")
AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
OK = "\033[32m✓\033[0m"
FAIL = "\033[31m✗\033[0m"


def ask(label: str, current: str = "", secret: bool = True) -> str:
    hint = " (Enter = köhnəsini saxla)" if current else ""
    prompt = f"{label}{hint}: "
    return ((getpass.getpass(prompt) if secret else input(prompt)).strip() or current)


def validate_redirect(uri: str) -> None:
    try:
        parts = urlsplit(uri)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.query or parts.fragment:
            raise ValueError
        if parts.username or parts.password:
            raise ValueError
        if parts.scheme == "http" and parts.hostname not in {"localhost", "127.0.0.1"}:
            raise ValueError
        if parts.hostname in {"localhost", "127.0.0.1"} and parts.port is None:
            raise ValueError
    except ValueError:
        raise RuntimeError("Redirect URI düzgün deyil: qeydiyyatdakı sabit HTTPS URL və ya portlu localhost URL yaz.") from None


def authorization_url(client_key: str, redirect_uri: str, state: str, verifier: str) -> str:
    # TikTok desktop Login Kit specifically uses SHA256 HEX (not base64url).
    return AUTHORIZE_URL + "?" + urlencode({
        "client_key": client_key, "scope": server.SCOPES, "response_type": "code",
        "redirect_uri": redirect_uri, "state": state,
        "code_challenge": hashlib.sha256(verifier.encode()).hexdigest(), "code_challenge_method": "S256",
    })


def parse_callback(value: str, expected_state: str, redirect_uri: str, pasted_state: str = "") -> str:
    if value.startswith(("http://", "https://")):
        parts = urlsplit(value)
        expected = urlsplit(redirect_uri)
        if (parts.scheme, parts.netloc, parts.path) != (expected.scheme, expected.netloc, expected.path) or parts.fragment:
            raise RuntimeError("Qayıdış URL-i qeydiyyatdakı Redirect URI ilə uyğun gəlmir.")
        params = parse_qs(parts.query, keep_blank_values=True)
        if len(params.get("state", [])) != 1:
            raise RuntimeError("Qayıdış URL-ində tək state olmalıdır. setup.py skriptini yenidən işlət.")
        state = params["state"][0]
        codes = params.get("code", [])
        code = codes[0] if len(codes) == 1 else ""
        denied = "error" in params
    else:
        state, code, denied = pasted_state, value.strip(), False
    if not state or not secrets.compare_digest(state, expected_state):
        raise RuntimeError("OAuth state uyğun gəlmir. Bu cəhd saxlanmadı; setup.py skriptini yenidən işlət.")
    if denied or not code:
        raise RuntimeError("TikTok icazə vermədi və ya code yoxdur. setup.py skriptini yenidən işlət.")
    server.remember_secrets(code)
    return code


async def exchange_code(client_key: str, client_secret: str, redirect_uri: str, code: str, verifier: str) -> dict:
    server.remember_secrets(client_key, client_secret, code, verifier)
    response = await server._request("POST", server.TOKEN_URL, data={
        "client_key": client_key, "client_secret": client_secret, "redirect_uri": redirect_uri,
        "grant_type": "authorization_code", "code": code, "code_verifier": verifier,
    })
    return server._raise_for_tiktok_error(response)


async def configure() -> int:
    env = {k: v or "" for k, v in dotenv_values(ENV_PATH).items()}
    example = dotenv_values(EXAMPLE_PATH)
    print("\n— TikTok —")
    client_key = ask("Client Key", env.get("TIKTOK_CLIENT_KEY", ""))
    client_secret = ask("Client Secret", env.get("TIKTOK_CLIENT_SECRET", ""))
    if not client_key or not client_secret:
        raise RuntimeError("Client Key və Client Secret boş ola bilməz. TikTok Developer Portal-dan götür.")
    server.remember_secrets(client_key, client_secret)
    redirect_uri = ask("Redirect URI", env.get("TIKTOK_REDIRECT_URI") or example["TIKTOK_REDIRECT_URI"], secret=False)
    validate_redirect(redirect_uri)
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    server.remember_secrets(verifier)
    print("\nBu linki brauzerdə aç, çətir.az TikTok hesabına daxil ol və icazələri təsdiqlə:")
    # client_key is a public OAuth identifier; client_secret/verifier/tokens never enter this URL.
    print(authorization_url(client_key, redirect_uri, state, verifier))
    print("\nSonra ünvan sətrindəki tam qayıdış URL-ini kopyala.")
    print("Localhost səhifəsi açılmasa da, ünvan sətrindəki URL işləyir. Linki və qayıdış URL-ini paylaşma.")
    value = ask("Tam qayıdış URL-i (və ya yalnız code)")
    pasted_state = ""
    if not value.startswith(("http://", "https://")):
        pasted_state = ask("Qayıdış URL-indəki state (təhlükəsizlik yoxlaması)")
    code = parse_callback(value, state, redirect_uri, pasted_state)
    body = await exchange_code(client_key, client_secret, redirect_uri, code, verifier)
    granted = set(body.get("scope", "").split(","))
    missing = set(server.SCOPES.split(",")) - granted
    server.save_tokens(body, {
        "TIKTOK_CLIENT_KEY": client_key, "TIKTOK_CLIENT_SECRET": client_secret,
        "TIKTOK_REDIRECT_URI": redirect_uri,
    })
    print(f"  {OK} Tokenlər .env faylına təhlükəsiz saxlandı (chmod 600).")
    info = await server.get_account_info()
    print(f"  {OK} Hesab: {server.redact(str(info.get('display_name', 'ad qaytarılmadı')))}")
    if missing:
        print(f"  {FAIL} Verilməyən icazələr: {', '.join(sorted(missing))}. Portalda əlavə edib yenidən işlət.")
        return 1
    print('\nHazırdır. Yeni MCP sessiyası aç və yaz: "TikTok hesab məlumatlarımı göstər".\n')
    return 0


def main() -> int:
    try:
        return asyncio.run(configure())
    except (KeyboardInterrupt, EOFError):
        print("\nDayandırıldı.")
        return 1
    except RuntimeError as exc:
        print(f"  {FAIL} {server.redact(str(exc))}")
        return 1
    except Exception:
        print(f"  {FAIL} Qurulum alınmadı. Şəbəkəni və fayl icazələrini yoxla, setup.py skriptini yenidən işlət.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
