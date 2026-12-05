"""Combinatorial Yandex Wordstat Mask Generator & Yandex Cloud Search API v2 Collector.

Generates structured SEO semantic masks for VIN.AI across 50 Russian cities and 8 clusters,
collects live monthly impressions and regional demand distribution via Yandex Cloud Wordstat API v2,
and ranks all 50 cities by real Wordstat demand.

Usage:
    python3 scripts/wordstat_masks_generator.py
    python3 scripts/wordstat_masks_generator.py --fetch-live
"""

from __future__ import annotations

import asyncio
import csv
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]

OUTPUT_CSV = ROOT / "backend" / "data" / "wordstat_masks_seed.csv"
LIVE_OUTPUT_CSV = ROOT / "backend" / "data" / "wordstat_live_frequencies.csv"
NESTED_OUTPUT_CSV = ROOT / "backend" / "data" / "wordstat_nested_phrases.csv"
REGIONS_RAW_CSV = ROOT / "backend" / "data" / "wordstat_regions_raw.csv"
CITIES_PRIORITY_CSV = ROOT / "backend" / "data" / "cities_wordstat_priority.csv"

API_BASE = "https://searchapi.api.cloud.yandex.net/v2/wordstat"

# 50 major Russian cities & truck logistics hubs:
# (wordstat_city_ru, slug, display_name, in_city_ru, default_yandex_region_id, parent_region_hint)
CITIES_50: List[Tuple[str, str, str, str, int, str]] = [
    ("москва", "moskva", "Москва", "в Москве", 213, "Москва и Московская область"),
    ("санкт петербург", "spb", "Санкт-Петербург", "в Санкт-Петербурге", 2, "Санкт-Петербург и Ленинградская область"),
    ("екатеринбург", "ekaterinburg", "Екатеринбург", "в Екатеринбурге", 54, "Свердловская область"),
    ("казань", "kazan", "Казань", "в Казани", 43, "Республика Татарстан"),
    ("новосибирск", "novosibirsk", "Новосибирск", "в Новосибирске", 65, "Новосибирская область"),
    ("краснодар", "krasnodar", "Краснодар", "в Краснодаре", 35, "Краснодарский край"),
    ("нижний новгород", "nizhny-novgorod", "Нижний Новгород", "в Нижнем Новгороде", 47, "Нижегородская область"),
    ("челябинск", "chelyabinsk", "Челябинск", "в Челябинске", 56, "Челябинская область"),
    ("самара", "samara", "Самара", "в Самаре", 51, "Самарская область"),
    ("ростов на дону", "rostov-na-donu", "Ростов-на-Дону", "в Ростове-на-Дону", 39, "Ростовская область"),
    ("уфа", "ufa", "Уфа", "в Уфе", 172, "Республика Башкортостан"),
    ("омск", "omsk", "Омск", "в Омске", 66, "Омская область"),
    ("воронеж", "voronezh", "Воронеж", "в Воронеже", 193, "Воронежская область"),
    ("пермь", "perm", "Пермь", "в Перми", 50, "Пермский край"),
    ("волгоград", "volgograd", "Волгоград", "в Волгограде", 38, "Волгоградская область"),
    ("красноярск", "krasnoyarsk", "Красноярск", "в Красноярске", 62, "Красноярский край"),
    ("саратов", "saratov", "Саратов", "в Саратове", 194, "Саратовская область"),
    ("тюмень", "tyumen", "Тюмень", "в Тюмени", 55, "Тюменская область"),
    ("тольятти", "tolyatti", "Тольятти", "в Тольятти", 240, "Самарская область"),
    ("барнаул", "barnaul", "Барнаул", "в Барнауле", 197, "Алтайский край"),
    ("ижевск", "izhevsk", "Ижевск", "в Ижевске", 44, "Удмуртская Республика"),
    ("ульяновск", "ulyanovsk", "Ульяновск", "в Ульяновске", 195, "Ульяновская область"),
    ("иркутск", "irkutsk", "Иркутск", "в Иркутске", 63, "Иркутская область"),
    ("хабаровск", "khabarovsk", "Хабаровск", "в Хабаровске", 76, "Хабаровский край"),
    ("владивосток", "vladivostok", "Владивосток", "во Владивостоке", 75, "Приморский край"),
    ("ярославль", "yaroslavl", "Ярославль", "в Ярославле", 16, "Ярославская область"),
    ("махачкала", "makhachkala", "Махачкала", "в Махачкале", 28, "Республика Дагестан"),
    ("томск", "tomsk", "Томск", "в Томске", 67, "Томская область"),
    ("оренбург", "orenburg", "Оренбург", "в Оренбурге", 48, "Оренбургская область"),
    ("кемерово", "kemerovo", "Кемерово", "в Кемерово", 64, "Кемеровская область"),
    ("новокузнецк", "novokuznetsk", "Новокузнецк", "в Новокузнецке", 237, "Кемеровская область"),
    ("рязань", "ryazan", "Рязань", "в Рязани", 11, "Рязанская область"),
    ("астрахань", "astrakhan", "Астрахань", "в Астрахани", 37, "Астраханская область"),
    ("набережные челны", "naberezhnye-chelny", "Набережные Челны", "в Набережных Челнах", 236, "Республика Татарстан"),
    ("пенза", "penza", "Пенза", "в Пензе", 49, "Пензенская область"),
    ("липецк", "lipetsk", "Липецк", "в Липецке", 9, "Липецкая область"),
    ("киров", "kirov", "Киров", "в Кирове", 46, "Кировская область"),
    ("чебоксары", "cheboksary", "Чебоксары", "в Чебоксарах", 45, "Чувашская Республика"),
    ("тула", "tula", "Тула", "в Туле", 15, "Тульская область"),
    ("калининград", "kaliningrad", "Калининград", "в Калининграде", 22, "Калининградская область"),
    ("курск", "kursk", "Курск", "в Курске", 192, "Курская область"),
    ("белгород", "belgorod", "Белгород", "в Белгороде", 4, "Белгородская область"),
    ("ставрополь", "stavropol", "Ставрополь", "в Ставрополе", 36, "Ставропольский край"),
    ("сочи", "sochi", "Сочи", "в Сочи", 239, "Краснодарский край"),
    ("тверь", "tver", "Тверь", "в Твери", 14, "Тверская область"),
    ("магнитогорск", "magnitogorsk", "Магнитогорск", "в Магнитогорске", 235, "Челябинская область"),
    ("сургут", "surgut", "Сургут", "в Сургуте", 973, "Ханты-Мансийский АО"),
    ("архангельск", "arkhangelsk", "Архангельск", "в Архангельске", 20, "Архангельская область"),
    ("мурманск", "murmansk", "Мурманск", "в Мурманске", 23, "Мурманская область"),
    ("чита", "chita", "Чита", "в Чите", 68, "Забайкальский край"),
]

PASSENGER_MODELS = [
    ("киа рио", "kia/rio"),
    ("хендай солярис", "hyundai/solaris"),
    ("лада веста", "lada/vesta"),
    ("джили монжаро", "geely/monjaro"),
    ("чери тигго 7 про", "chery/tiggo-7-pro"),
    ("хавал джолион", "haval/jolion"),
    ("тойота камри", "toyota/camry"),
    ("бмв х5 г05", "bmw/x5-g05"),
    ("фольксваген поло", "vw/polo"),
    ("шкода октавия", "skoda/octavia"),
]

PASSENGER_PARTS = [
    ("тормозные колодки", "tormoznye-kolodki"),
    ("тормозные диски", "tormoznye-diski"),
    ("масляный фильтр", "maslyanyj-filtr"),
    ("комплект то", "komplekt-to"),
    ("амортизаторы", "amortizatory"),
    ("ступица передняя", "stupitsa-podshipnik"),
]

TRUCK_LCV_MODELS = [
    ("ситрак с7н", "sitrak/c7h"),
    ("камаз 54901", "kamaz/54901"),
    ("шакман х3000", "shacman/x3000"),
    ("газель некст", "gazel/next"),
    ("вольво фш", "volvo/fh"),
]

TRUCK_PARTS = [
    "патрон осушителя воздуха",
    "колодки оси saf",
    "пневморессора",
    "фильтр масляный",
    "топливный сепаратор",
]

MOTO_BRANDS = ["хонда cbr600rr", "ямаха mt 07", "бмв r1250gs", "мотозапчасти"]
MOTO_PARTS = ["тормозные колодки", "цепь 525", "масляный фильтр"]

OEM_ARTICLES = [
    "26300-35505",
    "58101-H0A10",
    "34116887397",
    "34116889570",
    "4329012232",
    "3057008500",
    "LF17356",
    "FS19925",
    "06455-MEL-D22",
]

NEGATIVE_WORDS = [
    "своими руками",
    "видео",
    "форум",
    "чертеж",
    "драйв2",
    "отзывы",
    "как поменять",
    "книга",
    "скачать",
]

# Core regional distribution probes (6 calls total -> ranks all 50 cities by real demand)
REGION_PROBE_PHRASES: List[Tuple[str, str]] = [
    ("general", "купить автозапчасти"),
    ("vin", "подбор запчастей по вин"),
    ("truck", "грузовые запчасти"),
    ("b2b", "автозапчасти оптом"),
    ("contract", "контрактные запчасти"),
    ("moto", "мотозапчасти"),
]

# Curated 72 commercial priority masks across 8 clusters (stays well below 100 req/hour Yandex Cloud quota)
PRIORITY_LIVE_MASKS: List[Tuple[str, str, str]] = [
    # 1. vin_plate_lookup (8)
    ("vin_plate_lookup", "подбор запчастей по вин", "/vin"),
    ("vin_plate_lookup", "запчасти по вин коду купить", "/vin"),
    ("vin_plate_lookup", "каталог запчастей по вин", "/vin"),
    ("vin_plate_lookup", "поиск запчастей по госномеру", "/vin"),
    ("vin_plate_lookup", "подбор запчастей по номеру кузова", "/vin"),
    ("vin_plate_lookup", "запчасти по frame номеру", "/vin"),
    ("vin_plate_lookup", "расшифровка вин кода автозапчасти", "/vin"),
    ("vin_plate_lookup", "подбор автозапчастей по стс", "/vin"),
    # 2. b2c_general (8)
    ("b2c_general", "купить автозапчасти", "/"),
    ("b2c_general", "интернет магазин автозапчастей", "/"),
    ("b2c_general", "запчасти для иномарок купить", "/"),
    ("b2c_general", "автозапчасти с доставкой", "/"),
    ("b2c_general", "купить запчасти на авто", "/"),
    ("b2c_general", "оригинальные автозапчасти купить", "/"),
    ("b2c_general", "аналоги автозапчастей подбор", "/"),
    ("b2c_general", "запчасти в рассрочку", "/"),
    # 3. b2b_sto_wholesale (8)
    ("b2b_sto_wholesale", "автозапчасти оптом", "/b2b"),
    ("b2b_sto_wholesale", "поставщики автозапчастей для сто", "/b2b"),
    ("b2b_sto_wholesale", "запчасти для автосервиса оптом", "/b2b"),
    ("b2b_sto_wholesale", "проценка запчастей онлайн", "/b2b"),
    ("b2b_sto_wholesale", "запчасти по безналу с ндс", "/b2b"),
    ("b2b_sto_wholesale", "поставщики запчастей с эдо", "/b2b"),
    ("b2b_sto_wholesale", "интеграция 1с автосервис запчасти", "/b2b"),
    ("b2b_sto_wholesale", "запчасти для автопарков оптом", "/b2b"),
    # 4. truck_commercial (12)
    ("truck_commercial", "грузовые запчасти", "/[city]/gruzovye"),
    ("truck_commercial", "запчасти sitrak c7h", "/[city]/sitrak/c7h"),
    ("truck_commercial", "запчасти shacman x3000", "/[city]/shacman/x3000"),
    ("truck_commercial", "запчасти камаз 54901", "/[city]/kamaz/54901"),
    ("truck_commercial", "запчасти газель некст", "/[city]/gazel/next"),
    ("truck_commercial", "запчасти volvo fh", "/[city]/gruzovye"),
    ("truck_commercial", "запчасти для полуприцепов saf", "/[city]/gruzovye"),
    ("truck_commercial", "запчасти wabco купить", "/[city]/gruzovye"),
    ("truck_commercial", "запчасти knorr bremse", "/[city]/gruzovye"),
    ("truck_commercial", "запчасти для китайских грузовиков", "/[city]/gruzovye"),
    ("truck_commercial", "запчасти cummins isf 2.8", "/[city]/gazel/next"),
    ("truck_commercial", "запчасти на тягачи", "/[city]/gruzovye"),
    # 5. model_category (12)
    ("model_category", "запчасти киа рио", "/[city]/kia/rio"),
    ("model_category", "запчасти хендай солярис", "/[city]/hyundai/solaris"),
    ("model_category", "запчасти лада веста", "/[city]/lada/vesta"),
    ("model_category", "запчасти джили монжаро", "/[city]/geely/monjaro"),
    ("model_category", "запчасти чери тигго 7 про", "/[city]/chery/tiggo-7-pro"),
    ("model_category", "запчасти хавал джолион", "/[city]/haval/jolion"),
    ("model_category", "запчасти тойота камри", "/[city]/toyota/camry"),
    ("model_category", "запчасти бмв х5", "/[city]/bmw/x5-g05"),
    ("model_category", "запчасти фольксваген поло", "/[city]/vw/polo"),
    ("model_category", "запчасти шкода октавия", "/[city]/skoda/octavia"),
    ("model_category", "запчасти чанган", "/[city]"),
    ("model_category", "запчасти омода с5", "/[city]"),
    # 6. model_part_node (10)
    ("model_part_node", "тормозные колодки купить", "/[city]/kia/rio/tormoznye-kolodki"),
    ("model_part_node", "тормозные диски купить", "/[city]/kia/rio/tormoznye-diski"),
    ("model_part_node", "масляный фильтр купить", "/[city]/kia/rio/maslyanyj-filtr"),
    ("model_part_node", "комплект фильтров для то", "/[city]/kia/rio/komplekt-to"),
    ("model_part_node", "амортизаторы купить", "/[city]/kia/rio/amortizatory"),
    ("model_part_node", "ступица подшипник купить", "/[city]/kia/rio/stupitsa-podshipnik"),
    ("model_part_node", "ремень грм комплект купить", "/[city]"),
    ("model_part_node", "сцепление комплект купить", "/[city]"),
    ("model_part_node", "свечи зажигания купить", "/[city]"),
    ("model_part_node", "радиатор охлаждения купить", "/[city]"),
    # 7. contract_and_moto (8)
    ("contract_and_moto", "контрактные запчасти купить", "/[city]/kontraktnye"),
    ("contract_and_moto", "бу запчасти с разборки", "/[city]/kontraktnye"),
    ("contract_and_moto", "контрактный двигатель купить", "/[city]/kontraktnye"),
    ("contract_and_moto", "контрактная акпп купить", "/[city]/kontraktnye"),
    ("contract_and_moto", "мотозапчасти купить", "/[city]/moto"),
    ("contract_and_moto", "запчасти для мотоциклов", "/[city]/moto"),
    ("contract_and_moto", "цепь и звезды на мотоцикл", "/[city]/moto"),
    ("contract_and_moto", "тормозные колодки на мотоцикл", "/[city]/moto"),
    # 8. oem_article (6)
    ("oem_article", "26300-35505", "/oem/26300-35505"),
    ("oem_article", "58101-H0A10", "/oem/58101-H0A10"),
    ("oem_article", "34116887397", "/oem/34116887397"),
    ("oem_article", "4329012232", "/oem/4329012232"),
    ("oem_article", "LF17356", "/oem/LF17356"),
    ("oem_article", "3057008500", "/oem/3057008500"),
]


class QuotaPerHourExceeded(RuntimeError):
    """Raised when Yandex Cloud Wordstat hourly limit (100 req/h) is reached."""


def _load_yandex_credentials() -> Tuple[str, str]:
    """Load Yandex Cloud API key and folder ID safely without printing secrets."""
    load_dotenv(ROOT / ".env", override=False)

    api_key = (os.getenv("YANDEX_CLOUD_API_KEY") or os.getenv("YC_API_KEY") or "").strip()
    folder_id = (os.getenv("YANDEX_FOLDER_ID") or os.getenv("YC_FOLDER_ID") or "").strip()
    if not api_key or not folder_id:
        raise RuntimeError(
            "Yandex Cloud credentials not found in .env or fallback env file"
        )
    return api_key, folder_id


def _exact_op(phrase: str) -> str:
    tokens = [t.strip() for t in phrase.split() if t.strip()]
    return '"%s"' % " ".join("!" + t for t in tokens)


def generate_masks() -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []

    for cluster, phrase, route_tpl in PRIORITY_LIVE_MASKS:
        rows.append(
            {
                "cluster": cluster,
                "mask_base": phrase,
                "mask_exact_operator": _exact_op(phrase),
                "target_route_template": route_tpl,
                "intent": "priority_live_probe",
                "priority": "P0",
            }
        )

    # Geo commercial masks across all 50 cities (300 geo masks)
    for city_ru, city_slug, _, _, _, _ in CITIES_50:
        for tpl, route_suffix in (
            ("купить автозапчасти %s", ""),
            ("магазин запчастей %s доставка", ""),
            ("грузовые запчасти %s", "/gruzovye"),
            ("запчасти для сто оптом %s", "/b2b-sto"),
            ("контрактные запчасти %s с гарантией", "/kontraktnye"),
            ("мотозапчасти %s купить", "/moto"),
        ):
            phrase = tpl % city_ru
            rows.append(
                {
                    "cluster": "geo_city_hub",
                    "mask_base": phrase,
                    "mask_exact_operator": _exact_op(phrase),
                    "target_route_template": "/%s%s" % (city_slug, route_suffix),
                    "intent": "geo_commercial",
                    "priority": "P0",
                }
            )

    # Brand + Model + Part matrix
    for model_ru, model_slug in PASSENGER_MODELS:
        for part_ru, part_slug in PASSENGER_PARTS:
            phrase = "%s %s купить" % (part_ru, model_ru)
            rows.append(
                {
                    "cluster": "model_part_node",
                    "mask_base": phrase,
                    "mask_exact_operator": _exact_op(phrase),
                    "target_route_template": "/[city]/%s/%s" % (model_slug, part_slug),
                    "intent": "transactional_part",
                    "priority": "P1",
                }
            )

    for tr_ru, tr_slug in TRUCK_LCV_MODELS:
        for tp in TRUCK_PARTS:
            phrase = "%s %s" % (tp, tr_ru)
            rows.append(
                {
                    "cluster": "truck_commercial",
                    "mask_base": phrase,
                    "mask_exact_operator": _exact_op(phrase),
                    "target_route_template": "/[city]/%s" % tr_slug,
                    "intent": "b2b_fleet",
                    "priority": "P0",
                }
            )

    for m_ru in MOTO_BRANDS:
        for mp in MOTO_PARTS:
            phrase = "%s %s" % (mp, m_ru)
            rows.append(
                {
                    "cluster": "moto_parts",
                    "mask_base": phrase,
                    "mask_exact_operator": _exact_op(phrase),
                    "target_route_template": "/[city]/moto",
                    "intent": "moto_commercial",
                    "priority": "P1",
                }
            )

    return rows


def export_csv() -> Path:
    rows = generate_masks()
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "cluster",
                "mask_base",
                "mask_exact_operator",
                "target_route_template",
                "intent",
                "priority",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    return OUTPUT_CSV


async def _wordstat_post(
    client: httpx.AsyncClient,
    endpoint: str,
    payload: Dict[str, Any],
    api_key: str,
    folder_id: str,
    retries: int = 5,
) -> Dict[str, Any]:
    body = dict(payload)
    body["folderId"] = folder_id
    headers = {
        "Authorization": "Api-Key %s" % api_key,
        "Content-Type": "application/json",
    }
    url = "%s/%s" % (API_BASE, endpoint)

    for attempt in range(retries):
        resp = await client.post(url, headers=headers, json=body)
        if resp.status_code == 200:
            await asyncio.sleep(0.36)
            return resp.json()
        if resp.status_code in (401, 403):
            raise RuntimeError("AUTH_ERROR HTTP %d on %s" % (resp.status_code, endpoint))
        if resp.status_code == 429:
            txt = resp.text[:250]
            if "PerHour" in txt or "hour" in txt.lower():
                raise QuotaPerHourExceeded("Hourly Wordstat API quota exceeded: %s" % txt)
            await asyncio.sleep(min(25.0, 2.0 ** (attempt + 1)))
            continue
        if resp.status_code in (500, 502, 503, 504):
            await asyncio.sleep(min(20.0, 1.5 * (2 ** attempt)))
            continue
        raise RuntimeError(
            "HTTP %d on %s (%s): %s" % (resp.status_code, endpoint, payload.get("phrase", ""), resp.text[:200])
        )
    raise RuntimeError("Failed after %d attempts on %s" % (retries, endpoint))


def _norm_label(text: str) -> str:
    return (
        text.lower()
        .replace("ё", "е")
        .replace("г. ", "")
        .replace("-", " ")
        .strip()
    )


async def collect_live_wordstat() -> None:
    api_key, folder_id = _load_yandex_credentials()
    (ROOT / "backend" / "data").mkdir(parents=True, exist_ok=True)

    async with httpx.AsyncClient(timeout=25.0, trust_env=False) as client:
        # 1. Regions tree (1 request)
        print("[1/3] Fetching Yandex Wordstat regions tree...", flush=True)
        tree = await _wordstat_post(client, "getRegionsTree", {}, api_key, folder_id)
        id_map: Dict[int, Tuple[str, str]] = {}
        label_to_ids: Dict[str, List[int]] = {}

        def walk(nodes: List[Dict[str, Any]], parent: str = "") -> None:
            for node in nodes:
                try:
                    rid = int(node.get("id"))
                except (TypeError, ValueError):
                    continue
                lbl = str(node.get("label") or "").strip()
                id_map[rid] = (lbl, parent)
                nkey = _norm_label(lbl)
                label_to_ids.setdefault(nkey, []).append(rid)
                walk(node.get("children") or [], lbl)

        walk(tree.get("regions") or [])
        print("  Loaded %d regions from getRegionsTree" % len(id_map), flush=True)

        # 2. Regional distribution for 6 core probes
        existing_probes: set = set()
        region_rows: List[Dict[str, Any]] = []
        if REGIONS_RAW_CSV.is_file():
            with REGIONS_RAW_CSV.open("r", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    existing_probes.add(r["probe_key"])
                    region_rows.append(r)

        print("[2/3] Fetching regional distribution (%d probes)..." % len(REGION_PROBE_PHRASES), flush=True)
        for probe_key, phrase in REGION_PROBE_PHRASES:
            if probe_key in existing_probes:
                continue
            data = await _wordstat_post(
                client,
                "regions",
                {"phrase": phrase, "regionType": "REGION_TYPE_ALL", "devices": ["DEVICE_ALL"]},
                api_key,
                folder_id,
            )
            results = data.get("results") or []
            for it in results:
                raw_rid = it.get("region") or it.get("regionId") or it.get("region_id") or it.get("id")
                try:
                    rid = int(raw_rid)
                except (TypeError, ValueError):
                    continue
                lbl, parent_lbl = id_map.get(rid, (str(it.get("label") or ""), ""))
                cnt = int(it.get("count") or 0)
                share = float(it.get("share") or 0.0)
                aff = float(it.get("affinityIndex") if "affinityIndex" in it else (it.get("affinity_index") or 0.0))
                region_rows.append(
                    {
                        "probe_key": probe_key,
                        "phrase": phrase,
                        "region_id": rid,
                        "region_name": lbl,
                        "parent_name": parent_lbl,
                        "count": cnt,
                        "share": round(share, 6),
                        "affinity_index": round(aff, 2),
                    }
                )
            print("  Region probe '%s': %d region rows" % (phrase, len(results)), flush=True)

        with REGIONS_RAW_CSV.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(
                fh,
                fieldnames=[
                    "probe_key",
                    "phrase",
                    "region_id",
                    "region_name",
                    "parent_name",
                    "count",
                    "share",
                    "affinity_index",
                ],
            )
            writer.writeheader()
            writer.writerows(region_rows)

        # Build 50-city priority table from region_rows
        by_region_probe: Dict[Tuple[int, str], Tuple[int, float]] = {}
        for rr in region_rows:
            rid = int(rr["region_id"])
            pkey = rr["probe_key"]
            by_region_probe[(rid, pkey)] = (int(rr["count"]), float(rr["affinity_index"]))

        city_priority_rows: List[Dict[str, Any]] = []
        for _, slug, name, in_city, default_rid, parent_hint in CITIES_50:
            norm_name = _norm_label(name)
            matched_rid = default_rid
            # Verify whether default_rid has data in Wordstat /regions
            if (default_rid, "general") not in by_region_probe:
                for cand_rid in label_to_ids.get(norm_name, []):
                    if (cand_rid, "general") in by_region_probe:
                        matched_rid = cand_rid
                        break

            # Special handling: Moscow (213) vs Moscow + Oblast (1) -> prefer city (213) if present else 1
            scope_note = "city"
            if (matched_rid, "general") not in by_region_probe:
                # Fallback to parent region if sub-city not itemized in /regions
                parent_rids = label_to_ids.get(_norm_label(parent_hint), [])
                for prid in parent_rids:
                    if (prid, "general") in by_region_probe:
                        matched_rid = prid
                        scope_note = "region_fallback:%s" % parent_hint
                        break

            gen_cnt, gen_aff = by_region_probe.get((matched_rid, "general"), (0, 0.0))
            vin_cnt, vin_aff = by_region_probe.get((matched_rid, "vin"), (0, 0.0))
            trk_cnt, trk_aff = by_region_probe.get((matched_rid, "truck"), (0, 0.0))
            b2b_cnt, b2b_aff = by_region_probe.get((matched_rid, "b2b"), (0, 0.0))
            con_cnt, con_aff = by_region_probe.get((matched_rid, "contract"), (0, 0.0))
            mot_cnt, mot_aff = by_region_probe.get((matched_rid, "moto"), (0, 0.0))

            composite = gen_cnt + vin_cnt + trk_cnt + b2b_cnt + con_cnt + mot_cnt
            affs = [a for a in (gen_aff, vin_aff, trk_aff, b2b_aff) if a > 0]
            avg_aff = round(sum(affs) / len(affs), 1) if affs else 100.0

            city_priority_rows.append(
                {
                    "rank": 0,
                    "slug": slug,
                    "name": name,
                    "in_city": in_city,
                    "yandex_region_id": matched_rid,
                    "scope_note": scope_note,
                    "total_demand": composite,
                    "general_count": gen_cnt,
                    "vin_count": vin_cnt,
                    "truck_count": trk_cnt,
                    "b2b_count": b2b_cnt,
                    "contract_count": con_cnt,
                    "moto_count": mot_cnt,
                    "avg_affinity_index": avg_aff,
                    "priority_tier": "Tier 3",
                    "recommended_hub_strategy": "",
                }
            )

        city_priority_rows.sort(key=lambda r: (-int(r["total_demand"]), -int(r["truck_count"]), r["name"]))
        for idx, cr in enumerate(city_priority_rows, 1):
            cr["rank"] = idx
            if idx <= 12:
                cr["priority_tier"] = "Tier 1"
                cr["recommended_hub_strategy"] = "Собственный экспресс-хаб 1.5-2 ч + Rossko/Berg/Armtek + B2B СТО"
            elif idx <= 30:
                cr["priority_tier"] = "Tier 2"
                cr["recommended_hub_strategy"] = "Партнёрский хаб + Яндекс Доставка СТО / СДЭК + фокусировка B2B/Truck"
            else:
                cr["priority_tier"] = "Tier 3"
                cr["recommended_hub_strategy"] = "Кросс-докинг от ближайшего федерального хаба (СДЭК / ТК ДЛ)"

        with CITIES_PRIORITY_CSV.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(
                fh,
                fieldnames=[
                    "rank",
                    "slug",
                    "name",
                    "in_city",
                    "yandex_region_id",
                    "scope_note",
                    "total_demand",
                    "general_count",
                    "vin_count",
                    "truck_count",
                    "b2b_count",
                    "contract_count",
                    "moto_count",
                    "avg_affinity_index",
                    "priority_tier",
                    "recommended_hub_strategy",
                ],
            )
            writer.writeheader()
            writer.writerows(city_priority_rows)
        print("  Saved 50-city priority ranking -> %s" % CITIES_PRIORITY_CSV, flush=True)

        # 3. TopRequests for PRIORITY_LIVE_MASKS
        done_masks: set = set()
        live_rows: List[Dict[str, Any]] = []
        nested_rows: List[Dict[str, Any]] = []
        if LIVE_OUTPUT_CSV.is_file():
            with LIVE_OUTPUT_CSV.open("r", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    done_masks.add(r["mask_base"])
                    live_rows.append(r)
        if NESTED_OUTPUT_CSV.is_file():
            with NESTED_OUTPUT_CSV.open("r", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    nested_rows.append(r)

        todo = [(c, m, rt) for c, m, rt in PRIORITY_LIVE_MASKS if m not in done_masks]
        print("[3/3] Fetching topRequests for %d priority masks (already done: %d)..." % (len(todo), len(done_masks)), flush=True)

        for idx, (cluster, phrase, route_tpl) in enumerate(todo, 1):
            try:
                data = await _wordstat_post(
                    client,
                    "topRequests",
                    {
                        "phrase": phrase,
                        "numPhrases": 200,
                        "regions": ["225"],
                        "devices": ["DEVICE_ALL"],
                    },
                    api_key,
                    folder_id,
                )
            except QuotaPerHourExceeded:
                print("Hourly quota reached at %d/%d masks; saving partial progress." % (idx - 1, len(todo)), flush=True)
                break

            total_count = int(data.get("totalCount") or 0)
            top_items = data.get("results") or []
            assoc_items = data.get("associations") or []
            top_preview = "; ".join(
                "%s (%s)" % (x.get("phrase"), x.get("count")) for x in top_items[:5]
            )
            live_rows.append(
                {
                    "cluster": cluster,
                    "mask_base": phrase,
                    "total_monthly_impressions": total_count,
                    "nested_count": len(top_items),
                    "top_5_nested": top_preview,
                    "target_route_template": route_tpl,
                }
            )
            for x in top_items[:40]:
                nested_rows.append(
                    {
                        "cluster": cluster,
                        "mask_base": phrase,
                        "kind": "top",
                        "phrase": x.get("phrase", ""),
                        "count": int(x.get("count") or 0),
                    }
                )
            for x in assoc_items[:15]:
                nested_rows.append(
                    {
                        "cluster": cluster,
                        "mask_base": phrase,
                        "kind": "assoc",
                        "phrase": x.get("phrase", ""),
                        "count": int(x.get("count") or 0),
                    }
                )
            if idx % 10 == 0 or idx == len(todo):
                print("  [%d/%d] %s -> %d/мес" % (idx, len(todo), phrase, total_count), flush=True)

        live_rows.sort(key=lambda r: -int(r["total_monthly_impressions"]))
        with LIVE_OUTPUT_CSV.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(
                fh,
                fieldnames=[
                    "cluster",
                    "mask_base",
                    "total_monthly_impressions",
                    "nested_count",
                    "top_5_nested",
                    "target_route_template",
                ],
            )
            writer.writeheader()
            writer.writerows(live_rows)

        with NESTED_OUTPUT_CSV.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(
                fh,
                fieldnames=["cluster", "mask_base", "kind", "phrase", "count"],
            )
            writer.writeheader()
            writer.writerows(nested_rows)

        print(
            "Done! Live masks=%d -> %s | Nested phrases=%d -> %s"
            % (len(live_rows), LIVE_OUTPUT_CSV, len(nested_rows), NESTED_OUTPUT_CSV),
            flush=True,
        )


if __name__ == "__main__":
    out = export_csv()
    total = len(generate_masks())
    print("Generated %d combinatorial Yandex Wordstat masks (50 cities) -> %s" % (total, out))
    print("Negative keywords: %s" % ", ".join("-" + w for w in NEGATIVE_WORDS))
    if "--fetch-live" in sys.argv:
        try:
            asyncio.run(collect_live_wordstat())
        except Exception as exc:
            print("Live Wordstat fetch error: %s" % exc)
            sys.exit(1)
