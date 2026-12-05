"""Pre-configured 1-click Hackathon Demo Scenarios for VIN.AI."""

from __future__ import annotations

from typing import Dict

from backend.schemas import AgentChatRequest


DEMO_SCENARIOS: Dict[str, Dict[str, object]] = {
    "b2c_sts_kia_rio": {
        "id": "b2c_sts_kia_rio",
        "title": "1. B2C Легковой по фото СТС",
        "subtitle": "Kia Rio IV · ТО-60 000 + передние колодки + авто-доукомплектование",
        "badge": "B2C · Фото СТС",
        "request": AgentChatRequest(
            message="Нужен комплект для ТО-60000 и передние колодки по фото СТС",
            vehicle_type="passenger",
            profile_type="b2c",
            city="moskva",
            vin_or_frame="Z94K241BAKR148920",
            attachment_type="sts_photo",
            attachment_text="СТС 77 45 918234 | KIA RIO | VIN Z94K241BAKR148920 | 2019 | G4FG 1.6L",
            attachment_filename="sts_kia_rio_2019.jpg",
            urgency="standard",
            quantity=1,
            channel="web",
        ),
    },
    "b2b_sto_urgent_bmw": {
        "id": "b2b_sto_urgent_bmw",
        "title": "2. B2B СТО · Автозамена дефицита",
        "subtitle": "BMW X5 G05 на подъёмнике · Заказ-наряд · Дефицит OEM 9 дней -> локальный аналог за 1.6 ч",
        "badge": "B2B СТО · Автономный агент",
        "request": AgentChatRequest(
            message="Машина на подъёмнике №3, по фото заказ-наряда нужны передние диски и колодки срочно до 3 часов",
            vehicle_type="passenger",
            profile_type="b2b",
            city="moskva",
            vin_or_frame="WBACR61090LJ98231",
            attachment_type="sto_order_photo",
            attachment_text="Заказ-наряд СТО #4092 | BMW X5 G05 30d | VIN WBACR61090LJ98231 | Замена передних тормозных дисков и колодок",
            attachment_filename="zakaz_naryad_bmw_x5.jpg",
            urgency="urgent",
            quantity=1,
            channel="web",
        ),
    },
    "truck_fleet_sitrak_saf": {
        "id": "truck_fleet_sitrak_saf",
        "title": "3. Грузовой автопарк (SITRAK + SAF)",
        "subtitle": "Парк 3 тягача MC13 + оси полуприцепа SAF BI9 · Дефицит WABCO -> Knorr-Bremse + ТК + B2B-счёт",
        "badge": "Truck B2B · Крупногабарит",
        "request": AgentChatRequest(
            message="Подберите на 3 сцепки SITRAK C7H осушители WABCO, колодки на ось SAF и пневморессоры с доставкой ТК",
            vehicle_type="truck",
            profile_type="b2b",
            city="ekaterinburg",
            vin_or_frame="LZZ5CLVB8PN109842",
            attachment_type="vin_plate",
            attachment_text="Шильдик тягача SITRAK C7H VIN LZZ5CLVB8PN109842 | Двигатель MC13.48-50 | Полуприцеп оси SAF BI9-22K",
            attachment_filename="shildik_sitrak_mc13.jpg",
            urgency="urgent",
            quantity=3,
            channel="web",
        ),
    },
    "yookassa_mcp_finops": {
        "id": "yookassa_mcp_finops",
        "title": "4. ИИ-Финаналитик ЮKassa MCP",
        "subtitle": "Анализ платежей, неоплаченных счетов, доли СБП и истории возвратов через MCP ЮKassa",
        "badge": "ЮKassa MCP · FinOps + HITL",
        "request": AgentChatRequest(
            message="Проанализируй все платежи и возвраты в ЮKassa за месяц, найди неоплаченные заказы и оцени риски возвратов",
            vehicle_type="passenger",
            profile_type="b2b",
            city="moskva",
            attachment_type="text",
            urgency="standard",
            quantity=1,
            channel="web",
        ),
    },
}
