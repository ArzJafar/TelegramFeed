"""Interactive Telegram connection helper (used by `telegramfeed telegram connect`).

Runs inside the API container with the session volume mounted, so the Telethon
session is persisted. Prompts for phone, verification code, and optional 2FA.
Never logs the code/2FA password or the session string.
"""

import asyncio
import getpass
import logging
from pathlib import Path

from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _session_path() -> Path:
    settings = get_settings()
    p = Path(settings.session_path)
    p.mkdir(parents=True, exist_ok=True)
    return p / f"{settings.session_name}.session"


async def _prompt_phone() -> str:
    while True:
        phone = input("Telegram phone number (+country code, e.g. +989...): ").strip()
        if phone.startswith("+") and len(phone) > 6:
            return phone
        print("Please include the country code, e.g. +989...")


async def _complete_2fa(client: TelegramClient, sess: Path) -> int:
    pw = getpass.getpass("Two-step verification password (input hidden): ")
    try:
        await client.sign_in(password=pw)
    except Exception as exc:
        print(f"2FA failed: {exc}")
        return 1
    else:
        me = await client.get_me()
        print(f"Authorized (2FA): {me.first_name} {me.last_name}" if me else "Authorized (2FA).")
        print(f"Session saved to: {sess}")
        return 0


async def run_interactive_connect() -> int:
    settings = get_settings()
    if not settings.api_id or not settings.api_hash:
        print("API_ID/API_HASH are not set. Run: ./telegramfeed telegram setup  first.")
        return 1

    sess = _session_path()
    if sess.exists():
        print(
            f"A session already exists at {sess}. To re-authenticate, remove it first or use 'reconnect' with --force."
        )
        # proceed anyway to allow re-auth (will prompt)

    client = TelegramClient(str(sess), settings.api_id, settings.api_hash)
    try:
        await client.connect()
        if await client.is_user_authorized():
            me = await client.get_me()
            print(
                f"Already authorized as: {me.first_name} {me.last_name} (@{me.username})"
                if me
                else "Already authorized."
            )
        else:
            phone = await _prompt_phone()
            await client.start(phone=phone)
            me = await client.get_me()
            print(
                f"Authorized as: {me.first_name} {me.last_name} (@{me.username})"
                if me
                else "Authorized."
            )
            print(f"Session saved to: {sess}")
    except SessionPasswordNeededError:
        return await _complete_2fa(client, sess)
    except (PhoneNumberInvalidError, PhoneCodeInvalidError) as exc:
        print(f"Login failed (check phone/code): {exc}")
        return 1
    except FloodWaitError as exc:
        print(f"Telegram rate limit: wait {exc.seconds}s and try again.")
        return 1
    except Exception as exc:
        print(f"Connection error: {exc}")
        return 1
    finally:
        await client.disconnect()
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(asyncio.run(run_interactive_connect()))
