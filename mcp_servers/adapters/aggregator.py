"""Concurrent aggregator over Berg, Rossko, and Armtek live adapters."""

from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List

from mcp_servers.adapters.armtek_adapter import fetch_armtek_offers
from mcp_servers.adapters.berg_adapter import fetch_berg_offers
from mcp_servers.adapters.rossko_adapter import fetch_rossko_offers


def get_suppliers_connector_status() -> Dict[str, Any]:
    """Return secret-free status of direct federal wholesaler API integrations."""
    berg_ok = bool((os.getenv("BERG_API_KEY") or "").strip())
    rossko_ok = bool((os.getenv("ROSSKO_KEY1") or "").strip() and (os.getenv("ROSSKO_KEY2") or "").strip())
    armtek_ok = bool((os.getenv("ARMTEK_LOGIN") or "").strip() and (os.getenv("ARMTEK_PASSWORD") or "").strip())

    return {
        "mode": "live" if any((berg_ok, rossko_ok, armtek_ok)) else "simulator_fallback",
        "suppliers": {
            "berg": {
                "configured": berg_ok,
                "protocol": "JSON REST v1.0",
                "endpoint": "https://api.berg.ru/v1.0/ordering/get_stock.json",
                "env_vars": ["BERG_API_KEY"],
            },
            "rossko": {
                "configured": rossko_ok,
                "protocol": "SOAP XML v2.1",
                "endpoint": "http://api.rossko.ru/service/v2.1/GetSearch",
                "env_vars": ["ROSSKO_KEY1", "ROSSKO_KEY2"],
            },
            "armtek": {
                "configured": armtek_ok,
                "protocol": "HTTP POST JSON + Basic Auth",
                "endpoint": "http://ws.armtek.ru/api/ws_search/search?format=json",
                "env_vars": ["ARMTEK_LOGIN", "ARMTEK_PASSWORD", "ARMTEK_VKORG", "ARMTEK_KUNNR_RG"],
            },
        },
    }


async def query_live_wholesalers(oem_number: str) -> List[Dict[str, Any]]:
    """Query all configured federal wholesaler APIs concurrently (returns [] if none configured)."""
    if not oem_number:
        return []

    tasks = []
    if (os.getenv("BERG_API_KEY") or "").strip():
        tasks.append(fetch_berg_offers(oem_number))
    if (os.getenv("ROSSKO_KEY1") or "").strip() and (os.getenv("ROSSKO_KEY2") or "").strip():
        tasks.append(fetch_rossko_offers(oem_number))
    if (os.getenv("ARMTEK_LOGIN") or "").strip() and (os.getenv("ARMTEK_PASSWORD") or "").strip():
        tasks.append(fetch_armtek_offers(oem_number))

    if not tasks:
        return []

    results = await asyncio.gather(*tasks, return_exceptions=True)
    merged: List[Dict[str, Any]] = []
    for res in results:
        if isinstance(res, list):
            merged.extend(res)
    merged.sort(key=lambda x: (float(x.get("delivery_hours", 99)), int(x.get("wholesale_price_rub", 999999))))
    return merged
