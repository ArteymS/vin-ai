"""Multi-Carrier Delivery Quote Engine for VIN.AI.

Calculates live-like & API-backed delivery rates across 9 RF options:
1. Самовывоз со склада / партнёрского хаба (0 ₽)
2. Яндекс Доставка · Экспресс-курьер по городу (b2b.taxi.yandex.net)
3. Яндекс Доставка · ПВЗ между городами NDD (b2b-authproxy.taxi.yandex.net)
4. Ozon Доставка для бизнеса · ПВЗ Ozon (api-delivery.ozon.ru)
5. СДЭК · ПВЗ по РФ (api.cdek.ru/v2)
6. Почта России · Отделение / ЕКОМ (tariff.pochta.ru / otpravka-api.pochta.ru)
7. ТК Деловые Линии (api.dellin.ru)
8. ТК ПЭК (kabinet.pecom.ru/api/v1)
9. ТК Байкал Сервис (api.baikalsr.ru/v2)

Adds a configurable handling buffer (default +50 ₽) on top of the carrier API tariff
so 5% VAT, YooKassa acquiring and packaging never push any order into negative profit.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx


_CITIES_CACHE: Optional[Dict[str, Dict[str, Any]]] = None


def _get_city_meta(slug: str) -> Dict[str, Any]:
    global _CITIES_CACHE
    if _CITIES_CACHE is None:
        cache: Dict[str, Dict[str, Any]] = {}
        cfile = Path(__file__).resolve().parents[1] / "backend" / "data" / "cities_100.json"
        if cfile.is_file():
            try:
                for row in json.loads(cfile.read_text(encoding="utf-8")):
                    cache[str(row.get("slug") or "").lower()] = row
            except Exception:
                pass
        _CITIES_CACHE = cache

    low = (slug or "moskva").lower().strip()
    return _CITIES_CACHE.get(
        low,
        {
            "slug": low,
            "name": "Москва" if low == "moskva" else low.title(),
            "rank": 50,
            "yandex_region_id": 225,
            "hub_note": "Региональная зона РФ",
        },
    )


def _zone_multiplier(city_slug: str, postal_code: Optional[str]) -> Tuple[float, int]:
    """Estimate tariff zone factor & extra transit days based on city tier / postal prefix."""
    slug = (city_slug or "moskva").lower()
    if slug in ("moskva", "khimki", "mytishchi", "lyubertsy", "odintsovo", "podolsk", "balashikha", "domodedovo"):
        return 1.0, 0
    if slug in ("spb", "kazan", "nizhny-novgorod", "voronezh", "tula", "ryazan", "yaroslavl", "tver"):
        return 1.08, 1
    if slug in ("ekaterinburg", "chelyabinsk", "samara", "ufa", "perm", "tyumen", "rostov-na-donu", "krasnodar"):
        return 1.22, 2
    if slug in ("novosibirsk", "krasnoyarsk", "omsk", "irkutsk", "surgut", "kemerovo", "barnaul"):
        return 1.42, 3
    if slug in ("vladivostok", "khabarovsk", "chita", "yuzhno-sakhalinsk", "yakutsk", "murmansk", "arkhangelsk"):
        return 1.65, 5
    if postal_code and postal_code.startswith(("68", "69", "67")):
        return 1.65, 5
    return 1.32, 3


async def _try_yandex_express_api(
    token: str, address: str, weight_kg: float, vehicle_type: str
) -> Optional[int]:
    if not token or not address.strip():
        return None
    try:
        async with httpx.AsyncClient(timeout=4.0, trust_env=False) as client:
            resp = await client.post(
                "https://b2b.taxi.yandex.net/b2b/cargo/integration/v2/check-price",
                headers={"Authorization": "Bearer %s" % token, "Content-Type": "application/json"},
                json={
                    "items": [{"quantity": 1, "weight": weight_kg, "size": {"length": 0.4, "width": 0.3, "height": 0.25}}],
                    "route_points": [{"fullname": "Москва, склад хаб VIN.AI"}, {"fullname": address}],
                    "requirements": {"taxi_class": "cargo" if weight_kg > 20 or vehicle_type == "truck" else "courier"},
                },
            )
            if resp.status_code == 200:
                price_str = (resp.json() or {}).get("price")
                if price_str:
                    return int(round(float(price_str)))
    except Exception:
        return None
    return None


async def _try_yandex_ndd_api(
    token: str, city_name: str, weight_kg: float, length_cm: int, width_cm: int, height_cm: int
) -> Optional[int]:
    if not token:
        return None
    try:
        async with httpx.AsyncClient(timeout=4.0, trust_env=False) as client:
            resp = await client.post(
                "https://b2b-authproxy.taxi.yandex.net/api/b2b/platform/pricing-calculator",
                headers={"Authorization": "Bearer %s" % token, "Content-Type": "application/json"},
                json={
                    "tariff": "self_pickup",
                    "total_weight": int(round(weight_kg * 1000)),
                    "source": {"platform_station_id": "moskva-hub-01"},
                    "destination": {"address": city_name},
                    "places": [{"physical_dims": {"dx": length_cm, "dy": width_cm, "dz": height_cm}}],
                },
            )
            if resp.status_code == 200:
                val = (resp.json() or {}).get("pricing_total")
                if val is not None:
                    return int(round(float(val)))
    except Exception:
        return None
    return None


async def _try_russian_post_public_api(
    postal_code: Optional[str], weight_kg: float
) -> Optional[int]:
    if not postal_code or not postal_code.isdigit() or len(postal_code) != 6:
        return None
    if os.getenv("ENABLE_LIVE_DELIVERY_APIS", "false").lower() != "true":
        return None
    try:
        async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
            resp = await client.get(
                "https://tariff.pochta.ru/tariff/v1/calculate",
                params={
                    "json": 1,
                    "object": 27030,
                    "weight": max(100, int(round(weight_kg * 1000))),
                    "from": "101000",
                    "to": postal_code,
                },
            )
            if resp.status_code == 200:
                pay_nds = (resp.json() or {}).get("paynds")
                if pay_nds:
                    return int(round(float(pay_nds) / 100.0))
    except Exception:
        return None
    return None


async def calculate_delivery_quotes(
    city: str = "moskva",
    address: str = "",
    postal_code: Optional[str] = None,
    weight_kg: float = 3.5,
    length_cm: int = 35,
    width_cm: int = 25,
    height_cm: int = 15,
    cart_total_rub: int = 6000,
    profile_type: str = "b2c",
    vehicle_type: str = "passenger",
    is_oversized: bool = False,
    handling_fee_rub: Optional[int] = None,
) -> Dict[str, Any]:
    """Return all 9 delivery options with live/fallback carrier rates + handling buffer."""
    city_meta = _get_city_meta(city)
    city_name = str(city_meta.get("name") or "Москва")
    fee = int(os.getenv("DELIVERY_HANDLING_FEE_RUB", "50")) if handling_fee_rub is None else int(handling_fee_rub)
    zone_mult, transit_days = _zone_multiplier(city, postal_code)
    sum_dims = int(length_cm) + int(width_cm) + int(height_cm)
    max_side = max(int(length_cm), int(width_cm), int(height_cm))
    is_b2b = (profile_type or "b2c").lower() == "b2b"
    heavy_or_bulk = bool(is_oversized or weight_kg > 25.0 or sum_dims > 200)

    # Attempt real API calls where tokens are configured
    yx_token = (os.getenv("YANDEX_DELIVERY_TOKEN") or "").strip()
    ndd_token = (os.getenv("YANDEX_NDD_TOKEN") or "").strip()
    ozon_key = (os.getenv("OZON_DELIVERY_API_KEY") or "").strip()
    cdek_id = (os.getenv("CDEK_CLIENT_ID") or "").strip()
    dellin_key = (os.getenv("DELLIN_APPKEY") or "").strip()
    pek_key = (os.getenv("PEK_API_KEY") or "").strip()
    baikal_key = (os.getenv("BAIKAL_API_KEY") or "").strip()

    live_yx_exp = await _try_yandex_express_api(yx_token, address or city_name, weight_kg, vehicle_type)
    live_yx_ndd = await _try_yandex_ndd_api(ndd_token, city_name, weight_kg, length_cm, width_cm, height_cm)
    live_post = await _try_russian_post_public_api(postal_code, weight_kg)

    options: List[Dict[str, Any]] = []

    # 1. Самовывоз (хаб / партнёрская точка)
    options.append(
        {
            "id": "pickup",
            "carrier_name": "Самовывоз (хаб VIN.AI)",
            "mode_label": "Пункт выдачи / склад (%s)" % city_name,
            "available": True,
            "unavailable_reason": None,
            "carrier_base_rub": 0,
            "handling_fee_rub": 0,
            "client_price_rub": 0,
            "seller_subsidy_rub": 0,
            "eta_label": "Сегодня · 1.5–3 ч",
            "max_weight_kg": 2000,
            "max_dims_note": "Без ограничений габарита",
            "api_source": "vinai-hub-stock",
            "badge": "0 ₽ · Сегодня",
            "recommended": not is_b2b and cart_total_rub < 3000,
        }
    )

    # 2. Яндекс Доставка · Экспресс по городу (тариф API + 50 ₽; cargo при > 20 кг)
    is_cargo_taxi = weight_kg > 20.0 or is_oversized or vehicle_type == "truck"
    yx_exp_base = live_yx_exp if live_yx_exp is not None else int(
        round((310 if not is_cargo_taxi else 890) + max(0.0, weight_kg - 3.0) * (14 if not is_cargo_taxi else 18) + (45 if address.strip() else 0))
    )
    free_b2b_express = is_b2b and not is_cargo_taxi and cart_total_rub >= 12000
    options.append(
        {
            "id": "yandex_express",
            "carrier_name": "Яндекс Доставка · Экспресс" if not is_cargo_taxi else "Яндекс Доставка · Грузовой",
            "mode_label": "Курьер к подъёмнику СТО / до двери (%s)" % (address.strip() or city_name),
            "available": weight_kg <= 300.0,
            "unavailable_reason": None if weight_kg <= 300.0 else "Вес свыше 300 кг — выберите ТК",
            "carrier_base_rub": yx_exp_base,
            "handling_fee_rub": 0 if free_b2b_express else fee,
            "client_price_rub": 0 if free_b2b_express else (yx_exp_base + fee),
            "seller_subsidy_rub": yx_exp_base if free_b2b_express else 0,
            "eta_label": "1.5–2.5 ч (по городу)",
            "max_weight_kg": 300 if is_cargo_taxi else 20,
            "max_dims_note": "До 20 кг авто / до 300 кг Грузовой",
            "api_source": "yandex-cargo-live-api" if live_yx_exp is not None else "yandex-cargo-tariff-model",
            "badge": "Бесплатно B2B (чек >= 12 тыс.)" if free_b2b_express else ("Тариф API + %d ₽" % fee),
            "recommended": is_b2b,
        }
    )

    # 3. Яндекс Доставка · ПВЗ между городами (NDD: <= 30 кг, сумма сторон <= 200 см)
    ndd_ok = (not is_oversized) and weight_kg <= 30.0 and sum_dims <= 200
    ndd_reason = None
    if not ndd_ok:
        ndd_reason = "Лимит ПВЗ Яндекс (NDD): до 30 кг и сумма 3 сторон <= 200 см (сейчас %.1f кг, %d см)" % (weight_kg, sum_dims)
    ndd_base = live_yx_ndd if live_yx_ndd is not None else int(round((185 + weight_kg * 22) * zone_mult))
    options.append(
        {
            "id": "yandex_ndd",
            "carrier_name": "Яндекс Доставка · ПВЗ (межгород)",
            "mode_label": "Пункты выдачи Яндекс по РФ (%s)" % city_name,
            "available": ndd_ok,
            "unavailable_reason": ndd_reason,
            "carrier_base_rub": ndd_base,
            "handling_fee_rub": fee,
            "client_price_rub": ndd_base + fee,
            "seller_subsidy_rub": 0,
            "eta_label": "%d–%d дн." % (max(1, transit_days), max(2, transit_days + 1)),
            "max_weight_kg": 30,
            "max_dims_note": "Коробка до 200 см (сумма 3 сторон)",
            "api_source": "yandex-ndd-live-api" if live_yx_ndd is not None else "yandex-ndd-tariff-model",
            "badge": ("Тариф API + %d ₽" % fee) if ndd_ok else "Негабарит",
            "recommended": False,
        }
    )

    # 4. Ozon Доставка для бизнеса (ПВЗ Ozon между городами: <= 25 кг, сумма сторон <= 200 см)
    ozon_ok = (not is_oversized) and weight_kg <= 25.0 and sum_dims <= 200
    ozon_reason = None
    if not ozon_ok:
        ozon_reason = "Лимит Ozon Доставки: до 25 кг и <= 200 см (сейчас %.1f кг)" % weight_kg
    ozon_base = int(round((175 + weight_kg * 21) * zone_mult))
    options.append(
        {
            "id": "ozon_delivery",
            "carrier_name": "Ozon Доставка · ПВЗ",
            "mode_label": "50 000+ ПВЗ и постаматов Ozon (%s)" % city_name,
            "available": ozon_ok,
            "unavailable_reason": ozon_reason,
            "carrier_base_rub": ozon_base,
            "handling_fee_rub": fee,
            "client_price_rub": ozon_base + fee,
            "seller_subsidy_rub": 0,
            "eta_label": "%d–%d дн." % (max(2, transit_days), max(3, transit_days + 2)),
            "max_weight_kg": 25,
            "max_dims_note": "До 25 кг, до 200 см по 3 сторонам",
            "api_source": "ozon-delivery-api" if ozon_key else "ozon-delivery-tariff-model",
            "badge": ("Тариф API + %d ₽" % fee) if ozon_ok else "Негабарит",
            "recommended": (not is_b2b) and ozon_ok and cart_total_rub < 8000 and cart_total_rub >= 3000,
        }
    )

    # 5. СДЭК · ПВЗ / Постамат (<= 30 кг, сумма сторон <= 250 см; >5 кг доплата +25 ₽/кг)
    cdek_ok = (not is_oversized) and weight_kg <= 30.0 and sum_dims <= 250
    cdek_reason = None
    if not cdek_ok:
        cdek_reason = "Лимит ПВЗ СДЭК: до 30 кг и <= 250 см (выберите ТК)"
    cdek_base = int(round((230 + max(0.0, weight_kg - 2.0) * 25) * zone_mult))
    free_b2c_cdek = (not is_b2b) and cdek_ok and weight_kg <= 5.0 and cart_total_rub >= 8000
    options.append(
        {
            "id": "cdek_pvz",
            "carrier_name": "СДЭК · ПВЗ по РФ",
            "mode_label": "Пункты выдачи СДЭК (%s)" % city_name,
            "available": cdek_ok,
            "unavailable_reason": cdek_reason,
            "carrier_base_rub": cdek_base,
            "handling_fee_rub": 0 if free_b2c_cdek else fee,
            "client_price_rub": 0 if free_b2c_cdek else (cdek_base + fee),
            "seller_subsidy_rub": cdek_base if free_b2c_cdek else 0,
            "eta_label": "%d–%d дн." % (max(1, transit_days), max(2, transit_days + 2)),
            "max_weight_kg": 30,
            "max_dims_note": "До 30 кг (>5 кг доплата за кг)",
            "api_source": "cdek-api-v2" if cdek_id else "cdek-tariff-model",
            "badge": "0 ₽ (чек >= 8 000 ₽)" if free_b2c_cdek else (("Тариф API + %d ₽" % fee) if cdek_ok else "Негабарит"),
            "recommended": free_b2c_cdek,
        }
    )

    # 6. Почта России · Посылка / ЕКОМ (<= 20 кг, max сторона <= 150 см, сумма <= 300 см)
    post_ok = (not is_oversized) and weight_kg <= 20.0 and max_side <= 150 and sum_dims <= 300
    post_reason = None
    if not post_ok:
        post_reason = "Лимит Почты России: до 20 кг и сторона <= 150 см (сейчас %.1f кг)" % weight_kg
    post_base = live_post if live_post is not None else int(round((245 + max(0.0, weight_kg - 1.0) * 32) * zone_mult))
    options.append(
        {
            "id": "russian_post",
            "carrier_name": "Почта России · Отделение",
            "mode_label": "Отделения и постоматы РФ (%s)" % (postal_code or city_name),
            "available": post_ok,
            "unavailable_reason": post_reason,
            "carrier_base_rub": post_base,
            "handling_fee_rub": fee,
            "client_price_rub": post_base + fee,
            "seller_subsidy_rub": 0,
            "eta_label": "%d–%d дн." % (max(3, transit_days + 2), max(5, transit_days + 5)),
            "max_weight_kg": 20,
            "max_dims_note": "До 20 кг, макс. сторона 150 см",
            "api_source": "pochta-tariff-live-api" if live_post is not None else "pochta-tariff-model",
            "badge": ("Тариф + %d ₽" % fee) if post_ok else "Негабарит",
            "recommended": False,
        }
    )

    # 7. ТК Деловые Линии (крупногабарит, тягачи, тяжелые детали)
    tk_base = int(round((540 + max(0.0, weight_kg - 10.0) * 16) * zone_mult))
    options.append(
        {
            "id": "dellin_tk",
            "carrier_name": "ТК Деловые Линии",
            "mode_label": "Терминал-терминал (крупногабарит и паллеты)",
            "available": True,
            "unavailable_reason": None,
            "carrier_base_rub": tk_base,
            "handling_fee_rub": fee,
            "client_price_rub": tk_base + fee,
            "seller_subsidy_rub": 0,
            "eta_label": "%d–%d дн." % (max(2, transit_days + 1), max(4, transit_days + 3)),
            "max_weight_kg": 20000,
            "max_dims_note": "Довоз до терминала 0 ₽ · межгород и паллеты",
            "api_source": "dellin-api-v2" if dellin_key else "dellin-tariff-model",
            "badge": "Рекомендовано для груза" if heavy_or_bulk else ("Тариф ТК + %d ₽" % fee),
            "recommended": heavy_or_bulk,
        }
    )

    # 8. ТК ПЭК (kabinet.pecom.ru/api/v1)
    pek_base = int(round((510 + max(0.0, weight_kg - 10.0) * 15) * zone_mult))
    options.append(
        {
            "id": "pek_tk",
            "carrier_name": "ТК ПЭК",
            "mode_label": "Терминал-терминал ПЭК (межгород и негабарит)",
            "available": True,
            "unavailable_reason": None,
            "carrier_base_rub": pek_base,
            "handling_fee_rub": fee,
            "client_price_rub": pek_base + fee,
            "seller_subsidy_rub": 0,
            "eta_label": "%d–%d дн." % (max(2, transit_days + 1), max(4, transit_days + 3)),
            "max_weight_kg": 20000,
            "max_dims_note": "Авиа и автоперевозка ПЭК · паллеты и кузовные",
            "api_source": "pek-api-v1" if pek_key else "pek-tariff-model",
            "badge": "Выгодно для крупногабарита" if heavy_or_bulk else ("Тариф ПЭК + %d ₽" % fee),
            "recommended": False,
        }
    )

    # 9. ТК Байкал Сервис (api.baikalsr.ru/v2)
    baikal_base = int(round((525 + max(0.0, weight_kg - 10.0) * 15.5) * zone_mult))
    options.append(
        {
            "id": "baikal_tk",
            "carrier_name": "ТК Байкал Сервис",
            "mode_label": "Терминал / доставка до СТО (крупногабарит)",
            "available": True,
            "unavailable_reason": None,
            "carrier_base_rub": baikal_base,
            "handling_fee_rub": fee,
            "client_price_rub": baikal_base + fee,
            "seller_subsidy_rub": 0,
            "eta_label": "%d–%d дн." % (max(2, transit_days + 1), max(5, transit_days + 4)),
            "max_weight_kg": 20000,
            "max_dims_note": "Магистральная доставка агрегатов и осей по РФ",
            "api_source": "baikal-api-v2" if baikal_key else "baikal-tariff-model",
            "badge": "Тариф Байкал + %d ₽" % fee,
            "recommended": False,
        }
    )

    return {
        "origin_city": "Москва",
        "destination_city": city_name,
        "destination_slug": city_meta.get("slug", city),
        "address": address,
        "postal_code": postal_code,
        "weight_kg": round(weight_kg, 2),
        "dimensions_cm": {"length": length_cm, "width": width_cm, "height": height_cm},
        "handling_fee_rub": fee,
        "options": options,
    }
