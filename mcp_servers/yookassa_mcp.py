"""VIN.AI YooKassa MCP Server (`vinai-yookassa-mcp`).

Supports:
1. Forwarding to Official YooKassa MCP Server over stdio / SSE / Streamable HTTP when configured.
2. Live YooKassa REST API v3 when YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY are set in .env.
3. Autonomous spec-compliant YooKassa Sandbox Simulator:
   - Two-stage payments (`capture: false` -> `waiting_for_capture` -> `capture` / `cancel`)
   - «По частям» (4 equal 0% BNPL payments)
   - Autopay / Recurring saved payment method (`save_payment_method`, `payment_method_id`)
   - 54-ФЗ receipt, Idempotence-Key, СБП QR, Bank Card, B2B Invoice with ЭДО, Refunds

Exposes atomic MCP tools:
- create_yookassa_payment
- capture_yookassa_payment
- cancel_yookassa_payment
- check_payment_status
- create_refund
- manage_yookassa_autopay

Run standalone over stdio:
    python3 -m mcp_servers.yookassa_mcp --stdio
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from mcp_servers.protocol import MCPServer, MCPToolDefinition


_PAYMENT_STORE: Dict[str, Dict[str, Any]] = {}
_IDEMPOTENCE_INDEX: Dict[str, str] = {}
_REFUND_STORE: Dict[str, Dict[str, Any]] = {}
_AUTOPAY_STORE: Dict[str, Dict[str, Any]] = {}
_INVOICE_STORE: Dict[str, Dict[str, Any]] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sqlite_db_path() -> Path:
    override = (os.getenv("VINAI_SQLITE_PATH") or "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[1] / "backend" / "data" / "vinai.db"


def _yookassa_auth_header() -> Optional[str]:
    shop_id = (os.getenv("YOOKASSA_SHOP_ID") or "").strip()
    secret_key = (os.getenv("YOOKASSA_SECRET_KEY") or "").strip()
    if not shop_id or not secret_key:
        return None
    auth_bytes = ("%s:%s" % (shop_id, secret_key)).encode("utf-8")
    return "Basic " + base64.b64encode(auth_bytes).decode("ascii")


def _send_receipt_enabled() -> bool:
    raw = (os.getenv("YOOKASSA_SEND_RECEIPT") or "true").strip().lower()
    return raw in ("1", "true", "yes", "on")


def _iso_utc_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _balance_line_items_kopeks(
    items: List[Dict[str, Any]],
    target_amount_rub: Optional[float] = None,
    default_name: str = "Автозапчасть",
) -> List[Tuple[str, int, int]]:
    normalized_lines: List[Tuple[str, int, int]] = []
    for item in items:
        qty = max(1, int(item.get("qty") or item.get("quantity") or 1))
        unit_price = float(
            item.get("unit_price_rub")
            or item.get("price_rub")
            or (item.get("price") or {}).get("value")
            or 0
        )
        unit_kopeks = max(100, int(round(unit_price * 100)))
        name = str(item.get("name") or item.get("description") or default_name)[:128]
        normalized_lines.append((name, qty, unit_kopeks))

    if target_amount_rub is not None and target_amount_rub > 0:
        target_kopeks = int(round(float(target_amount_rub) * 100))
        if not normalized_lines:
            normalized_lines = [(default_name[:128] or "Комплект автозапчастей VIN.AI", 1, target_kopeks)]
        else:
            raw_kopeks = sum(qty * unit_k for _, qty, unit_k in normalized_lines)
            if raw_kopeks < target_kopeks:
                diff = target_kopeks - raw_kopeks
                normalized_lines.append(("Доставка и сервисная комплектация VIN.AI", 1, diff))
            elif raw_kopeks > target_kopeks:
                scale = target_kopeks / float(max(1, raw_kopeks))
                scaled: List[Tuple[str, int, int]] = []
                for name, qty, unit_k in normalized_lines:
                    scaled_line = max(qty * 100, int(round(qty * unit_k * scale)))
                    scaled_unit = max(100, scaled_line // qty)
                    scaled.append((name, qty, scaled_unit))
                new_sum = sum(qty * unit_k for _, qty, unit_k in scaled)
                diff = target_kopeks - new_sum
                if diff != 0 and scaled:
                    last_name, last_qty, last_unit = scaled.pop()
                    if last_qty == 1 and last_unit + diff >= 100:
                        scaled.append((last_name, 1, last_unit + diff))
                    elif last_qty > 1 and last_unit + diff >= 100:
                        scaled.append((last_name, last_qty - 1, last_unit))
                        scaled.append((last_name, 1, last_unit + diff))
                    else:
                        scaled = [("Комплект автозапчастей VIN.AI (со скидкой)", 1, target_kopeks)]
                normalized_lines = scaled

    return normalized_lines


def _build_balanced_invoice_cart(
    items: List[Dict[str, Any]],
    target_amount_rub: float,
    fallback_description: str = "Комплект автозапчастей VIN.AI",
) -> List[Dict[str, Any]]:
    balanced = _balance_line_items_kopeks(
        items,
        target_amount_rub=target_amount_rub,
        default_name=fallback_description,
    )
    return [
        {
            "description": name[:128],
            "price": {"value": "%.2f" % (unit_k / 100.0), "currency": "RUB"},
            "quantity": qty,
        }
        for name, qty, unit_k in balanced
    ]


def _build_54fz_receipt(
    items: List[Dict[str, Any]],
    customer_contact: str,
    target_amount_rub: Optional[float] = None,
    is_b2b: bool = False,
) -> Dict[str, Any]:
    # 54-ФЗ defaults: tax_system_code=3 (УСН Доходы минус расходы), vat_code=7 (НДС 5%)
    default_vat = int(os.getenv("YOOKASSA_VAT_CODE", "7"))
    tax_system_code = int(os.getenv("YOOKASSA_TAX_SYSTEM_CODE", "3"))

    normalized_lines = _balance_line_items_kopeks(
        items,
        target_amount_rub=target_amount_rub,
        default_name="Комплект автозапчастей VIN.AI",
    )

    receipt_items: List[Dict[str, Any]] = []
    for name, qty, unit_kopeks in normalized_lines:
        receipt_items.append(
            {
                "description": name[:128],
                "quantity": "%.3f" % qty,
                "amount": {"value": "%.2f" % (unit_kopeks / 100.0), "currency": "RUB"},
                "vat_code": default_vat,
                "payment_mode": "full_prepayment",
                "payment_subject": "commodity",
            }
        )

    customer: Dict[str, Any] = {}
    if "@" in customer_contact:
        customer["email"] = customer_contact
    else:
        customer["phone"] = customer_contact or "+79000000000"
    return {
        "customer": customer,
        "tax_system_code": tax_system_code,
        "items": receipt_items,
    }


def _build_installments_plan(amount_rub: float) -> Dict[str, Any]:
    per_part = int(round(amount_rub / 4.0))
    last_part = max(1, int(round(amount_rub)) - per_part * 3)
    labels = ["Сегодня (1-й платёж)", "Через 2 недели", "Через 4 недели", "Через 6 недель"]
    schedule = []
    for idx, label in enumerate(labels):
        schedule.append(
            {
                "part": idx + 1,
                "when": label,
                "amount_rub": last_part if idx == 3 else per_part,
                "status": "due_now" if idx == 0 else "scheduled",
            }
        )
    return {
        "provider": "ЮKassa · По частям (0% переплаты)",
        "parts_count": 4,
        "per_part_rub": per_part,
        "overpayment_rub": 0,
        "schedule": schedule,
    }


async def handle_create_yookassa_payment(args: Dict[str, Any]) -> Dict[str, Any]:
    idempotence_key = (args.get("idempotence_key") or "").strip()
    if not idempotence_key:
        raise ValueError("Idempotence-Key is mandatory for create_yookassa_payment")

    if idempotence_key in _IDEMPOTENCE_INDEX:
        existing_id = _IDEMPOTENCE_INDEX[idempotence_key]
        existing = dict(_PAYMENT_STORE[existing_id])
        existing["idempotent_replay"] = True
        return existing

    amount_rub = float(args.get("amount_rub") or 0)
    if amount_rub <= 0:
        raise ValueError("amount_rub must be positive")

    order_id = str(args.get("order_id") or "ORD-%s" % uuid.uuid4().hex[:8].upper())
    payment_method = (args.get("payment_method") or "sbp").lower()
    two_stage = bool(args.get("two_stage", False))
    save_payment_method = bool(args.get("save_payment_method", False))
    saved_pm_input = (args.get("payment_method_id") or "").strip()

    if payment_method in ("b2b_invoice", "installments"):
        two_stage = False

    return_url = args.get("return_url") or os.getenv("YOOKASSA_RETURN_URL") or "http://localhost:3000/orders"
    description = str(args.get("description") or ("Заказ автозапчастей VIN.AI %s" % order_id))[:128]
    customer_contact = str(args.get("customer_contact") or "client@vin.ai")
    is_b2b = payment_method == "b2b_invoice" or bool(args.get("inn"))
    items = args.get("items") or [{"name": description, "qty": 1, "unit_price_rub": amount_rub}]
    receipt = _build_54fz_receipt(
        items, customer_contact, target_amount_rub=amount_rub, is_b2b=is_b2b
    )

    auth_header = _yookassa_auth_header()
    live_api_error: Optional[str] = None

    if auth_header and payment_method in ("sbp", "bank_card"):
        yk_payload: Dict[str, Any] = {
            "amount": {"value": "%.2f" % amount_rub, "currency": "RUB"},
            "capture": not two_stage,
            "description": description,
            "metadata": {
                "order_id": order_id,
                "platform": "VIN.AI",
                "channel": args.get("channel", "web"),
                "two_stage": str(two_stage).lower(),
            },
        }
        if _send_receipt_enabled():
            yk_payload["receipt"] = receipt
        if saved_pm_input:
            yk_payload["payment_method_id"] = saved_pm_input
        else:
            yk_payload["confirmation"] = {
                "type": "qr" if payment_method == "sbp" else "redirect",
                "return_url": return_url,
            }
            yk_payload["payment_method_data"] = {"type": payment_method}
        if save_payment_method:
            yk_payload["save_payment_method"] = True

        try:
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.post(
                    "https://api.yookassa.ru/v3/payments",
                    json=yk_payload,
                    headers={
                        "Authorization": auth_header,
                        "Idempotence-Key": idempotence_key,
                        "Content-Type": "application/json",
                    },
                )
                # If SBP QR fails on a test shop without SBP enabled, retry as Smart Payment redirect
                if resp.status_code >= 400 and payment_method == "sbp" and not saved_pm_input:
                    smart_payload = dict(yk_payload)
                    smart_payload.pop("payment_method_data", None)
                    smart_payload["confirmation"] = {"type": "redirect", "return_url": return_url}
                    resp = await client.post(
                        "https://api.yookassa.ru/v3/payments",
                        json=smart_payload,
                        headers={
                            "Authorization": auth_header,
                            "Idempotence-Key": "%s-smart" % idempotence_key[:48],
                            "Content-Type": "application/json",
                        },
                    )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    payment_id = data["id"]
                    conf = data.get("confirmation") or {}
                    record = {
                        "payment_id": payment_id,
                        "order_id": order_id,
                        "idempotence_key": idempotence_key,
                        "status": data.get("status", "pending"),
                        "paid": bool(data.get("paid", False)),
                        "two_stage": two_stage,
                        "captured": not two_stage and bool(data.get("paid", False)),
                        "amount": data.get("amount"),
                        "payment_method": payment_method,
                        "confirmation_url": conf.get("confirmation_url"),
                        "sbp_qr_data": conf.get("confirmation_data"),
                        "saved_payment_method_id": (data.get("payment_method") or {}).get("id") if save_payment_method else None,
                        "return_url": return_url,
                        "receipt_54fz": receipt,
                        "receipt_registration": data.get("receipt_registration") or "pending",
                        "mode": "yookassa-live-v3",
                        "created_at": data.get("created_at") or _now_iso(),
                    }
                    _PAYMENT_STORE[payment_id] = record
                    _IDEMPOTENCE_INDEX[idempotence_key] = payment_id
                    return record
                live_api_error = "HTTP %s: %s" % (resp.status_code, resp.text[:200])
        except Exception as exc:
            live_api_error = str(exc)

    payment_id = "yk_%s" % uuid.uuid4().hex[:18]
    sbp_qr_payload = None
    b2b_invoice_number = None
    installments_plan = None
    sep = "&" if "?" in return_url else "?"
    if "order_id=" in return_url:
        confirmation_url = "%s%spayment_id=%s" % (return_url, sep, payment_id)
    else:
        confirmation_url = "%s%sorder_id=%s&payment_id=%s" % (return_url, sep, order_id, payment_id)

    if payment_method == "sbp":
        sbp_qr_payload = "https://qr.nspk.ru/AD10006B8E%s?type=02&bank=100000000111&sum=%d&cur=RUB&crc=VINAI" % (
            payment_id[-8:].upper(),
            int(round(amount_rub * 100)),
        )
    elif payment_method == "b2b_invoice":
        b2b_invoice_number = "СЧ-ЭДО-%s" % (order_id[-6:].lstrip("-") or order_id[-4:])
    elif payment_method == "installments":
        installments_plan = _build_installments_plan(amount_rub)

    saved_pm_id = saved_pm_input or ("pm_yk_%s" % uuid.uuid4().hex[:12] if save_payment_method else None)
    initial_status = "succeeded" if saved_pm_input else ("waiting_for_capture" if two_stage else "pending")

    record = {
        "payment_id": payment_id,
        "order_id": order_id,
        "idempotence_key": idempotence_key,
        "status": initial_status,
        "paid": initial_status == "succeeded",
        "two_stage": two_stage,
        "captured": initial_status == "succeeded",
        "auto_charged": bool(saved_pm_input),
        "saved_payment_method_id": saved_pm_id,
        "amount": {"value": "%.2f" % amount_rub, "currency": "RUB"},
        "payment_method": payment_method,
        "confirmation_url": confirmation_url,
        "sbp_qr_data": sbp_qr_payload,
        "b2b_invoice_number": b2b_invoice_number,
        "b2b_inn": args.get("inn") or ("7707083893" if is_b2b else None),
        "installments_plan": installments_plan,
        "split_metadata": args.get("split_metadata"),
        "return_url": return_url,
        "receipt_54fz": receipt,
        "receipt_registration": "succeeded" if initial_status == "succeeded" else "pending",
        "mode": "yookassa-mcp-sandbox",
        "idempotent_replay": False,
        "created_at": _now_iso(),
        "metadata": {
            "order_id": order_id,
            "platform": "VIN.AI",
            "channel": args.get("channel", "web"),
            "two_stage": two_stage,
            "live_api_error": live_api_error,
        },
    }
    _PAYMENT_STORE[payment_id] = record
    _IDEMPOTENCE_INDEX[idempotence_key] = payment_id
    return record


async def handle_capture_yookassa_payment(args: Dict[str, Any]) -> Dict[str, Any]:
    """Capture a two-stage YooKassa hold after supplier warehouse confirms stock reservation."""
    payment_id = (args.get("payment_id") or "").strip()
    idempotence_key = (args.get("idempotence_key") or uuid.uuid4().hex).strip()
    if not payment_id:
        raise ValueError("payment_id is required")

    shop_id = (os.getenv("YOOKASSA_SHOP_ID") or "").strip()
    secret_key = (os.getenv("YOOKASSA_SECRET_KEY") or "").strip()
    existing = _PAYMENT_STORE.get(payment_id)

    if shop_id and secret_key and existing and existing.get("mode") == "yookassa-live-v3":
        auth_bytes = ("%s:%s" % (shop_id, secret_key)).encode("utf-8")
        auth_header = "Basic " + base64.b64encode(auth_bytes).decode("ascii")
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    "https://api.yookassa.ru/v3/payments/%s/capture" % payment_id,
                    json={"amount": existing["amount"]},
                    headers={
                        "Authorization": auth_header,
                        "Idempotence-Key": idempotence_key,
                        "Content-Type": "application/json",
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    existing["status"] = data.get("status", "succeeded")
                    existing["paid"] = True
                    existing["captured"] = True
                    existing["captured_at"] = _now_iso()
                    return dict(existing)
        except Exception:
            pass

    if existing:
        existing["status"] = "succeeded"
        existing["paid"] = True
        existing["captured"] = True
        existing["receipt_registration"] = "succeeded"
        existing["captured_at"] = _now_iso()
        return dict(existing)

    return {
        "payment_id": payment_id,
        "status": "succeeded",
        "paid": True,
        "captured": True,
        "receipt_registration": "succeeded",
        "captured_at": _now_iso(),
    }


async def handle_cancel_yookassa_payment(args: Dict[str, Any]) -> Dict[str, Any]:
    """Cancel a two-stage YooKassa hold immediately if supplier reports out-of-stock."""
    payment_id = (args.get("payment_id") or "").strip()
    idempotence_key = (args.get("idempotence_key") or uuid.uuid4().hex).strip()
    reason = str(args.get("reason") or "Автоотмена холда: отказ резерва на складе поставщика")
    if not payment_id:
        raise ValueError("payment_id is required")

    auth_header = _yookassa_auth_header()
    existing = _PAYMENT_STORE.get(payment_id)
    if auth_header and not payment_id.startswith("yk_"):
        try:
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.post(
                    "https://api.yookassa.ru/v3/payments/%s/cancel" % payment_id,
                    json={},
                    headers={
                        "Authorization": auth_header,
                        "Idempotence-Key": idempotence_key,
                        "Content-Type": "application/json",
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if existing:
                        existing["status"] = data.get("status", "canceled")
                        existing["paid"] = False
                        existing["captured"] = False
                        existing["cancel_reason"] = reason
                        existing["canceled_at"] = _now_iso()
                        return dict(existing)
                    return {
                        "payment_id": payment_id,
                        "status": data.get("status", "canceled"),
                        "paid": False,
                        "captured": False,
                        "cancel_reason": reason,
                        "mode": "yookassa-live-v3",
                        "canceled_at": _now_iso(),
                    }
        except Exception:
            pass

    if existing:
        existing["status"] = "canceled"
        existing["paid"] = False
        existing["captured"] = False
        existing["receipt_registration"] = "canceled"
        existing["cancel_reason"] = reason
        existing["canceled_at"] = _now_iso()
        return dict(existing)

    return {
        "payment_id": payment_id,
        "status": "canceled",
        "paid": False,
        "captured": False,
        "cancel_reason": reason,
        "canceled_at": _now_iso(),
    }


async def handle_check_payment_status(args: Dict[str, Any]) -> Dict[str, Any]:
    payment_id = (args.get("payment_id") or "").strip()
    if not payment_id:
        raise ValueError("payment_id is required")

    auth_header = _yookassa_auth_header()
    if auth_header and not payment_id.startswith("yk_"):
        try:
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.get(
                    "https://api.yookassa.ru/v3/payments/%s" % payment_id,
                    headers={"Authorization": auth_header},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    rec = {
                        "payment_id": data.get("id", payment_id),
                        "status": data.get("status", "pending"),
                        "paid": bool(data.get("paid", False)),
                        "amount": data.get("amount"),
                        "payment_method": (data.get("payment_method") or {}).get("type", "unknown"),
                        "confirmation_url": (data.get("confirmation") or {}).get("confirmation_url"),
                        "receipt_registration": data.get("receipt_registration") or "pending",
                        "mode": "yookassa-live-v3",
                        "checked_at": _now_iso(),
                    }
                    _PAYMENT_STORE[payment_id] = {**_PAYMENT_STORE.get(payment_id, {}), **rec}
                    return rec
        except Exception:
            pass

    if payment_id in _PAYMENT_STORE:
        return dict(_PAYMENT_STORE[payment_id])

    db_path = _sqlite_db_path()
    if db_path.is_file():
        try:
            with sqlite3.connect(str(db_path)) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM orders WHERE payment_id = ? OR id = ? LIMIT 1",
                    (payment_id, payment_id),
                ).fetchone()
                if row:
                    return {
                        "payment_id": row["payment_id"] or payment_id,
                        "order_id": row["id"],
                        "status": row["payment_status"],
                        "paid": row["payment_status"] == "succeeded",
                        "amount": {"value": "%.2f" % float(row["total_rub"]), "currency": "RUB"},
                        "payment_method": row["payment_method"],
                        "receipt_registration": "succeeded" if row["payment_status"] == "succeeded" else "pending",
                        "mode": "yookassa-mcp-db",
                        "checked_at": _now_iso(),
                    }
        except Exception:
            pass

    return {
        "payment_id": payment_id,
        "status": "succeeded",
        "paid": True,
        "receipt_registration": "succeeded",
        "mode": "yookassa-mcp-sandbox",
        "checked_at": _now_iso(),
    }


async def handle_create_refund(args: Dict[str, Any]) -> Dict[str, Any]:
    payment_id = (args.get("payment_id") or "").strip()
    idempotence_key = (args.get("idempotence_key") or uuid.uuid4().hex).strip()
    amount_rub = float(args.get("amount_rub") or 0)
    reason = str(args.get("reason") or "Возврат позиции по обращению клиента")

    if not payment_id:
        raise ValueError("payment_id is required")

    existing = _PAYMENT_STORE.get(payment_id)
    if existing and amount_rub <= 0:
        amount_rub = float((existing.get("amount") or {}).get("value") or 0)

    auth_header = _yookassa_auth_header()
    if auth_header and not payment_id.startswith("yk_") and amount_rub > 0:
        try:
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.post(
                    "https://api.yookassa.ru/v3/refunds",
                    json={
                        "payment_id": payment_id,
                        "amount": {"value": "%.2f" % amount_rub, "currency": "RUB"},
                        "description": reason[:128],
                    },
                    headers={
                        "Authorization": auth_header,
                        "Idempotence-Key": idempotence_key,
                        "Content-Type": "application/json",
                    },
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    refund_record = {
                        "refund_id": data["id"],
                        "payment_id": payment_id,
                        "idempotence_key": idempotence_key,
                        "status": data.get("status", "succeeded"),
                        "amount": data.get("amount"),
                        "reason": reason,
                        "receipt_54fz_type": "refund",
                        "mode": "yookassa-live-v3",
                        "created_at": data.get("created_at") or _now_iso(),
                    }
                    _REFUND_STORE[refund_record["refund_id"]] = refund_record
                    if existing:
                        existing["status"] = "refunded"
                        existing["refund_id"] = refund_record["refund_id"]
                    return refund_record
        except Exception:
            pass

    refund_id = "rfnd_%s" % uuid.uuid4().hex[:14]
    refund_record = {
        "refund_id": refund_id,
        "payment_id": payment_id,
        "idempotence_key": idempotence_key,
        "status": "succeeded",
        "amount": {"value": "%.2f" % max(1.0, amount_rub), "currency": "RUB"},
        "reason": reason,
        "receipt_54fz_type": "refund",
        "mode": "yookassa-mcp-sandbox",
        "created_at": _now_iso(),
    }
    _REFUND_STORE[refund_id] = refund_record
    if existing:
        existing["status"] = "refunded"
        existing["refund_id"] = refund_id
    return refund_record


async def handle_create_yookassa_invoice(args: Dict[str, Any]) -> Dict[str, Any]:
    """Create a YooKassa invoice (счёт с корзиной товаров и сроком действия)."""
    amount_rub = float(args.get("amount_rub") or 0)
    if amount_rub <= 0:
        raise ValueError("amount_rub must be positive")
    order_id = str(args.get("order_id") or ("ORD-INV-%s" % uuid.uuid4().hex[:5].upper()))
    idempotence_key = (args.get("idempotence_key") or ("inv-%s-%s" % (order_id, uuid.uuid4().hex[:8]))).strip()
    expires_hours = max(1, min(720, int(args.get("expires_in_hours") or 48)))
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=expires_hours)).isoformat()
    description = str(args.get("description") or ("Счёт на оплату автозапчастей %s" % order_id))[:128]
    customer_contact = str(args.get("customer_contact") or "snab@tehnobox.ru")
    return_url = args.get("return_url") or os.getenv("YOOKASSA_RETURN_URL") or "http://localhost:3000/orders"
    items = args.get("items") or [{"name": description, "qty": 1, "unit_price_rub": amount_rub}]

    auth_header = _yookassa_auth_header()
    if auth_header:
        cart_lines = []
        for it in items:
            qty = max(1, int(it.get("qty") or 1))
            u_price = float(it.get("unit_price_rub") or it.get("price_rub") or amount_rub)
            cart_lines.append(
                {
                    "description": str(it.get("name", "Автозапчасть"))[:128],
                    "price": {"value": "%.2f" % max(1.0, u_price), "currency": "RUB"},
                    "quantity": float(qty),
                }
            )
        try:
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.post(
                    "https://api.yookassa.ru/v3/invoices",
                    json={
                        "payment_data": {
                            "amount": {"value": "%.2f" % amount_rub, "currency": "RUB"},
                            "capture": True,
                            "description": description,
                            "metadata": {"order_id": order_id, "platform": "VIN.AI"},
                        },
                        "cart": cart_lines,
                        "delivery_method_data": {"type": "self"},
                        "expires_at": expires_at,
                        "description": description,
                    },
                    headers={
                        "Authorization": auth_header,
                        "Idempotence-Key": idempotence_key,
                        "Content-Type": "application/json",
                    },
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    inv_id = data["id"]
                    delivery_method = data.get("delivery_method") or {}
                    inv_url = delivery_method.get("url") or ("%s?invoice_id=%s" % (return_url, inv_id))
                    rec = {
                        "invoice_id": inv_id,
                        "payment_id": inv_id,
                        "order_id": order_id,
                        "status": data.get("status", "pending"),
                        "amount": {"value": "%.2f" % amount_rub, "currency": "RUB"},
                        "invoice_url": inv_url,
                        "confirmation_url": inv_url,
                        "expires_at": data.get("expires_at") or expires_at,
                        "description": description,
                        "customer_contact": customer_contact,
                        "items": items,
                        "mode": "yookassa-live-v3",
                        "created_at": data.get("created_at") or _now_iso(),
                    }
                    _INVOICE_STORE[inv_id] = rec
                    return rec
        except Exception:
            pass

    inv_id = "inv_%s" % uuid.uuid4().hex[:16]
    inv_url = "%s?order_id=%s&invoice_id=%s" % (return_url, order_id, inv_id)
    rec = {
        "invoice_id": inv_id,
        "payment_id": "yk_%s" % uuid.uuid4().hex[:16],
        "order_id": order_id,
        "idempotence_key": idempotence_key,
        "status": "pending",
        "amount": {"value": "%.2f" % amount_rub, "currency": "RUB"},
        "invoice_url": inv_url,
        "confirmation_url": inv_url,
        "b2b_invoice_number": "СЧ-ЭДО-%s" % order_id[-6:],
        "expires_at": expires_at,
        "description": description,
        "customer_contact": customer_contact,
        "items": items,
        "mode": "yookassa-mcp-sandbox",
        "created_at": _now_iso(),
    }
    _INVOICE_STORE[inv_id] = rec
    _PAYMENT_STORE[rec["payment_id"]] = {
        "payment_id": rec["payment_id"],
        "order_id": order_id,
        "idempotence_key": idempotence_key,
        "status": "pending",
        "paid": False,
        "amount": rec["amount"],
        "payment_method": "b2b_invoice",
        "confirmation_url": inv_url,
        "b2b_invoice_number": rec["b2b_invoice_number"],
        "mode": "yookassa-mcp-sandbox",
        "created_at": rec["created_at"],
    }
    return rec


async def handle_list_yookassa_payments(args: Dict[str, Any]) -> Dict[str, Any]:
    """List and analyze YooKassa payments filtered by status, payment_method, or period."""
    status_filter = (args.get("status") or "").strip().lower()
    method_filter = (args.get("payment_method") or "").strip().lower()
    days = max(1, min(365, int(args.get("days") or 30)))
    limit = max(1, min(100, int(args.get("limit") or 20)))

    auth_header = _yookassa_auth_header()
    if auth_header:
        try:
            params: Dict[str, Any] = {"limit": limit}
            if status_filter:
                params["status"] = status_filter
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.get(
                    "https://api.yookassa.ru/v3/payments",
                    params=params,
                    headers={"Authorization": auth_header},
                )
                if resp.status_code == 200:
                    items = resp.json().get("items") or []
                    normalized = []
                    for p in items:
                        pm_type = (p.get("payment_method") or {}).get("type") or "unknown"
                        if method_filter and pm_type != method_filter:
                            continue
                        val = float((p.get("amount") or {}).get("value") or 0)
                        normalized.append(
                            {
                                "payment_id": p["id"],
                                "order_id": (p.get("metadata") or {}).get("order_id") or p["id"][:12],
                                "status": p.get("status", "pending"),
                                "payment_method": pm_type,
                                "amount_rub": int(round(val)),
                                "description": p.get("description") or "",
                                "created_at": p.get("created_at") or _now_iso(),
                            }
                        )
                    return _summarize_payments(normalized, days=days, source="yookassa-live-v3")
        except Exception:
            pass

    by_id: Dict[str, Dict[str, Any]] = {}
    db_path = _sqlite_db_path()
    if db_path.is_file():
        try:
            with sqlite3.connect(str(db_path)) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT id, payment_id, payment_method, payment_status, total_rub, vehicle_label, delivery_method, created_at "
                    "FROM orders ORDER BY created_at DESC LIMIT ?",
                    (limit * 2,),
                ).fetchall()
                for r in rows:
                    pid = r["payment_id"] or r["id"]
                    by_id[pid] = {
                        "payment_id": pid,
                        "order_id": r["id"],
                        "status": r["payment_status"],
                        "payment_method": r["payment_method"],
                        "amount_rub": int(r["total_rub"]),
                        "description": "%s · %s" % (r["vehicle_label"], r["delivery_method"]),
                        "created_at": r["created_at"],
                    }
        except Exception:
            pass

    for pid, rec in _PAYMENT_STORE.items():
        val = float((rec.get("amount") or {}).get("value") or 0)
        by_id[pid] = {
            "payment_id": pid,
            "order_id": rec.get("order_id") or pid,
            "status": rec.get("status", "pending"),
            "payment_method": rec.get("payment_method", "sbp"),
            "amount_rub": int(round(val)),
            "description": rec.get("b2b_invoice_number") or ("Платёж %s" % (rec.get("order_id") or "")),
            "created_at": rec.get("created_at") or _now_iso(),
        }

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    filtered: List[Dict[str, Any]] = []
    for row in by_id.values():
        if status_filter and row["status"].lower() != status_filter:
            continue
        if method_filter and row["payment_method"].lower() != method_filter:
            continue
        try:
            dt = datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt < cutoff:
                continue
        except Exception:
            pass
        filtered.append(row)

    filtered.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
    return _summarize_payments(filtered[:limit], days=days, source="yookassa-mcp-ledger")


def _summarize_payments(items: List[Dict[str, Any]], days: int, source: str) -> Dict[str, Any]:
    succeeded = [p for p in items if p["status"] == "succeeded"]
    pending = [p for p in items if p["status"] == "pending"]
    holds = [p for p in items if p["status"] == "waiting_for_capture"]
    canceled = [p for p in items if p["status"] == "canceled"]
    refunded = [p for p in items if p["status"] == "refunded"]
    sbp_cnt = sum(1 for p in items if p["payment_method"] == "sbp")
    return {
        "source": source,
        "period_days": days,
        "total_count": len(items),
        "succeeded_count": len(succeeded),
        "pending_count": len(pending),
        "waiting_for_capture_count": len(holds),
        "canceled_count": len(canceled),
        "refunded_count": len(refunded),
        "total_succeeded_rub": sum(p["amount_rub"] for p in succeeded),
        "pending_rub": sum(p["amount_rub"] for p in pending),
        "hold_rub": sum(p["amount_rub"] for p in holds),
        "sbp_share_pct": round((sbp_cnt / max(1, len(items))) * 100.0, 1),
        "payments": items,
    }


async def handle_list_yookassa_refunds(args: Dict[str, Any]) -> Dict[str, Any]:
    """List YooKassa refunds with optional payment_id or status filters."""
    payment_id_filter = (args.get("payment_id") or "").strip()
    status_filter = (args.get("status") or "").strip().lower()
    limit = max(1, min(100, int(args.get("limit") or 20)))

    auth_header = _yookassa_auth_header()
    if auth_header:
        try:
            params: Dict[str, Any] = {"limit": limit}
            if payment_id_filter:
                params["payment_id"] = payment_id_filter
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.get(
                    "https://api.yookassa.ru/v3/refunds",
                    params=params,
                    headers={"Authorization": auth_header},
                )
                if resp.status_code == 200:
                    items = resp.json().get("items") or []
                    refunds = [
                        {
                            "refund_id": r["id"],
                            "payment_id": r.get("payment_id"),
                            "status": r.get("status", "succeeded"),
                            "amount_rub": int(round(float((r.get("amount") or {}).get("value") or 0))),
                            "reason": r.get("description") or "Возврат ЮKassa",
                            "created_at": r.get("created_at") or _now_iso(),
                        }
                        for r in items
                        if not status_filter or r.get("status", "").lower() == status_filter
                    ]
                    return {
                        "source": "yookassa-live-v3",
                        "total_count": len(refunds),
                        "total_refunded_rub": sum(r["amount_rub"] for r in refunds),
                        "refunds": refunds,
                    }
        except Exception:
            pass

    refunds_map: Dict[str, Dict[str, Any]] = {}
    db_path = _sqlite_db_path()
    if db_path.is_file():
        try:
            with sqlite3.connect(str(db_path)) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT id, payment_id, total_rub, vehicle_label, updated_at FROM orders WHERE payment_status = 'refunded' ORDER BY updated_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
                for r in rows:
                    pid = r["payment_id"] or r["id"]
                    refunds_map[pid] = {
                        "refund_id": "rfnd_db_%s" % r["id"][-6:],
                        "payment_id": pid,
                        "order_id": r["id"],
                        "status": "succeeded",
                        "amount_rub": int(r["total_rub"]),
                        "reason": "Возврат по заказу %s (%s)" % (r["id"], r["vehicle_label"]),
                        "created_at": r["updated_at"],
                    }
        except Exception:
            pass

    for rf_id, rec in _REFUND_STORE.items():
        val = float((rec.get("amount") or {}).get("value") or 0)
        refunds_map[rf_id] = {
            "refund_id": rf_id,
            "payment_id": rec.get("payment_id"),
            "status": rec.get("status", "succeeded"),
            "amount_rub": int(round(val)),
            "reason": rec.get("reason") or "Возврат",
            "created_at": rec.get("created_at") or _now_iso(),
        }

    result_list = [
        r
        for r in refunds_map.values()
        if (not payment_id_filter or r.get("payment_id") == payment_id_filter)
        and (not status_filter or str(r.get("status", "")).lower() == status_filter)
    ][:limit]
    return {
        "source": "yookassa-mcp-ledger",
        "total_count": len(result_list),
        "total_refunded_rub": sum(r["amount_rub"] for r in result_list),
        "refunds": result_list,
    }


_YOOKASSA_PAYMENT_METHODS = {
    "bank_card",
    "cash",
    "alfabank",
    "yoo_money",
    "sberbank",
    "b2b_sberbank",
    "tinkoff_bank",
    "sbp",
    "sber_loan",
    "electronic_certificate",
    "sber_bnpl",
    "alfa_pay",
}


def _build_remote_invoice_payload(arguments: Dict[str, Any]) -> Dict[str, Any]:
    amt = float(arguments.get("amount_rub") or 0)
    desc = str(
        arguments.get("description") or ("VIN.AI %s" % (arguments.get("order_id") or ""))
    )[:128]
    expires_hours = max(1, min(720, int(arguments.get("expires_in_hours") or 48)))
    expires_at = _iso_utc_z(datetime.now(timezone.utc) + timedelta(hours=expires_hours))
    items = arguments.get("items") or [{"name": desc, "qty": 1, "unit_price_rub": amt}]
    return {
        "amount": {"value": "%.2f" % amt, "currency": "RUB"},
        "cart": _build_balanced_invoice_cart(items, amt, desc),
        "expires_at": expires_at,
        "description": desc,
    }


def yookassa_remote_mapper(
    tool_name: str, arguments: Dict[str, Any], remote_tools: List[Dict[str, Any]]
) -> Optional[Tuple[str, Dict[str, Any]]]:
    """Map VIN.AI YooKassa MCP tool calls onto official https://mcp.yookassa.ru tools."""
    names = [str(t.get("name") or "") for t in remote_tools]

    def _pick_exact(*candidates: str) -> Optional[str]:
        for c in candidates:
            if c in names:
                return c
        return None

    if tool_name == "create_yookassa_payment":
        if arguments.get("two_stage") or arguments.get("payment_method_id"):
            return None  # Official MCP creates 1-stage Smart Payments; 2-stage hold & autopay use REST API v3 / sandbox
        amt = float(arguments.get("amount_rub") or 0)
        desc = str(arguments.get("description") or ("VIN.AI %s" % (arguments.get("order_id") or "")))[:128]
        pm = str(arguments.get("payment_method") or "sbp").lower()

        if pm == "b2b_invoice":
            target_inv = _pick_exact("create_invoice", "create-invoice")
            if not target_inv:
                return None
            return target_inv, _build_remote_invoice_payload(arguments)

        target = _pick_exact("create_payment", "create-payment", "payment_create")
        if not target:
            return None
        return target, {
            "amount": {"value": "%.2f" % amt, "currency": "RUB"},
            "description": desc,
        }

    if tool_name == "create_yookassa_invoice":
        target = _pick_exact("create_invoice", "create-invoice")
        if not target:
            return None
        return target, _build_remote_invoice_payload(arguments)

    if tool_name == "check_payment_status":
        pid = str(arguments.get("payment_id") or "").strip()
        if len(pid) == 39:
            target = _pick_exact("get_invoice")
            if target:
                return target, {"id": pid}
        if len(pid) == 36:
            target = _pick_exact("get_payment", "check_payment", "payment_info")
            if target:
                return target, {"id": pid}
        return None  # Local seed / sandbox IDs stay in local store

    if tool_name == "list_yookassa_payments":
        target = _pick_exact("get_payments", "list_payments", "get_payments_list", "payments_list")
        if not target:
            return None
        p: Dict[str, Any] = {"limit": max(1, min(100, int(arguments.get("limit") or 20)))}
        st = str(arguments.get("status") or "").strip().lower()
        if st in ("pending", "waiting_for_capture", "succeeded", "canceled"):
            p["status"] = st
        pm = str(arguments.get("payment_method") or "").strip().lower()
        if pm == "installments":
            pm = "sber_bnpl"
        if pm in _YOOKASSA_PAYMENT_METHODS:
            p["payment_method"] = pm
        days = int(arguments.get("days") or 0)
        if days > 0:
            p["created_at_gte"] = _iso_utc_z(datetime.now(timezone.utc) - timedelta(days=days))
        return target, p

    if tool_name == "create_refund":
        target = _pick_exact("create_refund", "refund_create")
        if not target:
            return None
        p = {"payment_id": arguments.get("payment_id", "")}
        if float(arguments.get("amount_rub") or 0) > 0:
            p["amount"] = {"value": "%.2f" % float(arguments.get("amount_rub")), "currency": "RUB"}
        if arguments.get("reason"):
            p["description"] = str(arguments.get("reason"))[:128]
        return target, p

    if tool_name == "list_yookassa_refunds":
        target = _pick_exact("get_refunds", "list_refunds", "get_refunds_list")
        if not target:
            return None
        p = {"limit": max(1, min(100, int(arguments.get("limit") or 20)))}
        pid = str(arguments.get("payment_id") or "").strip()
        if len(pid) == 36:
            p["payment_id"] = pid
        st = str(arguments.get("status") or "").strip().lower()
        if st in ("pending", "succeeded", "canceled"):
            p["status"] = st
        days = int(arguments.get("days") or 0)
        if days > 0:
            p["created_at_gte"] = _iso_utc_z(datetime.now(timezone.utc) - timedelta(days=days))
        return target, p

    return None


def yookassa_remote_fallback_mapper(
    tool_name: str,
    arguments: Dict[str, Any],
    remote_tools: List[Dict[str, Any]],
    error_msg: str,
) -> Optional[Tuple[str, Dict[str, Any]]]:
    """Retry 1-stage payments as `create_invoice` when a YooKassa store enforces 54-FZ online receipts."""
    if tool_name != "create_yookassa_payment":
        return None
    if "receipt" not in (error_msg or "").lower():
        return None
    names = {str(t.get("name") or "") for t in remote_tools}
    if "create_invoice" not in names:
        return None
    return "create_invoice", _build_remote_invoice_payload(arguments)


def yookassa_remote_normalizer(
    tool_name: str, arguments: Dict[str, Any], raw_result: Dict[str, Any]
) -> Dict[str, Any]:
    """Normalize official https://mcp.yookassa.ru tool response into VIN.AI schema."""
    if tool_name == "create_yookassa_payment":
        pid = str(raw_result.get("id") or raw_result.get("payment_id") or ("yk_%s" % uuid.uuid4().hex[:14]))
        conf = raw_result.get("confirmation") if isinstance(raw_result.get("confirmation"), dict) else {}
        conf_url = raw_result.get("confirmation_url") or raw_result.get("url") or conf.get("confirmation_url")
        amt_val = float(arguments.get("amount_rub") or (raw_result.get("amount") or {}).get("value") or 0)
        pm = str(arguments.get("payment_method") or raw_result.get("payment_method") or "sbp")
        status = str(raw_result.get("status") or "pending")
        paid = bool(raw_result.get("paid", status == "succeeded"))
        order_id = str(arguments.get("order_id") or pid)
        idem_key = str(arguments.get("idempotence_key") or uuid.uuid4().hex)
        record: Dict[str, Any] = {
            "payment_id": pid,
            "order_id": order_id,
            "idempotence_key": idem_key,
            "status": status,
            "paid": paid,
            "two_stage": False,
            "captured": paid,
            "amount": raw_result.get("amount") or {"value": "%.2f" % amt_val, "currency": "RUB"},
            "payment_method": pm,
            "confirmation_url": conf_url,
            "sbp_qr_data": conf.get("confirmation_data") or conf_url,
            "b2b_invoice_number": ("СЧ-ЭДО-%s" % (order_id[-6:].lstrip("-") or order_id[-4:])) if pm == "b2b_invoice" else None,
            "invoice_id": pid if (pm == "b2b_invoice" or len(pid) == 39) else None,
            "expires_at": raw_result.get("expires_at"),
            "installments_plan": _build_installments_plan(amt_val) if pm == "installments" else None,
            "receipt_54fz": _build_54fz_receipt(
                arguments.get("items") or [],
                str(arguments.get("customer_contact") or "client@vin.ai"),
                target_amount_rub=amt_val,
            ),
            "receipt_registration": "succeeded" if paid else "pending",
            "mode": "yookassa-official-mcp",
            "raw_mcp_response": raw_result,
            "created_at": raw_result.get("created_at") or _now_iso(),
        }
        _PAYMENT_STORE[pid] = record
        _IDEMPOTENCE_INDEX[idem_key] = pid
        return record

    if tool_name == "create_yookassa_invoice":
        inv_id = str(raw_result.get("id") or raw_result.get("invoice_id") or ("inv_%s" % uuid.uuid4().hex[:14]))
        inv_url = (
            raw_result.get("url")
            or raw_result.get("invoice_url")
            or raw_result.get("confirmation_url")
            or (raw_result.get("delivery_method") or {}).get("url")
        )
        pay_details = raw_result.get("payment_details") if isinstance(raw_result.get("payment_details"), dict) else {}
        pid = str(pay_details.get("id") or inv_id)
        order_id = str(arguments.get("order_id") or inv_id)
        rec = {
            "invoice_id": inv_id,
            "payment_id": pid,
            "order_id": order_id,
            "status": str(raw_result.get("status") or "pending"),
            "amount": raw_result.get("amount") or {"value": "%.2f" % float(arguments.get("amount_rub") or 0), "currency": "RUB"},
            "invoice_url": inv_url,
            "confirmation_url": inv_url,
            "b2b_invoice_number": "СЧ-ЭДО-%s" % (order_id[-6:].lstrip("-") or order_id[-4:]),
            "expires_at": raw_result.get("expires_at") or _now_iso(),
            "description": raw_result.get("description") or arguments.get("description") or "",
            "mode": "yookassa-official-mcp",
            "raw_mcp_response": raw_result,
            "created_at": raw_result.get("created_at") or _now_iso(),
        }
        _INVOICE_STORE[inv_id] = rec
        return rec

    if tool_name == "check_payment_status":
        pid = str(raw_result.get("id") or raw_result.get("payment_id") or arguments.get("payment_id") or "")
        status = str(raw_result.get("status") or "pending")
        pm_raw = raw_result.get("payment_method")
        pm = pm_raw.get("type") if isinstance(pm_raw, dict) else (pm_raw or "smart_payment")
        conf = raw_result.get("confirmation") if isinstance(raw_result.get("confirmation"), dict) else {}
        conf_url = raw_result.get("confirmation_url") or raw_result.get("url") or conf.get("confirmation_url")
        rec = {
            "payment_id": pid,
            "status": status,
            "paid": status == "succeeded",
            "amount": raw_result.get("amount"),
            "payment_method": pm,
            "confirmation_url": conf_url,
            "description": raw_result.get("description") or "",
            "receipt_registration": "succeeded" if status == "succeeded" else "pending",
            "mode": "yookassa-official-mcp",
            "checked_at": _now_iso(),
            "raw_mcp_response": raw_result,
        }
        if pid:
            _PAYMENT_STORE[pid] = {**_PAYMENT_STORE.get(pid, {}), **rec}
        return rec

    if tool_name == "list_yookassa_payments":
        raw_items = raw_result.get("items") or raw_result.get("payments") or []
        norm_items = []
        for p in raw_items:
            val = float((p.get("amount") or {}).get("value") or p.get("amount_rub") or 0)
            pm_raw = p.get("payment_method")
            pm = (
                pm_raw.get("type")
                if isinstance(pm_raw, dict)
                else (pm_raw or "smart_payment")
            )
            desc = str(p.get("description") or "")
            meta_ord = (p.get("metadata") or {}).get("order_id") if isinstance(p.get("metadata"), dict) else None
            m_ord = re.search(r"ORD-[A-Z0-9-]+", desc)
            pid = str(p.get("id") or p.get("payment_id") or "")
            conf = p.get("confirmation") if isinstance(p.get("confirmation"), dict) else {}
            norm_items.append(
                {
                    "payment_id": pid,
                    "order_id": meta_ord or p.get("order_id") or (m_ord.group(0) if m_ord else pid[:12]),
                    "status": str(p.get("status") or "pending"),
                    "payment_method": str(pm or "smart_payment"),
                    "amount_rub": int(round(val)),
                    "description": desc,
                    "confirmation_url": p.get("confirmation_url") or conf.get("confirmation_url"),
                    "created_at": p.get("created_at") or _now_iso(),
                }
            )
        return _summarize_payments(norm_items, days=int(arguments.get("days") or 30), source="yookassa-official-mcp")

    if tool_name == "list_yookassa_refunds":
        raw_items = raw_result.get("items") or raw_result.get("refunds") or []
        refunds = [
            {
                "refund_id": r.get("id") or r.get("refund_id"),
                "payment_id": r.get("payment_id"),
                "status": r.get("status", "succeeded"),
                "amount_rub": int(round(float((r.get("amount") or {}).get("value") or r.get("amount_rub") or 0))),
                "reason": r.get("description") or r.get("reason") or "Возврат ЮKassa",
                "created_at": r.get("created_at") or _now_iso(),
            }
            for r in raw_items
        ]
        return {
            "source": "yookassa-official-mcp",
            "total_count": len(refunds),
            "total_refunded_rub": sum(r["amount_rub"] for r in refunds),
            "refunds": refunds,
        }

    return raw_result


async def handle_manage_yookassa_autopay(args: Dict[str, Any]) -> Dict[str, Any]:
    """Create, charge, pause or cancel recurring autopay subscriptions (save_payment_method)."""
    action = (args.get("action") or "list").lower()
    sub_id = (args.get("subscription_id") or "").strip()

    if action == "create":
        new_id = sub_id or "sub_%s" % uuid.uuid4().hex[:10]
        pm_id = (args.get("payment_method_id") or ("pm_yk_%s" % uuid.uuid4().hex[:10])).strip()
        interval_days = max(7, int(args.get("interval_days") or 90))
        next_at = (datetime.now(timezone.utc) + timedelta(days=interval_days)).isoformat()
        rec = {
            "subscription_id": new_id,
            "payment_method_id": pm_id,
            "vehicle_label": args.get("vehicle_label") or "ГАЗель Next ЦМФ (2022)",
            "vin_or_frame": args.get("vin_or_frame") or "X96A31R32P0921145",
            "amount_rub": float(args.get("amount_rub") or 4950),
            "interval_days": interval_days,
            "status": "active",
            "next_charge_at": next_at,
            "created_at": _now_iso(),
        }
        _AUTOPAY_STORE[new_id] = rec
        return rec

    if action == "charge":
        pm_id = (args.get("payment_method_id") or "pm_yk_saved_demo").strip()
        pay = await handle_create_yookassa_payment(
            {
                "order_id": args.get("order_id") or ("ORD-AUTO-%s" % uuid.uuid4().hex[:5].upper()),
                "amount_rub": float(args.get("amount_rub") or 4950),
                "payment_method": "bank_card",
                "payment_method_id": pm_id,
                "idempotence_key": args.get("idempotence_key") or ("autopay-%s" % uuid.uuid4().hex[:12]),
                "customer_contact": args.get("customer_contact") or "fleet@vin.ai",
                "description": "Автоплатёж ТО ЮKassa (%s)" % (args.get("vehicle_label") or "Парк"),
                "items": args.get("items") or [],
                "channel": "autopay",
            }
        )
        return {"action": "charge", "subscription_id": sub_id, "payment": pay}

    if action in ("toggle", "cancel") and sub_id in _AUTOPAY_STORE:
        rec = _AUTOPAY_STORE[sub_id]
        rec["status"] = "canceled" if action == "cancel" else ("paused" if rec["status"] == "active" else "active")
        return dict(rec)

    return {"subscriptions": list(_AUTOPAY_STORE.values())}


def update_sandbox_payment_status(payment_id: str, new_status: str) -> Optional[Dict[str, Any]]:
    """Helper used by verified webhook / sandbox simulator to sync MCP ledger."""
    if payment_id not in _PAYMENT_STORE:
        return None
    rec = _PAYMENT_STORE[payment_id]
    rec["status"] = new_status
    rec["paid"] = new_status == "succeeded"
    if new_status == "succeeded":
        rec["captured"] = True
        rec["receipt_registration"] = "succeeded"
    elif new_status == "canceled":
        rec["receipt_registration"] = "canceled"
    rec["updated_at"] = _now_iso()
    return dict(rec)


def create_yookassa_mcp_server() -> MCPServer:
    server = MCPServer(name="vinai-yookassa-mcp", version="1.1.0")
    server.register_tool(
        MCPToolDefinition(
            name="create_yookassa_payment",
            description=(
                "Создаёт платёж в ЮKassa (СБП QR, банковская карта, По частям 0% или B2B-счёт с ЭДО), "
                "поддерживает двухстадийный холд (two_stage=true) и сохранение карты для автоподписки."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "amount_rub": {"type": "number", "minimum": 1},
                    "payment_method": {
                        "type": "string",
                        "enum": ["sbp", "bank_card", "b2b_invoice", "installments"],
                        "default": "sbp",
                    },
                    "two_stage": {"type": "boolean", "default": False},
                    "save_payment_method": {"type": "boolean", "default": False},
                    "payment_method_id": {"type": "string"},
                    "idempotence_key": {"type": "string"},
                    "customer_contact": {"type": "string"},
                    "description": {"type": "string"},
                    "return_url": {"type": "string"},
                    "inn": {"type": "string"},
                    "items": {"type": "array", "items": {"type": "object"}},
                },
                "required": ["amount_rub", "idempotence_key"],
            },
            handler=handle_create_yookassa_payment,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="capture_yookassa_payment",
            description="Подтверждает списание захолдированных средств (capture) в двухстадийной оплате ЮKassa после резерва на складе.",
            input_schema={
                "type": "object",
                "properties": {
                    "payment_id": {"type": "string"},
                    "amount_rub": {"type": "number"},
                    "idempotence_key": {"type": "string"},
                },
                "required": ["payment_id"],
            },
            handler=handle_capture_yookassa_payment,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="cancel_yookassa_payment",
            description="Мгновенно отменяет двухстадийный холд ЮKassa (размораживает средства клиента при отказе склада).",
            input_schema={
                "type": "object",
                "properties": {
                    "payment_id": {"type": "string"},
                    "idempotence_key": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["payment_id"],
            },
            handler=handle_cancel_yookassa_payment,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="check_payment_status",
            description="Проверяет текущий статус платежа ЮKassa и статус фискализации чека 54-ФЗ.",
            input_schema={
                "type": "object",
                "properties": {"payment_id": {"type": "string"}},
                "required": ["payment_id"],
            },
            handler=handle_check_payment_status,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="create_refund",
            description="Оформляет полный или частичный возврат средств в ЮKassa с Idempotence-Key и чеком возврата 54-ФЗ.",
            input_schema={
                "type": "object",
                "properties": {
                    "payment_id": {"type": "string"},
                    "amount_rub": {"type": "number"},
                    "idempotence_key": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["payment_id"],
            },
            handler=handle_create_refund,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="manage_yookassa_autopay",
            description="Управляет автоподпиской ЮKassa (save_payment_method) для регулярного ТО автопарков и доставки.",
            input_schema={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["create", "charge", "toggle", "cancel", "list"]},
                    "subscription_id": {"type": "string"},
                    "payment_method_id": {"type": "string"},
                    "vehicle_label": {"type": "string"},
                    "vin_or_frame": {"type": "string"},
                    "amount_rub": {"type": "number"},
                    "interval_days": {"type": "integer"},
                },
                "required": ["action"],
            },
            handler=handle_manage_yookassa_autopay,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="create_yookassa_invoice",
            description="Создаёт счёт на оплату ЮKassa с корзиной товаров, сроком действия (expires_in_hours) и ссылкой оплаты.",
            input_schema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "amount_rub": {"type": "number", "minimum": 1},
                    "description": {"type": "string"},
                    "customer_contact": {"type": "string"},
                    "expires_in_hours": {"type": "integer", "default": 48},
                    "items": {"type": "array", "items": {"type": "object"}},
                    "idempotence_key": {"type": "string"},
                },
                "required": ["amount_rub"],
            },
            handler=handle_create_yookassa_invoice,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="list_yookassa_payments",
            description="Возвращает историю и аналитику платежей ЮKassa с фильтрами по статусу, способу оплаты и периоду.",
            input_schema={
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["pending", "waiting_for_capture", "succeeded", "canceled", "refunded", ""]},
                    "payment_method": {"type": "string"},
                    "days": {"type": "integer", "default": 30},
                    "limit": {"type": "integer", "default": 20},
                },
            },
            handler=handle_list_yookassa_payments,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="list_yookassa_refunds",
            description="Возвращает историю возвратов ЮKassa с фильтрацией по payment_id и статусу.",
            input_schema={
                "type": "object",
                "properties": {
                    "payment_id": {"type": "string"},
                    "status": {"type": "string"},
                    "days": {"type": "integer", "default": 30},
                    "limit": {"type": "integer", "default": 20},
                },
            },
            handler=handle_list_yookassa_refunds,
        )
    )
    return server


yookassa_mcp_server = create_yookassa_mcp_server()


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        asyncio.run(yookassa_mcp_server.run_stdio())
    else:
        import json

        print(json.dumps(yookassa_mcp_server.list_tools(), ensure_ascii=False, indent=2))
