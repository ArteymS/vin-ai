"""YooKassa MCP Payments (Two-stage Hold, Installments, Autopay, Master-only STO Links), Refunds & Webhooks."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response

from backend.agent_orchestrator import orchestrator
from backend.config import settings
from backend.database import db
from backend.pdf_invoice import generate_sto_client_estimate_pdf
from backend.schemas import (
    AutopayCreateRequest,
    InvoiceCreateRequest,
    PaymentCreateRequest,
    RefundRequest,
    StoClientLinkCreateRequest,
    StoLinkRecalculateRequest,
)
from backend.security import (
    decode_access_token,
    get_optional_user_id,
    require_non_production,
    require_operator_in_production,
    verify_yookassa_webhook,
)
from backend.services.push_deeplink import DeepLinkBuilder, PushNotificationService
from mcp_servers.yookassa_mcp import update_sandbox_payment_status

router = APIRouter(prefix="/payments", tags=["YooKassa Payments & Webhooks"])


@router.post("/create", summary="Создать заказ и платёж через ЮKassa MCP (СБП / Карта / По частям / B2B-счёт / Холд)")
async def create_payment(
    req: PaymentCreateRequest,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    order_id = "ORD-2026-%s" % uuid.uuid4().hex[:4].upper()
    idem_key = req.idempotence_key or ("yk-%s-%s" % (order_id, uuid.uuid4().hex[:10]))

    # Persistent idempotence check across restarts
    existing_pay = await db.fetch_one("SELECT * FROM payments WHERE idempotence_key = ?", (idem_key,))
    if existing_pay:
        existing_order = await db.get_order(existing_pay["order_id"])
        return {
            "order": existing_order or {"id": existing_pay["order_id"]},
            "payment": {
                "payment_id": existing_pay["payment_id"],
                "order_id": existing_pay["order_id"],
                "idempotence_key": existing_pay["idempotence_key"],
                "status": existing_pay["status"],
                "sbp_qr_data": existing_pay.get("sbp_qr_data"),
                "confirmation_url": existing_pay.get("confirmation_url"),
                "idempotent_replay": True,
            },
            "mcp_call": {"server": "vinai-yookassa-mcp", "tool": "create_yookassa_payment", "transport": "db-idempotent-cache", "latency_ms": 1},
        }

    return_url = req.return_url or DeepLinkBuilder.payment_callback_url(order_id, is_mobile=req.is_mobile)

    pay_res, call_rec = await orchestrator.yookassa_bridge.call_tool(
        "create_yookassa_payment",
        {
            "order_id": order_id,
            "amount_rub": req.amount_rub,
            "payment_method": req.payment_method,
            "two_stage": req.two_stage,
            "save_payment_method": req.save_payment_method,
            "idempotence_key": idem_key,
            "customer_contact": req.customer_contact,
            "description": "VIN.AI %s · %s (%s)" % (order_id, req.vehicle_label, req.tier),
            "return_url": return_url,
            "inn": req.inn,
            "items": req.items or [{"name": "Комплект запчастей VIN.AI (%s)" % req.tier, "qty": 1, "unit_price_rub": req.amount_rub}],
            "channel": req.channel,
        },
    )

    order = await db.create_order_with_payment(
        order_id=order_id,
        unified_user_id=unified_user_id,
        payload={
            "channel": req.channel,
            "profile_type": req.profile_type,
            "vehicle_type": req.vehicle_type,
            "vehicle_label": req.vehicle_label,
            "city": req.city,
            "tier": req.tier,
            "items": req.items,
            "amount_rub": req.amount_rub,
            "delivery_method": req.delivery_method,
            "delivery_eta": req.delivery_eta,
            "payment_method": req.payment_method,
        },
        payment_result=pay_res,
    )

    # Sync waiting_for_capture delivery state if two-stage hold was requested
    if pay_res.get("status") == "waiting_for_capture":
        order = await db.update_payment_and_order_status(pay_res["payment_id"], "waiting_for_capture") or order

    # Redeem Garage loyalty points if requested
    bonus_redeemed = 0
    if req.bonus_points_used > 0:
        loyalty = await db.get_loyalty_summary(unified_user_id)
        bonus_redeemed = min(int(req.bonus_points_used), int(loyalty.get("balance_points") or 0))
        if bonus_redeemed > 0:
            await db.add_loyalty_entry(
                unified_user_id=unified_user_id,
                delta_points=-bonus_redeemed,
                reason="Списание %d баллов при оплате заказа %s" % (bonus_redeemed, order_id),
                order_id=order_id,
            )

    # If user enabled save_payment_method -> create recurring autopay subscription
    subscription = None
    if req.save_payment_method and pay_res.get("saved_payment_method_id"):
        subscription = await db.create_autopay_subscription(
            unified_user_id=unified_user_id,
            data={
                "vehicle_label": req.vehicle_label,
                "vin_or_frame": "AUTO-SAVED",
                "title": "Автоподписка ТО · %s" % req.vehicle_label,
                "interval_days": req.autopay_interval_days or 90,
                "amount_rub": req.amount_rub,
                "payment_method_id": pay_res["saved_payment_method_id"],
                "items": req.items,
                "last_order_id": order_id,
            },
        )

    core_tradein = None
    if req.core_tradein_selected and req.core_rebate_rub > 0:
        core_tradein = {
            "enabled": True,
            "rebate_rub": req.core_rebate_rub,
            "note": "После сдачи старого агрегата возврат %s ₽ пройдёт через ЮKassa MCP (create_refund)." % req.core_rebate_rub,
        }

    return {
        "order": order,
        "payment": pay_res,
        "subscription": subscription,
        "core_tradein": core_tradein,
        "bonus_points_redeemed": bonus_redeemed,
        "cashback_points_pending": max(10, int(round(req.amount_rub * 0.05))),
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "transport": call_rec.transport,
            "latency_ms": call_rec.latency_ms,
            "notes": call_rec.notes,
        },
    }


@router.post(
    "/{payment_id}/core-tradein-claim",
    summary="Выпустить талон возврата старого узла (Core Charge Trade-In) по платежу ЮKassa",
)
async def claim_core_tradein_pass(
    payment_id: str,
    rebate_rub: int = Query(default=1200, ge=100, le=20000),
) -> Dict[str, Any]:
    order = await db.fetch_one("SELECT * FROM orders WHERE payment_id = ? LIMIT 1", (payment_id,))
    order_id = order["id"] if order else "ORD-CORE"
    return {
        "ok": True,
        "payment_id": payment_id,
        "order_id": order_id,
        "return_pass_code": "CORE-%s" % uuid.uuid4().hex[:6].upper(),
        "rebate_amount_rub": rebate_rub,
        "status": "awaiting_old_unit_handover",
        "handover_instructions": (
            "Передайте старый узел курьеру, в ПВЗ или мастеру СТО по коду талона — "
            "возврат залога придёт на карту/СБП через ЮKassa MCP (create_refund)."
        ),
    }


@router.post(
    "/{payment_id}/reserve-and-capture",
    summary="Двухстадийная оплата: авторезерв у поставщика -> capture или автоматический cancel холда",
)
async def reserve_and_capture_payment(
    payment_id: str,
    simulate_out_of_stock: bool = Query(default=False),
) -> Dict[str, Any]:
    order = await db.fetch_one("SELECT * FROM orders WHERE payment_id = ?", (payment_id,))
    order_id = order["id"] if order else "ORD-HOLD"
    import json as _json

    items = _json.loads(order["items_json"]) if order and order.get("items_json") else []

    reserve_res, rec_res = await orchestrator.suppliers_bridge.call_tool(
        "reserve_supplier_stock",
        {
            "order_id": order_id,
            "items": items,
            "simulate_out_of_stock": simulate_out_of_stock,
        },
    )

    if reserve_res.get("confirmed"):
        pay_res, rec_yk = await orchestrator.yookassa_bridge.call_tool(
            "capture_yookassa_payment",
            {
                "payment_id": payment_id,
                "idempotence_key": "cap-%s-%s" % (payment_id, uuid.uuid4().hex[:8]),
            },
        )
        new_status = "succeeded"
    else:
        pay_res, rec_yk = await orchestrator.yookassa_bridge.call_tool(
            "cancel_yookassa_payment",
            {
                "payment_id": payment_id,
                "idempotence_key": "can-%s-%s" % (payment_id, uuid.uuid4().hex[:8]),
                "reason": reserve_res.get("reason", "Нет остатка на складе"),
            },
        )
        new_status = "canceled"

    updated_order = await db.update_payment_and_order_status(payment_id, new_status)
    return {
        "reservation": reserve_res,
        "payment": pay_res,
        "order": updated_order,
        "new_status": new_status,
        "mcp_calls": [
            {"server": rec_res.server_name, "tool": rec_res.tool_name, "latency_ms": rec_res.latency_ms},
            {"server": rec_yk.server_name, "tool": rec_yk.tool_name, "latency_ms": rec_yk.latency_ms},
        ],
    }


@router.post("/{payment_id}/cancel", summary="Разморозить двухстадийный холд ЮKassa")
async def cancel_payment_hold(payment_id: str, reason: str = "Отмена холда пользователем") -> Dict[str, Any]:
    pay_res, rec_yk = await orchestrator.yookassa_bridge.call_tool(
        "cancel_yookassa_payment",
        {"payment_id": payment_id, "reason": reason},
    )
    updated_order = await db.update_payment_and_order_status(payment_id, "canceled")
    return {"payment": pay_res, "order": updated_order, "tool": rec_yk.tool_name}


@router.post(
    "/sto-client-link",
    summary="Создать ссылку на оплату клиенту от мастера СТО (строго только для роли B2B СТО)",
)
async def create_sto_client_payment_link(
    req: StoClientLinkCreateRequest,
    authorization: Optional[str] = Header(default=None),
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    # Strict role gate: ONLY Master STO (b2b) can generate a B2B2C client payment link
    if req.profile_type != "b2b":
        raise HTTPException(
            status_code=403,
            detail="Доступ запрещён: выставление платёжной ссылки клиенту доступно только для мастера СТО (профиль B2B).",
        )
    if authorization and authorization.lower().startswith("bearer "):
        try:
            claims = decode_access_token(authorization[7:].strip())
            if claims.get("profile_type") != "b2b":
                raise HTTPException(
                    status_code=403,
                    detail="Доступ запрещён: токен не имеет прав мастера СТО (B2B).",
                )
        except HTTPException:
            raise
        except Exception:
            pass

    factor = 1.0 + (req.markup_percent / 100.0)
    public_items: List[Dict[str, Any]] = []
    parts_client_sum = 0
    total_input_items = len(req.items)
    for idx, item in enumerate(req.items):
        qty = max(1, int(item.get("qty") or 1))
        base_unit = int(item.get("unit_price_rub") or item.get("price_rub") or 0)
        client_unit = int(round((base_unit * factor) / 10.0) * 10)
        parts_client_sum += client_unit * qty
        is_rec = bool(item.get("is_upsell")) or (total_input_items >= 2 and idx == total_input_items - 1)
        public_items.append(
            {
                "name": item.get("name", "Автозапчасть"),
                "brand": item.get("brand", ""),
                "article": item.get("article", ""),
                "qty": qty,
                "unit_price_rub": client_unit,
                "line_total_rub": client_unit * qty,
                "wholesale_unit_rub": base_unit,
                "dvi_status": "recommended" if is_rec else "critical",
                "dvi_note": (
                    "Рекомендуется заменить при текущем пробеге"
                    if is_rec
                    else "Обязательно к замене (выявлен критичный износ на подъёмнике)"
                ),
                "selected": True,
            }
        )

    if parts_client_sum <= 0:
        parts_client_sum = int(round((req.wholesale_amount_rub * factor) / 10.0) * 10)
        public_items.append(
            {
                "name": "Комплект запчастей (%s)" % req.vehicle_label,
                "brand": "VIN.AI Service",
                "article": "KIT-STO",
                "qty": 1,
                "unit_price_rub": parts_client_sum,
                "line_total_rub": parts_client_sum,
                "wholesale_unit_rub": int(req.wholesale_amount_rub),
                "dvi_status": "critical",
                "dvi_note": "Основной ремонтный комплект",
                "selected": True,
            }
        )

    # Append 1 optional seasonal DVI upsell (unchecked by default so initial client_total_rub is unchanged)
    public_items.append(
        {
            "name": "Щётки стеклоочистителя всесезонные + омыватель −25°C",
            "brand": "Bosch / VIN.AI",
            "article": "DVI-WIPER-SET",
            "qty": 1,
            "unit_price_rub": 1490,
            "line_total_rub": 1490,
            "wholesale_unit_rub": 950,
            "dvi_status": "recommended",
            "dvi_note": "Рекомендация мастера при осмотре (скидка пока авто в боксе)",
            "selected": False,
        }
    )

    active_items_for_payment = [
        {k: v for k, v in it.items() if k != "wholesale_unit_rub"}
        for it in public_items
        if it.get("selected", True)
    ]

    client_total_rub = parts_client_sum + int(req.labor_cost_rub)
    sto_profit_rub = max(0, client_total_rub - int(req.wholesale_amount_rub))
    link_id = "lnk_%s" % uuid.uuid4().hex[:10]
    order_id = "ORD-STO-%s" % uuid.uuid4().hex[:4].upper()
    public_url = "%s/pay/%s" % (settings.frontend_url.rstrip("/"), link_id)

    pay_res, _ = await orchestrator.yookassa_bridge.call_tool(
        "create_yookassa_payment",
        {
            "order_id": order_id,
            "amount_rub": client_total_rub,
            "payment_method": "sbp",
            "idempotence_key": "sto-link-%s" % link_id,
            "customer_contact": req.client_phone,
            "description": "%s · Ремонт %s" % (req.sto_company_name, req.vehicle_label),
            "return_url": public_url,
            "items": active_items_for_payment + (
                [{"name": "Работы СТО по установке", "qty": 1, "unit_price_rub": req.labor_cost_rub}]
                if req.labor_cost_rub > 0
                else []
            ),
            "split_metadata": {
                "sto_company": req.sto_company_name,
                "wholesale_rub": req.wholesale_amount_rub,
                "sto_profit_rub": sto_profit_rub,
            },
            "channel": "b2b2c_link",
        },
    )

    await db.create_order_with_payment(
        order_id=order_id,
        unified_user_id=unified_user_id,
        payload={
            "channel": "web",
            "profile_type": "b2b",
            "vehicle_type": "passenger",
            "vehicle_label": "%s (Клиент СТО: %s)" % (req.vehicle_label, req.client_name),
            "city": req.city,
            "tier": req.tier,
            "items": public_items,
            "amount_rub": client_total_rub,
            "delivery_method": "Экспресс-курьер к подъёмнику СТО",
            "delivery_eta": "1.6 ч",
            "payment_method": "sbp",
        },
        payment_result=pay_res,
    )

    link_record = await db.create_sto_payment_link(
        {
            "link_id": link_id,
            "order_id": order_id,
            "payment_id": pay_res["payment_id"],
            "unified_user_id": unified_user_id,
            "sto_company_name": req.sto_company_name,
            "client_name": req.client_name,
            "client_phone": req.client_phone,
            "vehicle_label": req.vehicle_label,
            "wholesale_amount_rub": req.wholesale_amount_rub,
            "markup_percent": req.markup_percent,
            "labor_cost_rub": req.labor_cost_rub,
            "sto_profit_rub": sto_profit_rub,
            "client_total_rub": client_total_rub,
            "public_items": public_items,
            "sbp_qr_data": pay_res.get("sbp_qr_data"),
            "installments_per_part_rub": int(round(client_total_rub / 4.0)),
            "status": pay_res.get("status", "pending"),
        }
    )

    return {
        "link": link_record,
        "public_path": "/pay/%s" % link_id,
        "public_url": public_url,
        "payment": pay_res,
    }


@router.get("/sto-client-links", summary="Список ссылок на оплату клиентам СТО (кабинет мастера)")
async def list_sto_links(unified_user_id: str = Depends(get_optional_user_id)) -> List[Dict[str, Any]]:
    return await db.list_sto_payment_links(unified_user_id)


@router.get("/sto-client-link/{link_id}", summary="Публичная страница оплаты по ссылке мастера СТО (без оптовых цен)")
async def get_sto_client_link_public(link_id: str) -> Dict[str, Any]:
    link = await db.get_sto_payment_link(link_id, public_only=True)
    if not link:
        raise HTTPException(status_code=404, detail="Платёжная ссылка не найдена")
    return link


@router.post(
    "/sto-client-link/{link_id}/recalculate",
    summary="Пересчитать смету DVI клиентом СТО и обновить платёж ЮKassa MCP",
)
async def recalculate_sto_client_link(
    link_id: str,
    req: StoLinkRecalculateRequest,
) -> Dict[str, Any]:
    link = await db.get_sto_payment_link(link_id, public_only=False)
    if not link:
        raise HTTPException(status_code=404, detail="Платёжная ссылка не найдена")
    if link.get("status") == "succeeded":
        raise HTTPException(status_code=400, detail="Счёт уже оплачен и не может быть пересчитан")

    items = list(link.get("items") or [])
    markup_pct = float(link.get("markup_percent") or 20.0)
    factor = 1.0 + (markup_pct / 100.0)
    selected_set = set(req.selected_indices)

    updated_items: List[Dict[str, Any]] = []
    for idx, it in enumerate(items):
        copy_it = dict(it)
        if copy_it.get("dvi_status") != "recommended":
            copy_it["selected"] = True
        else:
            copy_it["selected"] = idx in selected_set
        updated_items.append(copy_it)

    if updated_items and not any(it.get("selected") for it in updated_items):
        updated_items[0]["selected"] = True

    active_items = [it for it in updated_items if it.get("selected")]
    parts_client_sum = sum(int(it.get("line_total_rub") or 0) for it in active_items)
    wholesale_sum = 0
    for it in active_items:
        qty = max(1, int(it.get("qty") or 1))
        wu = int(it.get("wholesale_unit_rub") or round(int(it.get("unit_price_rub") or 0) / max(1.0, factor)))
        wholesale_sum += wu * qty

    labor_cost_rub = int(link.get("labor_cost_rub") or 0)
    new_total = max(100, parts_client_sum + labor_cost_rub)
    new_profit = max(0, new_total - wholesale_sum)

    order_id = str(link.get("order_id") or ("ORD-STO-%s" % uuid.uuid4().hex[:4].upper()))
    public_url = "%s/pay/%s" % (settings.frontend_url.rstrip("/"), link_id)
    receipt_items = [
        {k: v for k, v in it.items() if k != "wholesale_unit_rub"}
        for it in active_items
    ]
    if labor_cost_rub > 0:
        receipt_items.append({"name": "Работы СТО по установке", "qty": 1, "unit_price_rub": labor_cost_rub})

    pay_res, _ = await orchestrator.yookassa_bridge.call_tool(
        "create_yookassa_payment",
        {
            "order_id": order_id,
            "amount_rub": new_total,
            "payment_method": "sbp",
            "idempotence_key": "sto-recalc-%s-%s" % (link_id, uuid.uuid4().hex[:8]),
            "customer_contact": str(link.get("client_phone") or "+79990001122"),
            "description": "%s · Ремонт %s (DVI)" % (link.get("sto_company_name"), link.get("vehicle_label")),
            "return_url": public_url,
            "items": receipt_items,
            "split_metadata": {
                "sto_company": link.get("sto_company_name"),
                "wholesale_rub": wholesale_sum,
                "sto_profit_rub": new_profit,
            },
            "channel": "b2b2c_link",
        },
    )

    updated = await db.update_sto_payment_link_recalc(
        link_id=link_id,
        order_id=order_id,
        data={
            "wholesale_amount_rub": wholesale_sum,
            "sto_profit_rub": new_profit,
            "client_total_rub": new_total,
            "public_items": updated_items,
            "active_items": [
                {k: v for k, v in it.items() if k != "wholesale_unit_rub"}
                for it in active_items
            ],
        },
        payment_result=pay_res,
    )
    if not updated:
        raise HTTPException(status_code=500, detail="Не удалось обновить смету DVI")
    return updated


@router.get(
    "/sto-client-link/{link_id}/estimate-pdf",
    summary="Скачать акт осмотра и смету для клиента СТО в PDF (без оптовых цен)",
)
async def get_sto_client_estimate_pdf(link_id: str) -> Response:
    link = await db.get_sto_payment_link(link_id, public_only=True)
    if not link:
        raise HTTPException(status_code=404, detail="Платёжная ссылка не найдена")
    pdf_bytes = generate_sto_client_estimate_pdf(link)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="estimate-%s.pdf"' % link_id},
    )


@router.get("/subscriptions", summary="Список автоподписок ЮKassa на регулярное ТО")
async def list_autopay_subscriptions(
    unified_user_id: str = Depends(get_optional_user_id),
) -> List[Dict[str, Any]]:
    return await db.list_autopay_subscriptions(unified_user_id)


@router.post("/subscriptions", summary="Оформить автоподписку ЮKassa (save_payment_method)")
async def create_autopay_subscription(
    req: AutopayCreateRequest,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    mcp_res, _ = await orchestrator.yookassa_bridge.call_tool(
        "manage_yookassa_autopay",
        {
            "action": "create",
            "vehicle_label": req.vehicle_label,
            "vin_or_frame": req.vin_or_frame,
            "amount_rub": req.amount_rub,
            "interval_days": req.interval_days,
        },
    )
    sub = await db.create_autopay_subscription(
        unified_user_id=unified_user_id,
        data={
            "id": mcp_res.get("subscription_id"),
            "vehicle_label": req.vehicle_label,
            "vin_or_frame": req.vin_or_frame,
            "title": req.title,
            "interval_days": req.interval_days,
            "amount_rub": req.amount_rub,
            "payment_method_id": mcp_res.get("payment_method_id"),
            "items": req.items,
        },
    )
    return {"subscription": sub, "mcp": mcp_res}


@router.post("/subscriptions/{sub_id}/charge-now", summary="Выполнить автосписание по сохранённому способу оплаты ЮKassa")
async def charge_autopay_now(sub_id: str) -> Dict[str, Any]:
    sub = await db.get_autopay_subscription(sub_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Подписка не найдена")
    order_id = "ORD-AUTO-%s" % uuid.uuid4().hex[:4].upper()
    charge_res, _ = await orchestrator.yookassa_bridge.call_tool(
        "manage_yookassa_autopay",
        {
            "action": "charge",
            "subscription_id": sub_id,
            "order_id": order_id,
            "payment_method_id": sub["payment_method_id"],
            "vehicle_label": sub["vehicle_label"],
            "amount_rub": sub["amount_rub"],
            "items": sub["items"],
        },
    )
    pay_res = charge_res["payment"]
    order = await db.create_order_with_payment(
        order_id=order_id,
        unified_user_id=sub["unified_user_id"],
        payload={
            "channel": "web",
            "profile_type": "b2b",
            "vehicle_type": "lcv" if "ГАЗель" in sub["vehicle_label"] else "passenger",
            "vehicle_label": "%s (Автоподписка ЮKassa)" % sub["vehicle_label"],
            "city": "moskva",
            "tier": "optimum",
            "items": sub["items"],
            "amount_rub": sub["amount_rub"],
            "delivery_method": "Авто-пополнение парка (Экспресс-хаб)",
            "delivery_eta": "Сегодня · 3 ч",
            "payment_method": "bank_card",
        },
        payment_result=pay_res,
    )
    order = await db.update_payment_and_order_status(pay_res["payment_id"], "succeeded") or order
    await db.record_autopay_charge(sub_id, order_id, int(sub["interval_days"]))
    return {"order": order, "payment": pay_res, "subscription": await db.get_autopay_subscription(sub_id)}


@router.post("/subscriptions/{sub_id}/toggle", summary="Поставить автоподписку на паузу или возобновить")
async def toggle_autopay(sub_id: str) -> Dict[str, Any]:
    sub = await db.toggle_autopay_subscription(sub_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Подписка не найдена")
    return sub


@router.post("/invoice", summary="Создать счёт на оплату ЮKassa с корзиной и сроком действия через MCP")
async def create_yookassa_invoice(
    req: InvoiceCreateRequest,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    order_id = req.order_id or ("ORD-INV-%s" % uuid.uuid4().hex[:5].upper())
    idem_key = "inv-%s-%s" % (order_id, uuid.uuid4().hex[:8])
    inv_res, call_rec = await orchestrator.yookassa_bridge.call_tool(
        "create_yookassa_invoice",
        {
            "order_id": order_id,
            "amount_rub": req.amount_rub,
            "description": req.description or ("Счёт VIN.AI · %s (%s)" % (req.vehicle_label, req.tier)),
            "customer_contact": req.customer_contact,
            "expires_in_hours": req.expires_in_hours,
            "items": req.items or [{"name": "Комплект автозапчастей VIN.AI", "qty": 1, "unit_price_rub": req.amount_rub}],
            "idempotence_key": idem_key,
            "return_url": "%s/orders" % settings.frontend_url.rstrip("/"),
        },
    )
    pay_stub = {
        "payment_id": inv_res.get("payment_id") or inv_res["invoice_id"],
        "idempotence_key": idem_key,
        "status": inv_res.get("status", "pending"),
        "confirmation_url": inv_res.get("invoice_url") or inv_res.get("confirmation_url"),
        "b2b_invoice_number": inv_res.get("b2b_invoice_number") or ("СЧ-ЭДО-%s" % order_id[-5:]),
        "receipt_54fz": {},
    }
    order = await db.create_order_with_payment(
        order_id=order_id,
        unified_user_id=unified_user_id,
        payload={
            "channel": "web",
            "profile_type": req.profile_type,
            "vehicle_type": "passenger",
            "vehicle_label": req.vehicle_label,
            "city": req.city,
            "tier": req.tier,
            "items": req.items,
            "amount_rub": req.amount_rub,
            "delivery_method": "Счёт ЮKassa (B2B / ЭДО)",
            "delivery_eta": "Срок %d ч" % req.expires_in_hours,
            "payment_method": "b2b_invoice",
        },
        payment_result=pay_stub,
    )
    return {
        "order": order,
        "invoice": inv_res,
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "transport": call_rec.transport,
            "latency_ms": call_rec.latency_ms,
            "notes": call_rec.notes,
        },
    }


@router.get("/history", summary="Анализ и история платежей ЮKassa через MCP с фильтрами")
async def get_yookassa_payments_history(
    status: str = Query(default=""),
    payment_method: str = Query(default=""),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    res, call_rec = await orchestrator.yookassa_bridge.call_tool(
        "list_yookassa_payments",
        {
            "status": status,
            "payment_method": payment_method,
            "days": days,
            "limit": limit,
        },
    )
    return {
        "analytics": res,
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "transport": call_rec.transport,
            "latency_ms": call_rec.latency_ms,
            "notes": call_rec.notes,
        },
    }


@router.get("/refunds", summary="История возвратов ЮKassa через MCP")
async def get_yookassa_refunds_history(
    payment_id: str = Query(default=""),
    status: str = Query(default=""),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    res, call_rec = await orchestrator.yookassa_bridge.call_tool(
        "list_yookassa_refunds",
        {
            "payment_id": payment_id,
            "status": status,
            "days": days,
            "limit": limit,
        },
    )
    return {
        "refunds": res,
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "transport": call_rec.transport,
            "latency_ms": call_rec.latency_ms,
            "notes": call_rec.notes,
        },
    }


@router.get("/{payment_id}/status", summary="Проверить статус платежа через ЮKassa MCP")
async def get_payment_status(payment_id: str) -> Dict[str, Any]:
    res, call_rec = await orchestrator.yookassa_bridge.call_tool(
        "check_payment_status",
        {"payment_id": payment_id},
    )
    out = dict(res)
    out["transport"] = call_rec.transport
    new_status = str(out.get("status") or "").lower()
    if new_status in ("succeeded", "canceled", "waiting_for_capture", "refunded"):
        update_sandbox_payment_status(payment_id, new_status)
        synced_order = await db.update_payment_and_order_status(payment_id, new_status)
        out["synced_order"] = synced_order
        if new_status == "succeeded" and synced_order:
            await PushNotificationService.notify_order_status(
                unified_user_id=synced_order["unified_user_id"],
                order_id=synced_order["id"],
                title="VIN.AI · Оплата ЮKassa %s подтверждена" % synced_order["id"],
                body="Статус: succeeded (%s ₽). Доставка: %s"
                % (synced_order["total_rub"], synced_order["delivery_method"]),
            )
    return out


@router.post(
    "/{payment_id}/send-recovery",
    summary="Отправить напоминание на оплату с живой ссылкой ЮKassa и «По частям» (HITL)",
)
async def send_payment_recovery(payment_id: str) -> Dict[str, Any]:
    order = await db.fetch_one("SELECT * FROM orders WHERE payment_id = ? LIMIT 1", (payment_id,))
    pay_row = await db.fetch_one("SELECT * FROM payments WHERE payment_id = ? LIMIT 1", (payment_id,))

    conf_url = (pay_row or {}).get("confirmation_url")
    amount_rub = int(
        (order or {}).get("total_rub")
        or (pay_row or {}).get("amount_rub")
        or 0
    )
    if not order or not conf_url or amount_rub <= 0:
        mcp_res, _ = await orchestrator.yookassa_bridge.call_tool(
            "check_payment_status",
            {"payment_id": payment_id},
        )
        conf_url = conf_url or mcp_res.get("confirmation_url")
        if amount_rub <= 0:
            amount_rub = int(round(float((mcp_res.get("amount") or {}).get("value") or 0)))

    order_id = (order or {}).get("id") or payment_id[:16]
    channel = (order or {}).get("channel") or "web"
    unified_user_id = (order or {}).get("unified_user_id") or "usr_demo_unified_01"
    per_part = max(1, int(round(amount_rub / 4.0))) if amount_rub > 0 else 0
    link_str = conf_url or ("%s/orders" % settings.frontend_url.rstrip("/"))
    recovery_msg = (
        "Заказ %s ожидает оплаты (%s ₽). Оплатите по ссылке ЮKassa (СБП / Карта): %s "
        "или оформите «По частям» (4 × %s ₽ без переплаты)."
        % (order_id, amount_rub, link_str, per_part)
    )
    pushes = await PushNotificationService.notify_order_status(
        unified_user_id=unified_user_id,
        order_id=order_id,
        title="VIN.AI · Напоминание об оплате %s" % order_id,
        body=recovery_msg,
    )
    return {
        "ok": True,
        "payment_id": payment_id,
        "order_id": order_id,
        "amount_rub": amount_rub,
        "confirmation_url": conf_url,
        "channel": channel,
        "message": recovery_msg,
        "pushes": pushes,
    }


@router.post("/refund", summary="Оформить полный или частичный (поштучный) возврат средств через ЮKassa MCP")
async def create_payment_refund(
    req: RefundRequest,
    _: None = Depends(require_operator_in_production),
) -> Dict[str, Any]:
    order_row = await db.fetch_one("SELECT * FROM orders WHERE payment_id = ? LIMIT 1", (req.payment_id,))
    refund_amount = float(req.amount_rub or 0)
    if refund_amount <= 0 and req.refund_items:
        refund_amount = sum(
            max(1, int(it.get("qty") or 1)) * float(it.get("unit_price_rub") or 0)
            for it in req.refund_items
        )
    order_total = float((order_row or {}).get("total_rub") or 0)
    is_partial = bool(order_total > 0 and 0 < refund_amount < order_total)

    reason = req.reason
    if req.refund_items:
        tags = ", ".join(str(i.get("article") or i.get("name") or "") for i in req.refund_items[:5])
        if tags:
            reason = "%s [%s]" % (req.reason, tags)

    res, call_rec = await orchestrator.yookassa_bridge.call_tool(
        "create_refund",
        {
            "payment_id": req.payment_id,
            "amount_rub": refund_amount,
            "idempotence_key": "rfnd-%s-%s" % (req.payment_id, uuid.uuid4().hex[:8]),
            "reason": reason[:255],
        },
    )
    new_status = "partially_refunded" if is_partial else "refunded"
    order = await db.update_payment_and_order_status(req.payment_id, new_status)
    return {
        "refund": res,
        "order": order,
        "is_partial": is_partial,
        "refunded_amount_rub": refund_amount or order_total,
        "transport": call_rec.transport,
    }


async def _apply_webhook_event(event_payload: Dict[str, Any]) -> Dict[str, Any]:
    event_type = event_payload.get("event", "")
    obj = event_payload.get("object") or {}
    payment_id = str(obj.get("id") or event_payload.get("payment_id") or "")
    if not payment_id:
        raise HTTPException(status_code=400, detail="Missing object.id in YooKassa webhook")

    status_map = {
        "payment.waiting_for_capture": "waiting_for_capture",
        "payment.succeeded": "succeeded",
        "payment.canceled": "canceled",
        "refund.succeeded": "refunded",
    }
    new_status = status_map.get(event_type, obj.get("status") or "succeeded")
    update_sandbox_payment_status(payment_id, new_status)
    order = await db.update_payment_and_order_status(payment_id, new_status)

    pushes = []
    if order:
        pushes = await PushNotificationService.notify_order_status(
            unified_user_id=order["unified_user_id"],
            order_id=order["id"],
            title="VIN.AI · Статус заказа %s" % order["id"],
            body="Оплата %s (%s ₽). Доставка: %s" % (new_status, order["total_rub"], order["delivery_method"]),
        )
    return {"ok": True, "event": event_type, "payment_id": payment_id, "new_status": new_status, "order": order, "pushes": pushes}


@router.post("/yookassa/webhook", summary="Официальный Webhook-обработчик событий ЮKassa")
async def yookassa_webhook(
    request: Request,
    x_yookassa_signature: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    raw_body = await request.body()
    payload = verify_yookassa_webhook(raw_body, request, x_yookassa_signature)
    return await _apply_webhook_event(payload)


@router.post("/{payment_id}/simulate-webhook", summary="Симулировать подтверждение вебхука ЮKassa (для демо хакатона)")
async def simulate_yookassa_webhook(
    payment_id: str,
    event: str = "payment.succeeded",
) -> Dict[str, Any]:
    require_non_production("simulate-webhook")
    return await _apply_webhook_event(
        {
            "type": "notification",
            "event": event,
            "object": {"id": payment_id, "status": "succeeded" if event == "payment.succeeded" else "canceled"},
        }
    )
