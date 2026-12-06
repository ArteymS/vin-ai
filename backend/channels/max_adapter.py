"""MAX Messenger Bot Adapter (российский мессенджер MAX).

Supports text, photo attachments (СТС, заказ-наряды), voice ASR transcripts,
3 cart cards, and YooKassa SBP/card/B2B payment buttons.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from backend.agent_orchestrator import orchestrator
from backend.channels.gateway import omnichannel_gateway
from backend.config import settings
from backend.database import db
from backend.demo_scenarios import DEMO_SCENARIOS


def _compute_pickup_pin(order_id: str) -> str:
    return "%04d" % ((sum(ord(c) for c in order_id) * 73) % 9000 + 1000)


class MaxBotAdapter:
    """Normalizes MAX Bot Webhook / Update events and formats rich MAX interactive messages."""

    CHANNEL = "max"

    def _main_menu_row(self) -> List[Dict[str, str]]:
        return [
            {"type": "callback", "text": "📦 Мои заказы и ПИН", "payload": "menu:orders"},
            {"type": "callback", "text": "🚗 Гараж и Баллы", "payload": "menu:garage"},
        ]

    def build_welcome_payload(self) -> Dict[str, Any]:
        """Welcome message & 4 1-click demo buttons + menu for MAX bot_started / /start."""
        buttons: List[List[Dict[str, str]]] = [
            [{"type": "callback", "text": "🚗 ТО-60000 Kia Rio IV", "payload": "demo:b2c_sts_kia_rio"}],
            [{"type": "callback", "text": "⚡ СТО: Диски BMW X5 срочно", "payload": "demo:b2b_sto_urgent_bmw"}],
            [{"type": "callback", "text": "🚛 Тягач SITRAK + SAF", "payload": "demo:truck_fleet_sitrak_saf"}],
            [{"type": "callback", "text": "📊 Сверка счетов ЮKassa MCP", "payload": "demo:yookassa_mcp_finops"}],
            self._main_menu_row(),
        ]
        return {
            "text": (
                "👋 Добро пожаловать в **VIN.AI** — ИИ-снабженец автозапчастей с живым контуром **ЮKassa MCP**!\n\n"
                "Отправьте **фото СТС / заказ-наряда**, **VIN**, **госномер РФ** (например `А777ОР777`) "
                "или текстовый запрос (например *«диски и колодки на BMW X5 срочно»*).\n\n"
                "Или запустите готовый сценарий в 1 клик:"
            ),
            "format": "markdown",
            "attachments": [
                {
                    "type": "inline_keyboard",
                    "payload": {"buttons": buttons},
                }
            ],
        }

    async def _handle_orders_menu(self, external_user_id: str) -> Dict[str, Any]:
        uid = await db.resolve_unified_user(channel=self.CHANNEL, external_user_id=external_user_id)
        orders = await db.list_orders(unified_user_id=uid)
        lines = ["📦 **Ваши заказы VIN.AI** (синхронизация Web + MAX):\n"]
        buttons: List[List[Dict[str, str]]] = []
        for ord_row in orders[:5]:
            oid = str(ord_row["id"])
            pin = _compute_pickup_pin(oid)
            p_stat = str(ord_row.get("payment_status") or "pending")
            stat_icon = "✅" if p_stat == "succeeded" else ("↩️" if "refund" in p_stat else "⏳")
            lines.append(
                "%s **%s** · %s ₽ (%s)\n   %s · ПИН выдачи: `%s`"
                % (stat_icon, oid, ord_row["total_rub"], p_stat, ord_row["vehicle_label"], pin)
            )
            if p_stat == "pending" and ord_row.get("payment_id"):
                buttons.append(
                    [
                        {
                            "type": "callback",
                            "text": "✅ Проверить оплату %s" % oid,
                            "payload": "check:%s:%s" % (ord_row["payment_id"], oid),
                        }
                    ]
                )
        if not orders:
            lines.append("Заказов пока нет — запустите подбор ниже!")
        buttons.append([{"type": "callback", "text": "🚗 ТО-60000 Kia Rio IV", "payload": "demo:b2c_sts_kia_rio"}])
        buttons.append(self._main_menu_row())
        return {
            "platform": "MAX",
            "unified_user_id": uid,
            "recipient_id": external_user_id,
            "max_api_payload": {
                "text": "\n".join(lines),
                "format": "markdown",
                "attachments": [{"type": "inline_keyboard", "payload": {"buttons": buttons}}],
            },
        }

    async def _handle_garage_menu(self, external_user_id: str) -> Dict[str, Any]:
        uid = await db.resolve_unified_user(channel=self.CHANNEL, external_user_id=external_user_id)
        loyalty = await db.get_loyalty_summary(uid)
        vehicles = await db.list_vehicles(uid)
        lines = [
            "🚗 **Мой Гараж и Баллы VIN.AI**\n",
            "🏆 Баланс: **%s ₽** (%s · кэшбэк %s%%, до %s%% скидки)"
            % (
                loyalty["balance_points"],
                loyalty["tier_label"],
                loyalty["cashback_pct"],
                loyalty["max_redeem_pct"],
            ),
            "🎁 Код автоклуба (+500 Б): `%s`\n" % (loyalty.get("referral_code") or "VIN-CLUB-777"),
        ]
        buttons: List[List[Dict[str, str]]] = []
        for v in vehicles[:4]:
            fc = v.get("maintenance_forecast") or {}
            rem = fc.get("remaining_km", 0)
            lines.append(
                "• **%s %s (%s)** · `%s` · пробег %s км (до ТО: %s км)"
                % (v["brand"], v["model"], v["year"], v["vin_or_frame"], v["mileage_km"], rem)
            )
        buttons.append([{"type": "callback", "text": "🚗 Подобрать ТО Kia Rio IV", "payload": "demo:b2c_sts_kia_rio"}])
        buttons.append([{"type": "callback", "text": "⚡ Диски BMW X5 (СТО)", "payload": "demo:b2b_sto_urgent_bmw"}])
        buttons.append(self._main_menu_row())
        return {
            "platform": "MAX",
            "unified_user_id": uid,
            "recipient_id": external_user_id,
            "max_api_payload": {
                "text": "\n".join(lines),
                "format": "markdown",
                "attachments": [{"type": "inline_keyboard", "payload": {"buttons": buttons}}],
            },
        }

    async def _handle_check_payment_callback(
        self, payment_id: str, order_id: str, external_user_id: str
    ) -> Dict[str, Any]:
        res, _ = await orchestrator.yookassa_bridge.call_tool(
            "check_payment_status",
            {"payment_id": payment_id},
        )
        new_status = str(res.get("status") or "pending").lower()
        synced_order = None
        if new_status in ("succeeded", "canceled", "waiting_for_capture", "refunded"):
            synced_order = await db.update_payment_and_order_status(payment_id, new_status)

        target_oid = (synced_order or {}).get("id") or order_id or payment_id[:12]
        uid = (synced_order or {}).get("unified_user_id") or await db.resolve_unified_user(
            channel=self.CHANNEL, external_user_id=external_user_id
        )
        pay_row = await db.fetch_one(
            "SELECT confirmation_url FROM payments WHERE payment_id = ?",
            (payment_id,),
        )
        pay_url = str(res.get("confirmation_url") or (pay_row or {}).get("confirmation_url") or "")

        buttons: List[List[Dict[str, str]]] = []
        if new_status == "succeeded":
            pin = _compute_pickup_pin(target_oid)
            total_rub = int((synced_order or {}).get("total_rub") or 0)
            cashback = max(10, int(round(total_rub * 0.05))) if total_rub > 0 else 50
            text = (
                "✅ **Оплата по заказу %s подтверждена в ЮKassa MCP!**\n"
                "Чек 54-ФЗ сформирован, запчасти переданы в отгрузку.\n"
                "🔐 ПИН-код приёмки заказа: `%s`\n"
                "🏆 Начислено **+%s Баллов Гаража** (5%% кэшбэк)!"
                % (target_oid, pin, cashback)
            )
            buttons.append(self._main_menu_row())
        else:
            text = (
                "⏳ Счёт **%s** пока ожидает оплаты в ЮKassa MCP (статус: `%s`).\n"
                "Оплатите заказ по ссылке ниже и нажмите «Проверить статус» ещё раз:"
                % (target_oid, new_status)
            )
            if pay_url.startswith("https://"):
                buttons.append([{"type": "link", "text": "💳 Оплатить в ЮKassa", "url": pay_url}])
            buttons.append(
                [
                    {
                        "type": "callback",
                        "text": "✅ Я оплатил — проверить статус",
                        "payload": "check:%s:%s" % (payment_id, target_oid),
                    }
                ]
            )
            buttons.append(self._main_menu_row())

        return {
            "platform": "MAX",
            "unified_user_id": uid,
            "recipient_id": external_user_id,
            "order_id": target_oid,
            "payment_status": new_status,
            "max_api_payload": {
                "text": text,
                "format": "markdown",
                "attachments": [{"type": "inline_keyboard", "payload": {"buttons": buttons}}],
            },
        }

    async def handle_webhook(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        # Handle callback button press: pay:, demo:, check:, menu:
        callback = payload.get("callback") or {}
        callback_id = str(callback.get("callback_id") or payload.get("callback_id") or "")
        if callback or payload.get("update_type") == "message_callback":
            cb_payload = str(callback.get("payload") or payload.get("callback_payload") or "")
            sender = (callback.get("user") or payload.get("sender") or {})
            external_user_id = str(sender.get("user_id") or payload.get("user_id") or "max_demo_user")
            out: Dict[str, Any]
            if cb_payload.startswith("pay:"):
                out = await self._handle_payment_callback(cb_payload, external_user_id)
            elif cb_payload.startswith("stolink:"):
                out = await self._handle_sto_link_callback(cb_payload, external_user_id)
            elif cb_payload.startswith("check:"):
                parts = cb_payload.split(":", 2)
                pid = parts[1] if len(parts) > 1 else ""
                oid = parts[2] if len(parts) > 2 else ""
                out = await self._handle_check_payment_callback(pid, oid, external_user_id)
            elif cb_payload == "menu:orders":
                out = await self._handle_orders_menu(external_user_id)
            elif cb_payload == "menu:garage":
                out = await self._handle_garage_menu(external_user_id)
            elif cb_payload.startswith("demo:"):
                scenario_id = cb_payload.split(":", 1)[1].strip() or "b2c_sts_kia_rio"
                sc = DEMO_SCENARIOS.get(scenario_id) or DEMO_SCENARIOS["b2c_sts_kia_rio"]
                req_obj = sc["request"]  # type: ignore[assignment]
                gw_res = await omnichannel_gateway.handle_incoming(
                    channel=self.CHANNEL,
                    external_user_id=external_user_id,
                    message=req_obj.message,  # type: ignore[attr-defined]
                    vehicle_type=req_obj.vehicle_type,  # type: ignore[attr-defined]
                    profile_type=req_obj.profile_type,  # type: ignore[attr-defined]
                    city=req_obj.city,  # type: ignore[attr-defined]
                    attachment_type=req_obj.attachment_type,  # type: ignore[attr-defined]
                    attachment_text=req_obj.attachment_text,  # type: ignore[attr-defined]
                )
                out = self.format_reply(gw_res)
            else:
                out = {
                    "platform": "MAX",
                    "unified_user_id": "usr_demo_unified_01",
                    "recipient_id": external_user_id,
                    "max_api_payload": self.build_welcome_payload(),
                }
            if callback_id:
                out["callback_id"] = callback_id
            return out

        message_obj = payload.get("message") or payload
        sender = message_obj.get("sender") or payload.get("sender") or {}
        external_user_id = str(sender.get("user_id") or payload.get("user_id") or "max_demo_user")
        body = message_obj.get("body") or {}
        text = str(body.get("text") or payload.get("text") or "Подбор по СТС").strip()
        low = text.lower()
        if text in ("/start", "/demo", "Старт", "Меню"):
            return {
                "platform": "MAX",
                "unified_user_id": "usr_demo_unified_01",
                "recipient_id": external_user_id,
                "max_api_payload": self.build_welcome_payload(),
                "carts_count": 0,
                "mcp_steps": 0,
            }
        if low in ("/orders", "заказы", "мои заказы"):
            return await self._handle_orders_menu(external_user_id)
        if low in ("/garage", "гараж", "баллы"):
            return await self._handle_garage_menu(external_user_id)

        attachments = body.get("attachments") or []
        attachment_type = payload.get("attachment_type") or "text"
        attachment_text = None
        for att in attachments:
            if att.get("type") == "image":
                attachment_type = "sts_photo"
                attachment_text = att.get("ocr_text") or text
            elif att.get("type") == "audio":
                attachment_type = "voice"
                attachment_text = att.get("transcript") or text

        gw_res = await omnichannel_gateway.handle_incoming(
            channel=self.CHANNEL,
            external_user_id=external_user_id,
            message=text,
            vehicle_type=payload.get("vehicle_type", "passenger"),
            profile_type=payload.get("profile_type", "b2c"),
            city=payload.get("city", "moskva"),
            attachment_type=attachment_type,
            attachment_text=attachment_text,
        )
        return self.format_reply(gw_res)

    async def _handle_payment_callback(self, cb_payload: str, external_user_id: str) -> Dict[str, Any]:
        parts = cb_payload.split(":")
        session_id = parts[1] if len(parts) > 1 else ""
        tier = parts[2] if len(parts) > 2 else "optimum"
        created = await omnichannel_gateway.create_payment_from_session(
            channel=self.CHANNEL,
            session_id=session_id,
            tier=tier,
            external_user_id=external_user_id,
        )
        pay_res = created["payment"]
        order_id = created["order_id"]
        amount_rub = created["amount_rub"]
        pay_url = str(created["pay_url"] or "")
        reply_text = (
            "Заказ **%s** сформирован через ЮKassa MCP (%s ₽).\n"
            "Статус: `%s`.\nСсылка на оплату: %s\n\n"
            "После оплаты нажмите кнопку ниже — мы сразу проверим платёж в ЮKassa, "
            "начислим +5%% Баллами Гаража и выдадим ПИН-код приёмки."
            % (order_id, amount_rub, pay_res.get("status", "pending"), pay_url)
        )
        buttons: List[List[Dict[str, str]]] = []
        if pay_url.startswith("https://"):
            buttons.append([{"type": "link", "text": "💳 Оплатить %s ₽ в ЮKassa" % amount_rub, "url": pay_url}])
        buttons.append(
            [
                {
                    "type": "callback",
                    "text": "✅ Я оплатил — проверить статус в ЮKassa",
                    "payload": "check:%s:%s" % (pay_res.get("payment_id", ""), order_id),
                }
            ]
        )
        frontend_base = (settings.frontend_url or "").strip().rstrip("/")
        if frontend_base.startswith("https://"):
            buttons.append([{"type": "link", "text": "📦 Мои заказы VIN.AI", "url": "%s/orders" % frontend_base}])
        buttons.append(self._main_menu_row())

        api_payload: Dict[str, Any] = {
            "text": reply_text,
            "format": "markdown",
            "attachments": [{"type": "inline_keyboard", "payload": {"buttons": buttons}}],
        }

        return {
            "platform": "MAX",
            "unified_user_id": created["unified_user_id"],
            "recipient_id": external_user_id,
            "order_id": order_id,
            "payment": pay_res,
            "max_api_payload": api_payload,
        }

    async def _handle_sto_link_callback(self, cb_payload: str, external_user_id: str) -> Dict[str, Any]:
        parts = cb_payload.split(":")
        session_id = parts[1] if len(parts) > 1 else ""
        tier = parts[2] if len(parts) > 2 else "optimum"
        uid = await db.resolve_unified_user(channel=self.CHANNEL, external_user_id=external_user_id)
        session = await db.get_chat_session(session_id)

        selected_cart = None
        vehicle_label = "Автомобиль клиента СТО"
        city = "moskva"
        if session:
            carts = session.get("carts") or []
            veh = session.get("decoded_vehicle") or {}
            vehicle_label = "%s %s (%s)" % (veh.get("brand", "Авто"), veh.get("model", ""), veh.get("year", ""))
            city = str(session.get("city") or "moskva")
            selected_cart = next((c for c in carts if c.get("tier") == tier), carts[0] if carts else None)

        raw_items = (selected_cart or {}).get("items") or [
            {"name": "Комплект ТО VIN.AI", "brand": "VIN.AI", "article": "KIT-STO", "qty": 1, "unit_price_rub": 4950}
        ]
        markup_pct = 20.0
        factor = 1.0 + markup_pct / 100.0
        public_items: List[Dict[str, Any]] = []
        wholesale_sum = 0
        parts_client_sum = 0
        for idx, it in enumerate(raw_items):
            qty = max(1, int(it.get("qty") or 1))
            wu = int(it.get("unit_price_rub") or 0)
            cu = int(round((wu * factor) / 10.0) * 10)
            wholesale_sum += wu * qty
            parts_client_sum += cu * qty
            is_rec = bool(it.get("is_upsell")) or (len(raw_items) >= 2 and idx == len(raw_items) - 1)
            public_items.append(
                {
                    "name": it.get("name", "Запчасть"),
                    "brand": it.get("brand", ""),
                    "article": it.get("article", ""),
                    "qty": qty,
                    "unit_price_rub": cu,
                    "line_total_rub": cu * qty,
                    "wholesale_unit_rub": wu,
                    "dvi_status": "recommended" if is_rec else "critical",
                    "dvi_note": "Рекомендовано мастером при осмотре" if is_rec else "Критичный износ узла",
                    "selected": True,
                }
            )
        labor_cost_rub = int((selected_cart or {}).get("labor_estimate_rub") or 2400)
        client_total = max(100, parts_client_sum + labor_cost_rub)
        sto_profit = max(0, client_total - wholesale_sum)

        link_id = "lnk_%s" % uuid.uuid4().hex[:10]
        order_id = "ORD-STO-%s" % uuid.uuid4().hex[:4].upper()
        base_url = (settings.frontend_url or "https://vinai.space").strip().rstrip("/")
        if base_url.startswith("http://vinai.space"):
            base_url = "https://" + base_url[len("http://"):]
        public_url = "%s/pay/%s" % (base_url, link_id)

        pay_res, _ = await orchestrator.yookassa_bridge.call_tool(
            "create_yookassa_payment",
            {
                "order_id": order_id,
                "amount_rub": client_total,
                "payment_method": "sbp",
                "idempotence_key": "max-stolink-%s" % link_id,
                "description": "СТО Партнёр VIN.AI · %s" % vehicle_label,
                "return_url": public_url,
                "items": [{k: v for k, v in it.items() if k != "wholesale_unit_rub"} for it in public_items],
                "channel": "b2b2c_link",
            },
        )
        await db.create_order_with_payment(
            order_id=order_id,
            unified_user_id=uid,
            payload={
                "channel": self.CHANNEL,
                "profile_type": "b2b",
                "vehicle_type": (session or {}).get("vehicle_type") or "passenger",
                "vehicle_label": "%s (Ссылка из MAX)" % vehicle_label,
                "city": city,
                "tier": tier,
                "items": public_items,
                "amount_rub": client_total,
                "delivery_method": "Экспресс-курьер к подъёмнику СТО",
                "delivery_eta": "1.6 ч",
                "payment_method": "sbp",
            },
            payment_result=pay_res,
        )
        await db.create_sto_payment_link(
            {
                "link_id": link_id,
                "order_id": order_id,
                "payment_id": pay_res["payment_id"],
                "unified_user_id": uid,
                "sto_company_name": "СТО «ТехноБокс Сервис»",
                "client_name": "Клиент СТО",
                "client_phone": "+79990001122",
                "vehicle_label": vehicle_label,
                "wholesale_amount_rub": wholesale_sum,
                "markup_percent": markup_pct,
                "labor_cost_rub": labor_cost_rub,
                "sto_profit_rub": sto_profit,
                "client_total_rub": client_total,
                "public_items": public_items,
                "sbp_qr_data": pay_res.get("sbp_qr_data"),
                "installments_per_part_rub": int(round(client_total / 4.0)),
                "status": pay_res.get("status", "pending"),
            }
        )

        text = (
            "🔗 **Клиентская ссылка СТО сформирована (DVI + ЮKassa СБП)!**\n\n"
            "• Авто: **%s**\n"
            "• Сумма для клиента (запчасти +20%% + работа %s ₽): **%s ₽**\n"
            "• Скрытая валовая прибыль СТО (клиент её не видит): **+%s ₽**\n"
            "• Ссылка для пересылки клиенту в MAX/WhatsApp: %s"
            % (vehicle_label, labor_cost_rub, client_total, sto_profit, public_url)
        )
        buttons: List[List[Dict[str, str]]] = []
        if public_url.startswith("https://"):
            buttons.append([{"type": "link", "text": "📲 Открыть смету клиента СТО", "url": public_url}])
        buttons.append(
            [
                {
                    "type": "callback",
                    "text": "✅ Проверить оплату клиента",
                    "payload": "check:%s:%s" % (pay_res.get("payment_id", ""), order_id),
                }
            ]
        )
        buttons.append(self._main_menu_row())
        return {
            "platform": "MAX",
            "unified_user_id": uid,
            "recipient_id": external_user_id,
            "link_id": link_id,
            "public_url": public_url,
            "order_id": order_id,
            "max_api_payload": {
                "text": text,
                "format": "markdown",
                "attachments": [{"type": "inline_keyboard", "payload": {"buttons": buttons}}],
            },
        }

    def format_reply(self, gw_res: Dict[str, Any]) -> Dict[str, Any]:
        agent = gw_res["agent_response"]
        text_parts: List[str] = [agent.assistant_message]
        if getattr(agent, "obd2_diagnostics", None):
            diag_lines = ["🩺 **OBD-II диагностика (ИИ Fix Finder):**"]
            for diag in agent.obd2_diagnostics[:2]:
                causes = diag.get("causes") or []
                top_cause = causes[0] if causes else {}
                diag_lines.append(
                    "• `%s` — %s (вероятная причина: %s · %s%%)"
                    % (
                        diag.get("code"),
                        diag.get("title"),
                        top_cause.get("part", "проверка узла"),
                        top_cause.get("probability_pct", 60),
                    )
                )
            text_parts.append("\n".join(diag_lines))

        if getattr(agent, "engineering_specs", None):
            sp = agent.engineering_specs
            text_parts.append(
                "🔧 **Шпаргалка ТО:** масло %s (%s л) · сливная пробка %s · колёсные гайки %s"
                % (
                    sp.get("oil_viscosity", "5W-30"),
                    sp.get("oil_capacity_l", 4.0),
                    sp.get("drain_plug_torque_nm", "35 Н·м"),
                    sp.get("wheel_torque_nm", "110 Н·м"),
                )
            )

        opt_cart = next((c for c in agent.carts if c.tier == "optimum"), None)
        if opt_cart and getattr(opt_cart, "oes_advisor", None):
            oes = opt_cart.oes_advisor or {}
            text_parts.append(
                "🏭 **Совет конвейера (OES):** %s — экономия **%s ₽** (%s%%) vs OEM-упаковки"
                % (
                    oes.get("conveyor_supplier") or "Tier-1 OES",
                    oes.get("savings_rub", 0),
                    oes.get("savings_pct", 0),
                )
            )

        checkpoints = (getattr(agent, "mileage_advisor", None) or {}).get("checkpoints") or []
        if checkpoints:
            top_cp = checkpoints[0]
            text_parts.append(
                "⚠️ **Ресурсный совет (%s):** %s — %s"
                % (top_cp.get("interval", "ТО"), top_cp.get("title", ""), top_cp.get("why", ""))
            )

        buttons: List[List[Dict[str, str]]] = []
        for cart in agent.carts:
            buttons.append(
                [
                    {
                        "type": "callback",
                        "text": "Оплатить «%s» · %s ₽ (ЮKassa)" % (cart.title, cart.total_rub),
                        "payload": "pay:%s:%s" % (agent.session_id, cart.tier),
                    }
                ]
            )
        if agent.carts:
            buttons.append(
                [
                    {
                        "type": "callback",
                        "text": "🔗 Ссылка клиенту СТО (+20% маржи · DVI)",
                        "payload": "stolink:%s:optimum" % agent.session_id,
                    }
                ]
            )
        frontend_base = (settings.frontend_url or "").strip().rstrip("/")
        if frontend_base.startswith("https://"):
            buttons.append(
                [
                    {
                        "type": "link",
                        "text": "Открыть веб-кабинет VIN.AI",
                        "url": frontend_base,
                    }
                ]
            )
        if not agent.carts:
            buttons.append(
                [
                    {
                        "type": "callback",
                        "text": "🚗 Подобрать запчасти по СТС",
                        "payload": "demo:b2c_sts_kia_rio",
                    }
                ]
            )
        buttons.append(self._main_menu_row())

        api_payload: Dict[str, Any] = {
            "text": "\n\n".join(text_parts),
            "format": "markdown",
            "attachments": [
                {
                    "type": "inline_keyboard",
                    "payload": {"buttons": buttons},
                }
            ],
        }

        return {
            "platform": "MAX",
            "unified_user_id": gw_res["unified_user_id"],
            "recipient_id": gw_res["external_user_id"],
            "max_api_payload": api_payload,
            "decoded_vehicle": agent.decoded_vehicle,
            "carts_count": len(agent.carts),
            "mcp_steps": len(agent.mcp_trace),
        }


max_adapter = MaxBotAdapter()
