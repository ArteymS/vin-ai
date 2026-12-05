"""Garage & Fleet Management API v1."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from backend.database import db
from backend.schemas import VehicleCreateRequest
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
