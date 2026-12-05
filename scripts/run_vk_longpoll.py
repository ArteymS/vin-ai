"""Standalone VK Bots Long Poll runner for VIN.AI (works locally without public HTTPS).

Requires VK_GROUP_TOKEN and VK_GROUP_ID in `.env`. Uses `groups.getLongPollServer`,
passes `message_new` through `vk_adapter.handle_webhook`, and replies via `messages.send`.

Usage:
    python3 scripts/run_vk_longpoll.py
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import sys
from pathlib import Path
from typing import Any, Dict

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.channels.vk_adapter import vk_adapter  # noqa: E402
from backend.config import settings  # noqa: E402
from backend.database import db  # noqa: E402


async def run_vk_longpoll() -> None:
    token = (settings.vk_group_token or os.getenv("VK_GROUP_TOKEN") or "").strip()
    group_id = (os.getenv("VK_GROUP_ID") or "").strip()
    if not token or not group_id:
        print("Error: set VK_GROUP_TOKEN and VK_GROUP_ID in .env before running VK Long Poll bot.")
        sys.exit(1)

    await db.init()
    api_v = "5.199"
    print("VIN.AI VK Long Poll bot started...", flush=True)
    async with httpx.AsyncClient(timeout=35.0, trust_env=False) as client:
        srv_resp = await client.get(
            "https://api.vk.com/method/groups.getLongPollServer",
            params={"group_id": group_id, "access_token": token, "v": api_v},
        )
        srv = srv_resp.json().get("response") or {}
        server = srv.get("server")
        key = srv.get("key")
        ts = srv.get("ts")
        if not server or not key:
            raise RuntimeError("Failed to obtain VK Long Poll server: %s" % srv_resp.text)

        while True:
            try:
                lp = await client.get(
                    server,
                    params={"act": "a_check", "key": key, "ts": ts, "wait": 25},
                )
                data = lp.json()
                if "ts" in data:
                    ts = data["ts"]
                if data.get("failed"):
                    srv_resp = await client.get(
                        "https://api.vk.com/method/groups.getLongPollServer",
                        params={"group_id": group_id, "access_token": token, "v": api_v},
                    )
                    srv = srv_resp.json().get("response") or {}
                    server, key, ts = srv.get("server"), srv.get("key"), srv.get("ts")
                    continue

                for ev in data.get("updates") or []:
                    if ev.get("type") not in ("message_new", "message_event"):
                        continue
                    reply: Dict[str, Any] = await vk_adapter.handle_webhook(ev)
                    ev_ans = reply.get("vk_event_answer") or {}
                    if ev_ans.get("event_id"):
                        await client.post(
                            "https://api.vk.com/method/messages.sendMessageEventAnswer",
                            data={
                                "event_id": ev_ans["event_id"],
                                "user_id": ev_ans["user_id"],
                                "peer_id": ev_ans["peer_id"],
                                "access_token": token,
                                "v": api_v,
                            },
                        )
                    msg_payload = reply.get("vk_messages_send") or {}
                    if msg_payload.get("peer_id") and msg_payload.get("message"):
                        send_data: Dict[str, Any] = {
                            "peer_id": msg_payload["peer_id"],
                            "message": msg_payload["message"],
                            "random_id": random.randint(1, 2_000_000_000),
                            "access_token": token,
                            "v": api_v,
                        }
                        if msg_payload.get("keyboard"):
                            send_data["keyboard"] = json.dumps(msg_payload["keyboard"], ensure_ascii=False)
                        await client.post(
                            "https://api.vk.com/method/messages.send",
                            data=send_data,
                        )
            except Exception as exc:
                print("VK Long Poll retry: %s" % exc, flush=True)
                await asyncio.sleep(3.0)


if __name__ == "__main__":
    asyncio.run(run_vk_longpoll())
