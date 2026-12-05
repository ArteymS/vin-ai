"""Telegram Bot & Telegram Mini App Adapter."""

from __future__ import annotations

from typing import Any, Dict, List

from backend.channels.gateway import omnichannel_gateway
from backend.config import settings


class TelegramBotAdapter:
    """Processes Telegram Bot API updates (text, photo, voice, Mini App launch)."""

    CHANNEL = "telegram"

    async def handle_webhook(self, update: Dict[str, Any]) -> Dict[str, Any]:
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
        inline_keyboard.append(
            [
                {
                    "text": "🚀 Открыть VIN.AI Mini App",
                    "web_app": {"url": settings.telegram_mini_app_url},
                }
            ]
        )

        return {
            "platform": "Telegram",
            "unified_user_id": gw_res["unified_user_id"],
            "telegram_sendMessage": {
                "chat_id": chat_id or gw_res["external_user_id"],
                "text": agent.assistant_message,
                "parse_mode": "Markdown",
                "reply_markup": {"inline_keyboard": inline_keyboard},
            },
            "decoded_vehicle": agent.decoded_vehicle,
            "carts_count": len(agent.carts),
            "mcp_steps": len(agent.mcp_trace),
        }


telegram_adapter = TelegramBotAdapter()
