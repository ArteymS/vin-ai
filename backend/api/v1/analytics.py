"""Analytics & Scaling Insights API v1."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter

from backend.agent_orchestrator import orchestrator
from backend.database import db

router = APIRouter(prefix="/analytics", tags=["Analytics & Scaling"])


@router.get("/overview", summary="Аналитика спроса по городам, видам техники, марже и дефициту (для мини-складов и СТМ)")
async def analytics_overview() -> Dict[str, Any]:
    return await db.get_analytics_overview()


@router.get("/competitors", summary="Мониторинг цен конкурентов (Exist / Autodoc / Emex / ZZAP / Ozon) с анти-убыточным порогом")
async def analytics_competitors() -> Dict[str, Any]:
    probes = [
        {"article": "58101-H0A10", "brand": "Sangsin Hi-Q / Mobis", "part_name": "Колодки передние Kia Rio IV", "our_price_rub": 2890, "wholesale_cost_rub": 2050, "tier": "optimum"},
        {"article": "26300-35505", "brand": "MANN / Mobis", "part_name": "Фильтр масляный Hyundai/Kia 1.6", "our_price_rub": 980, "wholesale_cost_rub": 520, "tier": "optimum"},
        {"article": "150.2952.20", "brand": "Zimmermann Coat Z", "part_name": "Диск тормозной BMW X5 G05 348 мм", "our_price_rub": 17200, "wholesale_cost_rub": 14100, "tier": "optimum"},
        {"article": "II40100F", "brand": "Knorr-Bremse Gold", "part_name": "Патрон осушителя SITRAK / КАМАЗ", "our_price_rub": 5290, "wholesale_cost_rub": 4100, "tier": "optimum"},
        {"article": "F026402191", "brand": "Bosch / Fleetguard", "part_name": "Сепаратор ГАЗель Next Cummins ISF 2.8", "our_price_rub": 2350, "wholesale_cost_rub": 1590, "tier": "optimum"},
        {"article": "DID525VX3-112", "brand": "DID Japan", "part_name": "Цепь приводная 525VX3 Gold (Мото)", "our_price_rub": 12400, "wholesale_cost_rub": 9800, "tier": "optimum"},
    ]
    rows: List[Dict[str, Any]] = []
    for p in probes:
        res, _ = await orchestrator.suppliers_bridge.call_tool("monitor_competitor_prices", p)
        rows.append(res)
    return {
        "updated_label": "Синхронизация фидов рынка РФ · Анти-убыток включён",
        "items": rows,
    }
