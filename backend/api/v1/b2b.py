"""B2B STO & Fleet Portal API v1."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, Request

from backend.agent_orchestrator import orchestrator
from backend.api.v1.agent import _parse_multipart_or_json
from backend.database import db
from backend.schemas import AgentChatRequest
from backend.security import get_optional_user_id

router = APIRouter(prefix="/b2b", tags=["B2B STO & Fleets"])


@router.get("/dashboard", summary="Данные кабинета СТО и автопарков (оптовые поставщики, ЭДО, SLA)")
async def get_b2b_dashboard(unified_user_id: str = Depends(get_optional_user_id)) -> Dict[str, Any]:
    orders = await db.list_orders(unified_user_id=unified_user_id)
    b2b_orders = [o for o in orders if o["profile_type"] == "b2b"]
    return {
        "company_name": "ООО «ТехноБокс Сервис» / Автопарк УралТранс",
        "inn": "7724398120",
        "edo_provider": "Контур.Диадок / СБИС (автоматическая выгрузка УПД)",
        "connected_wholesalers": [
            {"name": "Rossko", "status": "online", "avg_eta_hours": 1.6, "discount_pct": 18},
            {"name": "Berg", "status": "online", "avg_eta_hours": 2.4, "discount_pct": 16},
            {"name": "Шате-М", "status": "online", "avg_eta_hours": 3.0, "discount_pct": 15},
            {"name": "Армтек", "status": "online", "avg_eta_hours": 2.1, "discount_pct": 17},
            {"name": "ТракПартс-Про", "status": "online", "avg_eta_hours": 3.5, "discount_pct": 14},
        ],
        "lift_express_sla_hours": 2.5,
        "b2b_orders_count": len(b2b_orders),
        "recent_b2b_orders": b2b_orders[:5],
    }


@router.post("/work-order-upload", summary="Загрузка фото заказ-наряда СТО для автоподбора")
async def upload_work_order(
    request: Request,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Any:
    raw = await request.body()
    data = _parse_multipart_or_json(request.headers.get("content-type", ""), raw)
    req = AgentChatRequest(
        message=str(data.get("message") or "Подберите детали по заказ-наряду СТО срочно к подъёмнику"),
        vehicle_type=str(data.get("vehicle_type") or "passenger"),  # type: ignore[arg-type]
        profile_type="b2b",
        city=str(data.get("city") or "moskva"),
        vin_or_frame=data.get("vin_or_frame") or "WBACR61090LJ98231",
        attachment_type="sto_order_photo",
        attachment_text=data.get("attachment_text") or data.get("attachment_filename") or "Заказ-наряд СТО BMW X5 G05 передние тормозные диски и колодки",
        attachment_filename=data.get("attachment_filename") or "zakaz_naryad_sto.jpg",
        urgency="urgent",
        quantity=int(data.get("quantity") or 1),
        channel="web",
    )
    return await orchestrator.process_query(req, unified_user_id)
