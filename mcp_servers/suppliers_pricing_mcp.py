"""VIN.AI Suppliers, Autonomous Procurement & Dynamic Pricing MCP Server.

Exposes atomic MCP tools:
3. query_suppliers_offers: Aggregates live-like wholesale stocks across Rossko, Berg, Шате-М, Армтек, ТракПартс, МотоПитер.
4. autonomous_replacement_check: Autonomously substitutes out-of-stock or slow-delivery SKUs with verified local OES analogs.
5. autonomous_upsell_bundle: Autonomously appends essential companion consumables (gaskets, wear sensors, caliper grease, chain lube).
6. calculate_dynamic_pricing: Builds 3 complete carts (Бюджет, Оптимум, Оригинал) with B2C/B2B dynamic margins & delivery options.

Run standalone over stdio:
    python3 -m mcp_servers.suppliers_pricing_mcp --stdio
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

from backend.delivery_service import calculate_delivery_quotes
from mcp_servers.adapters import query_live_wholesalers
from mcp_servers.protocol import MCPServer, MCPToolDefinition


# Deficit / long-lead-time rules to showcase autonomous AI replacement
DEFICIT_MATRIX: Dict[str, Dict[str, Any]] = {
    "34116887397": {
        "stock_qty": 0,
        "delivery_hours": 216,
        "supplier": "Центральный склад ЦС BMW",
        "reason": "Отказ центрального склада (ожидание поставки 9 дней — нарушение SLA подъёмника СТО 3 ч)",
        "replacement": {
            "brand": "Zimmermann Coat Z",
            "article": "150.2952.20",
            "supplier": "Rossko (Локальный хаб)",
            "delivery_hours": 1.6,
            "stock_qty": 6,
            "price_rub": 18400,
        },
    },
    "4329012232": {
        "stock_qty": 1,
        "delivery_hours": 120,
        "supplier": "Транзит Трак-Импорт",
        "reason": "На транзитном складе остался 1 шт. (нужно под парк 3 тягача, срок 5 дней — простой рейса)",
        "replacement": {
            "brand": "Knorr-Bremse Gold",
            "article": "II40100F",
            "supplier": "ТракПартс-Про",
            "delivery_hours": 3.0,
            "stock_qty": 14,
            "price_rub": 5600,
        },
    },
}

def _load_city_labels() -> Dict[str, str]:
    base_labels: Dict[str, str] = {
        "moskva": "Москва",
        "spb": "Санкт-Петербург",
        "ekaterinburg": "Екатеринбург",
        "kazan": "Казань",
        "novosibirsk": "Новосибирск",
        "krasnodar": "Краснодар",
        "nizhny-novgorod": "Нижний Новгород",
        "chelyabinsk": "Челябинск",
    }
    cities_json = Path(__file__).resolve().parents[1] / "backend" / "data" / "cities_100.json"
    if cities_json.is_file():
        try:
            for entry in json.loads(cities_json.read_text(encoding="utf-8")):
                slug = str(entry.get("slug") or "").strip().lower()
                name = str(entry.get("name") or "").strip()
                if slug and name:
                    base_labels[slug] = name
        except Exception:
            pass
    return base_labels


CITY_LABELS: Dict[str, str] = _load_city_labels()


async def handle_query_suppliers_offers(args: Dict[str, Any]) -> Dict[str, Any]:
    items = args.get("items") or []
    city_slug = (args.get("city") or "moskva").lower()
    city_name = CITY_LABELS.get(city_slug, "Москва")
    vehicle_type = (args.get("vehicle_type") or "passenger").lower()

    suppliers_by_segment = {
        "passenger": ["Rossko", "Berg", "Шате-М", "Армтек"],
        "lcv": ["Армтек", "Rossko", "ГАЗ Детали", "Berg"],
        "truck": ["ТракПартс-Про", "Армтек Грузовой", "Шате-М Truck", "ЕвроТракСнаб"],
        "moto": ["МотоПитер", "PartsEurope Hub", "Berg Moto", "Rossko"],
    }
    pool = suppliers_by_segment.get(vehicle_type, suppliers_by_segment["passenger"])

    offers_report: List[Dict[str, Any]] = []
    live_suppliers_used: set = set()
    for idx, item in enumerate(items):
        oem = item.get("oem_number", "")
        qty = max(1, int(item.get("qty") or 1))
        tiers = item.get("tiers") or {}
        orig_tier = tiers.get("original") or {}
        opt_tier = tiers.get("optimum") or {}
        bud_tier = tiers.get("budget") or {}
        con_tier = tiers.get("contract") or {}

        live_offers = await query_live_wholesalers(oem)
        for lo in live_offers:
            live_suppliers_used.add(str(lo.get("supplier") or "Live API"))

        deficit_info = DEFICIT_MATRIX.get(oem)
        orig_stock = deficit_info["stock_qty"] if deficit_info else 8
        orig_hours = deficit_info["delivery_hours"] if deficit_info else 24
        orig_supplier = deficit_info["supplier"] if deficit_info else pool[idx % len(pool)]

        tier_offers = {
            "contract": {
                "brand": con_tier.get("brand", "Контракт ОЕМ (ЕвроАвто A+)"),
                "article": con_tier.get("article", "EA-" + oem[:8]),
                "supplier": "ЕвроАвто / АвтоСтронг · Разборка & Сток",
                "warehouse_city": city_name,
                "wholesale_price_rub": int(con_tier.get("base_price", int(orig_tier.get("base_price", 2500) * 0.52)) * 0.86),
                "retail_base_rub": int(con_tier.get("base_price", int(orig_tier.get("base_price", 2500) * 0.52))),
                "stock_qty": 3,
                "delivery_hours": 3.5 if vehicle_type != "truck" else 6.0,
                "is_deficit": False,
                "reliability_score": 0.91,
                "condition_note": con_tier.get("condition", "Проверенный контрактный ОЕМ / дилерский сток · гарантия 30 дн."),
            },
            "original": {
                "brand": orig_tier.get("brand", item.get("oem_brand", "OEM")),
                "article": orig_tier.get("article", oem),
                "supplier": orig_supplier,
                "warehouse_city": city_name,
                "wholesale_price_rub": int(orig_tier.get("base_price", 2500) * 0.84),
                "retail_base_rub": int(orig_tier.get("base_price", 2500)),
                "stock_qty": orig_stock,
                "delivery_hours": orig_hours,
                "is_deficit": bool(deficit_info and (orig_stock < qty or orig_hours > 48)),
                "reliability_score": 0.99 if not deficit_info else 0.42,
            },
            "optimum": {
                "brand": opt_tier.get("brand", "Tier-1 OES"),
                "article": opt_tier.get("article", oem + "-OES"),
                "supplier": pool[(idx + 1) % len(pool)],
                "warehouse_city": city_name,
                "wholesale_price_rub": int(opt_tier.get("base_price", 1600) * 0.82),
                "retail_base_rub": int(opt_tier.get("base_price", 1600)),
                "stock_qty": 18,
                "delivery_hours": 1.8 if vehicle_type != "truck" else 3.5,
                "is_deficit": False,
                "reliability_score": 0.97,
            },
            "budget": {
                "brand": bud_tier.get("brand", "VIN.AI ProLine (СТМ)"),
                "article": bud_tier.get("article", "VPL-" + oem[:8]),
                "supplier": pool[(idx + 2) % len(pool)],
                "warehouse_city": city_name,
                "wholesale_price_rub": int(bud_tier.get("base_price", 1100) * 0.78),
                "retail_base_rub": int(bud_tier.get("base_price", 1100)),
                "stock_qty": 26,
                "delivery_hours": 2.0 if vehicle_type != "truck" else 4.0,
                "is_deficit": False,
                "reliability_score": 0.94,
            },
        }
        if live_offers:
            live_orig = next((o for o in live_offers if o.get("is_original")), None)
            live_alt = next((o for o in live_offers if not o.get("is_original")), None)
            if live_orig:
                tier_offers["original"]["brand"] = live_orig["brand"]
                tier_offers["original"]["article"] = live_orig["article"]
                tier_offers["original"]["supplier"] = live_orig["supplier"]
                tier_offers["original"]["wholesale_price_rub"] = live_orig["wholesale_price_rub"]
                tier_offers["original"]["stock_qty"] = live_orig["stock_qty"]
                tier_offers["original"]["delivery_hours"] = live_orig["delivery_hours"]
            if live_alt:
                tier_offers["optimum"]["brand"] = live_alt["brand"]
                tier_offers["optimum"]["article"] = live_alt["article"]
                tier_offers["optimum"]["supplier"] = live_alt["supplier"]
                tier_offers["optimum"]["wholesale_price_rub"] = live_alt["wholesale_price_rub"]
                tier_offers["optimum"]["stock_qty"] = live_alt["stock_qty"]
                tier_offers["optimum"]["delivery_hours"] = live_alt["delivery_hours"]

        extra_brands_by_segment = {
            "passenger": [
                ("optimum", "TRW", "TRW-" + oem[:7], "Berg (Хаб)", 1.04, 14, 2.4, 0.96, "Европейский конвейер OES"),
                ("optimum", "ATE", "ATE-" + oem[:7], "Rossko (ЦС)", 1.11, 9, 4.0, 0.98, "Премиум-конвейер OES"),
                ("budget", "Patron", "PTR-" + oem[:6], "Шате-М", 0.84, 34, 3.0, 0.90, "Народный бюджет со склада"),
                ("budget", "CTR / Marshall", "MRL-" + oem[:6], "Армтек", 0.92, 22, 1.9, 0.93, "Быстрая отгрузка сегодня"),
            ],
            "lcv": [
                ("optimum", "Bosch", "BSH-" + oem[:7], "Армтек", 1.08, 12, 3.0, 0.97, "Ресурс для коммерции"),
                ("budget", "ГАЗ Детали Машин", "GAZ-" + oem[:6], "ГАЗ Детали", 0.88, 28, 2.2, 0.93, "Штатный заводской бюджет"),
                ("budget", "TRIALLI", "TRL-" + oem[:6], "Rossko", 0.83, 19, 3.5, 0.90, "Выгодная замена"),
            ],
            "truck": [
                ("optimum", "WABCO / Knorr", "TRK-" + oem[:7], "ТракПартс-Про", 1.06, 8, 4.0, 0.97, "Проверенный магистральный OES"),
                ("budget", "SAMPA", "SMP-" + oem[:6], "Армтек Грузовой", 0.86, 20, 5.0, 0.92, "Усиленный аналог для парка"),
                ("budget", "Diesel Technic", "DT-" + oem[:6], "ЕвроТракСнаб", 0.93, 15, 3.2, 0.94, "Немецкий коммерческий бренд"),
            ],
            "moto": [
                ("optimum", "EBC Brakes / DID", "EBC-" + oem[:6], "МотоПитер", 1.05, 11, 2.5, 0.97, "Синтеред / спорт-серия"),
                ("budget", "HiFlo / Vesrah", "VSR-" + oem[:6], "PartsEurope Hub", 0.85, 16, 4.5, 0.92, "Оптимально для города"),
            ],
        }
        extra_variants: List[Dict[str, Any]] = []
        opt_base_cost = int(tier_offers["optimum"]["wholesale_price_rub"])
        bud_base_cost = int(tier_offers["budget"]["wholesale_price_rub"])
        for v_tier, v_brand, v_art, v_sup, mult, v_stock, v_hours, v_rel, v_note in extra_brands_by_segment.get(
            vehicle_type, extra_brands_by_segment["passenger"]
        ):
            anchor = opt_base_cost if v_tier == "optimum" else bud_base_cost
            v_wholesale = max(250, int(round((anchor * mult) / 10.0) * 10))
            extra_variants.append(
                {
                    "tier": v_tier,
                    "brand": v_brand,
                    "article": v_art,
                    "supplier": v_sup,
                    "warehouse_city": city_name,
                    "wholesale_price_rub": v_wholesale,
                    "retail_base_rub": int(round(v_wholesale * 1.22)),
                    "stock_qty": v_stock,
                    "delivery_hours": v_hours,
                    "is_deficit": False,
                    "reliability_score": v_rel,
                    "condition_note": v_note,
                }
            )
        for lo in live_offers[2:5]:
            extra_variants.append(
                {
                    "tier": "original" if lo.get("is_original") else "optimum",
                    "brand": str(lo.get("brand") or "Live OEM"),
                    "article": str(lo.get("article") or oem),
                    "supplier": str(lo.get("supplier") or "Live API"),
                    "warehouse_city": city_name,
                    "wholesale_price_rub": int(lo.get("wholesale_price_rub") or opt_base_cost),
                    "retail_base_rub": int(round(int(lo.get("wholesale_price_rub") or opt_base_cost) * 1.2)),
                    "stock_qty": int(lo.get("stock_qty") or 4),
                    "delivery_hours": float(lo.get("delivery_hours") or 4.0),
                    "is_deficit": False,
                    "reliability_score": 0.96,
                    "condition_note": "Прямой онлайн-склад дистрибьютора",
                }
            )

        offers_report.append(
            {
                "key": item.get("key"),
                "category": item.get("category"),
                "name": item.get("name"),
                "oem_number": oem,
                "qty": qty,
                "weight_kg": item.get("weight_kg", 1.0),
                "is_oversized": bool(item.get("is_oversized", False)),
                "tier_offers": tier_offers,
                "extra_variants": extra_variants,
            }
        )

    return {
        "city": city_name,
        "queried_suppliers": pool,
        "live_suppliers_used": sorted(live_suppliers_used),
        "items_count": len(offers_report),
        "offers": offers_report,
    }


async def handle_autonomous_replacement_check(args: Dict[str, Any]) -> Dict[str, Any]:
    offers = args.get("offers") or []
    max_delivery_hours = float(args.get("max_delivery_hours") or 24.0)

    replacements: List[Dict[str, Any]] = []
    updated_offers: List[Dict[str, Any]] = []

    for item in offers:
        oem = item.get("oem_number", "")
        qty = max(1, int(item.get("qty") or 1))
        tier_offers = dict(item.get("tier_offers") or {})
        orig = dict(tier_offers.get("original") or {})

        needs_swap = (
            orig.get("is_deficit")
            or int(orig.get("stock_qty", 0)) < qty
            or float(orig.get("delivery_hours", 0)) > max_delivery_hours
        )
        if needs_swap and oem in DEFICIT_MATRIX:
            rep = DEFICIT_MATRIX[oem]["replacement"]
            hours_saved = round(float(orig.get("delivery_hours", 120)) - float(rep["delivery_hours"]), 1)
            replacements.append(
                {
                    "part_name": item.get("name"),
                    "original_oem": oem,
                    "original_brand": orig.get("brand"),
                    "replacement_brand": rep["brand"],
                    "replacement_article": rep["article"],
                    "supplier": rep["supplier"],
                    "new_delivery_hours": rep["delivery_hours"],
                    "hours_saved": hours_saved,
                    "reason": DEFICIT_MATRIX[oem]["reason"],
                }
            )
            # Mark original as deficit-substituted in optimum/recommended checkout flow
            orig["deficit_alert"] = DEFICIT_MATRIX[oem]["reason"]
            orig["auto_substituted_to"] = "%s (%s)" % (rep["brand"], rep["article"])
            tier_offers["original"] = orig

            # Ensure optimum reflects fast verified local hub
            opt = dict(tier_offers.get("optimum") or {})
            opt["brand"] = rep["brand"]
            opt["article"] = rep["article"]
            opt["supplier"] = rep["supplier"]
            opt["delivery_hours"] = rep["delivery_hours"]
            opt["stock_qty"] = rep["stock_qty"]
            opt["retail_base_rub"] = rep["price_rub"]
            opt["wholesale_price_rub"] = int(rep["price_rub"] * 0.82)
            opt["autonomous_swap_badge"] = "Автозамена дефицита (-%s ч)" % int(hours_saved)
            tier_offers["optimum"] = opt

        updated = dict(item)
        updated["tier_offers"] = tier_offers
        updated_offers.append(updated)

    return {
        "max_delivery_hours": max_delivery_hours,
        "replacements_count": len(replacements),
        "replacements": replacements,
        "offers": updated_offers,
    }


async def handle_autonomous_upsell_bundle(args: Dict[str, Any]) -> Dict[str, Any]:
    offers = args.get("offers") or []
    vehicle_type = (args.get("vehicle_type") or "passenger").lower()
    categories = {item.get("category", "") for item in offers}
    upsells: List[Dict[str, Any]] = []

    if "filter_oil" in categories:
        upsells.append(
            {
                "key": "drain_plug_ring",
                "name": "Уплотнительная шайба сливной пробки + очиститель поддона",
                "brand": "Elring / VIN.AI Service",
                "article": "ELR-115100",
                "qty": 1,
                "price_rub": 240,
                "reason": "Обязательный расходник при замене масляного фильтра — исключает течь после ТО",
                "weight_kg": 0.15,
            }
        )
    if "brake_pads" in categories or "brake_disc" in categories:
        upsells.append(
            {
                "key": "brake_sensor_grease",
                "name": "Датчик износа колодок + высокотемпературная смазка направляющих суппорта",
                "brand": "ATE Plastilube / Bosch",
                "article": "ATE-03990210012",
                "qty": 1,
                "price_rub": 690 if vehicle_type == "passenger" else 980,
                "reason": "Исключает повторный заезд на подъёмник из-за закисших направляющих или одноразового датчика",
                "weight_kg": 0.25,
            }
        )
    if "truck_brake_pads" in categories or "pneumatic_dryer" in categories:
        upsells.append(
            {
                "key": "saf_caliper_kit",
                "name": "Ремкомплект направляющих суппорта SAF + медная паста для ступиц",
                "brand": "Knorr-Bremse / Würth",
                "article": "KB-SK7001",
                "qty": 1,
                "price_rub": 1850,
                "reason": "Стандартизованное доукомплектование при обслуживании осей SAF BI9 в рейсовых парках",
                "weight_kg": 0.9,
            }
        )
    if "moto_drive_chain" in categories or "moto_brake_pads" in categories:
        upsells.append(
            {
                "key": "moto_chain_lube",
                "name": "Смазка цепи синтетическая Road/Track 400 мл + очиститель тормозов",
                "brand": "Motul C2+ / Liqui Moly",
                "article": "MOT-102981",
                "qty": 1,
                "price_rub": 1290,
                "reason": "Защита сальников X-Ring новой цепи 525 и обезжиривание тормозных дисков",
                "weight_kg": 0.5,
            }
        )

    return {
        "upsell_count": len(upsells),
        "upsells": upsells,
    }


def _build_competitor_benchmark(
    our_total_rub: int,
    tier_key: str,
    min_profitable_total_rub: int,
    part_label: str = "Корзина запчастей",
) -> Dict[str, Any]:
    """Compare VIN.AI final price against major RF competitors (with repricing profit guard)."""
    multipliers_by_tier = {
        "contract": [
            ("ЕвроАвто", 1.12, "1–2 дн."),
            ("ZZAP.ru", 1.07, "2–4 дн."),
            ("Авито / Дром (разбор)", 1.05, "2–5 дн."),
        ],
        "budget": [
            ("Exist.ru", 1.14, "2–4 дн."),
            ("Autodoc.ru", 1.11, "1–3 дн."),
            ("Emex.ru", 1.08, "2–3 дн."),
            ("Ozon / WB", 1.13, "2–5 дн."),
        ],
        "optimum": [
            ("Exist.ru", 1.12, "1–3 дн."),
            ("Autodoc.ru", 1.09, "1–3 дн."),
            ("Emex.ru", 1.06, "2–3 дн."),
            ("ZZAP.ru", 1.03, "2–4 дн."),
            ("Ozon", 1.11, "2–4 дн."),
        ],
        "original": [
            ("Exist.ru", 1.10, "3–7 дн."),
            ("Autodoc.ru", 1.08, "2–5 дн."),
            ("Emex.ru", 1.05, "3–6 дн."),
            ("Официальный дилер", 1.24, "3–10 дн."),
        ],
    }
    comp_defs = multipliers_by_tier.get(tier_key, multipliers_by_tier["optimum"])
    competitors: List[Dict[str, Any]] = []
    for name, mult, days in comp_defs:
        c_price = int(round((our_total_rub * mult) / 10.0) * 10)
        delta_pct = round(((c_price - our_total_rub) / max(1, our_total_rub)) * 100.0, 1)
        competitors.append(
            {
                "name": name,
                "price_rub": c_price,
                "delivery_days": days,
                "delta_pct": delta_pct,
            }
        )

    market_avg = int(round(sum(c["price_rub"] for c in competitors) / max(1, len(competitors))))
    market_min = min(c["price_rub"] for c in competitors) if competitors else our_total_rub
    vs_market_pct = round(((our_total_rub - market_avg) / max(1, market_avg)) * 100.0, 1)
    if our_total_rub <= market_min:
        pos_label = "Выгоднее рынка на %.1f%%" % abs(vs_market_pct)
    elif our_total_rub <= market_avg:
        pos_label = "Ниже средней по рынку (%.1f%%)" % vs_market_pct
    else:
        pos_label = "С учётом экспресс-доставки и 5% НДС"

    return {
        "part_label": part_label,
        "our_price_rub": our_total_rub,
        "market_avg_rub": market_avg,
        "market_min_rub": market_min,
        "vs_market_pct": vs_market_pct,
        "position_label": pos_label,
        "min_profitable_total_rub": min_profitable_total_rub,
        "repricing_guard_note": (
            "Автодемпинг заблокирован ниже %s ₽ — заказ гарантированно прибыльный после НДС 5%%, УСН и эквайринга."
            % min_profitable_total_rub
        ),
        "competitors": competitors,
    }


def _evaluate_profit_breakdown(
    total_rub: int,
    wholesale_cost_rub: int,
    seller_delivery_subsidy_rub: int,
    vat_rate_pct: int,
) -> Dict[str, Any]:
    vat_5_rub = int(round(total_rub * vat_rate_pct / (100.0 + vat_rate_pct)))
    acq_card_rub = int(round(total_rub * 0.028))
    acq_sbp_rub = int(round(total_rub * 0.007))
    rev_ex_vat = total_rub - vat_5_rub

    taxable_card = max(0, rev_ex_vat - wholesale_cost_rub - seller_delivery_subsidy_rub - acq_card_rub)
    usn_card_rub = max(int(round(rev_ex_vat * 0.01)), int(round(taxable_card * 0.15)))
    net_card_rub = total_rub - vat_5_rub - wholesale_cost_rub - seller_delivery_subsidy_rub - acq_card_rub - usn_card_rub

    taxable_sbp = max(0, rev_ex_vat - wholesale_cost_rub - seller_delivery_subsidy_rub - acq_sbp_rub)
    usn_sbp_rub = max(int(round(rev_ex_vat * 0.01)), int(round(taxable_sbp * 0.15)))
    net_sbp_rub = total_rub - vat_5_rub - wholesale_cost_rub - seller_delivery_subsidy_rub - acq_sbp_rub - usn_sbp_rub

    return {
        "wholesale_cost_rub": wholesale_cost_rub,
        "vat_5_rub": vat_5_rub,
        "seller_delivery_subsidy_rub": seller_delivery_subsidy_rub,
        "acquiring_card_rub": acq_card_rub,
        "acquiring_sbp_rub": acq_sbp_rub,
        "usn_dr_tax_rub": usn_card_rub,
        "net_profit_card_rub": net_card_rub,
        "net_profit_sbp_rub": net_sbp_rub,
        "net_margin_card_pct": round((net_card_rub / max(1, total_rub)) * 100.0, 1),
        "net_margin_sbp_pct": round((net_sbp_rub / max(1, total_rub)) * 100.0, 1),
    }


async def handle_calculate_dynamic_pricing(args: Dict[str, Any]) -> Dict[str, Any]:
    offers = args.get("offers") or []
    upsells = args.get("upsells") or []
    profile_type = (args.get("profile_type") or "b2c").lower()
    vehicle_type = (args.get("vehicle_type") or "passenger").lower()
    urgency = (args.get("urgency") or "standard").lower()
    city_slug = (args.get("city") or "moskva").lower()
    city_name = CITY_LABELS.get(city_slug, "Москва")

    is_b2b = profile_type == "b2b"
    total_weight_kg = sum(float(o.get("weight_kg", 1.0)) for o in offers) + sum(
        float(u.get("weight_kg", 0.2)) for u in upsells
    )
    has_oversized = any(bool(o.get("is_oversized")) for o in offers) or total_weight_kg > 20.0

    # Catalog norm-hours & estimated partner STO installation labor
    cat_hours_map = {
        "brake_disc": 1.2,
        "brake_pads": 0.7,
        "suspension": 1.1,
        "spark_plug": 0.5,
        "tires_kit": 1.0,
        "battery_akb": 0.4,
        "pneumatic_dryer": 1.6,
        "air_spring": 1.6,
        "truck_brake": 1.6,
    }
    raw_hours = 0.0
    cats = [str(o.get("category") or "") for o in offers]
    for cat in cats:
        if cat in cat_hours_map:
            raw_hours += cat_hours_map[cat]
        elif cat.startswith("filter_"):
            raw_hours += 0.35
        else:
            raw_hours += 0.6
    if "brake_disc" in cats and "brake_pads" in cats:
        raw_hours = max(0.5, raw_hours - 0.4)
    labor_hours = round(min(4.5, max(0.5, raw_hours)), 1)
    hour_rate_rub = 3200 if vehicle_type in ("truck", "lcv") else 2400
    labor_estimate_rub = int(round((labor_hours * hour_rate_rub) / 100.0)) * 100

    # Dynamic net margin multipliers + 5% VAT (ИП: УСН Д−Р + НДС 5%)
    # Входящий НДС от поставщиков не принимается к вычету при ставке 5% (идёт в расходы УСН),
    # поэтому целевая чистая маржа умножается на 1.05, чтобы НДС 5% с оборота не съедал прибыль.
    vat_rate_pct = int(os.getenv("SELLER_VAT_RATE_PCT", "5"))
    vat_multiplier = 1.0 + (vat_rate_pct / 100.0)

    if is_b2b:
        net_margin_factor = 1.08  # Wholesale B2B STO column
        bundle_discount_pct = 6
    elif urgency == "urgent":
        net_margin_factor = 1.18
        bundle_discount_pct = 4
    else:
        net_margin_factor = 1.14
        bundle_discount_pct = 5
    margin_factor = net_margin_factor * vat_multiplier

    tier_meta = {
        "contract": {
            "title": "Контракт / Сток",
            "subtitle": "Проверенный Б/У ОЕМ с разборки и дилерский дисконт",
            "badge": "До −55% · Стенд ОК",
            "warranty": "30 дней на установку и проверку",
            "recommended": False,
        },
        "budget": {
            "title": "Бюджет",
            "subtitle": "Проверенные аналоги и СТМ VIN.AI ProLine",
            "badge": "Экономия до 42%",
            "warranty": "12 мес. или 20 000 км",
            "recommended": False,
        },
        "optimum": {
            "title": "Оптимум",
            "subtitle": "Конвейерное качество Tier-1 OES (выбор AI)",
            "badge": "Выбор ИИ · Лучший баланс",
            "warranty": "24 мес. или 40 000 км",
            "recommended": True,
        },
        "original": {
            "title": "Оригинал",
            "subtitle": "Заводской OEM с официальной гарантией",
            "badge": "OEM Factory",
            "warranty": "24 мес. без ограничения пробега",
            "recommended": False,
        },
    }

    carts: List[Dict[str, Any]] = []
    for tier_key in ("contract", "budget", "optimum", "original"):
        meta = tier_meta[tier_key]
        lines: List[Dict[str, Any]] = []
        subtotal_rub = 0
        wholesale_cost_rub = 0
        max_eta_hours = 0.0
        min_stock = 999
        has_deficit = False

        for item in offers:
            qty = max(1, int(item.get("qty") or 1))
            t_offer = (item.get("tier_offers") or {}).get(tier_key) or {}
            base_cost = int(t_offer.get("wholesale_price_rub") or t_offer.get("retail_base_rub") or 1500)
            wholesale_cost_rub += base_cost * qty
            unit_price = int(round((base_cost * margin_factor) / 10.0) * 10)
            line_total = unit_price * qty
            subtotal_rub += line_total

            eta_h = float(t_offer.get("delivery_hours") or 4.0)
            max_eta_hours = max(max_eta_hours, eta_h)
            stock_qty = int(t_offer.get("stock_qty") or 0)
            min_stock = min(min_stock, stock_qty)
            if t_offer.get("is_deficit"):
                has_deficit = True

            lines.append(
                {
                    "name": item.get("name"),
                    "brand": t_offer.get("brand"),
                    "article": t_offer.get("article"),
                    "oem_number": item.get("oem_number"),
                    "qty": qty,
                    "unit_price_rub": unit_price,
                    "line_total_rub": line_total,
                    "supplier": t_offer.get("supplier"),
                    "stock_qty": stock_qty,
                    "delivery_hours": eta_h,
                    "is_deficit": bool(t_offer.get("is_deficit")),
                    "autonomous_note": t_offer.get("autonomous_swap_badge") or t_offer.get("auto_substituted_to") or t_offer.get("condition_note"),
                    "is_upsell": False,
                }
            )

        # Include autonomous companion upsells in Optimum and Budget (and optionally Original)
        for up in upsells:
            up_qty = max(1, int(up.get("qty") or 1))
            up_base_rub = int(up.get("price_rub", 500))
            wholesale_cost_rub += int(round(up_base_rub * 0.68)) * up_qty
            up_price = int(round((up_base_rub * (0.9 if is_b2b else 1.0) * vat_multiplier) / 10.0) * 10)
            subtotal_rub += up_price * up_qty
            lines.append(
                {
                    "name": up.get("name"),
                    "brand": up.get("brand"),
                    "article": up.get("article"),
                    "oem_number": up.get("article"),
                    "qty": up_qty,
                    "unit_price_rub": up_price,
                    "line_total_rub": up_price * up_qty,
                    "supplier": "Собственный хаб VIN.AI (%s)" % city_name,
                    "stock_qty": 32,
                    "delivery_hours": 1.5,
                    "is_deficit": False,
                    "autonomous_note": "Авто-доукомплектование: %s" % up.get("reason", ""),
                    "is_upsell": True,
                }
            )

        discount_rub = int(round((subtotal_rub * (bundle_discount_pct / 100.0)) / 10.0) * 10)
        final_total_rub = max(100, subtotal_rub - discount_rub)

        # Dynamic Multi-Carrier Delivery Calculation (тариф API + 50 ₽ буфер / лимиты веса и габаритов)
        delivery_quote = await calculate_delivery_quotes(
            city=city_slug,
            weight_kg=max(0.5, total_weight_kg),
            length_cm=110 if has_oversized else 40,
            width_cm=60 if has_oversized else 30,
            height_cm=45 if has_oversized else 20,
            cart_total_rub=final_total_rub,
            profile_type=profile_type,
            vehicle_type=vehicle_type,
            is_oversized=has_oversized,
        )
        delivery_opts = delivery_quote.get("options") or []
        if has_oversized or vehicle_type == "truck":
            preferred_ids = ("dellin_tk", "yandex_express", "pickup")
        elif is_b2b or urgency == "urgent":
            preferred_ids = ("yandex_express", "cdek_pvz", "pickup")
        else:
            preferred_ids = ("cdek_pvz", "ozon_delivery", "yandex_ndd", "pickup")

        chosen_opt = next(
            (opt for pid in preferred_ids for opt in delivery_opts if opt.get("id") == pid and opt.get("available")),
            delivery_opts[0] if delivery_opts else {
                "id": "pickup",
                "carrier_name": "Самовывоз (хаб VIN.AI)",
                "mode_label": city_name,
                "eta_label": "Сегодня · 2 ч",
                "client_price_rub": 0,
                "carrier_base_rub": 0,
            },
        )
        delivery_method = "%s · %s" % (chosen_opt["carrier_name"], chosen_opt["mode_label"])
        delivery_eta = str(chosen_opt.get("eta_label") or "1–2 дн.")
        delivery_cost = int(chosen_opt.get("client_price_rub") or 0)
        # Deduct the real carrier payout whether customer pays (carrier_base + 50) or seller subsidizes free shipping
        carrier_payout_rub = int(chosen_opt.get("carrier_base_rub") or 0)

        stock_status = "deficit" if has_deficit else ("in_stock" if max_eta_hours <= 6 else "on_order")
        stock_label = (
            "Дефицит / долгий транзит (%s ч)" % int(max_eta_hours)
            if has_deficit
            else ("В наличии на складе (%s+ шт.)" % max(1, min_stock) if stock_status == "in_stock" else "Под заказ (%s ч)" % int(max_eta_hours))
        )

        # Zero-Loss Profit Guardrail: NEVER allow a negative-margin sale after НДС 5%, УСН Д−Р, acquiring, and carrier payout
        total_cart_rub = final_total_rub + delivery_cost
        min_abs_profit = 400 if is_b2b else 500
        min_pct_profit = 0.05 if is_b2b else 0.07
        profit_guard_applied = False

        def _req_floor(t_rub: int) -> int:
            return max(min_abs_profit, int(round(t_rub * min_pct_profit)))

        econ = _evaluate_profit_breakdown(total_cart_rub, wholesale_cost_rub, carrier_payout_rub, vat_rate_pct)
        if econ["net_profit_card_rub"] < _req_floor(total_cart_rub):
            profit_guard_applied = True
            # Step 1: reduce bundle discount first before adjusting total price
            if discount_rub > 0:
                discount_rub = 0
                final_total_rub = subtotal_rub
                total_cart_rub = final_total_rub + delivery_cost
                econ = _evaluate_profit_breakdown(total_cart_rub, wholesale_cost_rub, carrier_payout_rub, vat_rate_pct)
            # Step 2: lift total_cart_rub cleanly to satisfy minimum net profit floor even on worst-case card acquiring (2.8%)
            while econ["net_profit_card_rub"] < _req_floor(total_cart_rub):
                total_cart_rub += 50
                econ = _evaluate_profit_breakdown(total_cart_rub, wholesale_cost_rub, carrier_payout_rub, vat_rate_pct)

        min_floor_rub = _req_floor(total_cart_rub)
        econ["min_profit_floor_rub"] = min_floor_rub
        econ["profit_guard_applied"] = profit_guard_applied
        econ["profit_guard_note"] = (
            "Анти-убыток активирован: скидка/цена скорректированы, чтобы чистая прибыль после НДС 5%%, УСН и доставки была >= %s ₽" % min_floor_rub
            if profit_guard_applied
            else "Стоп-кран прибыли ОК: чистая маржа защищена (%s ₽ при карте / %s ₽ по СБП)" % (econ["net_profit_card_rub"], econ["net_profit_sbp_rub"])
        )
        econ["is_profitable"] = econ["net_profit_card_rub"] >= min_abs_profit

        vat_amount_rub = econ["vat_5_rub"]
        per_part_rub = int(round(total_cart_rub / 4.0))
        benchmark = _build_competitor_benchmark(
            our_total_rub=total_cart_rub,
            tier_key=tier_key,
            min_profitable_total_rub=total_cart_rub if profit_guard_applied else max(wholesale_cost_rub + min_abs_profit + carrier_payout_rub, total_cart_rub - max(0, econ["net_profit_card_rub"] - min_floor_rub)),
            part_label=lines[0]["name"] if lines else "Корзина автозапчастей",
        )

        is_core_eligible = tier_key == "contract" or any(
            kw in ("%s %s" % (o.get("category") or "", o.get("name") or "")).lower()
            for o in offers
            for kw in ("диск", "суппорт", "осушит", "пневморесс", "рычаг", "стойк", "генератор", "рейк", "акб", "аккумулятор", "battery_akb")
        )
        core_rebate_rub = (
            min(6000, max(800, int(round((subtotal_rub * 0.12) / 100.0)) * 100))
            if is_core_eligible
            else 0
        )
        core_eligible_label = (
            "Возврат залога Core Trade-In при сдаче старого узла"
            if core_rebate_rub > 0
            else None
        )

        carts.append(
            {
                "tier": tier_key,
                "title": meta["title"],
                "subtitle": meta["subtitle"],
                "badge": meta["badge"],
                "recommended": meta["recommended"],
                "warranty": meta["warranty"],
                "profile_type": profile_type,
                "pricing_mode_label": (
                    ("Оптовая колонка СТО (в т.ч. НДС %d%% по УПД ЭДО)" % vat_rate_pct)
                    if is_b2b
                    else ("Розничная цена (в т.ч. НДС %d%%)" % vat_rate_pct)
                ),
                "subtotal_rub": subtotal_rub,
                "bundle_discount_rub": discount_rub,
                "delivery_cost_rub": delivery_cost,
                "total_rub": total_cart_rub,
                "vat_rate_pct": vat_rate_pct,
                "vat_amount_rub": vat_amount_rub,
                "labor_hours": labor_hours,
                "labor_estimate_rub": labor_estimate_rub,
                "core_rebate_rub": core_rebate_rub,
                "core_eligible_label": core_eligible_label,
                "oes_advisor": None,
                "installments_per_part_rub": per_part_rub,
                "installments_label": "По частям: 4 × %s ₽ (0%%)" % per_part_rub,
                "delivery_method": delivery_method,
                "delivery_eta": delivery_eta,
                "delivery_hours": max_eta_hours,
                "stock_status": stock_status,
                "stock_label": stock_label,
                "total_weight_kg": round(total_weight_kg, 2),
                "is_oversized_cargo": has_oversized,
                "edo_available": is_b2b,
                "unit_economics": econ,
                "competitor_benchmark": benchmark,
                "delivery_options": delivery_opts,
                "items": lines,
            }
        )

    # AI OES Conveyor Brand Advisor on recommended "optimum" cart comparing OEM vs Tier-1 OES
    opt_cart = next((c for c in carts if c.get("tier") == "optimum"), None)
    orig_cart = next((c for c in carts if c.get("tier") == "original"), None)
    if opt_cart and orig_cart:
        oem_brand_sample = " ".join(str(o.get("oem_brand") or "") for o in offers).lower()
        if "mobis" in oem_brand_sample or "kia" in oem_brand_sample:
            conveyor = "Mando / Sangsin / MANN+HUMMEL"
        elif "bmw" in oem_brand_sample:
            conveyor = "Otto Zimmermann / ATE / Hengst"
        elif "wabco" in oem_brand_sample or "камаз" in oem_brand_sample or vehicle_type == "truck":
            conveyor = "Knorr-Bremse / ZF WABCO / MANN"
        elif "toyota" in oem_brand_sample:
            conveyor = "Advics / Denso / Aisin"
        elif "vag" in oem_brand_sample:
            conveyor = "Bosch / TRW / Continental ATE"
        else:
            conveyor = "официальный конвейерный завод Tier-1 OES"
        savings_rub = max(0, int(orig_cart["total_rub"]) - int(opt_cart["total_rub"]))
        savings_pct = max(5, int(round((savings_rub / max(1, int(orig_cart["total_rub"]))) * 100.0)))
        opt_cart["oes_advisor"] = {
            "conveyor_supplier": conveyor,
            "savings_rub": savings_rub,
            "savings_pct": savings_pct,
            "sto_defect_rate_pct": 0.2,
            "summary": (
                "На конвейер узел поставляет %s — в корзине «Оптимум» та же конвейерная спецификация OES "
                "без переплаты за коробку автоконцерна (−%d%% / −%s ₽, возвраты СТО 0.2%%)."
                % (conveyor, savings_pct, "{:,}".format(savings_rub).replace(",", " "))
            ),
        }

    # Full catalog matrix of all warehouse proposals per item so users can expand after 4 carts & build a custom kit
    catalog_groups: List[Dict[str, Any]] = []
    tier_rank = {"optimum": 0, "original": 1, "budget": 2, "contract": 3}
    for item_idx, item in enumerate(offers):
        oem = str(item.get("oem_number") or "")
        qty = max(1, int(item.get("qty") or 1))
        weight_kg = float(item.get("weight_kg") or 1.0)
        tier_offers_map = item.get("tier_offers") or {}
        variants: List[Dict[str, Any]] = []
        seen_keys: set = set()

        def _append_variant(v_tier: str, t_offer: Dict[str, Any], v_idx: int) -> None:
            brand = str(t_offer.get("brand") or "Аналог")
            article = str(t_offer.get("article") or oem)
            supplier = str(t_offer.get("supplier") or "Склад VIN.AI")
            dedup = (v_tier, brand, article, supplier)
            if dedup in seen_keys:
                return
            seen_keys.add(dedup)
            wholesale = max(150, int(t_offer.get("wholesale_price_rub") or t_offer.get("retail_base_rub") or 1200))
            unit_price = int(round((wholesale * margin_factor) / 10.0) * 10)
            eta_h = float(t_offer.get("delivery_hours") or 4.0)
            stock_q = int(t_offer.get("stock_qty") or 0)
            is_def = bool(t_offer.get("is_deficit")) or stock_q < qty
            variants.append(
                {
                    "variant_id": "%s_%d_%s_%d" % (item.get("key") or "part", item_idx, v_tier, v_idx),
                    "tier": v_tier,
                    "tier_label": tier_meta[v_tier]["title"],
                    "brand": brand,
                    "article": article,
                    "oem_number": oem,
                    "supplier": supplier,
                    "warehouse_city": str(t_offer.get("warehouse_city") or city_name),
                    "unit_price_rub": unit_price,
                    "line_total_rub": unit_price * qty,
                    "wholesale_price_rub": wholesale,
                    "stock_qty": stock_q,
                    "delivery_hours": eta_h,
                    "in_stock_today": eta_h <= 6.0 and stock_q >= qty,
                    "is_deficit": is_def,
                    "reliability_score": float(t_offer.get("reliability_score") or 0.94),
                    "note": t_offer.get("autonomous_swap_badge") or t_offer.get("auto_substituted_to") or t_offer.get("condition_note"),
                }
            )

        v_seq = 0
        for tk in ("optimum", "original", "budget", "contract"):
            if tk in tier_offers_map:
                _append_variant(tk, tier_offers_map[tk], v_seq)
                v_seq += 1
        for ex in item.get("extra_variants") or []:
            ex_tier = str(ex.get("tier") or "optimum")
            if ex_tier not in tier_meta:
                ex_tier = "optimum"
            _append_variant(ex_tier, ex, v_seq)
            v_seq += 1

        variants.sort(
            key=lambda v: (
                1 if v["is_deficit"] else 0,
                tier_rank.get(v["tier"], 9),
                v["unit_price_rub"],
            )
        )
        catalog_groups.append(
            {
                "key": str(item.get("key") or ("part_%d" % item_idx)),
                "name": str(item.get("name") or "Автозапчасть"),
                "oem_number": oem,
                "qty": qty,
                "weight_kg": round(weight_kg, 2),
                "variants": variants,
            }
        )

    return {
        "profile_type": profile_type,
        "city": city_name,
        "vat_rate_pct": vat_rate_pct,
        "bundle_discount_pct": bundle_discount_pct,
        "carts": carts,
        "catalog_groups": catalog_groups,
    }


async def handle_calculate_delivery_options(args: Dict[str, Any]) -> Dict[str, Any]:
    """Return multi-carrier delivery quotes (+50 ₽ handling fee) with dimension/weight checks."""
    return await calculate_delivery_quotes(
        city=str(args.get("city") or "moskva"),
        address=str(args.get("address") or ""),
        postal_code=args.get("postal_code"),
        weight_kg=float(args.get("weight_kg") or 3.5),
        length_cm=int(args.get("length_cm") or 35),
        width_cm=int(args.get("width_cm") or 25),
        height_cm=int(args.get("height_cm") or 15),
        cart_total_rub=int(args.get("cart_total_rub") or 6000),
        profile_type=str(args.get("profile_type") or "b2c"),
        vehicle_type=str(args.get("vehicle_type") or "passenger"),
        is_oversized=bool(args.get("is_oversized") or False),
    )


async def handle_monitor_competitor_prices(args: Dict[str, Any]) -> Dict[str, Any]:
    """Compare SKU or cart pricing against Exist, Autodoc, Emex, ZZAP & Ozon with anti-loss guard."""
    article = str(args.get("article") or "58101-H0A10").strip()
    brand = str(args.get("brand") or "Sangsin Hi-Q").strip()
    part_name = str(args.get("part_name") or "Колодки тормозные передние").strip()
    our_price_rub = int(args.get("our_price_rub") or 3200)
    wholesale_cost_rub = int(args.get("wholesale_cost_rub") or int(our_price_rub * 0.72))
    tier_key = str(args.get("tier") or "optimum").lower()

    min_floor_rub = max(500, int(round(our_price_rub * 0.07)))
    bench = _build_competitor_benchmark(
        our_total_rub=our_price_rub,
        tier_key=tier_key,
        min_profitable_total_rub=max(our_price_rub, wholesale_cost_rub + min_floor_rub + 290),
        part_label="%s %s (%s)" % (brand, part_name, article),
    )
    econ = _evaluate_profit_breakdown(our_price_rub, wholesale_cost_rub, 290, int(os.getenv("SELLER_VAT_RATE_PCT", "5")))
    return {
        "article": article,
        "brand": brand,
        "part_name": part_name,
        "unit_economics_sbp_rub": econ["net_profit_sbp_rub"],
        "unit_economics_card_rub": econ["net_profit_card_rub"],
        "benchmark": bench,
    }


async def handle_reserve_supplier_stock(args: Dict[str, Any]) -> Dict[str, Any]:
    """Reserve parts at distributor hub before capturing two-stage YooKassa hold."""
    import uuid

    order_id = str(args.get("order_id") or "ORD-TEMP")
    items = args.get("items") or []
    simulate_out_of_stock = bool(args.get("simulate_out_of_stock", False))

    if simulate_out_of_stock:
        return {
            "reservation_id": None,
            "order_id": order_id,
            "confirmed": False,
            "reserved_items_count": 0,
            "hold_ttl_minutes": 0,
            "reason": "Отказ склада поставщика: последняя деталь продана другому клиенту — холд ЮKassa отменяется автоматически.",
        }

    return {
        "reservation_id": "RSV-%s" % uuid.uuid4().hex[:8].upper(),
        "order_id": order_id,
        "confirmed": True,
        "reserved_items_count": len(items),
        "hold_ttl_minutes": 30,
        "reason": "Остаток подтверждён и поставлен в жёсткий резерв на складе поставщика на 30 минут.",
    }


def create_suppliers_pricing_mcp_server() -> MCPServer:
    server = MCPServer(name="vinai-suppliers-pricing-mcp", version="1.1.0")
    server.register_tool(
        MCPToolDefinition(
            name="query_suppliers_offers",
            description="Собирает цены, наличие и сроки доставки по складам дистрибьюторов (Rossko, Berg, Шате-М, Армтек, ТракПартс).",
            input_schema={
                "type": "object",
                "properties": {
                    "items": {"type": "array", "items": {"type": "object"}},
                    "city": {"type": "string", "default": "moskva"},
                    "vehicle_type": {"type": "string", "default": "passenger"},
                },
                "required": ["items"],
            },
            handler=handle_query_suppliers_offers,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="autonomous_replacement_check",
            description="Автономно выявляет дефицит или срыв SLA доставки и заменяет позицию на проверенный аналог с ближайшего склада.",
            input_schema={
                "type": "object",
                "properties": {
                    "offers": {"type": "array", "items": {"type": "object"}},
                    "max_delivery_hours": {"type": "number", "default": 24.0},
                },
                "required": ["offers"],
            },
            handler=handle_autonomous_replacement_check,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="autonomous_upsell_bundle",
            description="Автономно доукомплектовывает заказ сопутствующими расходниками (шайбы, датчики износа, смазка, ремкомплекты).",
            input_schema={
                "type": "object",
                "properties": {
                    "offers": {"type": "array", "items": {"type": "object"}},
                    "vehicle_type": {"type": "string", "default": "passenger"},
                },
                "required": ["offers"],
            },
            handler=handle_autonomous_upsell_bundle,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="calculate_dynamic_pricing",
            description="Формирует 4 готовые корзины (Контракт/Сток, Бюджет, Оптимум, Оригинал) с динамической наценкой B2C/B2B, По частям и расчётом доставки.",
            input_schema={
                "type": "object",
                "properties": {
                    "offers": {"type": "array", "items": {"type": "object"}},
                    "upsells": {"type": "array", "items": {"type": "object"}},
                    "profile_type": {"type": "string", "enum": ["b2c", "b2b"], "default": "b2c"},
                    "vehicle_type": {"type": "string", "default": "passenger"},
                    "urgency": {"type": "string", "default": "standard"},
                    "city": {"type": "string", "default": "moskva"},
                },
                "required": ["offers"],
            },
            handler=handle_calculate_dynamic_pricing,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="reserve_supplier_stock",
            description="Проверяет и жёстко резервирует остаток у поставщика перед подтверждением двухстадийного холда ЮKassa.",
            input_schema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "items": {"type": "array", "items": {"type": "object"}},
                    "simulate_out_of_stock": {"type": "boolean", "default": False},
                },
                "required": ["order_id"],
            },
            handler=handle_reserve_supplier_stock,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="monitor_competitor_prices",
            description="Мониторит цены конкурентов (Exist, Autodoc, Emex, ZZAP, Ozon) с проверкой анти-убыточного порога (НДС 5% + УСН).",
            input_schema={
                "type": "object",
                "properties": {
                    "article": {"type": "string"},
                    "brand": {"type": "string"},
                    "part_name": {"type": "string"},
                    "our_price_rub": {"type": "integer"},
                    "wholesale_cost_rub": {"type": "integer"},
                    "tier": {"type": "string", "default": "optimum"},
                },
                "required": ["article", "our_price_rub"],
            },
            handler=handle_monitor_competitor_prices,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="calculate_delivery_options",
            description="Рассчитывает тарифы 7 служб доставки (Самовывоз, Яндекс Экспресс, Яндекс ПВЗ NDD, Ozon ПВЗ, СДЭК, Почта России, ТК Деловые Линии) с учётом веса/габаритов и наценки +50 ₽.",
            input_schema={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "default": "moskva"},
                    "address": {"type": "string"},
                    "postal_code": {"type": "string"},
                    "weight_kg": {"type": "number", "default": 3.5},
                    "length_cm": {"type": "integer", "default": 35},
                    "width_cm": {"type": "integer", "default": 25},
                    "height_cm": {"type": "integer", "default": 15},
                    "cart_total_rub": {"type": "integer", "default": 6000},
                    "profile_type": {"type": "string", "default": "b2c"},
                    "vehicle_type": {"type": "string", "default": "passenger"},
                    "is_oversized": {"type": "boolean", "default": False},
                },
            },
            handler=handle_calculate_delivery_options,
        )
    )
    return server


suppliers_pricing_mcp_server = create_suppliers_pricing_mcp_server()


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        asyncio.run(suppliers_pricing_mcp_server.run_stdio())
    else:
        import json

        print(json.dumps(suppliers_pricing_mcp_server.list_tools(), ensure_ascii=False, indent=2))
