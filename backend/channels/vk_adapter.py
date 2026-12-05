"""VK (ВКонтакте) Community Bot & VK Mini Apps Adapter."""

from __future__ import annotations

from typing import Any, Dict, List

from backend.channels.gateway import omnichannel_gateway
from backend.config import settings


class VkBotAdapter:
    """Processes VK Callback API events (confirmation + message_new) & VK Mini Apps."""

    CHANNEL = "vk"

    async def handle_webhook(self, event: Dict[str, Any]) -> Any:
        event_type = event.get("type", "message_new")
        if event_type == "confirmation":
            return settings.vk_confirmation_code

        obj = (event.get("object") or {}).get("message") or event.get("object") or event
        external_user_id = str(obj.get("from_id") or event.get("user_id") or "vk_demo_user")
        text = str(obj.get("text") or event.get("text") or "Подбор запчастей").strip()

        attachments = obj.get("attachments") or []
        attachment_type = event.get("attachment_type") or "text"
        for att in attachments:
            if att.get("type") == "photo":
                attachment_type = "sts_photo"
            elif att.get("type") == "audio_message":
                attachment_type = "voice"

        gw_res = await omnichannel_gateway.handle_incoming(
            channel=self.CHANNEL,
            external_user_id=external_user_id,
            message=text,
            vehicle_type=event.get("vehicle_type", "passenger"),
            profile_type=event.get("profile_type", "b2c"),
            city=event.get("city", "moskva"),
            attachment_type=attachment_type,
        )
        return self.format_reply(gw_res)

    def format_reply(self, gw_res: Dict[str, Any]) -> Dict[str, Any]:
        agent = gw_res["agent_response"]
        buttons: List[List[Dict[str, Any]]] = []
        for cart in agent.carts:
            buttons.append(
                [
                    {
                        "action": {
                            "type": "callback",
                            "label": "%s · %s ₽ (ЮKassa)" % (cart.title, cart.total_rub),
                            "payload": "{\"cmd\":\"pay\",\"tier\":\"%s\"}" % cart.tier,
                        },
                        "color": "primary" if cart.recommended else "secondary",
                    }
                ]
            )
        buttons.append(
            [
                {
                    "action": {
                        "type": "open_app",
                        "app_id": int(settings.vk_mini_app_id or "51990001"),
                        "label": "Открыть VIN.AI (VK Mini App)",
                    }
                }
            ]
        )

        return {
            "platform": "VK",
            "unified_user_id": gw_res["unified_user_id"],
            "vk_messages_send": {
                "peer_id": gw_res["external_user_id"],
                "message": agent.assistant_message,
                "keyboard": {"inline": True, "buttons": buttons},
            },
            "decoded_vehicle": agent.decoded_vehicle,
            "carts_count": len(agent.carts),
            "mcp_steps": len(agent.mcp_trace),
        }


vk_adapter = VkBotAdapter()
