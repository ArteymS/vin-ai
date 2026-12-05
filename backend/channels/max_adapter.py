"""MAX Messenger Bot Adapter (российский мессенджер MAX).

Supports text, photo attachments (СТС, заказ-наряды), voice ASR transcripts,
3 cart cards, and YooKassa SBP/card/B2B payment buttons.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List

from backend.agent_orchestrator import orchestrator
from backend.channels.gateway import omnichannel_gateway
from backend.config import settings
from backend.database import db


class MaxBotAdapter:
    """Normalizes MAX Bot Webhook / Update events and formats rich MAX interactive messages."""

    CHANNEL = "max"

    async def handle_webhook(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        # Handle callback button press: pay:<session_id>:<tier>
        callback = payload.get("callback") or {}
        if callback or payload.get("update_type") == "message_callback":
            cb_payload = str(callback.get("payload") or payload.get("callback_payload") or "")
            sender = (callback.get("user") or payload.get("sender") or {})
            external_user_id = str(sender.get("user_id") or payload.get("user_id") or "max_demo_user")
            if cb_payload.startswith("pay:"):
                return await self._handle_payment_callback(cb_payload, external_user_id)

        message_obj = payload.get("message") or payload
        sender = message_obj.get("sender") or payload.get("sender") or {}
        external_user_id = str(sender.get("user_id") or payload.get("user_id") or "max_demo_user")
        body = message_obj.get("body") or {}
        text = str(body.get("text") or payload.get("text") or "Подбор по СТС").strip()

        attachments = body.get("attachments") or []
        attachment_type = payload.get("attachment_type") or "text"
        attachment_text = None
        for att in attachments:
            if att.get("type") == "image":
                attachment_type = "sts_photo"
                attachment_text = att.get("ocr_text") or text
            elif att.get("type") == "audio":
                attachment_type = "voice"
                attachment_text = att.get("transcript") or text

        gw_res = await omnichannel_gateway.handle_incoming(
            channel=self.CHANNEL,
            external_user_id=external_user_id,
            message=text,
            vehicle_type=payload.get("vehicle_type", "passenger"),
            profile_type=payload.get("profile_type", "b2c"),
            city=payload.get("city", "moskva"),
            attachment_type=attachment_type,
            attachment_text=attachment_text,
        )
        return self.format_reply(gw_res)

    async def _handle_payment_callback(self, cb_payload: str, external_user_id: str) -> Dict[str, Any]:
        parts = cb_payload.split(":")
        session_id = parts[1] if len(parts) > 1 else ""
        tier = parts[2] if len(parts) > 2 else "optimum"
        session = await db.fetch_one("SELECT * FROM chat_sessions WHERE id = ?", (session_id,))
        uid = await db.resolve_unified_user(channel=self.CHANNEL, external_user_id=external_user_id)

        selected_cart = None
        vehicle_label = "Автомобиль VIN.AI"
        if session:
            carts = json.loads(session.get("carts_json") or "[]")
            vehicle = json.loads(session.get("decoded_vehicle_json") or "{}")
            vehicle_label = "%s %s (%s)" % (
                vehicle.get("brand", "Авто"),
                vehicle.get("model", ""),
                vehicle.get("year", ""),
            )
            selected_cart = next((c for c in carts if c.get("tier") == tier), carts[0] if carts else None)

        amount_rub = int((selected_cart or {}).get("total_rub") or 4950)
        items = (selected_cart or {}).get("items") or [{"name": "Комплект запчастей VIN.AI", "qty": 1, "unit_price_rub": amount_rub}]
        order_id = "ORD-MAX-%s" % uuid.uuid4().hex[:4].upper()
        idem_key = "max-%s-%s" % (order_id, uuid.uuid4().hex[:8])

        pay_res, _ = await orchestrator.yookassa_bridge.call_tool(
            "create_yookassa_payment",
            {
                "order_id": order_id,
                "amount_rub": amount_rub,
                "payment_method": "sbp",
                "idempotence_key": idem_key,
                "description": "MAX · %s (%s)" % (order_id, vehicle_label),
                "return_url": "%s/orders" % settings.frontend_url.rstrip("/"),
                "items": items,
                "channel": "max",
            },
        )
        await db.create_order_with_payment(
            order_id=order_id,
            unified_user_id=uid,
            payload={
                "channel": "max",
                "profile_type": (session or {}).get("profile_type") or "b2c",
                "vehicle_type": (session or {}).get("vehicle_type") or "passenger",
                "vehicle_label": vehicle_label,
                "city": (session or {}).get("city") or "moskva",
                "tier": tier,
                "items": items,
                "amount_rub": amount_rub,
                "delivery_method": (selected_cart or {}).get("delivery_method") or "Экспресс / СДЭК",
                "delivery_eta": (selected_cart or {}).get("delivery_eta") or "Сегодня",
                "payment_method": "sbp",
            },
            payment_result=pay_res,
        )
        pay_url = pay_res.get("confirmation_url") or ("%s/orders" % settings.frontend_url.rstrip("/"))
        reply_text = (
            "Заказ **%s** сформирован через ЮKassa MCP (%s ₽).\n"
            "Статус: `%s`. Перейдите по ссылке для подтверждения оплаты:"
            % (order_id, amount_rub, pay_res.get("status", "pending"))
        )
        return {
            "platform": "MAX",
            "unified_user_id": uid,
            "recipient_id": external_user_id,
            "order_id": order_id,
            "payment": pay_res,
            "max_api_payload": {
                "text": reply_text,
                "format": "markdown",
                "attachments": [
                    {
                        "type": "inline_keyboard",
                        "payload": {
                            "buttons": [
                                [{"type": "link", "text": "Оплатить %s ₽ в ЮKassa" % amount_rub, "url": pay_url}],
                                [{"type": "link", "text": "Мои заказы VIN.AI", "url": "%s/orders" % settings.frontend_url.rstrip("/")}],
                            ]
                        },
                    }
                ],
            },
        }

    def format_reply(self, gw_res: Dict[str, Any]) -> Dict[str, Any]:
        agent = gw_res["agent_response"]
        buttons: List[List[Dict[str, str]]] = []
        for cart in agent.carts:
            buttons.append(
                [
                    {
                        "type": "callback",
                        "text": "Оплатить «%s» · %s ₽ (ЮKassa)" % (cart.title, cart.total_rub),
                        "payload": "pay:%s:%s" % (agent.session_id, cart.tier),
                    }
                ]
            )
        buttons.append(
            [
                {
                    "type": "link",
                    "text": "Открыть веб-кабинет VIN.AI",
                    "url": settings.frontend_url,
                }
            ]
        )

        return {
            "platform": "MAX",
            "unified_user_id": gw_res["unified_user_id"],
            "recipient_id": gw_res["external_user_id"],
            "max_api_payload": {
                "text": agent.assistant_message,
                "format": "markdown",
                "attachments": [
                    {
                        "type": "inline_keyboard",
                        "payload": {"buttons": buttons},
                    }
                ],
            },
            "decoded_vehicle": agent.decoded_vehicle,
            "carts_count": len(agent.carts),
            "mcp_steps": len(agent.mcp_trace),
        }


max_adapter = MaxBotAdapter()
