"""VIN.AI 1C:Автосервис / Альфа-Авто & Supplier Pricelist MCP Connector (`vinai-erp-1c-mcp`).

Exposes atomic MCP tools:
- sync_1c_work_order: Receives a work-order from 1C:Автосервис / Альфа-Авто, decodes VIN/Plate, and prepares 4 carts.
- export_1c_accounting_bundle: Generates EnterpriseData 1.15 / CommerceML JSON & XML packet for 1C accounting.
- import_supplier_pricelist: Normalizes articles and validates batch CSV/JSON stock uploads from Rossko/Berg/Armtek.

Run standalone over stdio:
    python3 -m mcp_servers.erp_1c_mcp --stdio
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from typing import Any, Dict, List

from mcp_servers.catalog_mcp import catalog_mcp_server
from mcp_servers.protocol import MCPServer, MCPToolDefinition
from mcp_servers.suppliers_pricing_mcp import suppliers_pricing_mcp_server


async def handle_sync_1c_work_order(args: Dict[str, Any]) -> Dict[str, Any]:
    doc_number = str(args.get("doc_number") or "ЗН-000418").strip()
    sto_inn = str(args.get("sto_inn") or "7724398120").strip()
    plate_or_vin = str(args.get("plate_or_vin") or "А777ОР777").strip().upper()
    vehicle_type = (args.get("vehicle_type") or "passenger").strip().lower()
    city = (args.get("city") or "moskva").strip().lower()
    requested_parts = str(args.get("requested_parts") or "передние тормозные диски и колодки").strip()

    decoded = await catalog_mcp_server.call_tool(
        "decode_vin_or_sts",
        {
            "vin_or_frame": plate_or_vin,
            "ocr_text": "1С:%s | ИНН:%s | %s" % (doc_number, sto_inn, requested_parts),
            "vehicle_type": vehicle_type,
            "attachment_type": "1c_work_order",
        },
    )
    parts_res = await catalog_mcp_server.call_tool(
        "search_parts_catalog",
        {
            "brand": decoded.get("brand", "BMW"),
            "model": decoded.get("model", "X5 G05 30d"),
            "vehicle_type": decoded.get("vehicle_type", vehicle_type),
            "query": requested_parts,
            "quantity": 1,
        },
    )
    offers_res = await suppliers_pricing_mcp_server.call_tool(
        "query_suppliers_offers",
        {
            "items": parts_res.get("items") or [],
            "city": city,
            "vehicle_type": decoded.get("vehicle_type", vehicle_type),
        },
    )
    rep_res = await suppliers_pricing_mcp_server.call_tool(
        "autonomous_replacement_check",
        {"offers": offers_res.get("offers") or [], "max_delivery_hours": 4.0},
    )
    upsell_res = await suppliers_pricing_mcp_server.call_tool(
        "autonomous_upsell_bundle",
        {"offers": rep_res.get("offers") or [], "vehicle_type": decoded.get("vehicle_type", vehicle_type)},
    )
    pricing_res = await suppliers_pricing_mcp_server.call_tool(
        "calculate_dynamic_pricing",
        {
            "offers": rep_res.get("offers") or [],
            "upsells": upsell_res.get("upsells") or [],
            "profile_type": "b2b",
            "vehicle_type": decoded.get("vehicle_type", vehicle_type),
            "urgency": "urgent",
            "city": city,
        },
    )
    carts = pricing_res.get("carts") or []
    opt_cart = next((c for c in carts if c["tier"] == "optimum"), carts[0] if carts else {})

    xml_preview = (
        "<EnterpriseData format=\"1.15\">\n"
        "  <Документ.ЗаказНаряд Номер=\"%s\" ИНН=\"%s\">\n"
        "    <ТранспортноеСредство VIN=\"%s\" Марка=\"%s\" Модель=\"%s\"/>\n"
        "    <РекомендованнаяКорзина Уровень=\"Оптимум\" СуммаРуб=\"%s\" ЭДО=\"true\"/>\n"
        "  </Документ.ЗаказНаряд>\n"
        "</EnterpriseData>"
    ) % (
        doc_number,
        sto_inn,
        decoded.get("vin") or decoded.get("frame") or "",
        decoded.get("brand"),
        decoded.get("model"),
        opt_cart.get("total_rub", 0),
    )

    return {
        "1c_doc_number": doc_number,
        "sto_inn": sto_inn,
        "decoded_vehicle": decoded,
        "replacements": rep_res.get("replacements") or [],
        "recommended_cart": opt_cart,
        "all_carts": carts,
        "enterprise_data_xml_preview": xml_preview,
    }


async def handle_export_1c_accounting_bundle(args: Dict[str, Any]) -> Dict[str, Any]:
    order_id = str(args.get("order_id") or "ORD-2026-0001")
    total_rub = int(args.get("total_rub") or 0)
    inn = str(args.get("inn") or "7724398120")
    payment_id = str(args.get("payment_id") or "yk_demo")
    edo_doc = str(args.get("edo_doc_number") or ("УПД-ЭДО-%s" % order_id[-4:]))
    items = args.get("items") or []
    vat_rate_pct = int(os.getenv("SELLER_VAT_RATE_PCT", "5"))
    vat_amount_rub = int(round(total_rub * vat_rate_pct / (100.0 + vat_rate_pct)))

    lines_xml = []
    for item in items:
        lines_xml.append(
            "      <Товар Наименование=\"%s\" Артикул=\"%s\" Количество=\"%s\" Цена=\"%s\" СтавкаНДС=\"%d%%\"/>"
            % (
                str(item.get("name", "Автозапчасть")).replace('"', "'"),
                item.get("article", "OEM"),
                item.get("qty", 1),
                item.get("unit_price_rub", 0),
                vat_rate_pct,
            )
        )

    xml_doc = (
        "<EnterpriseData format=\"1.15\">\n"
        "  <Документ.РеализацияТоваровУслуг Номер=\"%s\" УПД=\"%s\" ИННКонтрагента=\"%s\" СтавкаНДС=\"%d%%\" СуммаНДС=\"%d\">\n"
        "    <ПлатежЮKassa ID=\"%s\" Сумма=\"%s\"/>\n"
        "    <Товары>\n%s\n    </Товары>\n"
        "  </Документ.РеализацияТоваровУслуг>\n"
        "</EnterpriseData>"
    ) % (order_id, edo_doc, inn, vat_rate_pct, vat_amount_rub, payment_id, total_rub, "\n".join(lines_xml))

    return {
        "format": "1C:EnterpriseData 1.15 / CommerceML",
        "order_id": order_id,
        "edo_doc_number": edo_doc,
        "total_rub": total_rub,
        "vat_rate_pct": vat_rate_pct,
        "vat_amount_rub": vat_amount_rub,
        "xml": xml_doc,
    }


async def handle_import_supplier_pricelist(args: Dict[str, Any]) -> Dict[str, Any]:
    supplier = str(args.get("supplier") or "Rossko").strip()
    city = str(args.get("city") or "moskva").strip().lower()
    rows = args.get("rows") or []

    normalized: List[Dict[str, Any]] = []
    for row in rows:
        raw_art = str(row.get("article") or "")
        art_norm = re.sub(r"[^A-Z0-9]", "", raw_art.upper())
        if not art_norm:
            continue
        normalized.append(
            {
                "supplier": supplier,
                "city": city,
                "brand": str(row.get("brand") or "OEM"),
                "article_norm": art_norm,
                "part_name": str(row.get("part_name") or "Автозапчасть"),
                "price_rub": max(1, int(row.get("price_rub") or 1000)),
                "stock_qty": max(0, int(row.get("stock_qty") or 1)),
                "delivery_hours": float(row.get("delivery_hours") or 2.0),
            }
        )

    return {
        "supplier": supplier,
        "city": city,
        "imported_count": len(normalized),
        "normalized_rows": normalized,
    }


def create_erp_1c_mcp_server() -> MCPServer:
    server = MCPServer(name="vinai-erp-1c-mcp", version="1.0.0")
    server.register_tool(
        MCPToolDefinition(
            name="sync_1c_work_order",
            description="Принимает заказ-наряд из 1С:Автосервис / Альфа-Авто, расшифровывает VIN/Госномер и возвращает 4 оптовые корзины.",
            input_schema={
                "type": "object",
                "properties": {
                    "doc_number": {"type": "string"},
                    "sto_inn": {"type": "string"},
                    "plate_or_vin": {"type": "string"},
                    "vehicle_type": {"type": "string", "enum": ["passenger", "truck", "lcv", "moto"]},
                    "city": {"type": "string"},
                    "requested_parts": {"type": "string"},
                },
                "required": ["plate_or_vin", "requested_parts"],
            },
            handler=handle_sync_1c_work_order,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="export_1c_accounting_bundle",
            description="Формирует пакет EnterpriseData 1.15 / CommerceML (УПД + транзакция ЮKassa) для загрузки в 1С:Бухгалтерия.",
            input_schema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "total_rub": {"type": "integer"},
                    "inn": {"type": "string"},
                    "payment_id": {"type": "string"},
                    "edo_doc_number": {"type": "string"},
                    "items": {"type": "array", "items": {"type": "object"}},
                },
                "required": ["order_id"],
            },
            handler=handle_export_1c_accounting_bundle,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="import_supplier_pricelist",
            description="Нормализует артикулы (удаляет дефисы/пробелы) и подготавливает пакетный импорт прайс-листа оптовика в PostgreSQL.",
            input_schema={
                "type": "object",
                "properties": {
                    "supplier": {"type": "string"},
                    "city": {"type": "string"},
                    "rows": {"type": "array", "items": {"type": "object"}},
                },
                "required": ["supplier", "rows"],
            },
            handler=handle_import_supplier_pricelist,
        )
    )
    return server


erp_1c_mcp_server = create_erp_1c_mcp_server()


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        asyncio.run(erp_1c_mcp_server.run_stdio())
    else:
        import json

        print(json.dumps(erp_1c_mcp_server.list_tools(), ensure_ascii=False, indent=2))
