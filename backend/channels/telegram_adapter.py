"""Telegram Bot & Telegram Mini App Adapter."""

from __future__ import annotations

from typing import Any, Dict, List

from backend.channels.gateway import omnichannel_gateway
from backend.config import settings


class TelegramBotAdapter:
    """Processes Telegram Bot API updates (text, photo, voice, Mini App launch)."""

    CHANNEL = "telegram"

    async def handle_webhook(self, update: Dict[str, Any]) -> Dict[str, Any]:
        callback_query = update.get("callback_query") or {}
        if callback_query:
            cb_data = str(callback_query.get("data") or "")
            from_user = callback_query.get("from") or {}
            msg_obj = callback_query.get("message") or {}
            chat_obj = msg_obj.get("chat") or {}
            external_user_id = str(from_user.get("id") or "tg_demo_user")
            chat_id = chat_obj.get("id") or external_user_id
            if cb_data.startswith("yk_pay:"):
                parts = cb_data.split(":")
                session_id = parts[1] if len(parts) > 1 else ""
                tier = parts[2] if len(parts) > 2 else "optimum"
                created = await omnichannel_gateway.create_payment_from_session(
                    channel=self.CHANNEL,
                    session_id=session_id,
                    tier=tier,
                    external_user_id=external_user_id,
                )
                pay_res = created["payment"]
                pay_url = created["pay_url"]
                buttons: List[List[Dict[str, Any]]] = []
                if str(pay_url).startswith("https://"):
                    buttons.append(
                        [
                            {
                                "text": "💳 Оплатить %s ₽ в ЮKassa" % created["amount_rub"],
                                "url": pay_url,
                            }
                        ]
                    )
                text_body = (
                    "Заказ %s сформирован через ЮKassa MCP (%s ₽).\n"
                    "Статус: %s\nСсылка на оплату: %s"
                    % (
                        created["order_id"],
                        created["amount_rub"],
                        pay_res.get("status", "pending"),
                        pay_url,
                    )
                )
                return {
                    "platform": "Telegram",
                    "unified_user_id": created["unified_user_id"],
                    "order_id": created["order_id"],
                    "payment": pay_res,
                    "callback_query_id": callback_query.get("id"),
                    "telegram_sendMessage": {
                        "chat_id": chat_id,
                        "text": text_body,
                        **({"reply_markup": {"inline_keyboard": buttons}} if buttons else {}),
                    },
                }

        msg = update.get("message") or update.get("edited_message") or {}
        from_user = msg.get("from") or {}
        chat = msg.get("chat") or {}
        external_user_id = str(from_user.get("id") or update.get("user_id") or "tg_demo_user")
        chat_id = chat.get("id") or external_user_id

        text = str(msg.get("text") or msg.get("caption") or update.get("text") or "Подбор ТО").strip()
        attachment_type = update.get("attachment_type") or "text"
        if msg.get("photo"):
            attachment_type = "sts_photo"
        elif msg.get("voice"):
            attachment_type = "voice"

        gw_res = await omnichannel_gateway.handle_incoming(
            channel=self.CHANNEL,
            external_user_id=external_user_id,
            message=text,
            vehicle_type=update.get("vehicle_type", "passenger"),
            profile_type=update.get("profile_type", "b2c"),
            city=update.get("city", "moskva"),
            attachment_type=attachment_type,
        )
        return self.format_reply(gw_res, chat_id=chat_id)

    def format_reply(self, gw_res: Dict[str, Any], chat_id: Any = None) -> Dict[str, Any]:
        agent = gw_res["agent_response"]
        inline_keyboard: List[List[Dict[str, Any]]] = []
        for cart in agent.carts:
            inline_keyboard.append(
                [
                    {
                        "text": "💳 %s — %s ₽ (ЮKassa СБП)" % (cart.title, cart.total_rub),
                        "callback_data": "yk_pay:%s:%s" % (agent.session_id, cart.tier),
                    }
                ]
            )
        mini_app_url = (settings.telegram_mini_app_url or "").strip()
        if mini_app_url.startswith("https://"):
            inline_keyboard.append(
                [
                    {
                        "text": "🚀 Открыть VIN.AI Mini App",
                        "web_app": {"url": mini_app_url},
                    }
                ]
            )

        clean_text = (agent.assistant_message or "").replace("**", "").replace("`", "")
        return {
            "platform": "Telegram",
            "unified_user_id": gw_res["unified_user_id"],
            "telegram_sendMessage": {
                "chat_id": chat_id or gw_res["external_user_id"],
                "text": clean_text,
                "reply_markup": {"inline_keyboard": inline_keyboard},
            },
            "decoded_vehicle": agent.decoded_vehicle,
            "carts_count": len(agent.carts),
            "mcp_steps": len(agent.mcp_trace),
        }


telegram_adapter = TelegramBotAdapter()
