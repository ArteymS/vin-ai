"""MAX Messenger Bot Adapter (российский мессенджер MAX).

Supports text, photo attachments (СТС, заказ-наряды), voice ASR transcripts,
3 cart cards, and YooKassa SBP/card/B2B payment buttons.
"""

from __future__ import annotations

from typing import Any, Dict, List

from backend.channels.gateway import omnichannel_gateway
from backend.config import settings
from backend.demo_scenarios import DEMO_SCENARIOS


class MaxBotAdapter:
    """Normalizes MAX Bot Webhook / Update events and formats rich MAX interactive messages."""

    CHANNEL = "max"

    def build_welcome_payload(self) -> Dict[str, Any]:
        """Welcome message & 4 1-click demo buttons for MAX bot_started / /start."""
        buttons: List[List[Dict[str, str]]] = [
            [{"type": "callback", "text": "🚗 ТО-60000 Kia Rio IV", "payload": "demo:b2c_sts_kia_rio"}],
            [{"type": "callback", "text": "⚡ СТО: Диски BMW X5 срочно", "payload": "demo:b2b_sto_urgent_bmw"}],
            [{"type": "callback", "text": "🚛 Тягач SITRAK + SAF", "payload": "demo:truck_fleet_sitrak_saf"}],
            [{"type": "callback", "text": "📊 Сверка счетов ЮKassa MCP", "payload": "demo:yookassa_mcp_finops"}],
        ]
        return {
            "text": (
                "👋 Добро пожаловать в **VIN.AI** — ИИ-снабженец автозапчастей с живым контуром **ЮKassa MCP**!\n\n"
                "Отправьте **фото СТС / заказ-наряда**, **VIN**, **госномер РФ** (например `А777ОР777`) "
                "или текстовый запрос (например *«диски и колодки на BMW X5 срочно»*).\n\n"
                "Или запустите готовый сценарий в 1 клик:"
            ),
            "format": "markdown",
            "attachments": [
                {
                    "type": "inline_keyboard",
                    "payload": {"buttons": buttons},
                }
            ],
        }

    async def handle_webhook(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        # Handle callback button press: pay:<session_id>:<tier> or demo:<scenario_id>
        callback = payload.get("callback") or {}
        callback_id = str(callback.get("callback_id") or payload.get("callback_id") or "")
        if callback or payload.get("update_type") == "message_callback":
            cb_payload = str(callback.get("payload") or payload.get("callback_payload") or "")
            sender = (callback.get("user") or payload.get("sender") or {})
            external_user_id = str(sender.get("user_id") or payload.get("user_id") or "max_demo_user")
            if cb_payload.startswith("pay:"):
                out = await self._handle_payment_callback(cb_payload, external_user_id)
                if callback_id:
                    out["callback_id"] = callback_id
                return out
            if cb_payload.startswith("demo:"):
                scenario_id = cb_payload.split(":", 1)[1].strip() or "b2c_sts_kia_rio"
                sc = DEMO_SCENARIOS.get(scenario_id) or DEMO_SCENARIOS["b2c_sts_kia_rio"]
                req_obj = sc["request"]  # type: ignore[assignment]
                gw_res = await omnichannel_gateway.handle_incoming(
                    channel=self.CHANNEL,
                    external_user_id=external_user_id,
                    message=req_obj.message,  # type: ignore[attr-defined]
                    vehicle_type=req_obj.vehicle_type,  # type: ignore[attr-defined]
                    profile_type=req_obj.profile_type,  # type: ignore[attr-defined]
                    city=req_obj.city,  # type: ignore[attr-defined]
                    attachment_type=req_obj.attachment_type,  # type: ignore[attr-defined]
                    attachment_text=req_obj.attachment_text,  # type: ignore[attr-defined]
                )
                out = self.format_reply(gw_res)
                if callback_id:
                    out["callback_id"] = callback_id
                return out

        message_obj = payload.get("message") or payload
        sender = message_obj.get("sender") or payload.get("sender") or {}
        external_user_id = str(sender.get("user_id") or payload.get("user_id") or "max_demo_user")
        body = message_obj.get("body") or {}
        text = str(body.get("text") or payload.get("text") or "Подбор по СТС").strip()
        if text in ("/start", "/demo", "Старт", "Меню"):
            return {
                "platform": "MAX",
                "unified_user_id": "usr_demo_unified_01",
                "recipient_id": external_user_id,
                "max_api_payload": self.build_welcome_payload(),
                "carts_count": 0,
                "mcp_steps": 0,
            }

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
        created = await omnichannel_gateway.create_payment_from_session(
            channel=self.CHANNEL,
            session_id=session_id,
            tier=tier,
            external_user_id=external_user_id,
        )
        pay_res = created["payment"]
        order_id = created["order_id"]
        amount_rub = created["amount_rub"]
        pay_url = str(created["pay_url"] or "")
        reply_text = (
            "Заказ **%s** сформирован через ЮKassa MCP (%s ₽).\n"
            "Статус: `%s`.\nСсылка на оплату: %s"
            % (order_id, amount_rub, pay_res.get("status", "pending"), pay_url)
        )
        buttons: List[List[Dict[str, str]]] = []
        if pay_url.startswith("https://"):
            buttons.append([{"type": "link", "text": "💳 Оплатить %s ₽ в ЮKassa" % amount_rub, "url": pay_url}])
        frontend_base = (settings.frontend_url or "").strip().rstrip("/")
        if frontend_base.startswith("https://"):
            buttons.append([{"type": "link", "text": "📦 Мои заказы VIN.AI", "url": "%s/orders" % frontend_base}])
        else:
            buttons.append([{"type": "callback", "text": "🔄 Запустить ещё демо-сценарий", "payload": "demo:b2c_sts_kia_rio"}])

        api_payload: Dict[str, Any] = {
            "text": reply_text,
            "format": "markdown",
        }
        if buttons:
            api_payload["attachments"] = [{"type": "inline_keyboard", "payload": {"buttons": buttons}}]

        return {
            "platform": "MAX",
            "unified_user_id": created["unified_user_id"],
            "recipient_id": external_user_id,
            "order_id": order_id,
            "payment": pay_res,
            "max_api_payload": api_payload,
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
        frontend_base = (settings.frontend_url or "").strip().rstrip("/")
        if frontend_base.startswith("https://"):
            buttons.append(
                [
                    {
                        "type": "link",
                        "text": "Открыть веб-кабинет VIN.AI",
                        "url": frontend_base,
                    }
                ]
            )
        if not buttons:
            buttons.append(
                [
                    {
                        "type": "callback",
                        "text": "🚗 Подобрать запчасти по СТС",
                        "payload": "demo:b2c_sts_kia_rio",
                    }
                ]
            )

        api_payload: Dict[str, Any] = {
            "text": agent.assistant_message,
            "format": "markdown",
            "attachments": [
                {
                    "type": "inline_keyboard",
                    "payload": {"buttons": buttons},
                }
            ],
        }

        return {
            "platform": "MAX",
            "unified_user_id": gw_res["unified_user_id"],
            "recipient_id": gw_res["external_user_id"],
            "max_api_payload": api_payload,
            "decoded_vehicle": agent.decoded_vehicle,
            "carts_count": len(agent.carts),
            "mcp_steps": len(agent.mcp_trace),
        }


max_adapter = MaxBotAdapter()
