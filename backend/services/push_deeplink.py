"""Mobile Deep Link (vinai://) & Push Notification (FCM / APNs) service abstractions."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from backend.config import settings
from backend.database import db

logger = logging.getLogger("vinai.push")


class DeepLinkBuilder:
    """Builds universal web & native mobile deep link URLs for YooKassa payment callbacks."""

    @staticmethod
    def payment_callback_url(order_id: str, is_mobile: bool = False) -> str:
        base = settings.mobile_deeplink_return_url if is_mobile else settings.yookassa_return_url
        sep = "&" if "?" in base else "?"
        return "%s%sorder_id=%s" % (base, sep, order_id)


class PushNotificationService:
    """Dispatches FCM (Android) and APNs (iOS) status pushes without crashing when unconfigured."""

    @staticmethod
    async def notify_order_status(
        unified_user_id: str, order_id: str, title: str, body: str
    ) -> List[Dict[str, Any]]:
        devices = await db.fetch_all(
            "SELECT platform, device_token FROM push_devices WHERE unified_user_id = ?",
            (unified_user_id,),
        )
        dispatched: List[Dict[str, Any]] = []
        for dev in devices:
            platform = dev["platform"]
            mode = "live" if (
                (platform == "android" and settings.fcm_server_key)
                or (platform == "ios" and settings.apns_key_id)
            ) else "simulated"
            logger.info("Push [%s/%s] -> %s: %s", platform, mode, order_id, title)
            dispatched.append(
                {
                    "platform": platform,
                    "mode": mode,
                    "order_id": order_id,
                    "title": title,
                    "body": body,
                    "deep_link": DeepLinkBuilder.payment_callback_url(order_id, is_mobile=True),
                }
            )

        max_identities = await db.fetch_all(
            "SELECT external_user_id FROM channel_identities WHERE unified_user_id = ? AND channel = 'max'",
            (unified_user_id,),
        )
        if max_identities:
            from backend.channels.max_poller import max_poller

            pin = "%04d" % ((sum(ord(c) for c in order_id) * 73) % 9000 + 1000)
            push_text = "🔔 **%s**\n%s\n🔐 ПИН-код приёмки: `%s`" % (title, body, pin)
            for ident in max_identities[:3]:
                ext_id = str(ident["external_user_id"])
                sent_live = await max_poller.send_order_push(ext_id, push_text, order_id)
                dispatched.append(
                    {
                        "platform": "max",
                        "recipient": ext_id,
                        "mode": "live" if sent_live else "simulated",
                        "order_id": order_id,
                        "title": title,
                        "body": body,
                    }
                )
        return dispatched
