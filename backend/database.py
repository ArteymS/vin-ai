"""Dual-driver async database layer (PostgreSQL via asyncpg with automatic SQLite fallback)."""

from __future__ import annotations

import asyncio
import csv
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import BASE_DIR, settings


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ago_iso(hours: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()


class DatabaseManager:
    """Thread-safe async DB facade supporting PostgreSQL (asyncpg) and local SQLite fallback."""

    def __init__(self) -> None:
        self.driver: str = "sqlite"
        self.pg_pool: Any = None
        self._lock = asyncio.Lock()
        self._initialized = False

    async def init(self) -> None:
        if self._initialized:
            return
        async with self._lock:
            if self._initialized:
                return
            schema_sql = (BASE_DIR / "backend" / "db" / "schema.sql").read_text(encoding="utf-8")

            # Attempt PostgreSQL only if DATABASE_URL looks like postgresql://
            if settings.database_url.startswith("postgres"):
                try:
                    import asyncpg  # type: ignore

                    self.pg_pool = await asyncio.wait_for(
                        asyncpg.create_pool(dsn=settings.database_url, min_size=1, max_size=5),
                        timeout=2.5,
                    )
                    async with self.pg_pool.acquire() as conn:
                        await conn.execute(schema_sql)
                    self.driver = "postgres"
                except Exception:
                    self.pg_pool = None
                    self.driver = "sqlite"

            if self.driver == "sqlite":
                Path(settings.sqlite_path).parent.mkdir(parents=True, exist_ok=True)
                with sqlite3.connect(settings.sqlite_path) as conn:
                    conn.executescript(schema_sql)
                    conn.commit()

            await self._seed_if_empty()
            await self._seed_autopay_if_empty()
            await self._seed_tenant_if_empty()
            await self._seed_loyalty_and_csi_if_empty()
            self._initialized = True

    async def close(self) -> None:
        if self.pg_pool is not None:
            await self.pg_pool.close()
            self.pg_pool = None

    async def execute(self, sql: str, params: tuple = ()) -> None:
        await self.init()
        if self.driver == "postgres" and self.pg_pool is not None:
            pg_sql = self._to_pg_placeholders(sql)
            async with self.pg_pool.acquire() as conn:
                await conn.execute(pg_sql, *params)
        else:
            def _run() -> None:
                with sqlite3.connect(settings.sqlite_path) as conn:
                    conn.execute(sql, params)
                    conn.commit()

            await asyncio.to_thread(_run)

    async def fetch_all(self, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
        await self.init()
        if self.driver == "postgres" and self.pg_pool is not None:
            pg_sql = self._to_pg_placeholders(sql)
            async with self.pg_pool.acquire() as conn:
                rows = await conn.fetch(pg_sql, *params)
                return [dict(r) for r in rows]
        else:
            def _run() -> List[Dict[str, Any]]:
                with sqlite3.connect(settings.sqlite_path) as conn:
                    conn.row_factory = sqlite3.Row
                    cur = conn.execute(sql, params)
                    return [dict(row) for row in cur.fetchall()]

            return await asyncio.to_thread(_run)

    async def fetch_one(self, sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
        rows = await self.fetch_all(sql, params)
        return rows[0] if rows else None

    @staticmethod
    def _to_pg_placeholders(sql: str) -> str:
        idx = 0
        out = []
        for ch in sql:
            if ch == "?":
                idx += 1
                out.append("$%d" % idx)
            else:
                out.append(ch)
        return "".join(out)

    async def _seed_if_empty(self) -> None:
        existing = await self._raw_count("unified_users")
        if existing > 0:
            return

        now = _now_iso()
        demo_uid = "usr_demo_unified_01"
        sto_uid = "usr_b2b_sto_01"

        await self._raw_exec(
            """
            INSERT INTO unified_users (id, display_name, phone, email, profile_type, company_name, inn, city, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (demo_uid, "Артём Соколов", "+79991234567", "artem@vin.ai", "b2c", None, None, "moskva", now),
        )
        await self._raw_exec(
            """
            INSERT INTO unified_users (id, display_name, phone, email, profile_type, company_name, inn, city, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sto_uid,
                "СТО «ТехноБокс-М» / Парк Логистик",
                "+74957778899",
                "snab@tehnobox.ru",
                "b2b",
                "ООО «ТехноБокс Сервис»",
                "7724398120",
                "moskva",
                now,
            ),
        )

        # Link omnichannel identities to single unified_user_id
        for ch, ext_id in (("web", "web_demo_01"), ("max", "max_79991234567"), ("telegram", "tg_420091"), ("vk", "vk_881204")):
            await self._raw_exec(
                """
                INSERT INTO channel_identities (id, unified_user_id, channel, external_user_id, linked_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("cid_%s" % ch, demo_uid, ch, ext_id, now),
            )

        vehicles_seed = [
            (
                "veh_kia_rio",
                demo_uid,
                "passenger",
                "Kia",
                "Rio IV",
                2019,
                "Z94K241BAKR148920",
                "К412МР799",
                "1.6 G4FG (123 л.с.)",
                None,
                61400,
                "Личный гараж",
                json.dumps(
                    [
                        {"date": "2025-10-12", "mileage_km": 52100, "work": "Замена масла 5W-30 + фильтр Mobis", "cost_rub": 4890},
                        {"date": "2025-05-04", "mileage_km": 44800, "work": "Замена свечей NGK + фильтр салона", "cost_rub": 3950},
                    ],
                    ensure_ascii=False,
                ),
                _ago_iso(720),
            ),
            (
                "veh_bmw_x5",
                demo_uid,
                "passenger",
                "BMW",
                "X5 G05 30d",
                2020,
                "WBACR61090LJ98231",
                "А777ОР777",
                "3.0d B57D30 (249 л.с.)",
                None,
                84200,
                "Клиент СТО · Подъёмник №3",
                json.dumps(
                    [
                        {"date": "2025-11-02", "mileage_km": 78000, "work": "ТО масляное + топливный фильтр Mahle", "cost_rub": 18200},
                    ],
                    ensure_ascii=False,
                ),
                _ago_iso(480),
            ),
            (
                "veh_sitrak_c7h",
                demo_uid,
                "truck",
                "SITRAK",
                "C7H 4x2 (Тягач) + п/п SAF",
                2023,
                "LZZ5CLVB8PN109842",
                "Т904ОА196",
                "MC13.48-50 (480 л.с.)",
                "MCY13Q + оси полуприцепа SAF BI9-22K",
                214500,
                "Автопарк «УралТранс» (3 сцепки)",
                json.dumps(
                    [
                        {"date": "2025-10-28", "mileage_km": 198000, "work": "Ревизия осей SAF + замена амортизаторов", "cost_rub": 44600},
                    ],
                    ensure_ascii=False,
                ),
                _ago_iso(360),
            ),
            (
                "veh_gazelle_next",
                demo_uid,
                "lcv",
                "ГАЗель",
                "Next ЦМФ",
                2022,
                "X96A31R32P0921145",
                "Р280ГН152",
                "Cummins ISF 2.8 (149 л.с.)",
                "Усиленный задний мост ГАЗ",
                128900,
                "Городская доставка",
                json.dumps([], ensure_ascii=False),
                _ago_iso(240),
            ),
            (
                "veh_honda_cbr",
                demo_uid,
                "moto",
                "Honda",
                "CBR600RR",
                2021,
                "JH2PC4008MK401122",
                "6004АВ77",
                "599 cc Inline-4 (121 л.с.)",
                "Showa BPF / Цепь 525",
                16400,
                "Личный мотогараж",
                json.dumps([], ensure_ascii=False),
                _ago_iso(120),
            ),
        ]
        for row in vehicles_seed:
            await self._raw_exec(
                """
                INSERT INTO vehicles (
                    id, unified_user_id, vehicle_type, brand, model, year,
                    vin_or_frame, plate, engine, axle_system, mileage_km, fleet_name, history_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )

        orders_seed = [
            (
                "ORD-2026-8841",
                demo_uid,
                "telegram",
                "b2b",
                "passenger",
                "BMW X5 G05 30d (2020)",
                "moskva",
                "optimum",
                json.dumps(
                    [
                        {"name": "Диск тормозной передний Zimmermann Coat Z", "article": "150.2952.20", "qty": 2, "unit_price_rub": 15980},
                        {"name": "Колодки передние ATE Ceramic", "article": "13.0470-4890.2", "qty": 1, "unit_price_rub": 9740},
                        {"name": "Датчик износа + ATE Plastilube", "article": "ATE-03990210012", "qty": 1, "unit_price_rub": 880},
                    ],
                    ensure_ascii=False,
                ),
                42580,
                "Экспресс-курьер к подъёмнику СТО (Москва)",
                "1.6 ч",
                "in_transit",
                "yk_seed_8841",
                "sbp",
                "succeeded",
                "УПД-ЭДО-884102",
                "EXP-MSK-9041",
                _ago_iso(2),
                _ago_iso(1),
            ),
            (
                "ORD-2026-8819",
                demo_uid,
                "web",
                "b2c",
                "passenger",
                "Kia Rio IV (2019)",
                "moskva",
                "optimum",
                json.dumps(
                    [
                        {"name": "Фильтр масляный MANN-FILTER", "article": "W811/80", "qty": 1, "unit_price_rub": 790},
                        {"name": "Фильтр салона угольный MANN", "article": "CUK24013", "qty": 1, "unit_price_rub": 1120},
                        {"name": "Колодки передние Sangsin Hi-Q", "article": "SP1849", "qty": 1, "unit_price_rub": 2680},
                    ],
                    ensure_ascii=False,
                ),
                4590,
                "ПВЗ СДЭК (ул. Ленинская Слобода, 19)",
                "Доставлен",
                "delivered",
                "yk_seed_8819",
                "bank_card",
                "succeeded",
                None,
                "CDEK-14892044",
                _ago_iso(72),
                _ago_iso(48),
            ),
            (
                "ORD-2026-8802",
                demo_uid,
                "max",
                "b2b",
                "truck",
                "SITRAK C7H 4x2 + п/п SAF (парк 3 шт.)",
                "ekaterinburg",
                "optimum",
                json.dumps(
                    [
                        {"name": "Патрон осушителя Knorr-Bremse Gold", "article": "II40100F", "qty": 3, "unit_price_rub": 4930},
                        {"name": "Колодки оси SAF BI9 Textar Pro+", "article": "2924404", "qty": 3, "unit_price_rub": 8610},
                        {"name": "Пневморессора SAF Airtech Heavy", "article": "34884KP", "qty": 2, "unit_price_rub": 10020},
                    ],
                    ensure_ascii=False,
                ),
                60660,
                "ТК Деловые Линии (крупногабарит 114 кг)",
                "В пути · сегодня 18:00",
                "tk_shipping",
                "yk_seed_8802",
                "b2b_invoice",
                "succeeded",
                "УПД-ЭДО-880219",
                "DL-99102488",
                _ago_iso(18),
                _ago_iso(6),
            ),
            (
                "ORD-2026-8790",
                demo_uid,
                "vk",
                "b2c",
                "moto",
                "Honda CBR600RR (2021)",
                "spb",
                "optimum",
                json.dumps(
                    [
                        {"name": "Цепь приводная DID 525VX3 Gold", "article": "DID525VX3-112", "qty": 1, "unit_price_rub": 11630},
                        {"name": "Смазка цепи Motul C2+", "article": "MOT-102981", "qty": 1, "unit_price_rub": 1290},
                    ],
                    ensure_ascii=False,
                ),
                12920,
                "Самовывоз хаб VIN.AI (Санкт-Петербург)",
                "Готов к выдаче",
                "ready_for_pickup",
                "yk_seed_8790",
                "sbp",
                "succeeded",
                None,
                "SPB-PICK-771",
                _ago_iso(24),
                _ago_iso(12),
            ),
        ]
        for row in orders_seed:
            await self._raw_exec(
                """
                INSERT INTO orders (
                    id, unified_user_id, channel, profile_type, vehicle_type, vehicle_label,
                    city, cart_tier, items_json, total_rub, delivery_method, delivery_eta,
                    delivery_status, payment_id, payment_method, payment_status, edo_doc_number,
                    tracking_code, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )

        zero_stock_seed = [
            ("zs_1", "ekaterinburg", "truck", "4329012232", "Патрон осушителя WABCO / Knorr-Bremse MC13", 48, 5600, "Открыть мини-склад Truck (Промзона ЕКБ) + запуск СТМ VIN.AI ProLine Truck"),
            ("zs_2", "moskva", "passenger", "34116887397", "Диск тормозной передний BMW G05 348 мм", 34, 18400, "Держать страховой остаток 12 пар на хабе Москва-Юг"),
            ("zs_3", "kazan", "truck", "3057008500", "Комплект тормозных колодок оси полуприцепа SAF BI9", 29, 9800, "Локализовать 40 компл. на трассе М-7 (Казань) + СТМ ProLine Heavy"),
            ("zs_4", "novosibirsk", "passenger", "26300-35505", "Расходники ТО Kia/Hyundai/Geely (фильтры)", 72, 2450, "Запуск СТМ VIN.AI ProLine Filter Pack (маржа +34%)"),
            ("zs_5", "krasnodar", "lcv", "FS19925", "Топливный сепаратор ГАЗель Next Cummins ISF 2.8", 23, 1950, "Пополнить хаб Краснодар для логистических парков"),
        ]
        for row in zero_stock_seed:
            await self._raw_exec(
                """
                INSERT INTO zero_stock_queries (id, city, vehicle_type, oem_number, part_name, requests_count, avg_check_rub, recommended_action)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )

    async def _raw_count(self, table: str) -> int:
        if self.driver == "postgres" and self.pg_pool is not None:
            async with self.pg_pool.acquire() as conn:
                val = await conn.fetchval("SELECT COUNT(*) FROM %s" % table)
                return int(val or 0)
        with sqlite3.connect(settings.sqlite_path) as conn:
            cur = conn.execute("SELECT COUNT(*) FROM %s" % table)
            return int(cur.fetchone()[0])

    async def _raw_exec(self, sql: str, params: tuple) -> None:
        if self.driver == "postgres" and self.pg_pool is not None:
            pg_sql = self._to_pg_placeholders(sql)
            async with self.pg_pool.acquire() as conn:
                await conn.execute(pg_sql, *params)
        else:
            with sqlite3.connect(settings.sqlite_path) as conn:
                conn.execute(sql, params)
                conn.commit()

    # -----------------------------------------------------------------------
    # Domain Methods
    # -----------------------------------------------------------------------
    async def resolve_unified_user(
        self,
        channel: str = "web",
        external_user_id: Optional[str] = None,
        phone: Optional[str] = None,
        profile_type: str = "b2c",
    ) -> str:
        await self.init()
        if external_user_id:
            row = await self.fetch_one(
                "SELECT unified_user_id FROM channel_identities WHERE channel = ? AND external_user_id = ?",
                (channel, external_user_id),
            )
            if row:
                return str(row["unified_user_id"])

        # For hackathon omnichannel continuity, link new channel test sessions to demo user if phone matches or default demo
        unified_id = "usr_demo_unified_01"
        if phone:
            user_row = await self.fetch_one("SELECT id FROM unified_users WHERE phone = ?", (phone,))
            if user_row:
                unified_id = str(user_row["id"])
            else:
                unified_id = "usr_%s" % uuid.uuid4().hex[:10]
                await self.execute(
                    """
                    INSERT INTO unified_users (id, display_name, phone, profile_type, city, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (unified_id, "Клиент %s" % phone, phone, profile_type, "moskva", _now_iso()),
                )

        if external_user_id:
            await self.execute(
                """
                INSERT INTO channel_identities (id, unified_user_id, channel, external_user_id, linked_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(channel, external_user_id) DO NOTHING
                """,
                ("cid_%s" % uuid.uuid4().hex[:10], unified_id, channel, external_user_id, _now_iso()),
            )
        return unified_id

    @staticmethod
    def _compute_maintenance_forecast(vehicle: Dict[str, Any]) -> Dict[str, Any]:
        """Compute next scheduled maintenance milestone, remaining distance and recommended kit."""
        vtype = str(vehicle.get("vehicle_type") or "passenger")
        interval_km = 15000 if vtype == "truck" else (6000 if vtype == "moto" else 10000)
        mileage_km = max(0, int(vehicle.get("mileage_km") or 0))
        history = vehicle.get("history") or []

        hist_mileages = [int(h.get("mileage_km") or 0) for h in history if h.get("mileage_km") is not None]
        if hist_mileages:
            last_service_km = max(hist_mileages)
        else:
            last_service_km = max(0, (mileage_km // interval_km) * interval_km - int(interval_km * 0.2))

        next_service_km = last_service_km + interval_km
        km_since_last = max(0, mileage_km - last_service_km)
        remaining_km = max(0, next_service_km - mileage_km)
        wear_pct = min(100, int(round((km_since_last / max(1, interval_km)) * 100)))

        if mileage_km >= next_service_km:
            urgency = "overdue"
        elif remaining_km <= 2000:
            urgency = "soon"
        else:
            urgency = "ok"

        if vtype == "truck":
            recommended_kit = "Комплект ТО тягача + патрон осушителя + фильтры"
            estimated_kit_rub = 14800
        elif vtype == "lcv":
            recommended_kit = "Масло ДВС + топливный сепаратор + масляный и воздушный фильтры"
            estimated_kit_rub = 5900
        elif vtype == "moto":
            recommended_kit = "Моторное масло 10W-40 + масляный фильтр + смазка цепи"
            estimated_kit_rub = 4400
        else:
            recommended_kit = "Масло ДВС + фильтры (масляный, воздушный, салонный)"
            estimated_kit_rub = 4950

        return {
            "interval_km": interval_km,
            "last_service_km": last_service_km,
            "next_service_km": next_service_km,
            "remaining_km": remaining_km,
            "wear_pct": wear_pct,
            "urgency": urgency,
            "recommended_kit": recommended_kit,
            "estimated_kit_rub": estimated_kit_rub,
        }

    async def list_vehicles(self, unified_user_id: str, vehicle_type: Optional[str] = None) -> List[Dict[str, Any]]:
        if vehicle_type and vehicle_type != "all":
            rows = await self.fetch_all(
                "SELECT * FROM vehicles WHERE unified_user_id = ? AND vehicle_type = ? ORDER BY created_at DESC",
                (unified_user_id, vehicle_type),
            )
        else:
            rows = await self.fetch_all(
                "SELECT * FROM vehicles WHERE unified_user_id = ? ORDER BY created_at DESC",
                (unified_user_id,),
            )
        for r in rows:
            r["history"] = json.loads(r.pop("history_json", "[]") or "[]")
            r["maintenance_forecast"] = self._compute_maintenance_forecast(r)
        return rows

    async def create_vehicle(self, unified_user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        vid = "veh_%s" % uuid.uuid4().hex[:10]
        now = _now_iso()
        await self.execute(
            """
            INSERT INTO vehicles (
                id, unified_user_id, vehicle_type, brand, model, year,
                vin_or_frame, plate, engine, axle_system, mileage_km, fleet_name, history_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vid,
                unified_user_id,
                data["vehicle_type"],
                data["brand"],
                data["model"],
                int(data["year"]),
                data["vin_or_frame"].upper(),
                data.get("plate"),
                data.get("engine"),
                data.get("axle_system"),
                int(data.get("mileage_km", 0)),
                data.get("fleet_name") or "Мой гараж",
                "[]",
                now,
            ),
        )
        row = await self.fetch_one("SELECT * FROM vehicles WHERE id = ?", (vid,))
        if row:
            row["history"] = []
            row.pop("history_json", None)
            row["maintenance_forecast"] = self._compute_maintenance_forecast(row)
        return row or {"id": vid}

    async def update_vehicle_mileage(
        self,
        vehicle_id: str,
        mileage_km: int,
        work_note: Optional[str] = None,
        cost_rub: int = 0,
    ) -> Optional[Dict[str, Any]]:
        row = await self.fetch_one("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,))
        if not row:
            return None
        history = json.loads(row.pop("history_json", "[]") or "[]")
        if work_note and work_note.strip():
            history.insert(
                0,
                {
                    "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    "mileage_km": int(mileage_km),
                    "work": work_note.strip(),
                    "cost_rub": max(0, int(cost_rub)),
                },
            )
        await self.execute(
            "UPDATE vehicles SET mileage_km = ?, history_json = ? WHERE id = ?",
            (int(mileage_km), json.dumps(history, ensure_ascii=False), vehicle_id),
        )
        updated = await self.fetch_one("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,))
        if not updated:
            return None
        updated["history"] = json.loads(updated.pop("history_json", "[]") or "[]")
        updated["maintenance_forecast"] = self._compute_maintenance_forecast(updated)
        return updated

    async def save_chat_session(
        self,
        session_id: str,
        unified_user_id: str,
        channel: str,
        vehicle_type: str,
        profile_type: str,
        city: str,
        query_text: str,
        decoded_vehicle: Dict[str, Any],
        carts: List[Dict[str, Any]],
        mcp_trace: List[Dict[str, Any]],
    ) -> None:
        await self.execute(
            """
            INSERT INTO chat_sessions (
                id, unified_user_id, channel, vehicle_type, profile_type, city,
                query_text, decoded_vehicle_json, carts_json, mcp_trace_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                unified_user_id,
                channel,
                vehicle_type,
                profile_type,
                city,
                query_text,
                json.dumps(decoded_vehicle, ensure_ascii=False),
                json.dumps(carts, ensure_ascii=False),
                json.dumps(mcp_trace, ensure_ascii=False),
                _now_iso(),
            ),
        )

    async def get_chat_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        if not session_id:
            return None
        row = await self.fetch_one("SELECT * FROM chat_sessions WHERE id = ?", (session_id,))
        if not row:
            return None
        out = dict(row)
        out["decoded_vehicle"] = json.loads(out.pop("decoded_vehicle_json", "{}") or "{}")
        out["carts"] = json.loads(out.pop("carts_json", "[]") or "[]")
        return out

    async def create_order_with_payment(
        self,
        order_id: str,
        unified_user_id: str,
        payload: Dict[str, Any],
        payment_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        now = _now_iso()
        payment_id = payment_result["payment_id"]
        edo_doc = payment_result.get("b2b_invoice_number") or (
            "УПД-ЭДО-%s" % order_id[-4:] if payload["profile_type"] == "b2b" else None
        )
        tracking = "VIN-%s-%s" % (payload["city"][:3].upper(), order_id[-4:])
        await self.execute(
            """
            INSERT INTO orders (
                id, unified_user_id, channel, profile_type, vehicle_type, vehicle_label,
                city, cart_tier, items_json, total_rub, delivery_method, delivery_eta,
                delivery_status, payment_id, payment_method, payment_status, edo_doc_number,
                tracking_code, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                unified_user_id,
                payload["channel"],
                payload["profile_type"],
                payload["vehicle_type"],
                payload["vehicle_label"],
                payload["city"],
                payload["tier"],
                json.dumps(payload["items"], ensure_ascii=False),
                int(payload["amount_rub"]),
                payload["delivery_method"],
                payload["delivery_eta"],
                "awaiting_payment",
                payment_id,
                payload["payment_method"],
                payment_result.get("status", "pending"),
                edo_doc,
                tracking,
                now,
                now,
            ),
        )
        await self.execute(
            """
            INSERT INTO payments (
                payment_id, order_id, idempotence_key, amount_rub, payment_method,
                status, confirmation_url, sbp_qr_data, receipt_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(payment_id) DO NOTHING
            """,
            (
                payment_id,
                order_id,
                payment_result["idempotence_key"],
                int(payload["amount_rub"]),
                payload["payment_method"],
                payment_result.get("status", "pending"),
                payment_result.get("confirmation_url"),
                payment_result.get("sbp_qr_data"),
                json.dumps(payment_result.get("receipt_54fz") or {}, ensure_ascii=False),
                now,
                now,
            ),
        )
        return await self.get_order(order_id) or {"id": order_id}

    async def update_payment_and_order_status(self, payment_id: str, new_status: str) -> Optional[Dict[str, Any]]:
        now = _now_iso()
        existing_order = await self.fetch_one("SELECT delivery_status FROM orders WHERE payment_id = ?", (payment_id,))
        delivery_status = "awaiting_payment"
        if new_status == "waiting_for_capture":
            delivery_status = "hold_reserved_pending"
        elif new_status == "succeeded":
            delivery_status = "assembling"
        elif new_status == "canceled":
            delivery_status = "canceled"
        elif new_status == "refunded":
            delivery_status = "refunded"
        elif new_status == "partially_refunded":
            delivery_status = (existing_order or {}).get("delivery_status") or "assembling"

        await self.execute(
            "UPDATE payments SET status = ?, updated_at = ? WHERE payment_id = ?",
            (new_status, now, payment_id),
        )
        await self.execute(
            "UPDATE orders SET payment_status = ?, delivery_status = ?, updated_at = ? WHERE payment_id = ?",
            (new_status, delivery_status, now, payment_id),
        )
        await self.execute(
            "UPDATE sto_payment_links SET status = ?, updated_at = ? WHERE payment_id = ?",
            (new_status, now, payment_id),
        )
        row = await self.fetch_one("SELECT * FROM orders WHERE payment_id = ?", (payment_id,))
        if row:
            row["items"] = json.loads(row.pop("items_json", "[]") or "[]")
            if new_status == "succeeded":
                # Idempotent 5% Garage Points cashback award on YooKassa payment completion
                existing_cb = await self.fetch_one(
                    "SELECT id FROM loyalty_ledger WHERE order_id = ? AND delta_points > 0 LIMIT 1",
                    (row["id"],),
                )
                if not existing_cb:
                    cashback = max(10, int(round(int(row.get("total_rub") or 0) * 0.05)))
                    await self.add_loyalty_entry(
                        unified_user_id=row["unified_user_id"],
                        delta_points=cashback,
                        reason="Кэшбэк 5%% за оплату заказа %s через ЮKassa" % row["id"],
                        order_id=row["id"],
                    )
        return row

    async def _seed_autopay_if_empty(self) -> None:
        existing = await self._raw_count("autopay_subscriptions")
        if existing > 0:
            return
        next_at = (datetime.now(timezone.utc) + timedelta(days=14)).isoformat()
        await self._raw_exec(
            """
            INSERT INTO autopay_subscriptions (
                id, unified_user_id, vehicle_label, vin_or_frame, title,
                interval_days, amount_rub, payment_method_id, items_json,
                status, next_charge_at, last_order_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "sub_gazelle_fleet_01",
                "usr_demo_unified_01",
                "ГАЗель Next ЦМФ (2022)",
                "X96A31R32P0921145",
                "Плановое ТО Cummins ISF 2.8 (каждые 30 дней)",
                30,
                4950,
                "pm_yk_saved_gazelle_99",
                json.dumps(
                    [
                        {"name": "Фильтр масляный Cummins ISF 2.8", "article": "W950/26", "qty": 1, "unit_price_rub": 1260},
                        {"name": "Фильтр-сепаратор топливный Bosch", "article": "F026402191", "qty": 1, "unit_price_rub": 2080},
                        {"name": "Уплотнительная шайба + смазка", "article": "ELR-115100", "qty": 1, "unit_price_rub": 240},
                    ],
                    ensure_ascii=False,
                ),
                "active",
                next_at,
                "ORD-2026-8802",
                _now_iso(),
            ),
        )

    async def create_sto_payment_link(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        await self.execute(
            """
            INSERT INTO sto_payment_links (
                link_id, order_id, payment_id, unified_user_id, sto_company_name,
                client_name, client_phone, vehicle_label, wholesale_amount_rub,
                markup_percent, labor_cost_rub, sto_profit_rub, client_total_rub,
                public_items_json, sbp_qr_data, installments_per_part_rub, status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["link_id"],
                data["order_id"],
                data["payment_id"],
                data["unified_user_id"],
                data["sto_company_name"],
                data["client_name"],
                data["client_phone"],
                data["vehicle_label"],
                int(data["wholesale_amount_rub"]),
                float(data["markup_percent"]),
                int(data["labor_cost_rub"]),
                int(data["sto_profit_rub"]),
                int(data["client_total_rub"]),
                json.dumps(data["public_items"], ensure_ascii=False),
                data.get("sbp_qr_data"),
                int(data.get("installments_per_part_rub", 0)),
                data.get("status", "pending"),
                now,
                now,
            ),
        )
        return await self.get_sto_payment_link(data["link_id"], public_only=False) or data

    async def get_sto_payment_link(self, link_id: str, public_only: bool = True) -> Optional[Dict[str, Any]]:
        row = await self.fetch_one("SELECT * FROM sto_payment_links WHERE link_id = ?", (link_id,))
        if not row:
            return None
        row["items"] = json.loads(row.pop("public_items_json", "[]") or "[]")
        pay_row = (
            await self.fetch_one("SELECT confirmation_url FROM payments WHERE payment_id = ?", (row.get("payment_id"),))
            if row.get("payment_id")
            else None
        )
        conf_url = (pay_row or {}).get("confirmation_url")
        if not conf_url and str(row.get("sbp_qr_data") or "").startswith("https://"):
            conf_url = row.get("sbp_qr_data")
        row["confirmation_url"] = conf_url
        if public_only:
            row.pop("wholesale_amount_rub", None)
            row.pop("markup_percent", None)
            row.pop("sto_profit_rub", None)
            row.pop("unified_user_id", None)
            for it in row.get("items") or []:
                if isinstance(it, dict):
                    it.pop("wholesale_unit_rub", None)
        return row

    async def update_sto_payment_link_recalc(
        self, link_id: str, order_id: str, data: Dict[str, Any], payment_result: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        now = _now_iso()
        new_pay_id = str(payment_result["payment_id"])
        new_status = str(payment_result.get("status") or "pending")
        new_total = int(data["client_total_rub"])

        await self.execute(
            """
            INSERT INTO payments (
                payment_id, order_id, idempotence_key, amount_rub, payment_method,
                status, confirmation_url, sbp_qr_data, receipt_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(payment_id) DO NOTHING
            """,
            (
                new_pay_id,
                order_id,
                payment_result.get("idempotence_key") or ("recalc-%s" % uuid.uuid4().hex[:8]),
                new_total,
                "sbp",
                new_status,
                payment_result.get("confirmation_url"),
                payment_result.get("sbp_qr_data"),
                json.dumps(payment_result.get("receipt_54fz") or {}, ensure_ascii=False),
                now,
                now,
            ),
        )
        await self.execute(
            "UPDATE orders SET items_json = ?, total_rub = ?, payment_id = ?, payment_status = ?, updated_at = ? WHERE id = ?",
            (
                json.dumps(data["active_items"], ensure_ascii=False),
                new_total,
                new_pay_id,
                new_status,
                now,
                order_id,
            ),
        )
        await self.execute(
            """
            UPDATE sto_payment_links
            SET payment_id = ?, wholesale_amount_rub = ?, sto_profit_rub = ?, client_total_rub = ?,
                public_items_json = ?, sbp_qr_data = ?, installments_per_part_rub = ?, status = ?, updated_at = ?
            WHERE link_id = ?
            """,
            (
                new_pay_id,
                int(data["wholesale_amount_rub"]),
                int(data["sto_profit_rub"]),
                new_total,
                json.dumps(data["public_items"], ensure_ascii=False),
                payment_result.get("sbp_qr_data"),
                int(round(new_total / 4.0)),
                new_status,
                now,
                link_id,
            ),
        )
        return await self.get_sto_payment_link(link_id, public_only=True)

    async def list_sto_payment_links(self, unified_user_id: str) -> List[Dict[str, Any]]:
        rows = await self.fetch_all(
            "SELECT * FROM sto_payment_links WHERE unified_user_id = ? ORDER BY created_at DESC",
            (unified_user_id,),
        )
        for r in rows:
            r["items"] = json.loads(r.pop("public_items_json", "[]") or "[]")
        return rows

    async def list_autopay_subscriptions(self, unified_user_id: str) -> List[Dict[str, Any]]:
        rows = await self.fetch_all(
            "SELECT * FROM autopay_subscriptions WHERE unified_user_id = ? ORDER BY created_at DESC",
            (unified_user_id,),
        )
        for r in rows:
            r["items"] = json.loads(r.pop("items_json", "[]") or "[]")
        return rows

    async def create_autopay_subscription(self, unified_user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        sub_id = data.get("id") or ("sub_%s" % uuid.uuid4().hex[:10])
        interval_days = max(7, int(data.get("interval_days") or 90))
        next_at = (datetime.now(timezone.utc) + timedelta(days=interval_days)).isoformat()
        await self.execute(
            """
            INSERT INTO autopay_subscriptions (
                id, unified_user_id, vehicle_label, vin_or_frame, title,
                interval_days, amount_rub, payment_method_id, items_json,
                status, next_charge_at, last_order_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sub_id,
                unified_user_id,
                data["vehicle_label"],
                data["vin_or_frame"],
                data["title"],
                interval_days,
                int(data["amount_rub"]),
                data.get("payment_method_id") or ("pm_yk_%s" % uuid.uuid4().hex[:10]),
                json.dumps(data.get("items") or [], ensure_ascii=False),
                "active",
                next_at,
                data.get("last_order_id"),
                _now_iso(),
            ),
        )
        row = await self.fetch_one("SELECT * FROM autopay_subscriptions WHERE id = ?", (sub_id,))
        if row:
            row["items"] = json.loads(row.pop("items_json", "[]") or "[]")
        return row or {"id": sub_id}

    async def get_autopay_subscription(self, sub_id: str) -> Optional[Dict[str, Any]]:
        row = await self.fetch_one("SELECT * FROM autopay_subscriptions WHERE id = ?", (sub_id,))
        if row:
            row["items"] = json.loads(row.pop("items_json", "[]") or "[]")
        return row

    async def toggle_autopay_subscription(self, sub_id: str) -> Optional[Dict[str, Any]]:
        row = await self.get_autopay_subscription(sub_id)
        if not row:
            return None
        new_status = "paused" if row["status"] == "active" else "active"
        await self.execute("UPDATE autopay_subscriptions SET status = ? WHERE id = ?", (new_status, sub_id))
        row["status"] = new_status
        return row

    async def record_autopay_charge(self, sub_id: str, order_id: str, interval_days: int) -> None:
        next_at = (datetime.now(timezone.utc) + timedelta(days=interval_days)).isoformat()
        await self.execute(
            "UPDATE autopay_subscriptions SET last_order_id = ?, next_charge_at = ? WHERE id = ?",
            (order_id, next_at, sub_id),
        )

    async def upsert_pricelist_rows(self, normalized_rows: List[Dict[str, Any]]) -> int:
        now = _now_iso()
        count = 0
        for row in normalized_rows:
            pid = "pl_%s_%s_%s" % (row["supplier"][:6], row["city"][:4], row["article_norm"][:14])
            await self.execute(
                """
                INSERT INTO supplier_pricelist_cache (
                    id, supplier, city, brand, article_norm, part_name, price_rub, stock_qty, delivery_hours, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    price_rub = excluded.price_rub,
                    stock_qty = excluded.stock_qty,
                    delivery_hours = excluded.delivery_hours,
                    updated_at = excluded.updated_at
                """,
                (
                    pid,
                    row["supplier"],
                    row["city"],
                    row["brand"],
                    row["article_norm"],
                    row["part_name"],
                    int(row["price_rub"]),
                    int(row["stock_qty"]),
                    float(row["delivery_hours"]),
                    now,
                ),
            )
            count += 1
        return count

    async def _enrich_order_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        row["items"] = json.loads(row.pop("items_json", "[]") or "[]")
        row["vin_fitment_guaranteed"] = True
        conf_url = None
        if row.get("payment_id"):
            pay_row = await self.fetch_one(
                "SELECT confirmation_url, sbp_qr_data FROM payments WHERE payment_id = ?",
                (row["payment_id"],),
            )
            if pay_row:
                conf_url = pay_row.get("confirmation_url")
                if not conf_url and str(pay_row.get("sbp_qr_data") or "").startswith("https://"):
                    conf_url = pay_row.get("sbp_qr_data")
        row["confirmation_url"] = conf_url
        csi_row = await self.fetch_one(
            "SELECT order_id, rating, comment, issue_type, escalated, bonus_awarded_rub, created_at FROM order_csi_reviews WHERE order_id = ?",
            (row["id"],),
        )
        row["csi_review"] = csi_row
        return row

    async def list_orders(self, unified_user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if unified_user_id:
            rows = await self.fetch_all(
                "SELECT * FROM orders WHERE unified_user_id = ? ORDER BY created_at DESC",
                (unified_user_id,),
            )
        else:
            rows = await self.fetch_all("SELECT * FROM orders ORDER BY created_at DESC")
        return [await self._enrich_order_row(r) for r in rows]

    async def get_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        row = await self.fetch_one("SELECT * FROM orders WHERE id = ?", (order_id,))
        if row:
            return await self._enrich_order_row(row)
        return None

    async def register_push_device(
        self, unified_user_id: str, platform: str, token: str, device_model: Optional[str] = None
    ) -> Dict[str, Any]:
        did = "dev_%s" % uuid.uuid4().hex[:10]
        now = _now_iso()
        await self.execute(
            """
            INSERT INTO push_devices (id, unified_user_id, platform, device_token, device_model, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (did, unified_user_id, platform, token, device_model, now),
        )
        return {"id": did, "platform": platform, "status": "registered"}

    async def _seed_tenant_if_empty(self) -> None:
        existing = await self._raw_count("tenant_settings")
        if existing > 0:
            return
        await self._raw_exec(
            """
            INSERT INTO tenant_settings (
                id, company_name, inn, ogrnip, city, b2b_markup_pct, b2c_markup_pct,
                min_profit_rub, yookassa_mcp_url, llm_provider, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "default",
                settings.seller_legal_name,
                settings.seller_inn,
                settings.seller_ogrnip,
                "moskva",
                8.0,
                14.0,
                400,
                settings.yookassa_mcp_url or "https://mcp.yookassa.ru",
                settings.llm_provider,
                _now_iso(),
            ),
        )

    async def get_tenant_settings(self) -> Dict[str, Any]:
        row = await self.fetch_one("SELECT * FROM tenant_settings WHERE id = ?", ("default",))
        if not row:
            await self._seed_tenant_if_empty()
            row = await self.fetch_one("SELECT * FROM tenant_settings WHERE id = ?", ("default",))
        out = dict(
            row
            or {
                "id": "default",
                "company_name": settings.seller_legal_name,
                "inn": settings.seller_inn,
                "ogrnip": settings.seller_ogrnip,
                "city": "moskva",
                "b2b_markup_pct": 8.0,
                "b2c_markup_pct": 14.0,
                "min_profit_rub": 400,
                "yookassa_mcp_url": settings.yookassa_mcp_url or "https://mcp.yookassa.ru",
                "llm_provider": settings.llm_provider,
            }
        )
        if not str(out.get("company_name") or "").strip() or "Шатров" in str(out.get("company_name") or ""):
            out["company_name"] = "ООО «ВИН.АИ Маркет»"
        return out

    async def upsert_tenant_settings(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        current = await self.get_tenant_settings()
        merged = {
            "company_name": str(data.get("company_name") or current["company_name"]),
            "inn": str(data.get("inn") or current["inn"]),
            "ogrnip": str(data.get("ogrnip") or current["ogrnip"]),
            "city": str(data.get("city") or current["city"]),
            "b2b_markup_pct": float(data.get("b2b_markup_pct") if data.get("b2b_markup_pct") is not None else current["b2b_markup_pct"]),
            "b2c_markup_pct": float(data.get("b2c_markup_pct") if data.get("b2c_markup_pct") is not None else current["b2c_markup_pct"]),
            "min_profit_rub": int(data.get("min_profit_rub") if data.get("min_profit_rub") is not None else current["min_profit_rub"]),
            "yookassa_mcp_url": str(data.get("yookassa_mcp_url") if data.get("yookassa_mcp_url") is not None else current["yookassa_mcp_url"]),
            "llm_provider": str(data.get("llm_provider") or current["llm_provider"]),
        }
        await self.execute(
            """
            INSERT INTO tenant_settings (
                id, company_name, inn, ogrnip, city, b2b_markup_pct, b2c_markup_pct,
                min_profit_rub, yookassa_mcp_url, llm_provider, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                company_name = excluded.company_name,
                inn = excluded.inn,
                ogrnip = excluded.ogrnip,
                city = excluded.city,
                b2b_markup_pct = excluded.b2b_markup_pct,
                b2c_markup_pct = excluded.b2c_markup_pct,
                min_profit_rub = excluded.min_profit_rub,
                yookassa_mcp_url = excluded.yookassa_mcp_url,
                llm_provider = excluded.llm_provider,
                updated_at = excluded.updated_at
            """,
            (
                "default",
                merged["company_name"],
                merged["inn"],
                merged["ogrnip"],
                merged["city"],
                merged["b2b_markup_pct"],
                merged["b2c_markup_pct"],
                merged["min_profit_rub"],
                merged["yookassa_mcp_url"],
                merged["llm_provider"],
                now,
            ),
        )
        return await self.get_tenant_settings()

    async def _seed_loyalty_and_csi_if_empty(self) -> None:
        existing_loy = await self._raw_count("loyalty_ledger")
        if existing_loy == 0:
            demo_uid = "usr_demo_unified_01"
            seed_entries = [
                ("loy_welcome_01", demo_uid, None, 100, "Приветственный бонус Умного Гаража VIN.AI", _ago_iso(96)),
                ("loy_ord_8819", demo_uid, "ORD-2026-8819", 230, "Кэшбэк 5% за оплату заказа ORD-2026-8819 в ЮKassa", _ago_iso(48)),
                ("loy_ord_8790", demo_uid, "ORD-2026-8790", 410, "Кэшбэк 5% за оплату заказа ORD-2026-8790 в ЮKassa", _ago_iso(12)),
                ("loy_csi_8819", demo_uid, "ORD-2026-8819", 50, "Бонус за оценку 5★ и отзыв по заказу ORD-2026-8819", _ago_iso(10)),
            ]
            for row in seed_entries:
                await self._raw_exec(
                    """
                    INSERT INTO loyalty_ledger (id, unified_user_id, order_id, delta_points, reason, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    row,
                )

        existing_csi = await self._raw_count("order_csi_reviews")
        if existing_csi == 0:
            await self._raw_exec(
                """
                INSERT INTO order_csi_reviews (
                    order_id, unified_user_id, rating, comment, issue_type, escalated, bonus_awarded_rub, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "ORD-2026-8819",
                    "usr_demo_unified_01",
                    5,
                    "Фильтры MANN оригинал, подошли по VIN идеально!",
                    None,
                    0,
                    50,
                    _ago_iso(10),
                ),
            )

    async def add_loyalty_entry(
        self,
        unified_user_id: str,
        delta_points: int,
        reason: str,
        order_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        lid = "loy_%s" % uuid.uuid4().hex[:10]
        now = _now_iso()
        await self.execute(
            """
            INSERT INTO loyalty_ledger (id, unified_user_id, order_id, delta_points, reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (lid, unified_user_id, order_id, int(delta_points), reason, now),
        )
        return {
            "id": lid,
            "unified_user_id": unified_user_id,
            "order_id": order_id,
            "delta_points": int(delta_points),
            "reason": reason,
            "created_at": now,
        }

    async def get_loyalty_summary(self, unified_user_id: str) -> Dict[str, Any]:
        rows = await self.fetch_all(
            "SELECT * FROM loyalty_ledger WHERE unified_user_id = ? ORDER BY created_at DESC LIMIT 20",
            (unified_user_id,),
        )
        agg = await self.fetch_one(
            "SELECT COALESCE(SUM(delta_points), 0) AS total_pts FROM loyalty_ledger WHERE unified_user_id = ?",
            (unified_user_id,),
        )
        balance = max(0, int((agg or {}).get("total_pts") or 0))
        ref_agg = await self.fetch_one(
            "SELECT COUNT(*) AS cnt FROM loyalty_ledger WHERE unified_user_id = ? AND reason LIKE 'Реферальный бонус%'",
            (unified_user_id,),
        )
        return {
            "unified_user_id": unified_user_id,
            "balance_points": balance,
            "cashback_pct": 5,
            "max_redeem_pct": 15,
            "tier_label": "Золотой Гараж · 5%" if balance >= 500 else "Старт Гаража · 5%",
            "referral_code": "VIN-CLUB-777",
            "referral_bonus_points": 500,
            "referrals_count": int((ref_agg or {}).get("cnt") or 0),
            "history": rows[:10],
        }

    async def claim_referral_bonus(self, unified_user_id: str, friend_contact: str) -> Dict[str, Any]:
        clean_friend = friend_contact.strip()
        pattern = "%%%s%%" % clean_friend
        existing = await self.fetch_one(
            "SELECT id FROM loyalty_ledger WHERE unified_user_id = ? AND reason LIKE 'Реферальный бонус%' AND reason LIKE ? LIMIT 1",
            (unified_user_id, pattern),
        )
        if existing:
            return {
                "awarded_points": 0,
                "already_claimed": True,
                "loyalty": await self.get_loyalty_summary(unified_user_id),
            }
        await self.add_loyalty_entry(
            unified_user_id=unified_user_id,
            delta_points=500,
            reason="Реферальный бонус +500 Б за приглашение %s (автоклуб)" % clean_friend,
            order_id=None,
        )
        return {
            "awarded_points": 500,
            "already_claimed": False,
            "loyalty": await self.get_loyalty_summary(unified_user_id),
        }

    async def submit_order_csi_review(
        self,
        order_id: str,
        unified_user_id: str,
        rating: int,
        comment: Optional[str] = None,
        issue_type: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        order = await self.get_order(order_id)
        if not order:
            return None
        clean_issue = None if issue_type in (None, "", "none") else issue_type
        escalated = 1 if (rating <= 3 or clean_issue in ("wrong_fitment", "defect", "late_delivery")) else 0

        bonus_awarded = 0
        if rating >= 4 and escalated == 0:
            existing_rev = await self.fetch_one(
                "SELECT bonus_awarded_rub FROM order_csi_reviews WHERE order_id = ?",
                (order_id,),
            )
            if not existing_rev or int(existing_rev.get("bonus_awarded_rub") or 0) == 0:
                bonus_awarded = 50
                await self.add_loyalty_entry(
                    unified_user_id=order["unified_user_id"] or unified_user_id,
                    delta_points=bonus_awarded,
                    reason="Бонус за оценку %d★ по заказу %s" % (rating, order_id),
                    order_id=order_id,
                )
            else:
                bonus_awarded = int(existing_rev.get("bonus_awarded_rub") or 0)

        now = _now_iso()
        await self.execute(
            """
            INSERT INTO order_csi_reviews (
                order_id, unified_user_id, rating, comment, issue_type, escalated, bonus_awarded_rub, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(order_id) DO UPDATE SET
                rating = excluded.rating,
                comment = excluded.comment,
                issue_type = excluded.issue_type,
                escalated = excluded.escalated,
                bonus_awarded_rub = MAX(order_csi_reviews.bonus_awarded_rub, excluded.bonus_awarded_rub),
                created_at = excluded.created_at
            """,
            (
                order_id,
                order["unified_user_id"] or unified_user_id,
                int(rating),
                comment,
                clean_issue,
                escalated,
                bonus_awarded,
                now,
            ),
        )
        review = await self.fetch_one("SELECT * FROM order_csi_reviews WHERE order_id = ?", (order_id,))
        loyalty = await self.get_loyalty_summary(order["unified_user_id"] or unified_user_id)

        care_resolution = None
        if escalated == 1:
            care_resolution = {
                "ticket_id": "CARE-%s" % order_id[-4:],
                "priority": "high",
                "message": (
                    "Мы уже открыли приоритетный тикет службы заботы по 100% VIN-гарантии совместимости: "
                    "готовы мгновенно подобрать замену за 1.6 ч с ближайшего склада или оформить возврат в ЮKassa MCP без споров."
                ),
                "replacement_url": "/?q=%s" % ("Экспресс-замена по гарантии для " + order["vehicle_label"]),
                "can_instant_refund": bool(order.get("payment_id") and order.get("payment_status") == "succeeded"),
                "payment_id": order.get("payment_id"),
            }

        return {
            "review": review,
            "loyalty_balance": loyalty["balance_points"],
            "care_resolution": care_resolution,
        }

    async def reset_demo_database(self) -> Dict[str, Any]:
        """Reset runtime tables back to clean hackathon demo seed (4 orders, 5 vehicles, 1 subscription)."""
        await self.init()
        tables = (
            "orders",
            "payments",
            "sto_payment_links",
            "chat_sessions",
            "autopay_subscriptions",
            "vehicles",
            "channel_identities",
            "unified_users",
            "zero_stock_queries",
            "order_csi_reviews",
            "loyalty_ledger",
        )
        for tbl in tables:
            await self.execute("DELETE FROM %s" % tbl)
        await self._seed_if_empty()
        await self._seed_autopay_if_empty()
        await self._seed_tenant_if_empty()
        await self._seed_loyalty_and_csi_if_empty()
        orders = await self.list_orders()
        return {"ok": True, "orders_count": len(orders)}

    async def get_analytics_overview(self) -> Dict[str, Any]:
        orders = await self.list_orders()
        paid_orders = [o for o in orders if o["payment_status"] == "succeeded"]
        live_gmv = sum(int(o["total_rub"]) for o in paid_orders)

        # Combine historical baseline + live orders so dashboard updates immediately when user pays
        baseline_gmv = 1842500
        total_gmv = baseline_gmv + live_gmv
        total_orders_count = 148 + len(orders)

        b2b_live = sum(int(o["total_rub"]) for o in paid_orders if o["profile_type"] == "b2b")
        b2c_live = sum(int(o["total_rub"]) for o in paid_orders if o["profile_type"] == "b2c")
        b2b_gmv = 1120000 + b2b_live
        b2c_gmv = 722500 + b2c_live

        zero_stock = await self.fetch_all("SELECT * FROM zero_stock_queries ORDER BY requests_count DESC")
        channels = await self.fetch_all("SELECT channel, COUNT(*) as cnt FROM orders GROUP BY channel")
        csi_agg = await self.fetch_one("SELECT AVG(rating) AS avg_r, COUNT(*) AS cnt FROM order_csi_reviews")
        loy_agg = await self.fetch_one("SELECT COALESCE(SUM(CASE WHEN delta_points > 0 THEN delta_points ELSE 0 END), 0) AS issued FROM loyalty_ledger")
        csi_avg = round(float(csi_agg["avg_r"]), 2) if csi_agg and csi_agg.get("cnt") else 4.9
        loyalty_issued = int((loy_agg or {}).get("issued") or 0)

        wordstat_city_priority: List[Dict[str, Any]] = []
        total_cities_covered = 50
        csv_path = BASE_DIR / "backend" / "data" / "cities_wordstat_priority.csv"
        if csv_path.is_file():
            with csv_path.open("r", encoding="utf-8") as fh:
                reader = list(csv.DictReader(fh))
                total_cities_covered = len(reader)
                for row in reader[:15]:
                    wordstat_city_priority.append(
                        {
                            "rank": int(row.get("rank") or 0),
                            "slug": row.get("slug", ""),
                            "name": row.get("name", ""),
                            "yandex_region_id": int(row.get("yandex_region_id") or 225),
                            "total_demand": int(row.get("total_demand") or 0),
                            "truck_count": int(row.get("truck_count") or 0),
                            "contract_count": int(row.get("contract_count") or 0),
                            "b2b_count": int(row.get("b2b_count") or 0),
                            "avg_affinity_index": float(row.get("avg_affinity_index") or 100.0),
                            "priority_tier": row.get("priority_tier", "Tier 1"),
                        }
                    )

        wordstat_part_types: List[Dict[str, Any]] = []
        total_part_types_measured = 0
        parts_csv_path = BASE_DIR / "backend" / "data" / "wordstat_part_types.csv"
        if parts_csv_path.is_file():
            with parts_csv_path.open("r", encoding="utf-8") as fh:
                p_reader = list(csv.DictReader(fh))
                total_part_types_measured = len(p_reader)
                for row in p_reader[:25]:
                    wordstat_part_types.append(
                        {
                            "rank": int(row.get("rank") or 0),
                            "slug": row.get("slug", ""),
                            "title": row.get("title", ""),
                            "system_group": row.get("system_group", ""),
                            "segment": row.get("segment", "universal"),
                            "monthly_impressions": int(row.get("monthly_impressions") or 0),
                            "wave": row.get("wave", "Wave 1"),
                            "return_risk": row.get("return_risk", "low"),
                            "chestny_znak": row.get("chestny_znak", "no"),
                        }
                    )

        return {
            "summary": {
                "total_gmv_rub": total_gmv,
                "live_session_gmv_rub": live_gmv,
                "orders_count": total_orders_count,
                "avg_check_rub": int(total_gmv / max(1, total_orders_count)),
                "b2b_share_pct": round((b2b_gmv / max(1, total_gmv)) * 100, 1),
                "b2c_share_pct": round((b2c_gmv / max(1, total_gmv)) * 100, 1),
                "b2b_margin_pct": 11.4,
                "b2c_margin_pct": 18.7,
                "vat_rate_pct": 5,
                "total_cities_covered": total_cities_covered,
                "total_part_types_measured": total_part_types_measured,
                "loss_making_orders_count": 0,
                "unit_economics_rules": {
                    "vat_pct": 5.0,
                    "usn_dr_pct": 15.0,
                    "sbp_acquiring_pct": 0.7,
                    "card_acquiring_pct": 2.8,
                    "min_profit_b2b_rub": 400,
                    "min_profit_b2c_rub": 500,
                    "min_margin_b2b_pct": 5.0,
                    "min_margin_b2c_pct": 7.0,
                },
                "autonomous_replacements_saved_orders": 37,
                "yookassa_sbp_share_pct": 64.0,
                "csi_avg_score": csi_avg,
                "repeat_ltv_share_pct": 68.4,
                "loyalty_points_issued": loyalty_issued,
            },
            "by_vehicle_type": [
                {"segment": "passenger", "label": "Легковые авто", "orders": 94 + sum(1 for o in orders if o["vehicle_type"] == "passenger"), "gmv_rub": 812000 + sum(o["total_rub"] for o in paid_orders if o["vehicle_type"] == "passenger"), "margin_pct": 17.8},
                {"segment": "truck", "label": "Грузовые и тягачи", "orders": 31 + sum(1 for o in orders if o["vehicle_type"] == "truck"), "gmv_rub": 798000 + sum(o["total_rub"] for o in paid_orders if o["vehicle_type"] == "truck"), "margin_pct": 12.2},
                {"segment": "lcv", "label": "Лёгкий коммерческий (LCV)", "orders": 16 + sum(1 for o in orders if o["vehicle_type"] == "lcv"), "gmv_rub": 164500 + sum(o["total_rub"] for o in paid_orders if o["vehicle_type"] == "lcv"), "margin_pct": 14.5},
                {"segment": "moto", "label": "Мототехника", "orders": 7 + sum(1 for o in orders if o["vehicle_type"] == "moto"), "gmv_rub": 68000 + sum(o["total_rub"] for o in paid_orders if o["vehicle_type"] == "moto"), "margin_pct": 21.3},
            ],
            "by_city": [
                {"city": "moskva", "label": "Москва", "orders": 64, "gmv_rub": 795000, "mini_warehouse_status": "Активен (2 хаба)"},
                {"city": "ekaterinburg", "label": "Екатеринбург", "orders": 28, "gmv_rub": 412000, "mini_warehouse_status": "Рекомендован запуск (Truck)"},
                {"city": "spb", "label": "Санкт-Петербург", "orders": 24, "gmv_rub": 308000, "mini_warehouse_status": "Активен (1 хаб)"},
                {"city": "kazan", "label": "Казань", "orders": 17, "gmv_rub": 219000, "mini_warehouse_status": "Кандидат М-7"},
                {"city": "novosibirsk", "label": "Новосибирск", "orders": 15, "gmv_rub": 184000, "mini_warehouse_status": "Кандидат СТМ ProLine"},
            ],
            "cart_tier_distribution": [
                {"tier": "contract", "label": "Контракт / Сток", "share_pct": 14},
                {"tier": "budget", "label": "Бюджет / СТМ", "share_pct": 24},
                {"tier": "optimum", "label": "Оптимум (Выбор ИИ)", "share_pct": 46},
                {"tier": "original", "label": "Оригинал OEM", "share_pct": 16},
            ],
            "channel_distribution": channels,
            "wordstat_city_priority": wordstat_city_priority,
            "wordstat_part_types": wordstat_part_types,
            "zero_stock_queries": zero_stock,
            "stm_recommendations": [
                {
                    "sku_group": "VIN.AI ProLine Filter Pack (Kia/Hyundai/Geely/Lada)",
                    "monthly_demand_units": 320,
                    "projected_gross_margin_pct": 34.5,
                    "target_cities": ["Москва", "Новосибирск", "Краснодар"],
                },
                {
                    "sku_group": "VIN.AI ProLine Truck Air & Brake (MC13 / SAF / WABCO)",
                    "monthly_demand_units": 145,
                    "projected_gross_margin_pct": 29.0,
                    "target_cities": ["Екатеринбург", "Казань", "Челябинск"],
                },
            ],
        }


db = DatabaseManager()
