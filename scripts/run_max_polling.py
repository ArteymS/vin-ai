#!/usr/bin/env python3
"""Live MAX Messenger Bot Long-Polling Runner for VIN.AI.

Usage:
    1. Set MAX_BOT_TOKEN in .env (from MAX @MasterBot / dev.max.ru)
    2. Run: python3 scripts/run_max_polling.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.channels.max_poller import max_poller  # noqa: E402
from backend.config import settings  # noqa: E402
from backend.database import db  # noqa: E402


async def main() -> None:
    token = settings.max_bot_token.strip()
    if not token:
        print("[ERROR] MAX_BOT_TOKEN не задан в .env. Получите токен у @MasterBot или на dev.max.ru.")
        return

    await db.init()
    res = await max_poller.verify_token(token)
    if not res.get("ok"):
        print("[ERROR] Не удалось подключиться к MAX API:", res.get("error"))
        return

    bot = res.get("bot") or {}
    print("[VIN.AI MAX Bot] Connected: %s (@%s) at %s" % (bot.get("name"), bot.get("username"), res.get("api_base_url")))
    await max_poller.start_if_configured()
    try:
        while True:
            await asyncio.sleep(5)
    except KeyboardInterrupt:
        await max_poller.stop()


if __name__ == "__main__":
    asyncio.run(main())
