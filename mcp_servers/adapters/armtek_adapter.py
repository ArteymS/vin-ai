"""Armtek (ws.armtek.ru) JSON REST Live Stock & Pricing Adapter."""

from __future__ import annotations

import base64
import os
from typing import Any, Dict, List

import httpx


ARMTEK_SEARCH_URL = "http://ws.armtek.ru/api/ws_search/search?format=json"


async def fetch_armtek_offers(oem_number: str, timeout_s: float = 5.0) -> List[Dict[str, Any]]:
    login = (os.getenv("ARMTEK_LOGIN") or "").strip()
    password = (os.getenv("ARMTEK_PASSWORD") or "").strip()
    vkorg = (os.getenv("ARMTEK_VKORG") or "4000").strip()
    kunnr_rg = (os.getenv("ARMTEK_KUNNR_RG") or "").strip()
    if not login or not password or not oem_number:
        return []

    auth_b64 = base64.b64encode(("%s:%s" % (login, password)).encode("utf-8")).decode("ascii")
    payload: Dict[str, Any] = {
        "VKORG": vkorg,
        "PIN": oem_number.strip(),
        "QUERY_TYPE": "1",
    }
    if kunnr_rg:
        payload["KUNNR_RG"] = kunnr_rg

    try:
        async with httpx.AsyncClient(timeout=timeout_s, trust_env=False) as client:
            resp = await client.post(
                ARMTEK_SEARCH_URL,
                data=payload,
                headers={"Authorization": "Basic %s" % auth_b64},
            )
        if resp.status_code != 200:
            return []
        data = resp.json() or {}
        rows = (data.get("RESP") or []) if isinstance(data.get("RESP"), list) else []
        offers: List[Dict[str, Any]] = []
        for row in rows:
            try:
                price = float(row.get("PRICE") or 0)
                qty = int(float(row.get("RVALUE") or 0))
            except (TypeError, ValueError):
                continue
            if price <= 0 or qty <= 0:
                continue
            dlv_days = float(row.get("DLVDT_DAYS") or 1.0)
            art = str(row.get("PIN") or oem_number).strip()
            offers.append(
                {
                    "supplier": "Армтек (Live API)",
                    "brand": str(row.get("BRAND") or "Armtek"),
                    "article": art,
                    "wholesale_price_rub": int(round(price)),
                    "stock_qty": qty,
                    "delivery_hours": max(2.0, dlv_days * 24.0),
                    "is_original": art.upper().replace("-", "") == oem_number.upper().replace("-", ""),
                }
            )
        return offers[:12]
    except Exception:
        return []
