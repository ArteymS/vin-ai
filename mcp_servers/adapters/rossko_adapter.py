"""Rossko SOAP/XML API v2.1 Live Stock & Pricing Adapter."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from typing import Any, Dict, List
from xml.sax.saxutils import escape

import httpx


ROSSKO_ENDPOINT = "http://api.rossko.ru/service/v2.1/GetSearch"


async def fetch_rossko_offers(oem_number: str, timeout_s: float = 5.0) -> List[Dict[str, Any]]:
    key1 = (os.getenv("ROSSKO_KEY1") or "").strip()
    key2 = (os.getenv("ROSSKO_KEY2") or "").strip()
    if not key1 or not key2 or not oem_number:
        return []

    envelope = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:api="http://api.rossko.ru/">'
        "<soapenv:Header/>"
        "<soapenv:Body><api:GetSearch>"
        "<api:KEY1>%s</api:KEY1>"
        "<api:KEY2>%s</api:KEY2>"
        "<api:text>%s</api:text>"
        "<api:delivery_id>000000001</api:delivery_id>"
        "</api:GetSearch></soapenv:Body></soapenv:Envelope>"
    ) % (escape(key1), escape(key2), escape(oem_number.strip()))

    try:
        async with httpx.AsyncClient(timeout=timeout_s, trust_env=False) as client:
            resp = await client.post(
                ROSSKO_ENDPOINT,
                content=envelope.encode("utf-8"),
                headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '"http://api.rossko.ru/GetSearch"'},
            )
        if resp.status_code != 200 or not resp.text:
            return []

        root = ET.fromstring(resp.text)
        offers: List[Dict[str, Any]] = []
        for part in root.iter():
            if not part.tag.endswith("Part"):
                continue
            brand = ""
            part_number = oem_number
            for child in part:
                tag = child.tag.split("}")[-1]
                if tag == "brand" and child.text:
                    brand = child.text.strip()
                elif tag == "partnumber" and child.text:
                    part_number = child.text.strip()
                elif tag == "stocks":
                    for st in child:
                        st_vals: Dict[str, str] = {}
                        for f in st:
                            st_vals[f.tag.split("}")[-1]] = (f.text or "").strip()
                        try:
                            price = float(st_vals.get("price") or 0)
                            count = int(st_vals.get("count") or 0)
                            days = float(st_vals.get("delivery") or 1)
                        except ValueError:
                            continue
                        if price > 0 and count > 0:
                            offers.append(
                                {
                                    "supplier": "Rossko (Live API)",
                                    "brand": brand or "Rossko",
                                    "article": part_number,
                                    "wholesale_price_rub": int(round(price)),
                                    "stock_qty": count,
                                    "delivery_hours": max(1.5, days * 24.0 if days >= 1 else 2.0),
                                    "is_original": part_number.upper().replace("-", "") == oem_number.upper().replace("-", ""),
                                }
                            )
        return offers[:12]
    except Exception:
        return []
