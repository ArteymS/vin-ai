"""VK (ВКонтакте) Community Bot & VK Mini Apps Adapter."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from backend.channels.gateway import omnichannel_gateway
from backend.config import settings


class VkBotAdapter:
    """Processes VK Callback API events (confirmation, message_new, message_event) & VK Mini Apps."""

    CHANNEL = "vk"

    async def handle_webhook(self, event: Dict[str, Any]) -> Any:
        event_type = event.get("type", "message_new")
        if event_type == "confirmation":
            return settings.vk_confirmation_code

        if event_type == "message_event":
            ev_obj = event.get("object") or event
            external_user_id = str(ev_obj.get("user_id") or "vk_demo_user")
            peer_id = ev_obj.get("peer_id") or external_user_id
            raw_payload = ev_obj.get("payload") or {}
            if isinstance(raw_payload, str):
                try:
                    raw_payload = json.loads(raw_payload)
                except Exception:
                    raw_payload = {}
            if raw_payload.get("cmd") == "pay":
                created = await omnichannel_gateway.create_payment_from_session(
                    channel=self.CHANNEL,
                    session_id=str(raw_payload.get("sid") or ""),
                    tier=str(raw_payload.get("tier") or "optimum"),
                    external_user_id=external_user_id,
                )
                pay_res = created["payment"]
                pay_url = created["pay_url"]
                link_buttons: List[List[Dict[str, Any]]] = []
                if str(pay_url).startswith("https://"):
                    link_buttons.append(
                        [
                            {
                                "action": {
                                    "type": "open_link",
                                    "link": pay_url,
                                    "label": "Оплатить %s ₽ в ЮKassa" % created["amount_rub"],
                                }
                            }
                        ]
                    )
                return {
                    "platform": "VK",
                    "unified_user_id": created["unified_user_id"],
                    "order_id": created["order_id"],
                    "payment": pay_res,
                    "vk_event_answer": {
                        "event_id": ev_obj.get("event_id"),
                        "user_id": ev_obj.get("user_id"),
                        "peer_id": peer_id,
                    },
                    "vk_messages_send": {
                        "peer_id": peer_id,
                        "message": (
                            "Заказ %s создан через ЮKassa MCP (%s ₽).\n"
                            "Статус: %s\nОплатить: %s"
                            % (
                                created["order_id"],
                                created["amount_rub"],
                                pay_res.get("status", "pending"),
                                pay_url,
                            )
                        ),
                        **({"keyboard": {"inline": True, "buttons": link_buttons}} if link_buttons else {}),
                    },
                }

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
                            "payload": json.dumps(
                                {"cmd": "pay", "sid": agent.session_id, "tier": cart.tier},
                                ensure_ascii=False,
                            ),
                        },
                        "color": "primary" if cart.recommended else "secondary",
                    }
                ]
            )
        vk_app_id = (settings.vk_mini_app_id or "").strip()
        if vk_app_id and vk_app_id != "51990001":
            buttons.append(
                [
                    {
                        "action": {
                            "type": "open_app",
                            "app_id": int(vk_app_id),
                            "label": "Открыть VIN.AI (VK Mini App)",
                        }
                    }
                ]
            )

        clean_text = (agent.assistant_message or "").replace("**", "").replace("`", "")
        return {
            "platform": "VK",
            "unified_user_id": gw_res["unified_user_id"],
            "vk_messages_send": {
                "peer_id": gw_res["external_user_id"],
                "message": clean_text,
                "keyboard": {"inline": True, "buttons": buttons},
            },
            "decoded_vehicle": agent.decoded_vehicle,
            "carts_count": len(agent.carts),
            "mcp_steps": len(agent.mcp_trace),
        }


vk_adapter = VkBotAdapter()
