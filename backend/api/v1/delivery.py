"""Multi-Carrier Delivery Quote API v1 (Yandex Express, Yandex NDD, Ozon, CDEK, Russian Post, Dellin)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter

from backend.delivery_service import calculate_delivery_quotes
from backend.schemas import DeliveryQuoteRequest

router = APIRouter(prefix="/delivery", tags=["Multi-Carrier Delivery"])


@router.post("/quote", summary="Рассчитать тарифы доставки по всем службам (тариф API + 50 ₽ буфер)")
async def quote_delivery_options(req: DeliveryQuoteRequest) -> Dict[str, Any]:
    return await calculate_delivery_quotes(
        city=req.city,
        address=req.address,
        postal_code=req.postal_code,
        weight_kg=req.weight_kg,
        length_cm=req.length_cm,
        width_cm=req.width_cm,
        height_cm=req.height_cm,
        cart_total_rub=req.cart_total_rub,
        profile_type=req.profile_type,
        vehicle_type=req.vehicle_type,
        is_oversized=req.is_oversized,
    )
