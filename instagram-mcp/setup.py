"""Interactive setup: asks for Instagram and Cloudinary keys, checks them, saves to .env.

Run from this folder:  uv run python setup.py
Input is hidden while typing/pasting, and values are never printed.
"""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values, set_key

ENV_PATH = Path(__file__).resolve().parent / ".env"
EXAMPLE_PATH = ENV_PATH.with_name(".env.example")

OK = "\033[32m✓\033[0m"
FAIL = "\033[31m✗\033[0m"


def ensure_env_file() -> None:
    if not ENV_PATH.exists():
        ENV_PATH.write_text(EXAMPLE_PATH.read_text() if EXAMPLE_PATH.exists() else "")
    os.chmod(ENV_PATH, 0o600)


def ask(label: str, current: str, secret: bool = True) -> str:
    hint = " (Enter = köhnəsini saxla)" if current else " (Enter = keç)"
    prompt = f"{label}{hint}: "
    value = (getpass.getpass(prompt) if secret else input(prompt)).strip()
    return value or current


def check_instagram(token: str, version: str, known_id: str = "") -> str | None:
    """Return the IG user id if the token works, else None."""
    is_fb = not token.startswith("IG")
    host = "graph.facebook.com" if is_fb else "graph.instagram.com"
    base = f"https://{host}/{version}"
    print(f"  Token növü: {'Facebook' if is_fb else 'Instagram'}")
    try:
        if is_fb and known_id:
            acct = httpx.get(
                f"{base}/{known_id}",
                params={"fields": "id,username", "access_token": token},
                timeout=30,
            ).json()
            if "error" in acct:
                print(f"  {FAIL} Token işləmir: {acct['error'].get('message')}")
                return None
            user_id = str(acct["id"])
            print(f"  {OK} Hesab: @{acct.get('username')}")
        elif is_fb:
            pages = httpx.get(
                f"{base}/me/accounts",
                params={"fields": "name,instagram_business_account{id,username}", "access_token": token},
                timeout=30,
            ).json()
            if "error" in pages:
                print(f"  {FAIL} Token işləmir: {pages['error'].get('message')}")
                return None
            linked = [p for p in pages.get("data", []) if p.get("instagram_business_account")]
            if not linked:
                print(
                    f"  {FAIL} Bu token heç bir Instagram biznes hesabı görmür. Instagram hesabını "
                    "Facebook səhifəsinə bağla və token yaradanda həmin səhifəni seç."
                )
                return None
            ig = linked[0]["instagram_business_account"]
            user_id = str(ig["id"])
            print(f"  {OK} Hesab: @{ig.get('username')} (səhifə: {linked[0].get('name')})")
        else:
            me = httpx.get(
                f"{base}/me",
                params={"fields": "user_id,username,account_type", "access_token": token},
                timeout=30,
            ).json()
            if "error" in me:
                print(f"  {FAIL} Token işləmir: {me['error'].get('message')}")
                return None
            user_id = str(me.get("user_id") or me.get("id"))
            print(f"  {OK} Hesab: @{me.get('username')} ({me.get('account_type', '?')})")
    except httpx.HTTPError as exc:
        print(f"  {FAIL} Meta-ya qoşulmaq olmadı: {exc}")
        return None

    limit = httpx.get(
        f"{base}/{user_id}/content_publishing_limit",
        params={"fields": "quota_usage", "access_token": token},
        timeout=30,
    ).json()
    if "error" in limit:
        print(
            f"  {FAIL} Paylaşım icazəsi yoxdur. Token yaradanda "
            "instagram_business_content_publish icazəsini ver."
        )
    else:
        print(f"  {OK} Paylaşım icazəsi var")
    return user_id


def check_cloudinary(cloud: str, key: str, secret: str) -> bool:
    try:
        resp = httpx.get(
            f"https://api.cloudinary.com/v1_1/{cloud}/ping", auth=(key, secret), timeout=30
        )
    except httpx.HTTPError as exc:
        print(f"  {FAIL} Cloudinary-yə qoşulmaq olmadı: {exc}")
        return False
    if resp.status_code == 200:
        print(f"  {OK} Cloudinary işləyir")
        return True
    print(f"  {FAIL} Cloudinary açarları işləmir (HTTP {resp.status_code})")
    return False


def main() -> int:
    ensure_env_file()
    env = {k: (v or "") for k, v in dotenv_values(ENV_PATH).items()}
    version = env.get("IG_API_VERSION") or "v23.0"

    print("\n— Instagram —")
    token = ask("Instagram access token", env.get("IG_ACCESS_TOKEN", ""))
    if token:
        user_id = check_instagram(token, version, env.get("IG_USER_ID", ""))
        if user_id:
            set_key(str(ENV_PATH), "IG_ACCESS_TOKEN", token, quote_mode="never")
            set_key(str(ENV_PATH), "IG_USER_ID", user_id, quote_mode="never")
        else:
            print("  Token saxlanmadı. Yenidən cəhd et.")

    print("\n— Cloudinary (kompüterdəki faylları paylaşmaq üçün) —")
    cloud = ask("Cloud name", env.get("CLOUDINARY_CLOUD_NAME", ""), secret=False)
    key = ask("API Key", env.get("CLOUDINARY_API_KEY", ""), secret=False)
    secret = ask("API Secret", env.get("CLOUDINARY_API_SECRET", ""))
    if cloud and key and secret:
        if check_cloudinary(cloud, key, secret):
            set_key(str(ENV_PATH), "CLOUDINARY_CLOUD_NAME", cloud, quote_mode="never")
            set_key(str(ENV_PATH), "CLOUDINARY_API_KEY", key, quote_mode="never")
            set_key(str(ENV_PATH), "CLOUDINARY_API_SECRET", secret, quote_mode="never")
        else:
            print("  Cloudinary açarları saxlanmadı.")

    os.chmod(ENV_PATH, 0o600)
    saved = dotenv_values(ENV_PATH)
    if saved.get("IG_ACCESS_TOKEN"):
        print("\nHazırdır. Claude-da yeni sessiya aç və yaz: \"Instagram hesab məlumatlarımı göstər\".\n")
        return 0
    print("\nInstagram token-i hələ saxlanmayıb. Token-i alıb skripti yenidən işlət.\n")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nDayandırıldı.")
        sys.exit(1)
