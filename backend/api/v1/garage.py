"""Garage & Fleet Management API v1."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from backend.agent_orchestrator import orchestrator
from backend.database import db
from backend.pdf_invoice import generate_vinpass_pdf
from backend.schemas import (
    GarageAutoDecodeRequest,
    ReferralClaimRequest,
    VehicleCreateRequest,
    VehicleMileageUpdateRequest,
)
from backend.security import get_optional_user_id

router = APIRouter(prefix="/garage", tags=["Garage & Fleet"])


@router.get("/vehicles", summary="Список автомобилей/техники в гараже или автопарке")
async def get_vehicles(
    vehicle_type: Optional[str] = Query(default=None),
    unified_user_id: str = Depends(get_optional_user_id),
) -> List[Dict[str, Any]]:
    return await db.list_vehicles(unified_user_id=unified_user_id, vehicle_type=vehicle_type)


@router.post("/vehicles", summary="Добавить автомобиль, грузовик или мотоцикл в гараж")
async def add_vehicle(
    req: VehicleCreateRequest,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    return await db.create_vehicle(unified_user_id=unified_user_id, data=req.model_dump())


@router.get("/loyalty", summary="Баланс и история «Баллов Гаража» (кэшбэк 5% с оплат ЮKassa)")
async def get_garage_loyalty(
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    return await db.get_loyalty_summary(unified_user_id=unified_user_id)


@router.post("/decode-auto", summary="Автозаполнение данных авто в Гараже по VIN, Frame или госномеру РФ")
async def decode_auto_for_garage(req: GarageAutoDecodeRequest) -> Dict[str, Any]:
    raw = req.vin_or_plate.strip().upper().replace(" ", "")
    is_vin_or_frame = bool(re.match(r"^[A-HJ-NPR-Z0-9]{17}$", raw)) or (
        "-" in raw and len(raw) >= 9
    )
    if is_vin_or_frame:
        res, _ = await orchestrator.catalog_bridge.call_tool(
            "decode_vin_or_sts",
            {"vin_or_frame": raw, "vehicle_type": req.vehicle_type or "passenger"},
        )
    else:
        res, _ = await orchestrator.catalog_bridge.call_tool(
            "lookup_plate_number",
            {"plate_number": raw, "vehicle_type": req.vehicle_type or ""},
        )
    return {
        "vehicle": {
            "vehicle_type": res.get("vehicle_type") or req.vehicle_type or "passenger",
            "brand": res.get("brand") or "",
            "model": res.get("model") or "",
            "year": int(res.get("year") or 2022),
            "vin_or_frame": res.get("vin") or res.get("frame") or raw,
            "plate": res.get("normalized_plate") or res.get("plate") or ("" if is_vin_or_frame else raw),
            "engine": res.get("engine") or "",
            "axle_system": res.get("axle_system") or "",
        }
    }


@router.patch("/vehicles/{vehicle_id}/mileage", summary="Обновить пробег (и опционально запись в сервисную книжку) + пересчитать прогноз ТО")
async def update_garage_vehicle_mileage(
    vehicle_id: str,
    req: VehicleMileageUpdateRequest,
) -> Dict[str, Any]:
    updated = await db.update_vehicle_mileage(
        vehicle_id=vehicle_id,
        mileage_km=req.mileage_km,
        work_note=req.work_note,
        cost_rub=req.cost_rub,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Автомобиль не найден")
    return updated


@router.post("/referral/claim", summary="Начислить +500 Баллов Гаража по реферальной программе автоклуба")
async def claim_garage_referral(
    req: ReferralClaimRequest,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    return await db.claim_referral_bonus(unified_user_id=unified_user_id, friend_contact=req.friend_contact)


@router.get(
    "/vehicles/{vehicle_id}/vinpass-pdf",
    summary="Скачать цифровой паспорт обслуживания ТС VinPass (PDF) для перепродажи и автопарка",
)
async def download_vehicle_vinpass_pdf(vehicle_id: str) -> Response:
    import json as _json

    row = await db.fetch_one("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Автомобиль не найден")
    veh = dict(row)
    veh["history"] = _json.loads(veh.pop("history_json", "[]") or "[]")
    veh["maintenance_forecast"] = db._compute_maintenance_forecast(veh)

    all_orders = await db.list_orders(unified_user_id=veh["unified_user_id"])
    brand_low = str(veh.get("brand") or "").lower()
    matched_orders = [o for o in all_orders if brand_low and brand_low in str(o.get("vehicle_label") or "").lower()]
    if not matched_orders:
        matched_orders = all_orders[:5]

    tenant = await db.get_tenant_settings()
    seller_name = str((tenant or {}).get("company_name") or "ООО «ВИН.АИ Маркет»")
    pdf_bytes = generate_vinpass_pdf(veh, matched_orders, seller_name=seller_name)
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "", vehicle_id) or "vehicle"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="VinPass-%s.pdf"' % safe_id},
    )
