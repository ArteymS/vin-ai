"""Omnichannel Webhook & Simulator Endpoints (MAX, Telegram, ВКонтакте)."""

from __future__ import annotations

import hmac
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from fastapi.responses import PlainTextResponse

from backend.channels.max_adapter import max_adapter
from backend.channels.max_poller import max_poller
from backend.channels.telegram_adapter import telegram_adapter
from backend.channels.vk_adapter import vk_adapter
from backend.config import settings
from backend.schemas import MaxBotConnectRequest, OmnichannelSimulateRequest
from backend.security import require_operator_in_production

router = APIRouter(prefix="/channels", tags=["Omnichannel Bots (MAX, TG, VK)"])


@router.get("/info", summary="Конфигурация каналов (MAX, Telegram, VK, PWA, Mobile API)")
async def channels_info() -> Dict[str, Any]:
    return {
        "unified_identity_enabled": True,
        "channels": [
            {
                "id": "max",
                "name": "MAX Мессенджер",
                "bot_handle": "@vin_ai_bot",
                "url": "https://max.ru/vin_ai_bot",
                "features": ["Фото СТС и заказ-нарядов", "Голосовые запросы", "4 корзины", "Оплата ЮKassa СБП"],
                "webhook_endpoint": "/api/v1/channels/max/webhook",
            },
            {
                "id": "telegram",
                "name": "Telegram + Mini App",
                "bot_handle": "@vin_ai_parts_bot",
                "url": "https://t.me/vin_ai_parts_bot",
                "mini_app_url": settings.telegram_mini_app_url,
                "features": ["Telegram Mini App", "Inline-корзины", "СБП QR", "Уведомления о доставке"],
                "webhook_endpoint": "/api/v1/channels/telegram/webhook",
            },
            {
                "id": "vk",
                "name": "ВКонтакте + VK Mini Apps",
                "bot_handle": "vk.com/vin_ai_parts",
                "url": "https://vk.com/vin_ai_parts",
                "vk_mini_app_id": settings.vk_mini_app_id,
                "features": ["Бот сообщества VK", "VK Mini Apps", "Callback API", "Повтор заказа в 1 клик"],
                "webhook_endpoint": "/api/v1/channels/vk/webhook",
            },
        ],
    }


@router.post("/max/webhook", summary="Webhook адаптера мессенджера MAX")
async def max_webhook(
    payload: Dict[str, Any] = Body(...),
    x_max_bot_api_secret: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    expected = settings.max_webhook_secret.strip()
    if expected:
        actual = (x_max_bot_api_secret or "").strip()
        if not hmac.compare_digest(expected, actual):
            raise HTTPException(status_code=403, detail="Invalid MAX webhook secret")
    return await max_adapter.handle_webhook(payload)


@router.post("/telegram/webhook", summary="Webhook адаптера Telegram + Mini App")
async def telegram_webhook(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    return await telegram_adapter.handle_webhook(payload)


@router.post("/vk/webhook", summary="Webhook Callback API сообщества ВКонтакте")
async def vk_webhook(payload: Dict[str, Any] = Body(...)) -> Any:
    expected = settings.vk_secret_key.strip()
    if expected and payload.get("type") != "confirmation":
        actual = str(payload.get("secret") or "").strip()
        if not hmac.compare_digest(expected, actual):
            raise HTTPException(status_code=403, detail="Invalid VK Callback secret")
    res = await vk_adapter.handle_webhook(payload)
    if isinstance(res, str):
        return PlainTextResponse(content=res)
    return res


@router.get("/max/status", summary="Живой статус фонового бота MAX (platform-api2.max.ru)")
async def get_max_bot_status() -> Dict[str, Any]:
    return max_poller.get_status()


@router.post("/max/connect", summary="Подключить токен бота MAX и запустить живой Long-Polling без рестарта")
async def connect_max_bot(
    req: MaxBotConnectRequest,
    _: None = Depends(require_operator_in_production),
) -> Dict[str, Any]:
    return await max_poller.connect_and_start(req.bot_token, persist_env=req.persist_env)


@router.post("/max/disconnect", summary="Остановить фоновый Long-Polling бота MAX")
async def disconnect_max_bot(
    _: None = Depends(require_operator_in_production),
) -> Dict[str, Any]:
    await max_poller.stop()
    return {"ok": True, "status": max_poller.get_status()}


@router.post("/simulate", summary="Живой симулятор диалога в MAX / Telegram / VK для демонстрации")
async def simulate_channel_message(req: OmnichannelSimulateRequest) -> Dict[str, Any]:
    if req.channel == "max":
        return await max_adapter.handle_webhook(
            {
                "user_id": req.external_user_id,
                "text": req.message,
                "vehicle_type": req.vehicle_type,
                "profile_type": req.profile_type,
                "city": req.city,
                "attachment_type": req.attachment_type,
            }
        )
    if req.channel == "telegram":
        return await telegram_adapter.handle_webhook(
            {
                "user_id": req.external_user_id,
                "text": req.message,
                "vehicle_type": req.vehicle_type,
                "profile_type": req.profile_type,
                "city": req.city,
                "attachment_type": req.attachment_type,
            }
        )
    return await vk_adapter.handle_webhook(
        {
            "type": "message_new",
            "user_id": req.external_user_id,
            "text": req.message,
            "vehicle_type": req.vehicle_type,
            "profile_type": req.profile_type,
            "city": req.city,
            "attachment_type": req.attachment_type,
        }
    )
