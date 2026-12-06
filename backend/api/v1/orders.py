"""Orders & 1-Click Reorder API v1."""

from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Response

from backend.agent_orchestrator import orchestrator
from backend.database import db
from backend.pdf_invoice import generate_b2b_invoice_pdf
from backend.schemas import OrderCsiRequest
from backend.security import get_optional_user_id

router = APIRouter(prefix="/orders", tags=["Orders & Delivery"])


@router.get("", summary="Список активных и прошлых заказов (синхронизировано по unified_user_id)")
async def get_orders(unified_user_id: str = Depends(get_optional_user_id)) -> List[Dict[str, Any]]:
    return await db.list_orders(unified_user_id=unified_user_id)


@router.get("/{order_id}", summary="Детали заказа и статус доставки/оплаты")
async def get_order_detail(order_id: str) -> Dict[str, Any]:
    order = await db.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.get("/{order_id}/invoice-pdf", summary="Скачать B2B-счёт в PDF с выделенным НДС 5%")
async def download_order_invoice_pdf(order_id: str) -> Response:
    order = await db.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    tenant = await db.get_tenant_settings()
    enriched_order = dict(order)
    if tenant:
        enriched_order["seller_legal_name"] = tenant.get("company_name")
        enriched_order["seller_inn"] = tenant.get("inn")
        enriched_order["seller_ogrnip"] = tenant.get("ogrnip")
    pdf_bytes = generate_b2b_invoice_pdf(enriched_order)
    safe_order_id = re.sub(r"[^A-Za-z0-9_-]", "", order_id) or "order"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="VINAI-Invoice-%s.pdf"' % safe_order_id},
    )


@router.post("/{order_id}/reorder", summary="Повтор заказа в 1 клик через ЮKassa MCP")
async def reorder_in_one_click(
    order_id: str,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    orig = await db.get_order(order_id)
    if not orig:
        raise HTTPException(status_code=404, detail="Original order not found")

    new_order_id = "ORD-2026-%s" % uuid.uuid4().hex[:4].upper()
    idem_key = "reorder-%s-%s" % (order_id, uuid.uuid4().hex[:8])
    pay_res, _ = await orchestrator.yookassa_bridge.call_tool(
        "create_yookassa_payment",
        {
            "order_id": new_order_id,
            "amount_rub": orig["total_rub"],
            "payment_method": orig["payment_method"],
            "idempotence_key": idem_key,
            "items": orig["items"],
            "description": "Повтор заказа %s (%s)" % (order_id, orig["vehicle_label"]),
        },
    )
    created = await db.create_order_with_payment(
        order_id=new_order_id,
        unified_user_id=unified_user_id,
        payload={
            "channel": orig["channel"],
            "profile_type": orig["profile_type"],
            "vehicle_type": orig["vehicle_type"],
            "vehicle_label": orig["vehicle_label"],
            "city": orig["city"],
            "tier": orig["cart_tier"],
            "items": orig["items"],
            "amount_rub": orig["total_rub"],
            "delivery_method": orig["delivery_method"],
            "delivery_eta": orig["delivery_eta"],
            "payment_method": orig["payment_method"],
        },
        payment_result=pay_res,
    )
    return {"order": created, "payment": pay_res}


@router.post("/{order_id}/csi", summary="Оставить оценку заказа (CSI 1–5★) + служба заботы при проблеме")
async def submit_order_csi(
    order_id: str,
    req: OrderCsiRequest,
    unified_user_id: str = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    res = await db.submit_order_csi_review(
        order_id=order_id,
        unified_user_id=unified_user_id,
        rating=req.rating,
        comment=req.comment,
        issue_type=req.issue_type,
    )
    if not res:
        raise HTTPException(status_code=404, detail="Order not found")
    return res


@router.get("/{order_id}/tracking", summary="Публичная страница живого трекинга доставки, ПИН-кода приёмки и проверки")
async def get_order_tracking(order_id: str) -> Dict[str, Any]:
    order = await db.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    pickup_pin = "%04d" % ((sum(ord(c) for c in order_id) * 73) % 9000 + 1000)
    p_status = str(order.get("payment_status") or "pending")
    d_status = str(order.get("delivery_status") or "awaiting_payment")
    paid_ok = p_status in ("succeeded", "partially_refunded", "waiting_for_capture")
    assembling_ok = d_status in ("assembling", "in_transit", "tk_shipping", "ready_for_pickup", "delivered")
    dispatched_ok = d_status in ("in_transit", "tk_shipping", "ready_for_pickup", "delivered")
    delivered_ok = d_status in ("ready_for_pickup", "delivered")
    timeline = [
        {"step": "Заказ оформлен и зарезервирован", "detail": "VIN-гарантия совместимости активирована", "done": True},
        {
            "step": "Оплата и чек 54-ФЗ ЮKassa",
            "detail": "Статус платежа: %s" % p_status,
            "done": paid_ok,
        },
        {
            "step": "Проверка Честный ЗНАК и сборка на складе",
            "detail": "Маркировка DataMatrix сверена перед отгрузкой",
            "done": assembling_ok,
        },
        {
            "step": "Доставка / Выдача по ПИН-коду",
            "detail": "%s (%s)" % (order["delivery_method"], order["delivery_eta"]),
            "done": dispatched_ok or delivered_ok,
        },
    ]
    return {
        "order_id": order["id"],
        "vehicle_label": order["vehicle_label"],
        "city": order["city"],
        "delivery_method": order["delivery_method"],
        "delivery_eta": order["delivery_eta"],
        "delivery_status": d_status,
        "payment_status": p_status,
        "tracking_code": order.get("tracking_code") or ("TRK-%s" % order["id"][-4:]),
        "pickup_pin": pickup_pin,
        "courier_hub_phone": "+7 (495) 800-55-35",
        "total_rub": order["total_rub"],
        "items": order["items"],
        "route_map": {
            "hub_name": "Кросс-док хаб VIN.AI (%s)" % order["city"],
            "sorting_node": "Сортировочный терминал Экспресс-СДЭК",
            "destination_label": "%s · %s" % (order["city"], order["delivery_method"]),
            "progress_pct": 100 if delivered_ok else (78 if dispatched_ok else (52 if assembling_ok else 25)),
            "courier_name": "Алексей В. · Экспресс-борт #408",
            "eta_minutes": 0 if delivered_ok else (28 if dispatched_ok else 55),
        },
        "packing_proof": {
            "box_seal_code": "SEAL-%s" % order["id"][-4:].upper(),
            "inspector_label": "ОТК Склада #12 · Видеофиксация сборки",
            "datamatrix_verified": True,
            "items_checked_count": len(order["items"]),
            "package_weight_kg": round(
                max(0.8, sum(int(i.get("qty") or 1) * 1.2 for i in order["items"])),
                1,
            ),
            "packed_at": str(order.get("updated_at") or order.get("created_at") or "")[:16].replace("T", " "),
        },
        "timeline": timeline,
        "checklist": [
            "Сверьте код маркировки «Честный ЗНАК» и заводскую пломбу на упаковке.",
            "Назовите курьеру или на пункте выдачи ПИН-код приёмки %s." % pickup_pin,
            "Если деталь не подойдёт на подъёмнике — возврат через ЮKassa MCP в 1 клик.",
        ],
    }
