"""Embedded Background Long-Polling Runner for MAX Messenger Bot (platform-api2.max.ru)."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

from backend.channels.max_adapter import max_adapter
from backend.config import persist_env_var, settings
from backend.ocr_service import recognize_document_image


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MaxPollerManager:
    """Manages live MAX Bot long-polling inside FastAPI or standalone CLI without requiring a webhook domain."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task[None]] = None
        self._stop_event: Optional[asyncio.Event] = None
        self.active_base_url: str = settings.max_api_base_url.rstrip("/")
        self.bot_info: Optional[Dict[str, Any]] = None
        self.messages_processed: int = 0
        self.last_event_at: Optional[str] = None
        self.last_error: Optional[str] = None

    async def verify_token(self, token: str, base_url: Optional[str] = None) -> Dict[str, Any]:
        clean_tok = token.strip()
        if not clean_tok:
            return {"ok": False, "error": "Токен MAX_BOT_TOKEN пуст."}

        candidates = []
        for u in (
            base_url or settings.max_api_base_url,
            "https://platform-api2.max.ru",
            "https://platform-api.max.ru",
        ):
            cu = (u or "").strip().rstrip("/")
            if cu and cu not in candidates:
                candidates.append(cu)

        last_err = "Не удалось подключиться к MAX Bot API"
        # Russian Ministry of Digital Development TLS root requires verify=False on macOS/containers
        async with httpx.AsyncClient(timeout=8.0, verify=False, trust_env=False) as client:
            for url in candidates:
                try:
                    resp = await client.get("%s/me" % url, headers={"Authorization": clean_tok})
                    if resp.status_code == 200:
                        data = resp.json() or {}
                        uname = data.get("username") or ""
                        self.active_base_url = url
                        info = {
                            "user_id": data.get("user_id"),
                            "name": data.get("first_name") or data.get("name") or "VIN.AI MAX Bot",
                            "username": uname,
                            "url": ("https://max.ru/%s" % uname) if uname else "https://max.ru/se14862059_1_bot",
                        }
                        self.bot_info = info
                        self.last_error = None
                        return {"ok": True, "api_base_url": url, "bot": info}
                    last_err = "HTTP %s: %s" % (resp.status_code, resp.text[:160])
                except Exception as exc:
                    last_err = str(exc)

        self.last_error = last_err
        return {"ok": False, "error": last_err}

    async def start_if_configured(self) -> None:
        token = (settings.max_bot_token or "").strip()
        if not token:
            return
        if self._task and not self._task.done():
            return
        check = await self.verify_token(token)
        if not check.get("ok"):
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._poll_loop())

    async def connect_and_start(self, token: str, persist_env: bool = True) -> Dict[str, Any]:
        clean_tok = token.strip()
        check = await self.verify_token(clean_tok)
        if not check.get("ok"):
            return {"ok": False, "error": check.get("error"), "status": self.get_status()}

        await self.stop()
        settings.max_bot_token = clean_tok
        settings.max_api_base_url = self.active_base_url
        if persist_env:
            persist_env_var("MAX_BOT_TOKEN", clean_tok)
            persist_env_var("MAX_API_BASE_URL", self.active_base_url)

        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._poll_loop())
        return {"ok": True, "status": self.get_status()}

    async def stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
        self._task = None
        self._stop_event = None

    def get_status(self) -> Dict[str, Any]:
        running = bool(self._task and not self._task.done())
        return {
            "configured": bool((settings.max_bot_token or "").strip()),
            "running": running,
            "api_base_url": self.active_base_url,
            "bot_info": self.bot_info,
            "messages_processed": self.messages_processed,
            "last_event_at": self.last_event_at,
            "last_error": self.last_error,
        }

    async def send_order_push(self, external_user_id: str, text: str, order_id: str) -> bool:
        """Send proactive status notification to a real numeric MAX user without blocking demo runs."""
        token = (settings.max_bot_token or "").strip()
        uid_clean = str(external_user_id or "").strip()
        if not token or not uid_clean.isdigit():
            return False

        track_url = "%s/track/%s" % ((settings.frontend_url or "https://vinai.space").strip().rstrip("/"), order_id)
        if track_url.startswith("http://vinai.space"):
            track_url = "https://" + track_url[len("http://"):]
        buttons: List[List[Dict[str, str]]] = [
            [{"type": "callback", "text": "📦 Мои заказы и ПИН", "payload": "menu:orders"}]
        ]
        if track_url.startswith("https://"):
            buttons.insert(0, [{"type": "link", "text": "🚚 Живой трекинг заказа", "url": track_url}])

        payload = {
            "text": text,
            "format": "markdown",
            "attachments": [{"type": "inline_keyboard", "payload": {"buttons": buttons}}],
        }
        try:
            async with httpx.AsyncClient(timeout=6.0, verify=False, trust_env=False) as client:
                resp = await client.post(
                    "%s/messages" % self.active_base_url,
                    headers={"Authorization": token},
                    params={"user_id": int(uid_clean)},
                    json=payload,
                )
                return resp.status_code == 200
        except Exception:
            return False

    async def _enrich_image_attachments(self, client: httpx.AsyncClient, upd: Dict[str, Any]) -> None:
        msg = upd.get("message") or {}
        body = msg.get("body") or {}
        attachments = body.get("attachments") or []
        for att in attachments:
            if att.get("type") == "image" and not att.get("ocr_text"):
                img_url = str((att.get("payload") or {}).get("url") or att.get("url") or "").strip()
                if img_url.startswith("https://"):
                    try:
                        img_resp = await client.get(img_url)
                        if img_resp.status_code == 200 and len(img_resp.content) > 32:
                            b64 = base64.b64encode(img_resp.content).decode("ascii")
                            ocr = await recognize_document_image(
                                image_base64=b64,
                                filename="max_photo.jpg",
                                mime_type=img_resp.headers.get("content-type", "image/jpeg"),
                                attachment_type="sts_photo",
                            )
                            att["ocr_text"] = ocr.get("extracted_text") or ""
                    except Exception:
                        pass

    async def _process_update(self, client: httpx.AsyncClient, base_url: str, upd: Dict[str, Any]) -> None:
        upd_type = str(upd.get("update_type") or "")
        if upd_type == "bot_started":
            chat_id = upd.get("chat_id")
            user_id = (upd.get("user") or {}).get("user_id")
            send_params: Dict[str, Any] = {}
            if chat_id:
                send_params["chat_id"] = chat_id
            elif user_id:
                send_params["user_id"] = user_id
            if send_params:
                await client.post(
                    "%s/messages" % base_url,
                    params=send_params,
                    json=max_adapter.build_welcome_payload(),
                )
            self.messages_processed += 1
            self.last_event_at = _now_iso()
            return

        if upd_type in ("message_created", "message_callback"):
            if upd_type == "message_created":
                await self._enrich_image_attachments(client, upd)

            reply = await max_adapter.handle_webhook(upd)
            cb = upd.get("callback") or {}
            cb_id = str(cb.get("callback_id") or reply.get("callback_id") or "")
            if upd_type == "message_callback" and cb_id:
                try:
                    await client.post(
                        "%s/answers" % base_url,
                        params={"callback_id": cb_id},
                        json={"notification": "VIN.AI обработал запрос"},
                    )
                except Exception:
                    pass

            msg = upd.get("message") or {}
            recipient = msg.get("recipient") or {}
            chat_id = recipient.get("chat_id") or upd.get("chat_id")
            user_id = (
                (msg.get("sender") or {}).get("user_id")
                or (cb.get("user") or {}).get("user_id")
                or reply.get("recipient_id")
            )
            send_params = {}
            if chat_id:
                send_params["chat_id"] = chat_id
            elif user_id:
                send_params["user_id"] = user_id

            if send_params:
                await client.post(
                    "%s/messages" % base_url,
                    params=send_params,
                    json=reply["max_api_payload"],
                )
            self.messages_processed += 1
            self.last_event_at = _now_iso()

    async def _poll_loop(self) -> None:
        token = (settings.max_bot_token or "").strip()
        base_url = self.active_base_url
        marker: Optional[int] = None
        stop_ev = self._stop_event or asyncio.Event()

        async with httpx.AsyncClient(
            timeout=35.0,
            headers={"Authorization": token},
            verify=False,
            trust_env=False,
        ) as client:
            while not stop_ev.is_set():
                try:
                    params: Dict[str, Any] = {"timeout": 25}
                    if marker is not None:
                        params["marker"] = marker
                    resp = await client.get("%s/updates" % base_url, params=params)
                    if resp.status_code != 200:
                        self.last_error = "MAX /updates HTTP %s" % resp.status_code
                        await asyncio.sleep(3)
                        continue

                    self.last_error = None
                    data = resp.json() or {}
                    marker = data.get("marker", marker)
                    for upd in data.get("updates") or []:
                        await self._process_update(client, base_url, upd)
                except asyncio.CancelledError:
                    break
                except Exception as exc:
                    self.last_error = str(exc)[:180]
                    await asyncio.sleep(3)


max_poller = MaxPollerManager()
