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
