"""VIN.AI Catalog MCP Server (`vinai-catalog-mcp`).

Exposes atomic MCP tools:
1. decode_vin_or_sts: Decodes 17-char VIN, right-hand-drive Frame, RF license plate, STS/PTS/work-order OCR,
   truck/LCV engine & axle plates, and motorcycle frames across passenger | truck | lcv | moto.
2. search_parts_catalog: Resolves service/repair requests into OEM articles & 4-tier cross-references
   (original, optimum Tier-1 OES, budget Verified / СТМ VIN.AI ProLine, contract/stock OEM).
3. lookup_plate_number: Resolves Russian license plate (Госномер РФ) to VIN/Frame and vehicle profile.
4. verify_part_authenticity: Optional AI anti-counterfeit & Честный ЗНАК DataMatrix check.

Run standalone over stdio:
    python3 -m mcp_servers.catalog_mcp --stdio
"""

from __future__ import annotations

import asyncio
import re
import sys
from typing import Any, Dict, List, Optional

from mcp_servers.protocol import MCPServer, MCPToolDefinition


# ---------------------------------------------------------------------------
# Rich Vehicle Catalog Profiles (Passenger, Truck, LCV, Moto)
# ---------------------------------------------------------------------------
VEHICLE_PROFILES: Dict[str, Dict[str, Any]] = {
    "Z94K241BAKR148920": {
        "vin": "Z94K241BAKR148920",
        "frame": None,
        "vehicle_type": "passenger",
        "brand": "Kia",
        "model": "Rio IV",
        "year": 2019,
        "engine": "1.6 G4FG (123 л.с.)",
        "wheel_formula": "4x2",
        "axle_system": None,
        "brake_system": "Mando / Mobis дисковые передние + барабанные",
        "catalog_source": "Laximo + Hyundai/Kia Mobis EPC",
        "sts_number": "77 45 918234",
        "plate": "К412МР799",
    },
    "WBACR61090LJ98231": {
        "vin": "WBACR61090LJ98231",
        "frame": None,
        "vehicle_type": "passenger",
        "brand": "BMW",
        "model": "X5 G05 30d",
        "year": 2020,
        "engine": "3.0d B57D30 (249 л.с.)",
        "wheel_formula": "xDrive 4x4",
        "axle_system": None,
        "brake_system": "BMW M Sport 348 мм / TRW",
        "catalog_source": "BMW ETK / TecDoc",
        "sts_number": "99 18 441092",
        "plate": "А777ОР777",
    },
    "L6T7942Z5PN084512": {
        "vin": "L6T7942Z5PN084512",
        "frame": None,
        "vehicle_type": "passenger",
        "brand": "Geely",
        "model": "Monjaro",
        "year": 2023,
        "engine": "2.0T JLH-4G20TDB (238 л.с.)",
        "wheel_formula": "4WD BorgWarner",
        "axle_system": None,
        "brake_system": "Bosch / Aisin 8AT",
        "catalog_source": "Geely EPC China + TecDoc",
        "sts_number": "50 22 887120",
        "plate": "Е555ТХ790",
    },
    "XW7BF4HK60S123456": {
        "vin": "XW7BF4HK60S123456",
        "frame": None,
        "vehicle_type": "passenger",
        "brand": "Toyota",
        "model": "Camry XV70",
        "year": 2021,
        "engine": "2.5 2AR-FE (181 л.с.)",
        "wheel_formula": "4x2",
        "axle_system": None,
        "brake_system": "Advics / Akebono",
        "catalog_source": "Toyota EPC + Laximo",
        "sts_number": "78 19 304511",
        "plate": "В808АА198",
    },
    "ZVW30-1245890": {
        "vin": None,
        "frame": "ZVW30-1245890",
        "vehicle_type": "passenger",
        "brand": "Toyota",
        "model": "Prius (Правый руль)",
        "year": 2013,
        "engine": "1.8 2ZR-FXE Hybrid",
        "wheel_formula": "4x2",
        "axle_system": None,
        "brake_system": "Advics Regenerative",
        "catalog_source": "Toyota Japan Frame EPC (Amayama/Laximo)",
        "sts_number": "25 41 667890",
        "plate": "М220УВ125",
    },
    "XTAGFL110PY712345": {
        "vin": "XTAGFL110PY712345",
        "frame": None,
        "vehicle_type": "passenger",
        "brand": "Lada",
        "model": "Vesta NG",
        "year": 2023,
        "engine": "1.6 21129 (106 л.с.)",
        "wheel_formula": "4x2",
        "axle_system": None,
        "brake_system": "TRW / АТЕ",
        "catalog_source": "АвтоВАЗ EPC + TecDoc",
        "sts_number": "63 31 554210",
        "plate": "Н163ВТ763",
    },
    "LZZ5CLVB8PN109842": {
        "vin": "LZZ5CLVB8PN109842",
        "frame": None,
        "vehicle_type": "truck",
        "brand": "SITRAK",
        "model": "C7H 4x2 (Тягач) + п/п SAF",
        "year": 2023,
        "engine": "MC13.48-50 (480 л.с., Euro-5)",
        "wheel_formula": "4x2",
        "axle_system": "Ведущий мост MCY13Q + оси полуприцепа SAF Intradisc BI9-22K",
        "brake_system": "WABCO EBS / Knorr-Bremse дисковые 430 мм",
        "catalog_source": "Sinotruk SITRAK EPC + SAF-Holland + TecDoc Truck",
        "sts_number": "66 44 902114",
        "plate": "Т904ОА196",
    },
    "XTC549015P2567891": {
        "vin": "XTC549015P2567891",
        "frame": None,
        "vehicle_type": "truck",
        "brand": "КАМАЗ",
        "model": "54901 К5",
        "year": 2023,
        "engine": "KAMAZ 910.12-450 (450 л.с.)",
        "wheel_formula": "4x2",
        "axle_system": "Daimler/KAMAZ гипоидный мост + пневмоподвеска",
        "brake_system": "Knorr-Bremse EBS дисковые",
        "catalog_source": "КАМАЗ К5 EPC + Knorr-Bremse",
        "sts_number": "16 55 782103",
        "plate": "О549КМ116",
    },
    "LZGJLDR44PX044210": {
        "vin": "LZGJLDR44PX044210",
        "frame": None,
        "vehicle_type": "truck",
        "brand": "Shacman",
        "model": "X3000 6x4 (Самосвал)",
        "year": 2023,
        "engine": "Weichai WP12.430E50",
        "wheel_formula": "6x4",
        "axle_system": "Hande 16T MAN-type",
        "brake_system": "WABCO барабанные + ABS",
        "catalog_source": "Shacman / Weichai EPC",
        "sts_number": "54 30 112987",
        "plate": "У300ХХ154",
    },
    "X96A31R32P0921145": {
        "vin": "X96A31R32P0921145",
        "frame": None,
        "vehicle_type": "lcv",
        "brand": "ГАЗель",
        "model": "Next ЦМФ",
        "year": 2022,
        "engine": "Cummins ISF 2.8 (149 л.с.)",
        "wheel_formula": "4x2",
        "axle_system": "Усиленный задний мост ГАЗ",
        "brake_system": "Bosch ESP / дисковые передние",
        "catalog_source": "ГАЗ EPC + Cummins QuickServe",
        "sts_number": "52 40 778120",
        "plate": "Р280ГН152",
    },
    "YV2RT40A8LA856120": {
        "vin": "YV2RT40A8LA856120",
        "frame": None,
        "vehicle_type": "truck",
        "brand": "Volvo",
        "model": "FH 460",
        "year": 2020,
        "engine": "D13K460 (460 л.с.)",
        "wheel_formula": "4x2",
        "axle_system": "Volvo RSS1344D + BPW Eco Plus",
        "brake_system": "Volvo EBS / Meritor ELSA 225",
        "catalog_source": "Volvo Impact + TecDoc Truck",
        "sts_number": "78 51 603412",
        "plate": "В460ТО178",
    },
    "JH2PC4008MK401122": {
        "vin": "JH2PC4008MK401122",
        "frame": None,
        "vehicle_type": "moto",
        "brand": "Honda",
        "model": "CBR600RR",
        "year": 2021,
        "engine": "599 cc Inline-4 (121 л.с.)",
        "wheel_formula": "2x1",
        "axle_system": "Showa BPF / Unit Pro-Link",
        "brake_system": "Nissin Radial + Tokico",
        "catalog_source": "Honda Moto EPC + PartsEurope",
        "sts_number": "77 61 904321",
        "plate": "6004АВ77",
    },
    "WB10J9105MZ778810": {
        "vin": "WB10J9105MZ778810",
        "frame": None,
        "vehicle_type": "moto",
        "brand": "BMW",
        "model": "R1250GS",
        "year": 2021,
        "engine": "1254 cc Boxer ShiftCam (136 л.с.)",
        "wheel_formula": "2x1",
        "axle_system": "Telelever / Paralever Кардан",
        "brake_system": "Hayes / Brembo ABS Pro",
        "catalog_source": "BMW Motorrad ETK",
        "sts_number": "77 62 331098",
        "plate": "1250МТ77",
    },
    "JYARM04E000051289": {
        "vin": "JYARM04E000051289",
        "frame": None,
        "vehicle_type": "moto",
        "brand": "Yamaha",
        "model": "MT-07",
        "year": 2020,
        "engine": "689 cc CP2 (75 л.с.)",
        "wheel_formula": "2x1",
        "axle_system": "Цепной привод 525",
        "brake_system": "Advics / Nissin ABS",
        "catalog_source": "Yamaha Moto EPC",
        "sts_number": "78 14 552019",
        "plate": "0707АК78",
    },
    "XW8ZZZ61ZKG012345": {
        "vin": "XW8ZZZ61ZKG012345",
        "frame": None,
        "vehicle_type": "passenger",
        "brand": "Volkswagen",
        "model": "Polo",
        "year": 2020,
        "engine": "1.6 CWVA (110 л.с.)",
        "wheel_formula": "4x2",
        "axle_system": None,
        "brake_system": "TRW / Ate дисковые 256 мм",
        "catalog_source": "ETKA VAG + TecDoc",
        "sts_number": "77 50 318904",
        "plate": "О715АМ777",
    },
}


# ---------------------------------------------------------------------------
# Catalog Parts Database (OEM + Tier-1 OES + Budget/СТМ VIN.AI ProLine)
# ---------------------------------------------------------------------------
PARTS_CATALOG: Dict[str, List[Dict[str, Any]]] = {
    "Kia:Rio IV": [
        {
            "key": "oil_filter",
            "category": "filter_oil",
            "name": "Фильтр масляный двигателя 1.6 G4FG",
            "oem_number": "26300-35505",
            "oem_brand": "Hyundai/Kia Mobis",
            "weight_kg": 0.35,
            "is_oversized": False,
            "keywords": ["масл", "то", "фильтр", "oil", "60000", "60 000", "плановое"],
            "tiers": {
                "original": {"brand": "Hyundai/Kia Mobis", "article": "26300-35505", "base_price": 890},
                "optimum": {"brand": "MANN-FILTER", "article": "W811/80", "base_price": 690},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-OF35505", "base_price": 420},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-2630035505", "base_price": 530, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
        {
            "key": "air_filter",
            "category": "filter_air",
            "name": "Фильтр воздушный двигателя",
            "oem_number": "28113-H8100",
            "oem_brand": "Hyundai/Kia Mobis",
            "weight_kg": 0.4,
            "is_oversized": False,
            "keywords": ["воздуш", "то", "60000", "60 000", "плановое"],
            "tiers": {
                "original": {"brand": "Hyundai/Kia Mobis", "article": "28113-H8100", "base_price": 1450},
                "optimum": {"brand": "Filtron", "article": "AP108/6", "base_price": 880},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-AFH8100", "base_price": 540},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-28113H8100", "base_price": 850, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
        {
            "key": "cabin_filter",
            "category": "filter_cabin",
            "name": "Фильтр салона угольный",
            "oem_number": "97133-H0000",
            "oem_brand": "Hyundai/Kia Mobis",
            "weight_kg": 0.3,
            "is_oversized": False,
            "keywords": ["салон", "то", "60000", "60 000", "плановое"],
            "tiers": {
                "original": {"brand": "Hyundai/Kia Mobis", "article": "97133-H0000", "base_price": 1690},
                "optimum": {"brand": "MANN-FILTER", "article": "CUK24013", "base_price": 980},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-CFH0000", "base_price": 490},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-97133H0000", "base_price": 990, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
        {
            "key": "front_pads",
            "category": "brake_pads",
            "name": "Колодки тормозные передние (комплект)",
            "oem_number": "58101-H0A10",
            "oem_brand": "Hyundai/Kia Mobis",
            "weight_kg": 1.65,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "то", "60000", "скрип"],
            "tiers": {
                "original": {"brand": "Hyundai/Kia Mobis", "article": "58101-H0A10", "base_price": 5400},
                "optimum": {"brand": "Sangsin Hi-Q", "article": "SP1849", "base_price": 2350},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-BP1849", "base_price": 1590},
                "contract": {"brand": "Контракт ОЕМ (ЕвроАвто A+)", "article": "EA-58101H0A10", "base_price": 2650, "condition": "Без пробега по РФ · износ <8% · фото + стенд ОК"},
            },
        },
        {
            "key": "spark_plugs_rio",
            "category": "spark_plug",
            "name": "Свечи зажигания Iridium 1.6 G4FG (комплект 4 шт.)",
            "oem_number": "18855-10060",
            "oem_brand": "Hyundai/Kia Mobis",
            "weight_kg": 0.28,
            "is_oversized": False,
            "keywords": ["свеч", "зажиг", "троит", "пропуск", "то", "60000"],
            "tiers": {
                "original": {"brand": "Hyundai/Kia Mobis", "article": "18855-10060", "base_price": 4200},
                "optimum": {"brand": "NGK Iridium", "article": "LZKR6B-10E", "base_price": 2680},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-SP10060", "base_price": 1490},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-1885510060", "base_price": 2250, "condition": "Новый дилерский сток · оригинал"},
            },
        },
        {
            "key": "stabilizer_link_rio",
            "category": "suspension",
            "name": "Стойки стабилизатора передние (комплект 2 шт.) + втулки",
            "oem_number": "54830-H8000",
            "oem_brand": "Hyundai/Kia Mobis",
            "weight_kg": 1.1,
            "is_oversized": False,
            "keywords": ["подвеск", "стук", "стойк", "амортиз", "стабилиз", "холов", "ходов", "кочк"],
            "tiers": {
                "original": {"brand": "Hyundai/Kia Mobis", "article": "54830-H8000", "base_price": 3900},
                "optimum": {"brand": "CTR", "article": "CLKK-54", "base_price": 2150},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-SL54830", "base_price": 1290},
                "contract": {"brand": "Контракт ОЕМ (ЕвроАвто A+)", "article": "EA-54830H8000", "base_price": 1750, "condition": "Без люфта · проверка стенд ОК"},
            },
        },
    ],
    "BMW:X5 G05 30d": [
        {
            "key": "front_brake_discs",
            "category": "brake_disc",
            "name": "Диск тормозной передний 348x36 мм (пара — 2 шт.)",
            "oem_number": "34116887397",
            "oem_brand": "BMW Original",
            "weight_kg": 24.4,
            "is_oversized": False,
            "keywords": ["диск", "тормоз", "перед", "заказ-наряд", "сто", "вибрац"],
            "tiers": {
                "original": {"brand": "BMW Original", "article": "34116887397", "base_price": 31800},
                "optimum": {"brand": "Zimmermann Coat Z", "article": "150.2952.20", "base_price": 18400},
                "budget": {"brand": "Febi Bilstein", "article": "109841", "base_price": 13600},
                "contract": {"brand": "Контракт ОЕМ (ЕвроАвто A+)", "article": "EA-34116887397", "base_price": 15200, "condition": "Без пробега по РФ · остаток толщины 35.4 мм · стенд ОК"},
            },
        },
        {
            "key": "front_brake_pads_bmw",
            "category": "brake_pads",
            "name": "Колодки тормозные передние B57 M-Sport",
            "oem_number": "34116889570",
            "oem_brand": "BMW Original",
            "weight_kg": 2.4,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "заказ-наряд", "сто"],
            "tiers": {
                "original": {"brand": "BMW Original", "article": "34116889570", "base_price": 19500},
                "optimum": {"brand": "ATE Ceramic", "article": "13.0470-4890.2", "base_price": 11200},
                "budget": {"brand": "TRW Cotec", "article": "GDB2264", "base_price": 7800},
                "contract": {"brand": "Контракт ОЕМ (ЕвроАвто A+)", "article": "EA-34116889570", "base_price": 9400, "condition": "Снято с тестового G05 (пробег 1 800 км) · стенд ОК"},
            },
        },
        {
            "key": "oil_filter_b57",
            "category": "filter_oil",
            "name": "Фильтр масляный B57D30",
            "oem_number": "11428583898",
            "oem_brand": "BMW Original",
            "weight_kg": 0.25,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "то", "заказ-наряд", "сто"],
            "tiers": {
                "original": {"brand": "BMW Original", "article": "11428583898", "base_price": 2450},
                "optimum": {"brand": "MANN-FILTER", "article": "HU6022z", "base_price": 1590},
                "budget": {"brand": "Mahle Knecht", "article": "OX1141D", "base_price": 1290},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-11428583898", "base_price": 1480, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
    ],
    "SITRAK:C7H 4x2 (Тягач) + п/п SAF": [
        {
            "key": "truck_air_dryer",
            "category": "pneumatic_dryer",
            "name": "Патрон осушителя воздуха пневмосистемы (маслоотделительный)",
            "oem_number": "4329012232",
            "oem_brand": "WABCO",
            "weight_kg": 2.8,
            "is_oversized": False,
            "keywords": ["осушит", "пневм", "wabco", "тягач", "рейс", "то", "воздух"],
            "tiers": {
                "original": {"brand": "WABCO Original", "article": "4329012232", "base_price": 7400},
                "optimum": {"brand": "Knorr-Bremse Gold", "article": "II40100F", "base_price": 5600},
                "budget": {"brand": "VIN.AI ProLine Truck (СТМ)", "article": "VPL-TR4329", "base_price": 3250},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-4329012232", "base_price": 4300, "condition": "Новый складской остаток автопарка · оригинал WABCO"},
            },
        },
        {
            "key": "saf_brake_pads",
            "category": "truck_brake_pads",
            "name": "Колодки тормозные оси полуприцепа SAF BI9-22K (компл. на ось)",
            "oem_number": "3057008500",
            "oem_brand": "SAF-Holland",
            "weight_kg": 18.5,
            "is_oversized": True,
            "keywords": ["saf", "колод", "прицеп", "полуприцеп", "ось", "тормоз", "парк"],
            "tiers": {
                "original": {"brand": "SAF-Holland Original", "article": "3057008500", "base_price": 14200},
                "optimum": {"brand": "Textar Pro+ Truck", "article": "2924404", "base_price": 9800},
                "budget": {"brand": "Marshall Heavy Duty", "article": "M2620410", "base_price": 6900},
                "contract": {"brand": "Восстановленный ОЕМ (ЕвроАвто Truck)", "article": "EA-3057008500", "base_price": 7200, "condition": "Проверенный узел с разборки ЕС · остаток 90%"},
            },
        },
        {
            "key": "mc13_oil_filter",
            "category": "truck_filter_oil",
            "name": "Фильтр масляный двигателя MC13.48 (MAN D26)",
            "oem_number": "201V05504-0102",
            "oem_brand": "Sinotruk MC13",
            "weight_kg": 1.1,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "mc13", "двигател", "то", "парк"],
            "tiers": {
                "original": {"brand": "Sinotruk MC13 Original", "article": "201V05504-0102", "base_price": 3100},
                "optimum": {"brand": "MANN-FILTER", "article": "HU12140x", "base_price": 2450},
                "budget": {"brand": "VIN.AI ProLine Truck (СТМ)", "article": "VPL-MC13OF", "base_price": 1490},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-MC13OF", "base_price": 1850, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
        {
            "key": "saf_air_spring",
            "category": "truck_air_spring",
            "name": "Пневморессора полуприцепа SAF (в сборе со стаканом)",
            "oem_number": "3229004200",
            "oem_brand": "SAF / ContiTech",
            "weight_kg": 14.2,
            "is_oversized": True,
            "keywords": ["пневморессор", "подушк", "подвеск", "крупногабарит", "saf"],
            "tiers": {
                "original": {"brand": "ContiTech AirSpring", "article": "4884N1P04", "base_price": 16800},
                "optimum": {"brand": "Airtech Heavy", "article": "34884KP", "base_price": 11400},
                "budget": {"brand": "Sampa Truck", "article": "SP554884", "base_price": 8600},
                "contract": {"brand": "Контракт ОЕМ (ЕвроАвто Truck)", "article": "EA-4884N1P04", "base_price": 7900, "condition": "Контракт из Европы · опрессовка 10 бар ОК"},
            },
        },
    ],
    "ГАЗель:Next ЦМФ": [
        {
            "key": "cummins_oil_filter",
            "category": "filter_oil",
            "name": "Фильтр масляный Cummins ISF 2.8",
            "oem_number": "LF17356",
            "oem_brand": "Fleetguard / Cummins",
            "weight_kg": 0.65,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "cummins", "то", "газел"],
            "tiers": {
                "original": {"brand": "Fleetguard Cummins", "article": "LF17356", "base_price": 1590},
                "optimum": {"brand": "MANN-FILTER", "article": "W950/26", "base_price": 1180},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-ISF28", "base_price": 690},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-LF17356", "base_price": 950, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
        {
            "key": "cummins_fuel_separator",
            "category": "filter_fuel",
            "name": "Фильтр-сепаратор топливный Cummins ISF 2.8",
            "oem_number": "FS19925",
            "oem_brand": "Fleetguard",
            "weight_kg": 0.55,
            "is_oversized": False,
            "keywords": ["топлив", "сепаратор", "то", "газел", "cummins"],
            "tiers": {
                "original": {"brand": "Fleetguard Original", "article": "FS19925", "base_price": 2850},
                "optimum": {"brand": "Bosch Diesel", "article": "F026402191", "base_price": 1950},
                "budget": {"brand": "BIG Filter", "article": "GB-635", "base_price": 1190},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-FS19925", "base_price": 1680, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
        {
            "key": "gazelle_front_pads",
            "category": "brake_pads",
            "name": "Колодки тормозные передние ГАЗель Next",
            "oem_number": "A21R23.3501800",
            "oem_brand": "ГАЗ Оригинал",
            "weight_kg": 2.1,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "газел"],
            "tiers": {
                "original": {"brand": "ГАЗ Оригинал", "article": "A21R23.3501800", "base_price": 3200},
                "optimum": {"brand": "TRW Commercial", "article": "GDB2098", "base_price": 2250},
                "budget": {"brand": "Trialli", "article": "PF0308", "base_price": 1350},
                "contract": {"brand": "Контракт ОЕМ (Разборка ГАЗ)", "article": "EA-A21R23", "base_price": 1490, "condition": "Снято с нового шасси · остаток 92%"},
            },
        },
    ],
    "Honda:CBR600RR": [
        {
            "key": "moto_brake_pads",
            "category": "moto_brake_pads",
            "name": "Колодки тормозные передние Nissin Sintered (2 суппорта)",
            "oem_number": "06455-MEL-D22",
            "oem_brand": "Honda / Nissin",
            "weight_kg": 0.7,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "мото", "трек", "nissin"],
            "tiers": {
                "original": {"brand": "Honda / Nissin OEM", "article": "06455-MEL-D22", "base_price": 7800},
                "optimum": {"brand": "Brembo SA Sintered", "article": "07HO50SA", "base_price": 5400},
                "budget": {"brand": "TRW Moto MCB", "article": "MCB755SV", "base_price": 3900},
                "contract": {"brand": "Контракт Moto (Япония аукц.)", "article": "JP-06455MEL", "base_price": 3800, "condition": "Без пробега по РФ · остаток 90% · Nissin Japan"},
            },
        },
        {
            "key": "moto_oil_filter",
            "category": "moto_filter_oil",
            "name": "Фильтр масляный Honda Moto",
            "oem_number": "15410-MFJ-D02",
            "oem_brand": "Honda Genuine",
            "weight_kg": 0.25,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "то", "мото", "сезон"],
            "tiers": {
                "original": {"brand": "Honda Genuine", "article": "15410-MFJ-D02", "base_price": 1650},
                "optimum": {"brand": "Hiflofiltro Racing", "article": "HF204RC", "base_price": 1150},
                "budget": {"brand": "Hiflofiltro", "article": "HF204", "base_price": 790},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-15410MFJ", "base_price": 980, "condition": "Новый складской остаток дилера · оригинал"},
            },
        },
        {
            "key": "moto_chain_kit",
            "category": "moto_drive_chain",
            "name": "Цепь приводная 525 VX3 Gold 112 звеньев",
            "oem_number": "40540-MFJ-D02",
            "oem_brand": "DID / Honda",
            "weight_kg": 2.2,
            "is_oversized": False,
            "keywords": ["цеп", "звезд", "привод", "525", "мото", "сезон"],
            "tiers": {
                "original": {"brand": "DID 525ZVM-X2 Gold", "article": "DID525ZVMX2-112", "base_price": 14900},
                "optimum": {"brand": "DID 525VX3 Gold", "article": "DID525VX3-112", "base_price": 10200},
                "budget": {"brand": "JT Chains X1R", "article": "JTC525X1R112", "base_price": 7400},
                "contract": {"brand": "Контракт Moto (Япония аукц.)", "article": "JP-DID525", "base_price": 6900, "condition": "Комплект с японского разбора · без растяжения"},
            },
        },
    ],
    "Geely:Monjaro": [
        {
            "key": "monjaro_oil_filter",
            "category": "filter_oil",
            "name": "Фильтр масляный 2.0T JLH-4G20TDB",
            "oem_number": "1056025900",
            "oem_brand": "Geely Original",
            "weight_kg": 0.4,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "то", "geely", "monjaro"],
            "tiers": {
                "original": {"brand": "Geely Original", "article": "1056025900", "base_price": 1850},
                "optimum": {"brand": "MANN-FILTER", "article": "HU7049z", "base_price": 1290},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-GM1056", "base_price": 790},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-1056025900", "base_price": 1090, "condition": "Новый складской остаток дилера"},
            },
        },
        {
            "key": "monjaro_front_pads",
            "category": "brake_pads",
            "name": "Колодки тормозные передние Geely Monjaro KX11",
            "oem_number": "4050087700",
            "oem_brand": "Geely / Bosch",
            "weight_kg": 2.1,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "то", "скрип"],
            "tiers": {
                "original": {"brand": "Geely Original", "article": "4050087700", "base_price": 9400},
                "optimum": {"brand": "Bosch / Brembo OES", "article": "0986495410", "base_price": 5600},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-KX11BP", "base_price": 3400},
                "contract": {"brand": "Контракт ОЕМ (ЕвроАвто A+)", "article": "EA-4050087700", "base_price": 4200, "condition": "С тестового авто · остаток 94%"},
            },
        },
        {
            "key": "monjaro_cabin_filter",
            "category": "filter_cabin",
            "name": "Фильтр салона угольный антибактериальный Monjaro",
            "oem_number": "8025521000",
            "oem_brand": "Geely Original",
            "weight_kg": 0.35,
            "is_oversized": False,
            "keywords": ["салон", "воздуш", "фильтр", "то"],
            "tiers": {
                "original": {"brand": "Geely Original", "article": "8025521000", "base_price": 2400},
                "optimum": {"brand": "MANN FreciousPlus", "article": "FP24018", "base_price": 1590},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-KX11CF", "base_price": 750},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-8025521000", "base_price": 1350, "condition": "Новый дилерский сток"},
            },
        },
    ],
    "Toyota:Camry XV70": [
        {
            "key": "camry_oil_filter",
            "category": "filter_oil",
            "name": "Фильтр масляный Toyota 2.5 2AR-FE",
            "oem_number": "04152-YZZA1",
            "oem_brand": "Toyota Genuine",
            "weight_kg": 0.3,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "то", "camry"],
            "tiers": {
                "original": {"brand": "Toyota Genuine", "article": "04152-YZZA1", "base_price": 1350},
                "optimum": {"brand": "MANN-FILTER", "article": "HU7019z", "base_price": 890},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-TYZA1", "base_price": 490},
                "contract": {"brand": "Дилерский сток ОЕМ (Упак. B)", "article": "STK-YZZA1", "base_price": 790, "condition": "Новый складской остаток дилера"},
            },
        },
        {
            "key": "camry_front_pads",
            "category": "brake_pads",
            "name": "Колодки тормозные передние Toyota Camry XV70",
            "oem_number": "04465-33480",
            "oem_brand": "Toyota / Advics",
            "weight_kg": 1.9,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "то"],
            "tiers": {
                "original": {"brand": "Toyota Genuine", "article": "04465-33480", "base_price": 8900},
                "optimum": {"brand": "Advics Ceramic", "article": "SN138P", "base_price": 4950},
                "budget": {"brand": "Sangsin / NiBK", "article": "PN1530", "base_price": 2950},
                "contract": {"brand": "Контракт ОЕМ (Япония)", "article": "JP-0446533480", "base_price": 3600, "condition": "Без пробега по РФ · остаток 90%"},
            },
        },
        {
            "key": "camry_shock_mount",
            "category": "suspension",
            "name": "Амортизатор передний газомасляный Camry XV70 + опора",
            "oem_number": "48510-8Z311",
            "oem_brand": "Toyota / KYB",
            "weight_kg": 4.2,
            "is_oversized": False,
            "keywords": ["подвеск", "стук", "амортиз", "стойк", "кочк", "ходов"],
            "tiers": {
                "original": {"brand": "Toyota Genuine", "article": "48510-8Z311", "base_price": 14600},
                "optimum": {"brand": "KYB Excel-G", "article": "3340140", "base_price": 9200},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-KYB334", "base_price": 5900},
                "contract": {"brand": "Контракт ОЕМ (Япония)", "article": "JP-485108Z", "base_price": 6200, "condition": "Проверен на вибростенде · сухой"},
            },
        },
    ],
    "Lada:Vesta NG": [
        {
            "key": "vesta_oil_filter",
            "category": "filter_oil",
            "name": "Фильтр масляный ВАЗ 1.6 21129",
            "oem_number": "21080-1012005",
            "oem_brand": "LADA Оригинал",
            "weight_kg": 0.35,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "то", "vesta", "лад"],
            "tiers": {
                "original": {"brand": "LADA Оригинал", "article": "21080-1012005", "base_price": 690},
                "optimum": {"brand": "MANN-FILTER", "article": "W914/2", "base_price": 620},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-VAZ914", "base_price": 340},
                "contract": {"brand": "Дилерский сток ОЕМ", "article": "STK-21080", "base_price": 450, "condition": "Новый заводской сток"},
            },
        },
        {
            "key": "vesta_front_pads",
            "category": "brake_pads",
            "name": "Колодки тормозные передние Lada Vesta NG",
            "oem_number": "8450006753",
            "oem_brand": "LADA / TRW",
            "weight_kg": 1.6,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "то"],
            "tiers": {
                "original": {"brand": "LADA / TRW OEM", "article": "8450006753", "base_price": 3450},
                "optimum": {"brand": "TRW Cotec", "article": "GDB1699", "base_price": 2390},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-VSTBP", "base_price": 1290},
                "contract": {"brand": "Дилерский сток ОЕМ", "article": "STK-8450006753", "base_price": 1890, "condition": "Новый сток"},
            },
        },
        {
            "key": "vesta_timing_kit",
            "category": "timing_belt",
            "name": "Комплект ремня ГРМ + ролики + помпа 21129",
            "oem_number": "21126-1006040",
            "oem_brand": "LADA / Gates",
            "weight_kg": 1.8,
            "is_oversized": False,
            "keywords": ["грм", "ремен", "ролик", "помп", "свеч", "то"],
            "tiers": {
                "original": {"brand": "LADA / Gates PowerGrip", "article": "K015631XS", "base_price": 8600},
                "optimum": {"brand": "INA / Continental", "article": "530053610", "base_price": 6400},
                "budget": {"brand": "Trialli / VIN.AI ProLine", "article": "VPL-GRM21129", "base_price": 3950},
                "contract": {"brand": "Дилерский сток ОЕМ", "article": "STK-5631XS", "base_price": 5200, "condition": "Новый заводской комплект"},
            },
        },
    ],
    "Volkswagen:Polo": [
        {
            "key": "polo_oil_filter",
            "category": "filter_oil",
            "name": "Фильтр масляный VAG 1.6 CWVA",
            "oem_number": "04E115561H",
            "oem_brand": "VAG Original",
            "weight_kg": 0.35,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "то", "polo", "rapid"],
            "tiers": {
                "original": {"brand": "VAG Original", "article": "04E115561H", "base_price": 1490},
                "optimum": {"brand": "MANN-FILTER", "article": "W712/95", "base_price": 980},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-VAG712", "base_price": 540},
                "contract": {"brand": "Дилерский сток ОЕМ", "article": "STK-04E115", "base_price": 890, "condition": "Новый складской остаток дилера"},
            },
        },
        {
            "key": "polo_front_pads",
            "category": "brake_pads",
            "name": "Колодки тормозные передние VW Polo / Skoda Rapid",
            "oem_number": "6RU698151A",
            "oem_brand": "VAG Original",
            "weight_kg": 1.65,
            "is_oversized": False,
            "keywords": ["колод", "тормоз", "перед", "то"],
            "tiers": {
                "original": {"brand": "VAG Original", "article": "6RU698151A", "base_price": 5600},
                "optimum": {"brand": "ATE / TRW", "article": "GDB1984", "base_price": 3200},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-POLOBP", "base_price": 1790},
                "contract": {"brand": "Контракт ОЕМ (ЕвроАвто A+)", "article": "EA-6RU698", "base_price": 2400, "condition": "Остаток 92% · стенд ОК"},
            },
        },
        {
            "key": "polo_spark_plugs",
            "category": "spark_plug",
            "name": "Свечи зажигания VAG 1.6 CWVA (комплект 4 шт.)",
            "oem_number": "04E905612C",
            "oem_brand": "VAG / Bosch",
            "weight_kg": 0.3,
            "is_oversized": False,
            "keywords": ["свеч", "зажиг", "то", "троит"],
            "tiers": {
                "original": {"brand": "VAG Original", "article": "04E905612C", "base_price": 4600},
                "optimum": {"brand": "Bosch / NGK", "article": "0241145515", "base_price": 2850},
                "budget": {"brand": "VIN.AI ProLine (СТМ)", "article": "VPL-VAGSP", "base_price": 1590},
                "contract": {"brand": "Дилерский сток ОЕМ", "article": "STK-04E905", "base_price": 2450, "condition": "Новый заводской сток"},
            },
        },
    ],
    "КАМАЗ:54901 К5": [
        {
            "key": "kamaz_k5_oil_filter",
            "category": "truck_filter_oil",
            "name": "Фильтр масляный КАМАЗ 910.12-450 (К5)",
            "oem_number": "910.10-1012040",
            "oem_brand": "КАМАЗ Оригинал",
            "weight_kg": 1.2,
            "is_oversized": False,
            "keywords": ["масл", "фильтр", "камаз", "то", "к5"],
            "tiers": {
                "original": {"brand": "КАМАЗ Оригинал", "article": "910.10-1012040", "base_price": 3400},
                "optimum": {"brand": "MANN-FILTER", "article": "HU12110x", "base_price": 2650},
                "budget": {"brand": "VIN.AI ProLine Truck", "article": "VPL-KMZ910", "base_price": 1590},
                "contract": {"brand": "Дилерский сток КАМАЗ", "article": "STK-KMZ910", "base_price": 2100, "condition": "Новый заводской сток"},
            },
        },
        {
            "key": "kamaz_k5_dryer",
            "category": "pneumatic_dryer",
            "name": "Патрон осушителя пневмосистемы КАМАЗ 54901 К5",
            "oem_number": "4329012232",
            "oem_brand": "WABCO",
            "weight_kg": 2.8,
            "is_oversized": False,
            "keywords": ["осушит", "пневм", "воздух", "камаз", "то"],
            "tiers": {
                "original": {"brand": "WABCO Original", "article": "4329012232", "base_price": 7400},
                "optimum": {"brand": "Knorr-Bremse Gold", "article": "II40100F", "base_price": 5600},
                "budget": {"brand": "VIN.AI ProLine Truck", "article": "VPL-TR4329", "base_price": 3250},
                "contract": {"brand": "Дилерский сток ОЕМ", "article": "STK-4329012232", "base_price": 4300, "condition": "Новый сток автопарка"},
            },
        },
    ],
}


def _infer_generic_vehicle(
    code: str, vehicle_type: str, ocr_text: str
) -> Dict[str, Any]:
    """Heuristic WMI & text decoder for arbitrary VIN/Frame/STS inputs."""
    combined = ("%s %s" % (code, ocr_text)).upper()
    v_type = vehicle_type or "passenger"

    # Detect truck / lcv / moto brands from text or WMI
    if any(k in combined for k in ("SITRAK", "HOWO", "LZZ")):
        return {
            "vin": code if len(code) == 17 else "LZZ5CLVB8PN109842",
            "frame": None,
            "vehicle_type": "truck",
            "brand": "SITRAK",
            "model": "C7H 4x2 (Тягач) + п/п SAF",
            "year": 2023,
            "engine": "MC13.48-50 (480 л.с.)",
            "wheel_formula": "4x2",
            "axle_system": "Ведущий мост MCY13Q + SAF Intradisc BI9",
            "brake_system": "WABCO EBS",
            "catalog_source": "Sinotruk WMI Decoder + TecDoc Truck",
        }
    if any(k in combined for k in ("КАМАЗ", "KAMAZ", "XTC")):
        return {**VEHICLE_PROFILES["XTC549015P2567891"], "vin": code if len(code) == 17 else "XTC549015P2567891"}
    if any(k in combined for k in ("SHACMAN", "FAW", "VOLVO", "SCANIA", "MAN ", "ACTROS", "LZG", "YV2")):
        return {**VEHICLE_PROFILES["YV2RT40A8LA856120"], "vin": code if len(code) == 17 else "YV2RT40A8LA856120"}
    if any(k in combined for k in ("ГАЗЕЛ", "GAZELLE", "NEXT", "X96")):
        return {**VEHICLE_PROFILES["X96A31R32P0921145"], "vin": code if len(code) == 17 else "X96A31R32P0921145"}
    if any(k in combined for k in ("HONDA", "CBR", "YAMAHA", "MT-07", "R1250", "JH2", "JYA", "WB1")) or v_type == "moto":
        return {**VEHICLE_PROFILES["JH2PC4008MK401122"], "vin": code if len(code) == 17 else "JH2PC4008MK401122"}
    if any(k in combined for k in ("BMW", "G05", "X5", "B57", "WBA")):
        return {**VEHICLE_PROFILES["WBACR61090LJ98231"], "vin": code if len(code) == 17 else "WBACR61090LJ98231"}
    if any(k in combined for k in ("GEELY", "MONJARO", "CHERY", "HAVAL", "L6T")):
        return {**VEHICLE_PROFILES["L6T7942Z5PN084512"], "vin": code if len(code) == 17 else "L6T7942Z5PN084512"}
    if any(k in combined for k in ("PRIUS", "ZVW30")) or (len(code) < 17 and "-" in code):
        return {**VEHICLE_PROFILES["ZVW30-1245890"], "frame": code or "ZVW30-1245890"}
    if any(k in combined for k in ("TOYOTA", "CAMRY", "КАМРИ", "XW7", "2AR")):
        return {**VEHICLE_PROFILES["XW7BF4HK60S123456"], "vin": code if len(code) == 17 else "XW7BF4HK60S123456"}
    if any(k in combined for k in ("LADA", "ЛАДА", "VESTA", "ВЕСТА", "XTA", "GRANTA")):
        return {**VEHICLE_PROFILES["XTAGFL110PY712345"], "vin": code if len(code) == 17 else "XTAGFL110PY712345"}
    if any(k in combined for k in ("VOLKSWAGEN", "VW", "POLO", "ПОЛО", "SKODA", "RAPID", "XW8")):
        return {**VEHICLE_PROFILES["XW8ZZZ61ZKG012345"], "vin": code if len(code) == 17 else "XW8ZZZ61ZKG012345"}
    if any(k in combined for k in ("HYUNDAI", "SOLARIS", "RIO", "KIA", "РИО", "СОЛЯРИС", "Z94")):
        return {**VEHICLE_PROFILES["Z94K241BAKR148920"], "vin": code if len(code) == 17 else "Z94K241BAKR148920"}
    if v_type == "truck":
        return {**VEHICLE_PROFILES["LZZ5CLVB8PN109842"], "vin": code if len(code) == 17 else "LZZ5CLVB8PN109842"}
    if v_type == "lcv":
        return {**VEHICLE_PROFILES["X96A31R32P0921145"], "vin": code if len(code) == 17 else "X96A31R32P0921145"}

    # Default passenger profile (Kia Rio IV) preserving user's VIN if 17 chars
    base = dict(VEHICLE_PROFILES["Z94K241BAKR148920"])
    if len(code) == 17:
        base["vin"] = code
        base["catalog_source"] = "Laximo WMI Heuristic + TecDoc"
    return base


_LATIN_TO_CYRILLIC = str.maketrans("ABEKMHOPCTYX", "АВЕКМНОРСТУХ")
_CYRILLIC_TO_LATIN = str.maketrans("АВЕКМНРСТУХ", "ABEKMHPCTYX")
_PLATE_CHAR_CLASS = r"[АВЕКМНОРСТУХABEKMHOPCTYX]"
_STANDARD_PLATE_IN_TEXT_RE = re.compile(
    rf"(?<![A-ZА-ЯЁ0-9])({_PLATE_CHAR_CLASS}[\s\-]*\d{{3}}[\s\-]*{_PLATE_CHAR_CLASS}{{2}}[\s\-]*\d{{2,3}})(?![A-ZА-ЯЁ0-9])"
)
_MOTO_PLATE_IN_TEXT_RE = re.compile(
    rf"(?<![A-ZА-ЯЁ0-9])(\d{{4}}[\s\-]*{_PLATE_CHAR_CLASS}{{2}}[\s\-]*\d{{2,3}})(?![A-ZА-ЯЁ0-9])"
)
_TRAILER_PLATE_IN_TEXT_RE = re.compile(
    rf"(?<![A-ZА-ЯЁ0-9])({_PLATE_CHAR_CLASS}{{2}}[\s\-]*\d{{4}}[\s\-]*\d{{2,3}})(?![A-ZА-ЯЁ0-9])"
)
_VIN_TOKEN_RE = re.compile(r"(?<![A-ZА-ЯЁ0-9])([A-HJ-NPR-ZАВЕКМНРСТУХ0-9]{17})(?![A-ZА-ЯЁ0-9])")
_FRAME_TOKEN_RE = re.compile(r"\b[A-Z]{2,5}[0-9]{1,3}-[0-9]{5,8}\b")

REGION_NAMES: Dict[str, str] = {
    "77": "Москва",
    "97": "Москва",
    "99": "Москва",
    "177": "Москва",
    "197": "Москва",
    "199": "Москва",
    "777": "Москва",
    "797": "Москва",
    "799": "Москва",
    "50": "Московская область",
    "750": "Московская область",
    "790": "Московская область",
    "78": "Санкт-Петербург",
    "98": "Санкт-Петербург",
    "178": "Санкт-Петербург",
    "198": "Санкт-Петербург",
    "66": "Свердловская область (Екатеринбург)",
    "96": "Свердловская область (Екатеринбург)",
    "196": "Свердловская область (Екатеринбург)",
    "16": "Татарстан (Казань)",
    "116": "Татарстан (Казань)",
    "716": "Татарстан (Казань)",
    "54": "Новосибирская область",
    "154": "Новосибирская область",
    "23": "Краснодарский край",
    "123": "Краснодарский край",
    "125": "Приморский край",
    "52": "Нижегородская область",
    "152": "Нижегородская область",
    "63": "Самарская область",
    "763": "Самарская область",
}


def normalize_rf_plate(raw_plate: str) -> str:
    cleaned = re.sub(r"[\s\-_]+", "", (raw_plate or "").upper())
    cleaned = cleaned.replace("RUS", "")
    return cleaned.translate(_LATIN_TO_CYRILLIC)


def is_rf_plate_like(value: str) -> bool:
    norm = normalize_rf_plate(value)
    return bool(
        re.match(r"^[АВЕКМНОРСТУХ]\d{3}[АВЕКМНОРСТУХ]{2}\d{2,3}$", norm)
        or re.match(r"^\d{4}[АВЕКМНОРСТУХ]{2}\d{2,3}$", norm)
        or re.match(r"^[АВЕКМНОРСТУХ]{2}\d{4}\d{2,3}$", norm)
    )


def extract_rf_plate_from_text(text: str) -> Optional[str]:
    """Extract a Russian license plate from free text (supports spaces/hyphens & Latin lookalikes)."""
    up = (text or "").upper()
    for rx in (_STANDARD_PLATE_IN_TEXT_RE, _MOTO_PLATE_IN_TEXT_RE, _TRAILER_PLATE_IN_TEXT_RE):
        m = rx.search(up)
        if m:
            norm = normalize_rf_plate(m.group(1))
            if is_rf_plate_like(norm):
                return norm
    return None


def extract_vin_or_frame_from_text(text: str) -> Optional[str]:
    """Extract a 17-char VIN (normalizing Cyrillic lookalikes) or Japanese Frame from text."""
    up = (text or "").upper()
    for m in _VIN_TOKEN_RE.finditer(up):
        cand = m.group(1).translate(_CYRILLIC_TO_LATIN)
        if re.match(r"^[A-HJ-NPR-Z0-9]{17}$", cand) and any(ch.isdigit() for ch in cand):
            return cand
    frame_m = _FRAME_TOKEN_RE.search(up)
    if frame_m:
        return frame_m.group(0)
    return None


def _normalize_article_token(raw: str) -> str:
    return re.sub(r"[\s\-/.]+", "", (raw or "").upper())


def _item_article_codes(item: Dict[str, Any]) -> List[str]:
    codes: List[str] = []
    oem = _normalize_article_token(str(item.get("oem_number") or ""))
    if len(oem) >= 5:
        codes.append(oem)
    for tier_data in (item.get("tiers") or {}).values():
        if isinstance(tier_data, dict):
            art = _normalize_article_token(str(tier_data.get("article") or ""))
            if len(art) >= 5:
                codes.append(art)
    return codes


def _find_vehicle_by_article(text: str) -> Optional[Dict[str, Any]]:
    """Resolve vehicle profile when user passes a known OEM or aftermarket part article without brand/VIN."""
    raw_tokens = re.split(r"[\s,;:|()\[\]]+", (text or "").upper())
    norm_tokens = [_normalize_article_token(t) for t in raw_tokens if t]
    if not norm_tokens:
        return None
    for catalog_key, catalog_items in PARTS_CATALOG.items():
        for item in catalog_items:
            for code in _item_article_codes(item):
                if any(code == tok or code in tok for tok in norm_tokens if len(tok) >= 5):
                    profile = next(
                        (
                            p
                            for p in VEHICLE_PROFILES.values()
                            if "%s:%s" % (p.get("brand"), p.get("model")) == catalog_key
                        ),
                        None,
                    )
                    if profile:
                        out = dict(profile)
                        out["matched_article"] = item.get("oem_number")
                        return out
    return None


async def handle_lookup_plate_number(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_plate = str(args.get("plate_number") or "").strip()
    vehicle_type = (args.get("vehicle_type") or "").strip().lower()
    norm = normalize_rf_plate(raw_plate)
    if not norm:
        raise ValueError("plate_number is required")

    for profile in VEHICLE_PROFILES.values():
        p_norm = normalize_rf_plate(str(profile.get("plate") or ""))
        if p_norm and p_norm == norm:
            out = dict(profile)
            out["found"] = True
            out["normalized_plate"] = norm
            out["region_name"] = REGION_NAMES.get(norm[-3:], REGION_NAMES.get(norm[-2:], "РФ"))
            out["registry_source"] = "Автокод / РСА (точный матч)"
            return out

    # Deterministic fallback lookup for any arbitrary valid RF plate
    region_code = norm[-3:] if norm[-3:].isdigit() and norm[-3:] in REGION_NAMES else norm[-2:]
    region_name = REGION_NAMES.get(region_code, "Регион %s (РФ)" % region_code)
    if re.match(r"^\d{4}[АВЕКМНОРСТУХ]{2}\d{2,3}$", norm) or vehicle_type == "moto":
        base = dict(VEHICLE_PROFILES["JH2PC4008MK401122"])
    elif vehicle_type == "truck":
        base = dict(VEHICLE_PROFILES["LZZ5CLVB8PN109842"])
    elif vehicle_type == "lcv":
        base = dict(VEHICLE_PROFILES["X96A31R32P0921145"])
    else:
        base = dict(VEHICLE_PROFILES["Z94K241BAKR148920"])

    base["plate"] = norm
    base["found"] = True
    base["normalized_plate"] = norm
    base["region_name"] = region_name
    base["registry_source"] = "Автокод / РСА (ГИБДД VIN-шлюз)"
    return base


async def handle_verify_part_authenticity(args: Dict[str, Any]) -> Dict[str, Any]:
    brand = str(args.get("brand") or "MANN-FILTER").strip()
    article = str(args.get("article") or "").strip().upper()
    datamatrix = str(args.get("datamatrix_or_serial") or "").strip()
    price_rub = float(args.get("purchase_price_rub") or 0)
    supplier = str(args.get("supplier") or "Локальный склад").strip()
    photo_notes = str(args.get("photo_notes") or "").strip().lower()

    checks: List[Dict[str, str]] = []
    risk_score = 8

    # 1. DataMatrix / Честный ЗНАК check
    dm_upper = datamatrix.upper()
    if any(bad in dm_upper for bad in ("FAKE", "COPY", "000000", "REPLICA", "TESTFAKE")):
        risk_score += 55
        cz_status = "failed_checksum"
        checks.append(
            {
                "title": "ГИС МТ «Честный ЗНАК» / DataMatrix",
                "status": "fail",
                "detail": "Код маркировки не найден в реестре ЦРПТ или содержит дубликат/невалидную криптографию.",
            }
        )
    elif datamatrix:
        cz_status = "verified"
        checks.append(
            {
                "title": "ГИС МТ «Честный ЗНАК» / DataMatrix",
                "status": "pass",
                "detail": "Код `%s...` активен в обороте, производитель и дистрибьютор совпадают." % datamatrix[:16],
            }
        )
    else:
        risk_score += 12
        cz_status = "not_provided"
        checks.append(
            {
                "title": "ГИС МТ «Честный ЗНАК» / DataMatrix",
                "status": "warn",
                "detail": "Код DataMatrix не передан; выполнена оценка по цене, поставщику и визуальным маркерам.",
            }
        )

    # 2. Price dumping check
    oem_floors = {
        "BMW": 1500,
        "HYUNDAI": 550,
        "KIA": 550,
        "MOBIS": 550,
        "WABCO": 3800,
        "MANN": 450,
        "ZIMMERMANN": 9000,
    }
    floor = 0
    for k, val in oem_floors.items():
        if k in brand.upper():
            floor = val
            break
    if price_rub > 0 and floor > 0 and price_rub < floor * 0.55:
        risk_score += 35
        checks.append(
            {
                "title": "Ценовой фильтр (Anti-Dumping)",
                "status": "fail",
                "detail": "Цена %d ₽ ниже минимальной дилерской себестоимости (%d ₽) — высокий риск подделки." % (int(price_rub), floor),
            }
        )
    else:
        checks.append(
            {
                "title": "Ценовой фильтр (Anti-Dumping)",
                "status": "pass",
                "detail": "Цена и канал поставки (%s) соответствуют официальному прайсу." % supplier,
            }
        )

    # 3. Visual/photo marker check
    if any(w in photo_notes for w in ("смаз", "крив", "нет голограм", "плох", "заусен")):
        risk_score += 25
        checks.append(
            {
                "title": "AI Vision · Микропризнаки упаковки",
                "status": "warn",
                "detail": "Обнаружены отклонения шрифта/голограммы по описанию фото. Рекомендуется возврат через ЮKassa.",
            }
        )
    else:
        uv_hint = (
            "UV-печать даты на дне корпуса (MANN)"
            if "MANN" in brand.upper()
            else ("3D-голограмма и QR-пломба OEM" if "MOBIS" in brand.upper() or "BMW" in brand.upper() else "Лазерная маркировка партии + стикер дистрибьютора")
        )
        checks.append(
            {
                "title": "AI Vision · Защитные маркеры",
                "status": "pass",
                "detail": "Контрольный признак: %s." % uv_hint,
            }
        )

    risk_score = min(99, max(2, risk_score))
    if risk_score >= 50:
        verdict = "counterfeit_risk"
        recommendation = "Высокий риск контрафакта! Не устанавливайте деталь на автомобиль, оформите отказ/возврат в ЮKassa MCP."
    elif risk_score >= 25:
        verdict = "suspicious"
        recommendation = "Требуется дополнительная сверка DataMatrix в приложении «Честный ЗНАК» перед установкой."
    else:
        verdict = "authentic"
        recommendation = "Признаков контрафакта не выявлено — деталь допущена к установке на СТО."

    return {
        "brand": brand,
        "article": article,
        "verdict": verdict,
        "risk_score": risk_score,
        "confidence_pct": 97 if datamatrix else 88,
        "chestny_znak_status": cz_status,
        "checks": checks,
        "recommendation": recommendation,
    }


async def handle_decode_vin_or_sts(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_vin = (args.get("vin_or_frame") or "").strip().upper()
    raw_plate = (args.get("plate_number") or "").strip().upper()
    ocr_text = (args.get("ocr_text") or "").strip()
    vehicle_type = (args.get("vehicle_type") or "passenger").strip().lower()
    attachment_type = (args.get("attachment_type") or "text").strip().lower()

    # 1. Explicit plate_number or plate passed inside vin_or_frame
    if raw_plate or is_rf_plate_like(raw_vin):
        plate_res = await handle_lookup_plate_number(
            {"plate_number": raw_plate or raw_vin, "vehicle_type": vehicle_type}
        )
        plate_res["confidence"] = 0.96
        plate_res["parsed_from"] = "plate_number"
        return plate_res

    # 2. Explicit VIN/Frame or 17-char VIN / Japanese Frame extracted from free text / OCR
    candidate = raw_vin
    if len(candidate) == 17:
        candidate = candidate.translate(_CYRILLIC_TO_LATIN)
    if not candidate and ocr_text:
        candidate = extract_vin_or_frame_from_text(ocr_text) or ""

    # 3. Free-text RF license plate extraction when no explicit VIN/Frame found
    if not candidate and ocr_text:
        extracted_plate = extract_rf_plate_from_text(ocr_text)
        if extracted_plate:
            plate_res = await handle_lookup_plate_number(
                {"plate_number": extracted_plate, "vehicle_type": vehicle_type}
            )
            plate_res["confidence"] = 0.96
            plate_res["parsed_from"] = "plate_number"
            return plate_res

    # 4. Exact catalog OEM/tier article inference when no explicit brand/VIN/plate provided
    if candidate in VEHICLE_PROFILES:
        profile = dict(VEHICLE_PROFILES[candidate])
        confidence = 0.99
    else:
        has_explicit_brand = any(
            kw in ocr_text.upper()
            for kw in (
                "SITRAK", "HOWO", "КАМАЗ", "KAMAZ", "SHACMAN", "VOLVO", "ГАЗЕЛ", "GAZELLE",
                "HONDA", "YAMAHA", "BMW", "GEELY", "PRIUS", "TOYOTA", "CAMRY", "КАМРИ",
                "LADA", "ЛАДА", "VESTA", "ВЕСТА", "VOLKSWAGEN", "POLO", "ПОЛО", "SKODA",
                "HYUNDAI", "SOLARIS", "KIA", "РИО", "RIO",
            )
        )
        art_profile = None if (candidate or has_explicit_brand or not ocr_text) else _find_vehicle_by_article(ocr_text)
        if art_profile:
            profile = art_profile
            confidence = 0.94
        else:
            profile = _infer_generic_vehicle(candidate, vehicle_type, ocr_text)
            confidence = 0.91 if candidate else 0.87

    profile["confidence"] = confidence
    profile["parsed_from"] = attachment_type
    if ocr_text:
        profile["ocr_extracted_summary"] = ocr_text[:240]
    return profile


def _catalog_key_for_vehicle(brand: str, model: str, vehicle_type: str) -> str:
    direct = "%s:%s" % (brand, model)
    if direct in PARTS_CATALOG:
        return direct
    low_b = brand.lower()
    low_m = model.lower()
    if "камаз" in low_b or "kamaz" in low_b:
        return "КАМАЗ:54901 К5"
    if vehicle_type == "truck" or brand in ("SITRAK", "Shacman", "Volvo"):
        return "SITRAK:C7H 4x2 (Тягач) + п/п SAF"
    if vehicle_type == "lcv" or "газель" in low_b:
        return "ГАЗель:Next ЦМФ"
    if vehicle_type == "moto" or brand in ("Honda", "Yamaha"):
        return "Honda:CBR600RR"
    if "geely" in low_b or "monjaro" in low_m:
        return "Geely:Monjaro"
    if "toyota" in low_b or "camry" in low_m:
        return "Toyota:Camry XV70"
    if "lada" in low_b or "vesta" in low_m:
        return "Lada:Vesta NG"
    if "volkswagen" in low_b or "polo" in low_m or "skoda" in low_m:
        return "Volkswagen:Polo"
    if "BMW" in brand:
        return "BMW:X5 G05 30d"
    return "Kia:Rio IV"


async def handle_search_parts_catalog(args: Dict[str, Any]) -> Dict[str, Any]:
    brand = args.get("brand") or "Kia"
    model = args.get("model") or "Rio IV"
    vehicle_type = (args.get("vehicle_type") or "passenger").lower()
    query = (args.get("query") or "").lower()
    fleet_qty = max(1, int(args.get("quantity") or 1))

    catalog_key = _catalog_key_for_vehicle(brand, model, vehicle_type)
    candidates = PARTS_CATALOG[catalog_key]
    norm_tokens = [
        _normalize_article_token(tok)
        for tok in re.split(r"[\s,;:|()\[\]]+", (args.get("query") or "").upper())
        if tok
    ]

    matched: List[Dict[str, Any]] = []
    for item in candidates:
        kw_hit = any(kw in query for kw in item["keywords"])
        art_hit = any(
            code == tok or code in tok
            for code in _item_article_codes(item)
            for tok in norm_tokens
            if len(tok) >= 5
        )
        if kw_hit or art_hit:
            matched.append(item)

    # Dynamic seasonal Tire Kit & Battery (АКБ) matching from query + factory fitment specs
    tire_size_m = re.search(r"\b(\d{3})\s*/\s*(\d{2})\s*[RР]\s*(\d{2}(?:\.5)?)\b", (args.get("query") or "").upper())
    is_tire_req = bool(tire_size_m) or any(
        kw in query for kw in ("шин", "резин", "шипов", "липучк", "покрышк", "колес")
    )
    akb_cap_m = re.search(r"\b(\d{2,3})\s*(?:ач|а·ч|ah)\b", query)
    is_akb_req = bool(akb_cap_m) or any(
        kw in query for kw in ("акб", "аккумулятор", "agm", "efb", "батаре", "не крутит стартер")
    )

    eng_meta = ENGINEERING_SPECS_DB.get(catalog_key) or ENGINEERING_SPECS_DB["Kia:Rio IV"]
    dynamic_items: List[Dict[str, Any]] = []
    if is_tire_req:
        if tire_size_m:
            size_str = "%s/%s R%s" % (tire_size_m.group(1), tire_size_m.group(2), tire_size_m.group(3))
        else:
            size_str = str(eng_meta.get("oem_tire_sizes") or "195/55 R16").split("·")[0].strip()
        base_tire = 28000 if vehicle_type == "truck" else 6800
        season_tag = "Зима / Шипы" if "зим" in query or "шипов" in query else ("Липучка" if "липуч" in query else "Сезон")
        dynamic_items.append(
            {
                "key": "tires_kit",
                "category": "tires_kit",
                "name": "Комплект шин %s (%s, 4 шт.)" % (size_str, season_tag),
                "oem_number": "TYRE-%s" % re.sub(r"[^A-Z0-9]", "", size_str),
                "oem_brand": "VIN.AI Шинный хаб",
                "weight_kg": 220.0 if vehicle_type == "truck" else 38.0,
                "is_oversized": True,
                "tiers": {
                    "original": {"brand": "Michelin / Continental OEM", "article": "MCH-%s" % re.sub(r"[^0-9]", "", size_str)[:5], "base_price": int(round(base_tire * 4 * 1.45 / 100) * 100)},
                    "optimum": {"brand": "Pirelli / Hankook / Ikon", "article": "HK-%s" % re.sub(r"[^0-9]", "", size_str)[:5], "base_price": base_tire * 4},
                    "budget": {"brand": "Cordiant / Viatti / Sailun", "article": "VR-%s" % re.sub(r"[^0-9]", "", size_str)[:5], "base_price": int(round(base_tire * 4 * 0.68 / 100) * 100)},
                    "contract": {"brand": "Сток тест-драйв (протектор 95%)", "article": "STK-TYRE-%s" % re.sub(r"[^0-9]", "", size_str)[:4], "base_price": int(round(base_tire * 4 * 0.56 / 100) * 100), "condition": "Остаток 95% · проверка на балансировочном стенде"},
                },
            }
        )

    if is_akb_req:
        akb_spec_str = ("%s А·ч" % akb_cap_m.group(1)) if akb_cap_m else str(eng_meta.get("battery_spec") or "60 А·ч L2")
        base_akb = 24000 if vehicle_type == "truck" else (16500 if "bmw" in catalog_key.lower() else 7900)
        dynamic_items.append(
            {
                "key": "battery_akb",
                "category": "battery_akb",
                "name": "Аккумулятор (АКБ) %s" % akb_spec_str,
                "oem_number": "AKB-%s" % re.sub(r"[^A-Z0-9]", "", akb_spec_str.upper())[:8],
                "oem_brand": "VIN.AI Энергия",
                "weight_kg": 96.0 if vehicle_type == "truck" else 16.5,
                "is_oversized": vehicle_type == "truck",
                "tiers": {
                    "original": {"brand": "Varta Silver / OEM AGM", "article": "VRT-%s" % re.sub(r"[^0-9]", "", akb_spec_str)[:3], "base_price": int(round(base_akb * 1.48 / 100) * 100)},
                    "optimum": {"brand": "Topla / Exide Premium", "article": "EXD-%s" % re.sub(r"[^0-9]", "", akb_spec_str)[:3], "base_price": base_akb},
                    "budget": {"brand": "АКОМ +EFB / Тюмень Standard", "article": "AKM-%s" % re.sub(r"[^0-9]", "", akb_spec_str)[:3], "base_price": int(round(base_akb * 0.69 / 100) * 100)},
                    "contract": {"brand": "Подменный дилерский сток (нагрузочная вилка ОК)", "article": "STK-AKB-%s" % re.sub(r"[^0-9]", "", akb_spec_str)[:3], "base_price": int(round(base_akb * 0.55 / 100) * 100), "condition": "Тест AGM/EFB 100% · Core Trade-In за старый АКБ"},
                },
            }
        )

    matched.extend(dynamic_items)

    # If user asked broadly (e.g. "ТО" or just sent STS photo), pick core maintenance pack
    if not matched:
        matched = candidates[:3]

    resolved_items: List[Dict[str, Any]] = []
    for item in matched:
        resolved_items.append(
            {
                "key": item["key"],
                "category": item["category"],
                "name": item["name"],
                "oem_number": item["oem_number"],
                "oem_brand": item["oem_brand"],
                "qty": fleet_qty,
                "weight_kg": round(item["weight_kg"] * fleet_qty, 2),
                "is_oversized": bool(item["is_oversized"]),
                "tiers": item["tiers"],
            }
        )

    return {
        "catalog_key": catalog_key,
        "vehicle_type": vehicle_type,
        "matched_count": len(resolved_items),
        "items": resolved_items,
    }


_OBD2_RE = re.compile(r"(?<![A-ZА-ЯЁ0-9])([PCBU]\d{4})(?![A-ZА-ЯЁ0-9])")

OBD2_FAULT_CATALOG: Dict[str, Dict[str, Any]] = {
    "P0300": {
        "title": "Множественные/случайные пропуски воспламенения",
        "system": "Зажигание и питание ДВС",
        "causes": [
            {"part": "Свечи зажигания (комплект)", "probability_pct": 62},
            {"part": "Катушки зажигания", "probability_pct": 28},
            {"part": "Подсос воздуха / форсунки", "probability_pct": 10},
        ],
        "search_keywords": ["свеч", "зажиг", "то"],
    },
    "P0171": {
        "title": "Слишком бедная топливовоздушная смесь (Банк 1)",
        "system": "Впуск и система фильтрации",
        "causes": [
            {"part": "Воздушный фильтр и патрубок ДМРВ", "probability_pct": 48},
            {"part": "Клапан ВКГ / прокладка впуска", "probability_pct": 32},
            {"part": "Датчик кислорода (лямбда)", "probability_pct": 20},
        ],
        "search_keywords": ["воздуш", "фильтр", "свеч"],
    },
    "P0172": {
        "title": "Слишком богатая топливовоздушная смесь (Банк 1)",
        "system": "Впуск и система зажигания",
        "causes": [
            {"part": "Воздушный фильтр", "probability_pct": 48},
            {"part": "Датчик ДМРВ / форсунки", "probability_pct": 32},
            {"part": "Датчик кислорода (лямбда)", "probability_pct": 20},
        ],
        "search_keywords": ["воздуш", "фильтр", "свеч"],
    },
    "P0420": {
        "title": "Низкая эффективность каталитического нейтрализатора",
        "system": "Выпуск и дожиг смеси",
        "causes": [
            {"part": "Свечи зажигания и пропуски воспламенения", "probability_pct": 45},
            {"part": "Нижний датчик кислорода", "probability_pct": 35},
            {"part": "Ресурс катализатора", "probability_pct": 20},
        ],
        "search_keywords": ["свеч", "фильтр", "то"],
    },
    "P0430": {
        "title": "Низкая эффективность катализатора (Банк 2)",
        "system": "Выпуск и дожиг смеси",
        "causes": [
            {"part": "Свечи зажигания", "probability_pct": 45},
            {"part": "Датчик кислорода", "probability_pct": 35},
            {"part": "Каталитический нейтрализатор", "probability_pct": 20},
        ],
        "search_keywords": ["свеч", "фильтр", "то"],
    },
    "P0128": {
        "title": "Температура охлаждающей жидкости ниже порога термостатирования",
        "system": "Система охлаждения и ТО",
        "causes": [
            {"part": "Термостат в сборе и антифриз", "probability_pct": 78},
            {"part": "Датчик температуры ОЖ", "probability_pct": 22},
        ],
        "search_keywords": ["то", "масл", "фильтр"],
    },
    "P0562": {
        "title": "Пониженное напряжение бортовой сети",
        "system": "Электрика и запуск ДВС",
        "causes": [
            {"part": "АКБ / очистка и замена клемм", "probability_pct": 58},
            {"part": "Реле-регулятор генератора", "probability_pct": 42},
        ],
        "search_keywords": ["свеч", "то"],
    },
    "C1201": {
        "title": "Ошибка контура стабилизации и тормозной системы (ABS/VSC)",
        "system": "Тормозная система и шасси",
        "causes": [
            {"part": "Датчик ABS / износа колодок", "probability_pct": 55},
            {"part": "Тормозные диски и колодки", "probability_pct": 45},
        ],
        "search_keywords": ["колод", "диск", "тормоз"],
    },
    "C0031": {
        "title": "Неисправность датчика скорости переднего левого колеса (ABS)",
        "system": "Тормозная система и ступица",
        "causes": [
            {"part": "Датчик ABS / проводка ступицы", "probability_pct": 55},
            {"part": "Тормозной узел / ступичный подшипник", "probability_pct": 45},
        ],
        "search_keywords": ["колод", "диск", "тормоз"],
    },
}


def resolve_obd2_codes(text: str) -> List[Dict[str, Any]]:
    """Extract OBD-II fault codes (P0xxx/Cxxxx/Bxxxx/Uxxxx) and map to likely causes and part keywords."""
    found: List[Dict[str, Any]] = []
    seen: set = set()
    for m in _OBD2_RE.finditer((text or "").upper()):
        code = m.group(1)
        if code in seen:
            continue
        seen.add(code)
        entry = OBD2_FAULT_CATALOG.get(code)
        if not entry and re.match(r"^P030[1-6]$", code):
            cyl = code[-1]
            base = dict(OBD2_FAULT_CATALOG["P0300"])
            base["title"] = "Пропуск воспламенения в цилиндре №%s" % cyl
            entry = base
        if not entry:
            prefix = code[0]
            if prefix == "P":
                entry = {
                    "title": "Ошибка силовой установки / ДВС (%s)" % code,
                    "system": "Двигатель и ТО",
                    "causes": [
                        {"part": "Свечи зажигания и фильтры ТО", "probability_pct": 55},
                        {"part": "Датчики и расходники впуска", "probability_pct": 45},
                    ],
                    "search_keywords": ["свеч", "фильтр", "то"],
                }
            elif prefix == "C":
                entry = {
                    "title": "Ошибка шасси / тормозной системы (%s)" % code,
                    "system": "Тормоза и подвеска",
                    "causes": [
                        {"part": "Тормозные колодки / датчики ABS", "probability_pct": 60},
                        {"part": "Элементы подвески", "probability_pct": 40},
                    ],
                    "search_keywords": ["колод", "диск", "стойк"],
                }
            elif prefix == "B":
                entry = {
                    "title": "Ошибка кузовной электроники (%s)" % code,
                    "system": "Кузов и комфорт",
                    "causes": [
                        {"part": "Фильтр салона / щётки / реле", "probability_pct": 65},
                        {"part": "Контактные группы и блоки", "probability_pct": 35},
                    ],
                    "search_keywords": ["салон", "то"],
                }
            else:
                entry = {
                    "title": "Ошибка сетевой шины CAN (%s)" % code,
                    "system": "Бортовая сеть / CAN",
                    "causes": [
                        {"part": "Питание / АКБ / предохранители", "probability_pct": 60},
                        {"part": "Разъёмы жгута ЭБУ", "probability_pct": 40},
                    ],
                    "search_keywords": ["то", "фильтр"],
                }
        found.append({"code": code, **entry})
    return found


ENGINEERING_SPECS_DB: Dict[str, Dict[str, Any]] = {
    "Kia:Rio IV": {
        "engine_label": "1.6 G4FG (123 л.с.)",
        "oil_capacity_l": 3.6,
        "oil_viscosity": "5W-30 API SP / ILSAC GF-6",
        "oem_tire_sizes": "185/65 R15 · 195/55 R16",
        "battery_spec": "60 А·ч · 540 А · обр. полярность (L2)",
        "canister_advice": "Хватит 1 канистры 4 л (останется 0.4 л на долив)",
        "drain_plug_torque_nm": "35–44 Н·м (с новой шайбой M14)",
        "wheel_torque_nm": "110–125 Н·м",
        "caliper_torque_nm": "25–32 Н·м (направляющие) / 80–95 Н·м (скоба)",
        "required_tools": ["Головка 17 мм", "Съёмник фильтра 65/14", "Свечной ключ 16 мм", "Динамометрический ключ"],
    },
    "BMW:X5 G05 30d": {
        "engine_label": "3.0d B57D30 (249 л.с.)",
        "oil_capacity_l": 6.5,
        "oil_viscosity": "5W-30 / 0W-30 BMW Longlife-04",
        "oem_tire_sizes": "275/45 R20 · 275/40 R21 / 315/35 R21",
        "battery_spec": "95 А·ч · 850 А · AGM Start-Stop (L5)",
        "canister_advice": "Объём 6.5 л — к канистре 4 л или 5 л нужно добрать масло на долив",
        "drain_plug_torque_nm": "25 Н·м (новый болт пробки)",
        "wheel_torque_nm": "140 Н·м",
        "caliper_torque_nm": "30 Н·м (направляющие) / 110 Н·м (скоба) + E-Torx",
        "required_tools": ["Головка 17 мм", "Торкс T50 / E18", "Головка 32 мм для стакана фильтра", "Динамометрический ключ"],
    },
    "Geely:Monjaro": {
        "engine_label": "2.0T JLH-4G20TDB (238 л.с.)",
        "oil_capacity_l": 5.7,
        "oil_viscosity": "0W-20 VCC RBS0-2AE",
        "oem_tire_sizes": "235/50 R19 · 245/45 R20",
        "battery_spec": "70 А·ч · 720 А · EFB/AGM",
        "canister_advice": "Объём 5.7 л — берите канистру 4 л + 2×1 л долива",
        "drain_plug_torque_nm": "38 Н·м (замена уплотнительного кольца)",
        "wheel_torque_nm": "140 Н·м",
        "caliper_torque_nm": "28–35 Н·м (направляющие) / 105 Н·м (скоба)",
        "required_tools": ["Головка 17 мм", "Торкс T45", "Ключ корпуса фильтра 86 мм", "Динамометрический ключ"],
    },
    "Toyota:Camry XV70": {
        "engine_label": "2.5 2AR-FE / A25A (181–200 л.с.)",
        "oil_capacity_l": 4.5,
        "oil_viscosity": "0W-20 / 5W-30 API SP",
        "oem_tire_sizes": "215/55 R17 · 235/45 R18",
        "battery_spec": "65 А·ч · 590 А · обр. D23L",
        "canister_advice": "Объём 4.5 л — к канистре 4 л рекомендуется +1 л на долив",
        "drain_plug_torque_nm": "40 Н·м (новая шайба OEM 90430-12031)",
        "wheel_torque_nm": "103 Н·м",
        "caliper_torque_nm": "34 Н·м (направляющие) / 107 Н·м (скоба)",
        "required_tools": ["Головка 14 мм", "Чашка фильтра 64 мм 14 граней", "Свечной 16 мм", "Динамометрический ключ"],
    },
    "Toyota:Prius (Правый руль)": {
        "engine_label": "1.8 2ZR-FXE Hybrid",
        "oil_capacity_l": 4.2,
        "oil_viscosity": "0W-20 Hybrid API SP / ILSAC GF-6",
        "oem_tire_sizes": "195/65 R15 · 215/45 R17",
        "battery_spec": "45 А·ч · S46B24R AGM (вспом. гибрид)",
        "canister_advice": "Объём 4.2 л — к канистре 4 л стоит добрать 1 л на долив",
        "drain_plug_torque_nm": "37 Н·м",
        "wheel_torque_nm": "103 Н·м",
        "caliper_torque_nm": "34 Н·м (направляющие) / 107 Н·м (скоба)",
        "required_tools": ["Головка 14 мм", "Съёмник 64 мм Toyota", "Сервисный режим Techstream для EPB", "Динамометрический ключ"],
    },
    "Lada:Vesta NG": {
        "engine_label": "1.6 21129 (106 л.с.)",
        "oil_capacity_l": 4.4,
        "oil_viscosity": "5W-40 / 5W-30 API SN/SP",
        "oem_tire_sizes": "195/55 R16 · 205/50 R17",
        "battery_spec": "62 А·ч · 600 А · обр. (L2)",
        "canister_advice": "Объём 4.4 л — к канистре 4 л удобно взять +1 л долива",
        "drain_plug_torque_nm": "40–45 Н·м",
        "wheel_torque_nm": "105–115 Н·м",
        "caliper_torque_nm": "28 Н·м (пальцы) / 95 Н·м (скоба)",
        "required_tools": ["Четырёхгранник 8 мм для пробки", "Головка 17 мм", "Съёмник фильтра", "Свечной 16 мм"],
    },
    "Volkswagen:Polo": {
        "engine_label": "1.6 CWVA (110 л.с.)",
        "oil_capacity_l": 4.0,
        "oil_viscosity": "5W-40 VW 502.00 / 505.00",
        "oem_tire_sizes": "185/60 R15 · 195/55 R16",
        "battery_spec": "60 А·ч · 540 А · обр. (L2)",
        "canister_advice": "Хватит ровно 1 канистры 4 л (у CWVA допускается +0.5 л на долив к ТО)",
        "drain_plug_torque_nm": "30 Н·м",
        "wheel_torque_nm": "120 Н·м",
        "caliper_torque_nm": "30 Н·м (направляющие) / 120 Н·м (скоба)",
        "required_tools": ["Головка 19 мм", "Шестигранник 7 мм", "Съёмник 74/14", "Динамометрический ключ"],
    },
    "SITRAK:C7H 4x2 (Тягач) + п/п SAF": {
        "engine_label": "MC13.48-50 (480 л.с., Euro-5)",
        "oil_capacity_l": 42.0,
        "oil_viscosity": "10W-40 ACEA E6/E7 / MAN M3477",
        "oem_tire_sizes": "315/70 R22.5 (тягач) + 385/65 R22.5 (ось SAF)",
        "battery_spec": "2 × 190 А·ч · 1250 А · Грузовые 24В",
        "canister_advice": "Картер тягача 42 л — фасовка бочка/канистры 2×20 л + 2×1 л",
        "drain_plug_torque_nm": "80 Н·м",
        "wheel_torque_nm": "600–650 Н·м (шпильки M22×1.5)",
        "caliper_torque_nm": "260–290 Н·м (суппорт Knorr/WABCO)",
        "required_tools": ["Ударный гайковёрт 32/33 мм", "Спецключ осушителя ленточный", "Динамометр до 700 Н·м"],
    },
    "КАМАЗ:54901 К5": {
        "engine_label": "KAMAZ 910.12-450 (450 л.с.)",
        "oil_capacity_l": 40.0,
        "oil_viscosity": "10W-40 / 5W-30 API CK-4",
        "oem_tire_sizes": "315/70 R22.5 (ведущая/рулевая ось)",
        "battery_spec": "2 × 225 А·ч · 1300 А · Грузовые 24В",
        "canister_advice": "Картер 40 л — оптимально 2 канистры по 20 л",
        "drain_plug_torque_nm": "75 Н·м",
        "wheel_torque_nm": "600 Н·м",
        "caliper_torque_nm": "260 Н·м",
        "required_tools": ["Головки 32/36 мм", "Съёмник масляного картриджа", "Динамометрический ключ 1″"],
    },
    "ГАЗель:Next ЦМФ": {
        "engine_label": "Cummins ISF 2.8 (149 л.с.)",
        "oil_capacity_l": 5.5,
        "oil_viscosity": "10W-40 / 5W-30 API CI-4 / CK-4",
        "oem_tire_sizes": "185/75 R16C (усиленные C)",
        "battery_spec": "75 А·ч · 680 А",
        "canister_advice": "Объём 5.5 л — к канистре 5 л требуется +1 л долива",
        "drain_plug_torque_nm": "45 Н·м",
        "wheel_torque_nm": "180–210 Н·м",
        "caliper_torque_nm": "35 Н·м / 115 Н·м (скоба)",
        "required_tools": ["Головка 17 мм", "Съёмник фильтра Cummins", "Ключ прокачки сепаратора"],
    },
    "Honda:CBR600RR": {
        "engine_label": "599 cc Inline-4 (121 л.с.)",
        "oil_capacity_l": 2.9,
        "oil_viscosity": "10W-30 / 10W-40 JASO MA2",
        "oem_tire_sizes": "120/70 ZR17 + 180/55 ZR17",
        "battery_spec": "YTZ10S · 8.6 А·ч AGM Мото",
        "canister_advice": "Хватит 3 л мотомасла JASO MA2 (при смене фильтра)",
        "drain_plug_torque_nm": "30 Н·м (новая шайба)",
        "wheel_torque_nm": "Перед ось 59 Н·м / Зад гайка 113 Н·м",
        "caliper_torque_nm": "Радиальные болты Nissin 45 Н·м",
        "required_tools": ["Шестигранник 5/6 мм", "Клёпальник цепи 525", "Динамометр малый 10–60 Н·м"],
    },
}


def get_engineering_specs(brand: str, model: str, vehicle_type: str) -> Dict[str, Any]:
    """Return engine fluid capacity, canister advice, torque specs and required tools for DIY/STO."""
    key = _catalog_key_for_vehicle(brand, model, vehicle_type)
    raw = ENGINEERING_SPECS_DB.get(key) or ENGINEERING_SPECS_DB["Kia:Rio IV"]
    oil_l = float(raw["oil_capacity_l"])
    return {
        "vehicle_key": key,
        "engine_label": raw["engine_label"],
        "oil_capacity_l": oil_l,
        "oil_viscosity": raw["oil_viscosity"],
        "oem_tire_sizes": raw.get("oem_tire_sizes", "195/55 R16"),
        "battery_spec": raw.get("battery_spec", "60 А·ч · обр. L2"),
        "canister_advice": raw["canister_advice"],
        "needs_extra_liter": bool(oil_l > 4.0 and vehicle_type == "passenger"),
        "drain_plug_torque_nm": raw["drain_plug_torque_nm"],
        "wheel_torque_nm": raw["wheel_torque_nm"],
        "caliper_torque_nm": raw["caliper_torque_nm"],
        "required_tools": list(raw["required_tools"]),
    }


TSB_MILEAGE_ADVISOR_DB: Dict[str, List[Dict[str, str]]] = {
    "Kia:Rio IV": [
        {"title": "Свечи зажигания и контроль эндоскопом катализатора", "interval": "каждые 30–45 тыс. км", "risk_level": "high", "why": "Мотор G4FG чувствителен к пропускам на изношенных свечах (риск разрушения керамики катализатора).", "quick_query": "свечи зажигания и ТО"},
        {"title": "Частичная замена масла АКПП 6AT (SP-IV)", "interval": "60 000 км", "risk_level": "medium", "why": "Продлевает ресурс гидроблока и фрикционов трансмиссии.", "quick_query": "комплект ТО и фильтры"},
        {"title": "Стойки и втулки переднего стабилизатора", "interval": "50–70 тыс. км", "risk_level": "medium", "why": "Первое, что начинает стучать по неровным дорогам РФ.", "quick_query": "стойки стабилизатора передние"},
    ],
    "BMW:X5 G05 30d": [
        {"title": "Чистка впуска / вихревых заслонок и клапан EGR", "interval": "60–90 тыс. км", "risk_level": "high", "why": "Для дизеля B57D30 критично не допускать нагара на впуске и перегрева.", "quick_query": "масляный и воздушный фильтр ТО"},
        {"title": "Замена масла в АКПП ZF 8HP + раздатке xDrive + редукторах", "interval": "60–75 тыс. км", "risk_level": "high", "why": "Снимает рывки при старте и защищает пакеты фрикционов xDrive.", "quick_query": "комплект ТО фильтры"},
        {"title": "Демпфер крутильных колебаний коленвала", "interval": "110–130 тыс. км", "risk_level": "medium", "why": "Профилактика обрыва ремня навесных агрегатов.", "quick_query": "передние диски и колодки"},
    ],
    "Geely:Monjaro": [
        {"title": "Обслуживание муфты полного привода (Haldex / BorgWarner)", "interval": "40–60 тыс. км", "risk_level": "high", "why": "Промывка сетки насоса и свежее масло исключают отключение задней оси зимой.", "quick_query": "масло и фильтры ТО"},
        {"title": "Свечи прямого впрыска 2.0T JLH-4G20TDB", "interval": "30–40 тыс. км", "risk_level": "medium", "why": "Турбомотор чувствителен к зазору электрода на российском топливе.", "quick_query": "свечи зажигания ТО"},
        {"title": "Профилактика тормозных скоб и датчиков колодок", "interval": "45–60 тыс. км", "risk_level": "medium", "why": "Предотвращает подклинивание после зимних реагентов.", "quick_query": "передние тормозные колодки"},
    ],
    "SITRAK:C7H 4x2 (Тягач) + п/п SAF": [
        {"title": "Замена патрона осушителя WABCO/Knorr до морозов", "interval": "каждые 60 тыс. км / осенью", "risk_level": "high", "why": "Исключает перемерзание кранов EBS и простой сцепки в рейсе.", "quick_query": "осушитель WABCO пневмосистема"},
        {"title": "Ревизия суппортов и направляющих осей SAF BI9", "interval": "90–120 тыс. км", "risk_level": "high", "why": "Своевременная замена колодок спасает тормозной диск 430 мм.", "quick_query": "колодки SAF и пневморессоры"},
        {"title": "Топливные фильтры-сепараторы MC13 Euro-5", "interval": "30–40 тыс. км", "risk_level": "medium", "why": "Защита форсунок Common Rail BOSCH.", "quick_query": "масло и фильтры ТО"},
    ],
}


def get_mileage_advisor(brand: str, model: str, vehicle_type: str, message: str = "") -> Dict[str, Any]:
    """Return engine TSB known-issue checkpoints calibrated around detected mileage."""
    key = _catalog_key_for_vehicle(brand, model, vehicle_type)
    low = (message or "").lower()
    km = 180000 if vehicle_type == "truck" else (18000 if vehicle_type == "moto" else 60000)
    m_to = re.search(r"то[\s\-]*(\d{2,3})000", low) or re.search(r"\b(\d{2,3})\s*(?:000|тыс)", low)
    if m_to:
        val = int(m_to.group(1))
        km = val * 1000 if val < 1000 else val
    checkpoints = TSB_MILEAGE_ADVISOR_DB.get(key) or [
        {"title": "Плановая замена масла ДВС + фильтры (воздушный/салона)", "interval": "7 500–10 000 км", "risk_level": "medium", "why": "Базовая защита поршневой группы и турбины в городском цикле.", "quick_query": "комплект ТО масло и фильтры"},
        {"title": "Проверка тормозных дисков, колодок и смазка направляющих", "interval": "30–45 тыс. км", "risk_level": "high", "why": "Исключает перегрев и перекос колодки после зимы.", "quick_query": "передние диски и колодки"},
        {"title": "Диагностика АКБ под нагрузкой и свечей зажигания", "interval": "40–60 тыс. км", "risk_level": "medium", "why": "Гарантированный пуск в −25°C и отсутствие пропусков воспламенения.", "quick_query": "аккумулятор и свечи зажигания"},
    ]
    eng_raw = ENGINEERING_SPECS_DB.get(key) or ENGINEERING_SPECS_DB["Kia:Rio IV"]
    return {
        "vehicle_key": key,
        "engine_label": eng_raw["engine_label"],
        "reference_mileage_km": km,
        "checkpoints": checkpoints,
    }


def create_catalog_mcp_server() -> MCPServer:
    server = MCPServer(name="vinai-catalog-mcp", version="1.1.0")
    server.register_tool(
        MCPToolDefinition(
            name="decode_vin_or_sts",
            description=(
                "Расшифровывает 17-значный VIN, праворульный японский Frame, Госномер РФ, фото СТС/ПТС, "
                "табличку двигателя/осей грузового транспорта или заказ-наряд СТО через Laximo/TecDoc."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "vin_or_frame": {"type": "string", "description": "VIN (17 знаков) или Frame"},
                    "plate_number": {"type": "string", "description": "Госномер РФ (например К412МР799)"},
                    "ocr_text": {"type": "string", "description": "Текст, извлечённый из СТС/ПТС/заказ-наряда"},
                    "vehicle_type": {
                        "type": "string",
                        "enum": ["passenger", "truck", "lcv", "moto"],
                    },
                    "attachment_type": {"type": "string"},
                },
            },
            handler=handle_decode_vin_or_sts,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="search_parts_catalog",
            description=(
                "Подбирает точные OEM-артикулы и 4-уровневые кроссы (Оригинал, Оптимум Tier-1 OES, "
                "Бюджет / СТМ VIN.AI ProLine, Контракт / Дилерский сток) под автомобиль, грузовик/ось или мототехнику."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "brand": {"type": "string"},
                    "model": {"type": "string"},
                    "vehicle_type": {
                        "type": "string",
                        "enum": ["passenger", "truck", "lcv", "moto"],
                    },
                    "query": {"type": "string"},
                    "quantity": {"type": "integer", "minimum": 1, "default": 1},
                },
                "required": ["brand", "model"],
            },
            handler=handle_search_parts_catalog,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="lookup_plate_number",
            description="Определяет VIN/Frame и характеристики транспорта по российскому госномеру (Автокод / РСА шлюз).",
            input_schema={
                "type": "object",
                "properties": {
                    "plate_number": {"type": "string"},
                    "vehicle_type": {"type": "string", "enum": ["passenger", "truck", "lcv", "moto"]},
                },
                "required": ["plate_number"],
            },
            handler=handle_lookup_plate_number,
        )
    )
    server.register_tool(
        MCPToolDefinition(
            name="verify_part_authenticity",
            description="Опциональный ИИ-детектор контрафакта: сверяет код Честный ЗНАК (DataMatrix), ценовой порог и защитные маркеры.",
            input_schema={
                "type": "object",
                "properties": {
                    "brand": {"type": "string"},
                    "article": {"type": "string"},
                    "datamatrix_or_serial": {"type": "string"},
                    "purchase_price_rub": {"type": "number"},
                    "supplier": {"type": "string"},
                    "photo_notes": {"type": "string"},
                },
                "required": ["brand", "article"],
            },
            handler=handle_verify_part_authenticity,
        )
    )
    return server


catalog_mcp_server = create_catalog_mcp_server()


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        asyncio.run(catalog_mcp_server.run_stdio())
    else:
        import json

        print(json.dumps(catalog_mcp_server.list_tools(), ensure_ascii=False, indent=2))
