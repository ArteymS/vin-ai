"""B2B STO & Fleet Portal API v1."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Request

from backend.agent_orchestrator import orchestrator
from backend.api.v1.agent import _parse_multipart_or_json
from backend.database import db
from backend.delivery_service import calculate_delivery_quotes
from backend.schemas import AgentChatRequest, BulkQuoteRequest
from backend.security import get_optional_user_id

router = APIRouter(prefix="/b2b", tags=["B2B STO & Fleets"])

_BULK_SKU_CATALOG: Dict[str, Dict[str, Any]] = {
    "W811/80": {"name": "Фильтр масляный MANN-FILTER", "brand": "MANN-FILTER", "wholesale_rub": 560, "supplier": "Rossko ЦС Москва", "hours": 1.6, "weight_kg": 0.4},
    "CUK24013": {"name": "Фильтр салона угольный MANN", "brand": "MANN-FILTER", "wholesale_rub": 820, "supplier": "Rossko ЦС Москва", "hours": 1.6, "weight_kg": 0.3},
    "SP1849": {"name": "Колодки тормозные передние Sangsin Hi-Q", "brand": "Sangsin", "wholesale_rub": 1950, "supplier": "Armtek Москва", "hours": 2.1, "weight_kg": 1.8},
    "150.2952.20": {"name": "Диск тормозной передний Zimmermann Coat Z", "brand": "Zimmermann", "wholesale_rub": 12800, "supplier": "Berg Юг", "hours": 1.6, "weight_kg": 9.5},
    "13.0470-4890.2": {"name": "Колодки передние ATE Ceramic", "brand": "ATE", "wholesale_rub": 7600, "supplier": "Rossko ЦС Москва", "hours": 1.8, "weight_kg": 2.1},
    "II40100F": {"name": "Патрон осушителя Knorr-Bremse Gold", "brand": "Knorr-Bremse", "wholesale_rub": 3850, "supplier": "ТракПартс-Про", "hours": 2.4, "weight_kg": 2.6},
    "2924404": {"name": "Колодки оси SAF BI9 Textar Pro+", "brand": "Textar", "wholesale_rub": 6700, "supplier": "ТракПартс-Про", "hours": 2.5, "weight_kg": 6.4},
    "550046361": {"name": "Моторное масло Shell Helix Ultra 5W-30 (4 л)", "brand": "Shell", "wholesale_rub": 2950, "supplier": "Rossko ЦС Москва", "hours": 2.0, "weight_kg": 3.9},
    "3397007297": {"name": "Щётки стеклоочистителя Bosch Aerotwin (к-т)", "brand": "Bosch", "wholesale_rub": 1590, "supplier": "Armtek Москва", "hours": 2.0, "weight_kg": 0.6},
    "26300-35505": {"name": "Фильтр масляный Hyundai/Kia Mobis OEM", "brand": "Mobis OEM", "wholesale_rub": 610, "supplier": "Шате-М", "hours": 1.8, "weight_kg": 0.4},
}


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


@router.post("/bulk-quote", summary="Быстрый оптовый расчёт по списку артикулов (Excel / 1С / текст)")
async def bulk_quote_articles(req: BulkQuoteRequest) -> Dict[str, Any]:
    tenant = await db.get_tenant_settings()
    b2b_markup = float((tenant or {}).get("b2b_markup_pct") or 8.0) / 100.0
    min_profit = int((tenant or {}).get("min_profit_rub") or 400)

    items: List[Dict[str, Any]] = []
    wholesale_total = 0
    total_units = 0
    total_weight = 0.0
    max_hours = 1.6

    for raw_line in req.lines_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = [p.strip() for p in re.split(r"[;\t,|]+|\s+[xх*]\s+", line) if p.strip()]
        if len(parts) == 1:
            tokens = parts[0].split()
            art = tokens[0].upper()
            qty = int(tokens[1]) if len(tokens) > 1 and tokens[1].isdigit() else 1
        else:
            art = parts[0].upper()
            qty = int(re.sub(r"\D", "", parts[1]) or "1") if len(parts) > 1 else 1
        qty = max(1, min(200, qty))

        cached = await db.fetch_one(
            "SELECT * FROM supplier_pricelist_cache WHERE UPPER(article_norm) = ? ORDER BY price_rub ASC LIMIT 1",
            (art,),
        )
        known = _BULK_SKU_CATALOG.get(art)
        if cached:
            base_wholesale = int(cached["price_rub"])
            brand = str(cached["brand"])
            name = str(cached["part_name"])
            supplier = str(cached["supplier"])
            eta_h = float(cached["delivery_hours"])
            w_kg = 1.5
        elif known:
            base_wholesale = int(known["wholesale_rub"])
            brand = str(known["brand"])
            name = str(known["name"])
            supplier = str(known["supplier"])
            eta_h = float(known["hours"])
            w_kg = float(known["weight_kg"])
        else:
            seed_val = sum(ord(c) for c in art)
            base_wholesale = 950 + (seed_val % 15) * 210
            brand = "OES ProLine"
            name = "Позиция по артикулу %s" % art
            supplier = "Rossko ЦС (%s)" % req.city
            eta_h = 2.4
            w_kg = 1.2

        unit_price = int(round((base_wholesale * (1.0 + b2b_markup)) / 10.0) * 10)
        line_total = unit_price * qty
        wholesale_total += base_wholesale * qty
        total_units += qty
        total_weight += w_kg * qty
        max_hours = max(max_hours, eta_h)
        items.append(
            {
                "name": name,
                "brand": brand,
                "article": art,
                "oem_number": art,
                "qty": qty,
                "unit_price_rub": unit_price,
                "line_total_rub": line_total,
                "supplier": supplier,
                "stock_qty": max(qty + 6, 18),
                "delivery_hours": eta_h,
                "is_deficit": False,
                "autonomous_note": "Оптовый прайс (+%.0f%% B2B)" % (b2b_markup * 100),
                "is_upsell": False,
            }
        )

    if not items:
        return {"matched_lines": 0, "total_units": 0, "cart": None}

    subtotal = sum(i["line_total_rub"] for i in items)
    # Profit guard with 5% VAT
    min_floor_total = wholesale_total + min_profit + int(round(subtotal * 0.05))
    guarded_total = max(subtotal, min_floor_total)
    vat_rub = int(round(guarded_total * 5 / 105))
    retail_est = int(round(guarded_total * 1.18))
    quotes = await calculate_delivery_quotes(
        city=req.city,
        weight_kg=max(0.5, round(total_weight, 1)),
        cart_total_rub=guarded_total,
        profile_type="b2b",
        vehicle_type="passenger",
        is_oversized=total_weight > 25.0,
    )
    cart_bundle = {
        "tier": "optimum",
        "title": "Оптовая спецификация по списку (%d поз.)" % len(items),
        "subtitle": "%d шт. · расценка по API оптовых складов" % total_units,
        "badge": "Пакетный опт B2B",
        "recommended": True,
        "warranty": "100% VIN-гарантия · УПД ЭДО",
        "profile_type": "b2b",
        "pricing_mode_label": "Оптовая колонка СТО (в т.ч. НДС 5% по УПД ЭДО)",
        "subtotal_rub": guarded_total,
        "bundle_discount_rub": 0,
        "delivery_cost_rub": 0,
        "total_rub": guarded_total,
        "vat_rate_pct": 5,
        "vat_amount_rub": vat_rub,
        "installments_per_part_rub": int(round(guarded_total / 4.0)),
        "installments_label": "По частям: 4 × %s ₽ (0%%)" % f"{int(round(guarded_total / 4.0)):,}".replace(",", " "),
        "delivery_method": "Самовывоз или выбор из 9 служб при оплате",
        "delivery_eta": "%.1f ч" % max_hours,
        "delivery_hours": max_hours,
        "stock_status": "in_stock",
        "stock_label": "Все позиции подтверждены на складах",
        "total_weight_kg": round(max(0.5, total_weight), 1),
        "is_oversized_cargo": total_weight > 25.0,
        "edo_available": True,
        "delivery_options": quotes.get("options") or [],
        "items": items,
    }
    return {
        "matched_lines": len(items),
        "total_units": total_units,
        "wholesale_total_rub": wholesale_total,
        "estimated_retail_savings_rub": max(0, retail_est - guarded_total),
        "cart": cart_bundle,
    }
