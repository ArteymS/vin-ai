"""Standalone Telegram Long-Polling runner for VIN.AI Bot (no domain/HTTPS required).

Reads TELEGRAM_BOT_TOKEN from `.env`, polls `getUpdates`, forwards updates through
`telegram_adapter.handle_webhook`, and replies via `sendMessage` with YooKassa inline buttons.

Usage:
    python3 scripts/run_telegram_polling.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any, Dict

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.channels.telegram_adapter import telegram_adapter  # noqa: E402
from backend.config import settings  # noqa: E402
from backend.database import db  # noqa: E402


async def run_polling() -> None:
    token = (settings.telegram_bot_token or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        print("Error: set TELEGRAM_BOT_TOKEN in .env before running Telegram polling bot.")
        sys.exit(1)

    await db.init()
    base = "https://api.telegram.org/bot%s" % token
    offset = 0
    print("VIN.AI Telegram polling bot started...", flush=True)

    async with httpx.AsyncClient(timeout=35.0, trust_env=False) as client:
        while True:
            try:
                resp = await client.get(
                    "%s/getUpdates" % base,
                    params={"offset": offset, "timeout": 25},
                )
                if resp.status_code != 200:
                    await asyncio.sleep(3.0)
                    continue
                updates = resp.json().get("result") or []
                for upd in updates:
                    offset = max(offset, int(upd["update_id"]) + 1)
                    if not upd.get("message") and not upd.get("callback_query"):
                        continue
                    reply: Dict[str, Any] = await telegram_adapter.handle_webhook(upd)
                    cb_id = reply.get("callback_query_id")
                    if cb_id:
                        await client.post(
                            "%s/answerCallbackQuery" % base,
                            json={"callback_query_id": cb_id},
                        )
                    payload = reply.get("telegram_sendMessage") or {}
                    if payload.get("chat_id") and payload.get("text"):
                        await client.post("%s/sendMessage" % base, json=payload)
            except Exception as exc:
                print("Polling retry after error: %s" % exc, flush=True)
                await asyncio.sleep(3.0)


if __name__ == "__main__":
    asyncio.run(run_polling())
