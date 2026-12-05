#!/usr/bin/env python3
"""Live MAX Messenger Bot Long-Polling Runner for VIN.AI.

Usage:
    1. Set MAX_BOT_TOKEN in .env (from MAX Business / Chat-bot console)
    2. Run: python3 scripts/run_max_polling.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.channels.max_adapter import max_adapter  # noqa: E402
from backend.config import settings  # noqa: E402
from backend.database import db  # noqa: E402


async def main() -> None:
    token = settings.max_bot_token.strip()
    base_url = settings.max_api_base_url.rstrip("/")
    if not token:
        print("[ERROR] MAX_BOT_TOKEN не задан в .env. Получите токен в панели MAX Бизнес.")
        return

    await db.init()
    headers = {"Authorization": token}
    print("[VIN.AI MAX Bot] Polling started (%s)..." % base_url)
    marker: Optional[int] = None

    async with httpx.AsyncClient(timeout=35.0, headers=headers, trust_env=False) as client:
        while True:
            try:
                params: Dict[str, Any] = {"timeout": 25}
                if marker is not None:
                    params["marker"] = marker
                resp = await client.get("%s/updates" % base_url, params=params)
                if resp.status_code != 200:
                    print("[MAX API]", resp.status_code, resp.text[:160])
                    await asyncio.sleep(3)
                    continue

                data = resp.json()
                marker = data.get("marker", marker)
                for upd in data.get("updates") or []:
                    upd_type = upd.get("update_type") or ""
                    if upd_type in ("message_created", "message_callback"):
                        reply = await max_adapter.handle_webhook(upd)
                        msg = upd.get("message") or {}
                        recipient = msg.get("recipient") or {}
                        chat_id = recipient.get("chat_id") or upd.get("chat_id")
                        user_id = (
                            (msg.get("sender") or {}).get("user_id")
                            or (upd.get("callback") or {}).get("user", {}).get("user_id")
                            or reply.get("recipient_id")
                        )
                        send_params: Dict[str, Any] = {}
                        if chat_id:
                            send_params["chat_id"] = chat_id
                        elif user_id:
                            send_params["user_id"] = user_id
                        await client.post(
                            "%s/messages" % base_url,
                            params=send_params,
                            json=reply["max_api_payload"],
                        )
            except KeyboardInterrupt:
                break
            except Exception as exc:
                print("[MAX Polling Error]", exc)
                await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
