"""Unified Omnichannel Gateway linking web, mobile, MAX, Telegram, and VK via unified_user_id."""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict, Optional

from backend.agent_orchestrator import orchestrator
from backend.config import settings
from backend.database import db
from backend.schemas import AgentChatRequest, AgentChatResponse


class OmnichannelGateway:
    """Single entry point for all messenger & app channels without duplicating business logic."""

    async def handle_incoming(
        self,
        channel: str,
        external_user_id: str,
        message: str,
        vehicle_type: str = "passenger",
        profile_type: str = "b2c",
        city: str = "moskva",
        attachment_type: str = "text",
        attachment_text: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> Dict[str, Any]:
        unified_user_id = await db.resolve_unified_user(
            channel=channel,
            external_user_id=external_user_id,
            phone=phone,
            profile_type=profile_type,
        )

        req = AgentChatRequest(
            message=message,
            vehicle_type=vehicle_type,  # type: ignore[arg-type]
            profile_type=profile_type,  # type: ignore[arg-type]
            city=city,
            attachment_type=attachment_type,  # type: ignore[arg-type]
            attachment_text=attachment_text,
            channel=channel,  # type: ignore[arg-type]
            unified_user_id=unified_user_id,
        )
        agent_resp: AgentChatResponse = await orchestrator.process_query(req, unified_user_id)
        return {
            "unified_user_id": unified_user_id,
            "channel": channel,
            "external_user_id": external_user_id,
            "agent_response": agent_resp,
        }

    async def create_payment_from_session(
        self,
        channel: str,
        session_id: str,
        tier: str,
        external_user_id: str,
    ) -> Dict[str, Any]:
        """Create a real YooKassa MCP order & payment link from a saved messenger chat session."""
        uid = await db.resolve_unified_user(channel=channel, external_user_id=external_user_id)
        session = await db.fetch_one("SELECT * FROM chat_sessions WHERE id = ?", (session_id,))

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
        items = (selected_cart or {}).get("items") or [
            {"name": "Комплект запчастей VIN.AI", "qty": 1, "unit_price_rub": amount_rub}
        ]
        order_prefix = {"max": "MAX", "telegram": "TG", "vk": "VK"}.get(channel, "MSG")
        order_id = "ORD-%s-%s" % (order_prefix, uuid.uuid4().hex[:4].upper())
        idem_key = "%s-%s-%s" % (channel, order_id, uuid.uuid4().hex[:8])

        pay_res, _ = await orchestrator.yookassa_bridge.call_tool(
            "create_yookassa_payment",
            {
                "order_id": order_id,
                "amount_rub": amount_rub,
                "payment_method": "sbp",
                "idempotence_key": idem_key,
                "description": "%s · %s (%s)" % (order_prefix, order_id, vehicle_label),
                "return_url": "%s/orders" % settings.frontend_url.rstrip("/"),
                "items": items,
                "channel": channel,
            },
        )
        await db.create_order_with_payment(
            order_id=order_id,
            unified_user_id=uid,
            payload={
                "channel": channel,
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
        return {
            "unified_user_id": uid,
            "order_id": order_id,
            "amount_rub": amount_rub,
            "vehicle_label": vehicle_label,
            "payment": pay_res,
            "pay_url": pay_url,
        }


omnichannel_gateway = OmnichannelGateway()
