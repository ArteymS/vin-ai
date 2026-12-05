"""Berg.ru JSON REST API v1.0 Live Stock & Pricing Adapter."""

from __future__ import annotations

import os
from typing import Any, Dict, List

import httpx


BERG_API_URL = "https://api.berg.ru/v1.0/ordering/get_stock.json"


async def fetch_berg_offers(oem_number: str, timeout_s: float = 4.5) -> List[Dict[str, Any]]:
    api_key = (os.getenv("BERG_API_KEY") or "").strip()
    if not api_key or not oem_number:
        return []

    try:
        async with httpx.AsyncClient(timeout=timeout_s, trust_env=False) as client:
            resp = await client.get(
                BERG_API_URL,
                params={
                    "items[0][resource_article]": oem_number.strip(),
                    "analogs": 1,
                    "key": api_key,
                },
            )
        if resp.status_code != 200:
            return []
        data = resp.json() or {}
        resources = data.get("resources") or []
        offers: List[Dict[str, Any]] = []
        for res in resources:
            brand = str((res.get("brand") or {}).get("name") or "Berg OEM")
            article = str(res.get("article") or oem_number)
            for off in res.get("offers") or []:
                price = off.get("price")
                qty = off.get("quantity")
                period_days = off.get("average_period") or 1
                if price is None or not qty:
                    continue
                offers.append(
                    {
                        "supplier": "Berg (Live API)",
                        "brand": brand,
                        "article": article,
                        "wholesale_price_rub": int(round(float(price))),
                        "stock_qty": int(qty),
                        "delivery_hours": max(2.0, float(period_days) * 24.0),
                        "is_original": article.upper().replace("-", "") == oem_number.upper().replace("-", ""),
                    }
                )
        return offers[:12]
    except Exception:
        return []
