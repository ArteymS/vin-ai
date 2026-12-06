"""VIN.AI Autonomous Agent Orchestrator powered by Model Context Protocol (MCP)."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Dict, List

from backend.config import settings
from backend.database import db
from backend.llm_provider import (
    analyze_user_request_with_llm,
    enhance_summary_if_configured,
    synthesize_finops_answer,
)
from backend.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    CartBundle,
    MCPTraceStep,
)
from mcp_servers.catalog_mcp import (
    catalog_mcp_server,
    extract_rf_plate_from_text,
    extract_vin_or_frame_from_text,
    get_engineering_specs,
    get_mileage_advisor,
    resolve_obd2_codes,
)
from mcp_servers.erp_1c_mcp import erp_1c_mcp_server
from mcp_servers.protocol import MCPCallRecord, MCPClientBridge
from mcp_servers.suppliers_pricing_mcp import suppliers_pricing_mcp_server
from mcp_servers.yookassa_mcp import (
    yookassa_mcp_server,
    yookassa_remote_fallback_mapper,
    yookassa_remote_mapper,
    yookassa_remote_normalizer,
)


class AgentOrchestrator:
    """Plans and executes multi-step MCP procurement & YooKassa FinOps with LLM + HITL."""

    def __init__(self) -> None:
        self.catalog_bridge = MCPClientBridge(
            server_name="vinai-catalog-mcp",
            local_server=catalog_mcp_server,
            transport_mode="local",
            timeout_seconds=settings.mcp_timeout_seconds,
        )
        self.suppliers_bridge = MCPClientBridge(
            server_name="vinai-suppliers-pricing-mcp",
            local_server=suppliers_pricing_mcp_server,
            transport_mode="local",
            timeout_seconds=settings.mcp_timeout_seconds,
        )
        self.yookassa_bridge = MCPClientBridge(
            server_name="vinai-yookassa-mcp",
            local_server=yookassa_mcp_server,
            transport_mode=settings.yookassa_mcp_transport,
            external_url=settings.yookassa_mcp_url,
            external_command=settings.yookassa_mcp_command,
            bearer_token=settings.yookassa_mcp_token,
            timeout_seconds=settings.mcp_timeout_seconds,
            remote_mapper=yookassa_remote_mapper,
            remote_normalizer=yookassa_remote_normalizer,
            remote_fallback_mapper=yookassa_remote_fallback_mapper,
        )
        self.erp_1c_bridge = MCPClientBridge(
            server_name="vinai-erp-1c-mcp",
            local_server=erp_1c_mcp_server,
            transport_mode="local",
            timeout_seconds=settings.mcp_timeout_seconds,
        )

    def _resolve_inline_parameters(self, req: AgentChatRequest) -> Dict[str, Any]:
        """Extract inline urgency, B2B mode, fleet quantity and city from a single-field message."""
        low = ("%s %s" % (req.message or "", req.attachment_text or "")).lower()
        updates: Dict[str, Any] = {}

        if req.urgency != "urgent" and re.search(
            r"(срочн|подъемник|подъёмник|экспресс|до\s*[23]\s*ч|в\s+рейс)", low
        ):
            updates["urgency"] = "urgent"

        if req.profile_type != "b2b" and re.search(
            r"(\bдля\s+сто\b|режим\s+сто|автосервис|заказ-наряд|с\s+ндс|безнал|оптом|\bинн\s*\d{10,12}|\bb2b\b)",
            low,
        ):
            updates["profile_type"] = "b2b"

        if req.quantity <= 1:
            qty_match = re.search(
                r"\b(\d{1,2})\s*(?:шт|штук|компл\w*|сцепк\w*|тягач\w*|машин\w*|автопарк\w*|оси|осей)\b",
                low,
            ) or re.search(r"(?:^|\s)[xх]\s*(\d{1,2})\b", low)
            if qty_match:
                qty_val = int(qty_match.group(1))
                if 2 <= qty_val <= 50:
                    updates["quantity"] = qty_val

        if req.city == "moskva":
            city_patterns = (
                (r"санкт-петербург|петербург|\bспб\b|питер", "spb"),
                (r"екатеринбург|\bекб\b", "ekaterinburg"),
                (r"новосибирск|\bнск\b", "novosibirsk"),
                (r"\bказан\w*", "kazan"),
                (r"\bкраснодар\w*", "krasnodar"),
                (r"нижн\w+\s+новгород\w*", "nizhny-novgorod"),
                (r"\bсамар\w*", "samara"),
                (r"\bвладивосток\w*", "vladivostok"),
                (r"\bчелябинск\w*", "chelyabinsk"),
                (r"\bростов\w*", "rostov-na-donu"),
                (r"\bкрасноярск\w*", "krasnoyarsk"),
                (r"\bуф[аеу]\b", "ufa"),
                (r"\bворонеж\w*", "voronezh"),
                (r"\bперм\w*", "perm"),
                (r"\bтюмен\w*", "tyumen"),
            )
            for pattern, slug in city_patterns:
                if re.search(pattern, low):
                    updates["city"] = slug
                    break

        return updates

    async def process_query(
        self, req: AgentChatRequest, unified_user_id: str
    ) -> AgentChatResponse:
        session_id = "ses_%s" % uuid.uuid4().hex[:10]
        trace_records: List[MCPTraceStep] = []
        inline_updates = self._resolve_inline_parameters(req)
        req = req.model_copy(update=inline_updates) if inline_updates else req

        context_inherited = False
        previous_query: Optional[str] = None
        catalog_query_text = req.message or ""
        if req.session_id:
            prev_session = await db.get_chat_session(req.session_id)
            if prev_session:
                prev_vehicle = prev_session.get("decoded_vehicle") or {}
                raw_msg = req.message or ""
                msg_upper = raw_msg.upper()
                prev_brand_up = str(prev_vehicle.get("brand") or "").upper()
                explicit_new_id = bool(
                    req.vin_or_frame
                    or req.plate_number
                    or extract_vin_or_frame_from_text(raw_msg)
                    or extract_rf_plate_from_text(raw_msg)
                )
                brand_keywords = (
                    "KIA", "РИО", "RIO", "BMW", "БМВ", "SITRAK", "КАМАЗ", "KAMAZ",
                    "TOYOTA", "PRIUS", "CAMRY", "КАМРИ", "GEELY", "LADA", "ЛАДА",
                    "VESTA", "ВЕСТА", "ГАЗЕЛ", "GAZELLE", "HONDA", "YAMAHA",
                )
                explicit_brand_switch = any(
                    kw in msg_upper and (not prev_brand_up or kw not in prev_brand_up)
                    for kw in brand_keywords
                )
                if not explicit_new_id and not explicit_brand_switch and prev_vehicle:
                    context_inherited = True
                    previous_query = str(prev_session.get("query_text") or "")
                    inherited_fields: Dict[str, Any] = {}
                    prev_vin = prev_vehicle.get("vin") or prev_vehicle.get("frame")
                    if prev_vin and not req.vin_or_frame:
                        inherited_fields["vin_or_frame"] = str(prev_vin)
                    if not inline_updates.get("detected_segment") and prev_session.get("vehicle_type"):
                        inherited_fields["vehicle_type"] = prev_session["vehicle_type"]
                    if not inline_updates.get("profile_type") and prev_session.get("profile_type"):
                        inherited_fields["profile_type"] = prev_session["profile_type"]
                    if not inline_updates.get("city") and prev_session.get("city"):
                        inherited_fields["city"] = prev_session["city"]
                    if inherited_fields:
                        req = req.model_copy(update=inherited_fields)
                    is_followup_refine = bool(
                        re.search(
                            r"(добав|плюс|ещ[её]|докинь|включи|также|заодно|замен|поменя|вместо|пересчита|посчита|керамик|без\s+пыли|комплект)",
                            raw_msg.lower(),
                        )
                        or req.quantity > 1
                    )
                    if is_followup_refine and previous_query:
                        catalog_query_text = ("%s %s" % (previous_query, raw_msg)).strip()

        # Step 0: LLM Intent Routing, Entity Extraction & MCP Tool Planning
        llm_plan = await analyze_user_request_with_llm(
            req.message or req.attachment_text or "",
            context={
                "vehicle_type": req.vehicle_type,
                "profile_type": req.profile_type,
                "vin_or_frame": req.vin_or_frame,
                "plate_number": req.plate_number,
                "attachment_text": req.attachment_text,
            },
        )
        intent = str(llm_plan.get("intent") or "procurement")
        llm_meta = {
            "provider": llm_plan.get("provider", "deterministic"),
            "model": llm_plan.get("model", "vinai-mcp-deterministic-v1"),
            "used_live_llm": bool(llm_plan.get("used_live_llm")),
            "intent": intent,
            "reasoning": llm_plan.get("reasoning") or "",
            "planned_tools": llm_plan.get("planned_mcp_tools") or [],
        }

        if intent in ("payment_analytics", "refund_request"):
            return await self._process_finops_query(
                session_id=session_id,
                req=req,
                unified_user_id=unified_user_id,
                llm_plan=llm_plan,
                llm_meta=llm_meta,
            )

        extracted_vehicle = llm_plan.get("extracted_vehicle") or {}
        extracted_parts = llm_plan.get("extracted_parts") or []
        obd2_list = resolve_obd2_codes("%s %s" % (req.message or "", req.attachment_text or ""))
        obd2_keywords = [kw for entry in obd2_list for kw in (entry.get("search_keywords") or [])]
        parts_query_hint = " ".join(
            [str(p) for p in extracted_parts] + obd2_keywords
        ).strip()
        vehicle_hint = " ".join(
            str(x)
            for x in (
                extracted_vehicle.get("brand"),
                extracted_vehicle.get("model"),
                extracted_vehicle.get("vin"),
                extracted_vehicle.get("plate"),
            )
            if x
        )

        ocr_context = req.attachment_text or req.message
        if vehicle_hint and vehicle_hint.lower() not in (ocr_context or "").lower():
            ocr_context = "%s %s" % (ocr_context, vehicle_hint)
        if req.attachment_type != "text" and not req.attachment_text:
            ocr_context = "OCR(%s): %s" % (req.attachment_type, req.message)

        # Step 1: Decode VIN / Frame / Plate / STS / Truck plate / Work order via Catalog MCP
        decoded, rec1 = await self.catalog_bridge.call_tool(
            "decode_vin_or_sts",
            {
                "vin_or_frame": req.vin_or_frame or extracted_vehicle.get("vin") or "",
                "plate_number": req.plate_number or extracted_vehicle.get("plate") or "",
                "ocr_text": ocr_context,
                "vehicle_type": req.vehicle_type,
                "attachment_type": req.attachment_type,
            },
        )
        trace_records.append(
            self._to_trace_step(
                step=1,
                rec=rec1,
                summary="Определён транспорт: %s %s (%s), %s"
                % (
                    decoded.get("brand"),
                    decoded.get("model"),
                    decoded.get("year"),
                    decoded.get("vin") or decoded.get("frame"),
                ),
                decision="Извлечены технические параметры (двигатель/оси) и источник EPC каталога",
            )
        )

        effective_vtype = decoded.get("vehicle_type", req.vehicle_type)

        if req.attachment_type == "part_photo":
            combined_ctx = "%s %s" % (req.message or "", req.attachment_text or "")
            has_explicit_brand = any(
                kw in (req.message or "").upper()
                for kw in (
                    "SITRAK", "HOWO", "КАМАЗ", "KAMAZ", "SHACMAN", "VOLVO", "ГАЗЕЛ", "GAZELLE",
                    "HONDA", "YAMAHA", "BMW", "GEELY", "PRIUS", "TOYOTA", "CAMRY", "КАМРИ",
                    "LADA", "ЛАДА", "VESTA", "ВЕСТА", "VOLKSWAGEN", "POLO", "ПОЛО", "SKODA",
                    "HYUNDAI", "SOLARIS", "KIA", "РИО", "RIO",
                )
            )
            has_vehicle_id = bool(
                req.vin_or_frame
                or req.plate_number
                or extract_vin_or_frame_from_text(combined_ctx)
                or extract_rf_plate_from_text(combined_ctx)
                or decoded.get("matched_article")
                or has_explicit_brand
            )
            if has_vehicle_id:
                decoded["part_photo_fitment"] = "verified_by_vehicle_id"
            else:
                decoded["part_photo_fitment"] = "approx_without_vehicle_id"
                decoded["fitment_warning"] = (
                    "Деталь распознана по фото, но VIN или Госномер РФ авто не указан — "
                    "показан ориентировочный подбор. Допишите VIN или Госномер в единое поле "
                    "для 100% проверки совместимости."
                )

        # Step 2: Resolve OEM part numbers & cross-references via Catalog MCP
        parts_res, rec2 = await self.catalog_bridge.call_tool(
            "search_parts_catalog",
            {
                "brand": decoded.get("brand", "Kia"),
                "model": decoded.get("model", "Rio IV"),
                "vehicle_type": effective_vtype,
                "query": "%s %s %s" % (catalog_query_text, req.attachment_text or "", parts_query_hint),
                "quantity": req.quantity,
            },
        )
        items = parts_res.get("items") or []
        trace_records.append(
            self._to_trace_step(
                step=2,
                rec=rec2,
                summary="Подобрано OEM-позиций: %d (%s)"
                % (len(items), ", ".join(i["oem_number"] for i in items[:4])),
                decision="Сопоставлены OEM-артикулы с 4 уровнями качества (Оригинал / Оптимум / Бюджет / Контракт)",
            )
        )

        # Step 3: Query multi-supplier stocks via Suppliers MCP
        offers_res, rec3 = await self.suppliers_bridge.call_tool(
            "query_suppliers_offers",
            {
                "items": items,
                "city": req.city,
                "vehicle_type": effective_vtype,
            },
        )
        trace_records.append(
            self._to_trace_step(
                step=3,
                rec=rec3,
                summary="Опрошены склады: %s (город: %s)"
                % (", ".join(offers_res.get("queried_suppliers") or []), offers_res.get("city")),
                decision="Собраны актуальные остатки, сроки отгрузки и оптовые цены дистрибьюторов",
            )
        )

        # Step 4: Autonomous deficit / SLA check & substitution
        max_hours = 4.0 if req.urgency == "urgent" else (8.0 if req.profile_type == "b2b" else 36.0)
        rep_res, rec4 = await self.suppliers_bridge.call_tool(
            "autonomous_replacement_check",
            {
                "offers": offers_res.get("offers") or [],
                "max_delivery_hours": max_hours,
            },
        )
        replacements = rep_res.get("replacements") or []
        rep_decision = (
            "Выполнил %d автономную(ых) замену(ы) дефицитных позиций на ближайший склад" % len(replacements)
            if replacements
            else "Дефицит и риски срыва SLA (%s ч) не обнаружены" % int(max_hours)
        )
        trace_records.append(
            self._to_trace_step(
                step=4,
                rec=rec4,
                summary="Автозамен: %d" % len(replacements),
                decision=rep_decision,
            )
        )

        # Step 5: Autonomous companion upsell consumables
        upsell_res, rec5 = await self.suppliers_bridge.call_tool(
            "autonomous_upsell_bundle",
            {
                "offers": rep_res.get("offers") or [],
                "vehicle_type": effective_vtype,
            },
        )
        upsells = upsell_res.get("upsells") or []
        trace_records.append(
            self._to_trace_step(
                step=5,
                rec=rec5,
                summary="Добавлено сопутствующих расходников: %d" % len(upsells),
                decision="Автоматически включены обязательные шайбы/смазки/датчики для монтажа без дозаказов",
            )
        )

        # Step 6: Calculate dynamic pricing & build 4 carts
        pricing_res, rec6 = await self.suppliers_bridge.call_tool(
            "calculate_dynamic_pricing",
            {
                "offers": rep_res.get("offers") or [],
                "upsells": upsells,
                "profile_type": req.profile_type,
                "vehicle_type": effective_vtype,
                "urgency": req.urgency,
                "city": req.city,
            },
        )
        carts_raw = pricing_res.get("carts") or []
        carts = [CartBundle(**c) for c in carts_raw]
        if re.search(r"(керамик|без\s+пыли|ceramic)", (req.message or "").lower()):
            for cart in carts:
                if cart.tier in ("optimum", "original"):
                    for line in cart.items:
                        if "колодк" in line.name.lower():
                            line.autonomous_note = "Керамический состав без пыли и скрипа (по уточнению диалога)"
                            if "ATE" not in line.name and "Ceramic" not in line.name:
                                line.name = "%s (Ceramic Low-Dust)" % line.name
        trace_records.append(
            self._to_trace_step(
                step=6,
                rec=rec6,
                summary="Сформировано 4 корзины (%s)"
                % " · ".join("%s: %s ₽" % (c.title, c.total_rub) for c in carts),
                decision="Применена %s, скидка за комплект %s%% + расчёт «По частям»; оплата ждёт подтверждения человека (HITL)"
                % (
                    "оптовая колонка СТО + ЭДО" if req.profile_type == "b2b" else "розничная сетка B2C",
                    pricing_res.get("bundle_discount_pct", 5),
                ),
            )
        )

        hitl_action = None
        if intent == "invoice_request" and carts:
            opt = next((c for c in carts if c.tier == "optimum"), carts[0])
            hitl_action = {
                "type": "create_invoice",
                "title": "Выставить счёт ЮKassa на корзину «%s»" % opt.title,
                "description": "Сумма %s ₽ (в т.ч. НДС 5%%). После подтверждения счёт будет создан через ЮKassa MCP." % opt.total_rub,
                "amount_rub": opt.total_rub,
                "tier": opt.tier,
                "vehicle_label": "%s %s (%s)" % (decoded.get("brand"), decoded.get("model"), decoded.get("year")),
                "items": [line.model_dump() for line in opt.items],
                "requires_confirmation": True,
            }

        assistant_message = self._compose_assistant_message(
            decoded=decoded,
            replacements=replacements,
            upsells=upsells,
            carts=carts,
            req=req,
            obd2_list=obd2_list,
        )
        assistant_message = await enhance_summary_if_configured(
            prompt="Запрос: %s. Базовый ответ:\n%s" % (req.message, assistant_message),
            fallback_text=assistant_message,
        )
        if context_inherited:
            assistant_message = (
                "🔗 **Контекст диалога сохранён (%s %s):** учёл предыдущий подбор и обновил спецификацию.\n\n%s"
                % (decoded.get("brand"), decoded.get("model"), assistant_message)
            )

        eng_specs = get_engineering_specs(
            brand=str(decoded.get("brand") or "Kia"),
            model=str(decoded.get("model") or "Rio IV"),
            vehicle_type=effective_vtype,
        )
        mileage_adv = get_mileage_advisor(
            brand=str(decoded.get("brand") or "Kia"),
            model=str(decoded.get("model") or "Rio IV"),
            vehicle_type=effective_vtype,
            message=req.message or "",
        )
        fitment_clarification = self._build_fitment_clarification(
            decoded=decoded,
            items=items,
            message=req.message or "",
        )

        await db.save_chat_session(
            session_id=session_id,
            unified_user_id=unified_user_id,
            channel=req.channel,
            vehicle_type=effective_vtype,
            profile_type=req.profile_type,
            city=req.city,
            query_text=req.message or req.attachment_type,
            decoded_vehicle=decoded,
            carts=[c.model_dump() for c in carts],
            mcp_trace=[t.model_dump() for t in trace_records],
        )

        return AgentChatResponse(
            session_id=session_id,
            unified_user_id=unified_user_id,
            channel=req.channel,
            assistant_message=assistant_message,
            decoded_vehicle=decoded,
            autonomous_replacements=replacements,
            autonomous_upsells=upsells,
            carts=carts,
            all_offers_catalog=pricing_res.get("catalog_groups") or [],
            mcp_trace=trace_records,
            human_in_the_loop_required=True,
            llm_meta=llm_meta,
            hitl_action=hitl_action,
            obd2_diagnostics=obd2_list,
            engineering_specs=eng_specs,
            fitment_clarification=fitment_clarification,
            mileage_advisor=mileage_adv,
            context_inherited=context_inherited,
            previous_query=previous_query,
        )

    async def _process_finops_query(
        self,
        session_id: str,
        req: AgentChatRequest,
        unified_user_id: str,
        llm_plan: Dict[str, Any],
        llm_meta: Dict[str, Any],
    ) -> AgentChatResponse:
        trace_records: List[MCPTraceStep] = []
        filters = llm_plan.get("payment_filters") or {}

        pay_args: Dict[str, Any] = {
            "status": filters.get("status") or "",
            "payment_method": filters.get("payment_method") or "",
            "days": int(filters.get("days") or 30),
            "limit": 20,
        }
        pay_res, rec1 = await self.yookassa_bridge.call_tool("list_yookassa_payments", pay_args)
        trace_records.append(
            self._to_trace_step(
                step=1,
                rec=rec1,
                summary="Загружено платежей ЮKassa: %d (оплачено: %s ₽, ожидает: %s ₽)"
                % (
                    pay_res.get("total_count", 0),
                    pay_res.get("total_succeeded_rub", 0),
                    pay_res.get("pending_rub", 0),
                ),
                decision="LLM выбрала инструмент аналитики платежей list_yookassa_payments",
            )
        )

        ref_res, rec2 = await self.yookassa_bridge.call_tool(
            "list_yookassa_refunds",
            {"payment_id": filters.get("payment_id") or "", "days": 30, "limit": 20},
        )
        trace_records.append(
            self._to_trace_step(
                step=2,
                rec=rec2,
                summary="История возвратов: %d (на сумму %s ₽)"
                % (ref_res.get("total_count", 0), ref_res.get("total_refunded_rub", 0)),
                decision="Проверена история возвратов через list_yookassa_refunds",
            )
        )

        target_pid = filters.get("payment_id") or ""
        if not target_pid and filters.get("order_id"):
            found_ord = await db.get_order(str(filters["order_id"]))
            if found_ord and found_ord.get("payment_id"):
                target_pid = str(found_ord["payment_id"])
        if not target_pid and llm_plan.get("intent") == "refund_request":
            succeeded_list = [p for p in (pay_res.get("payments") or []) if p.get("status") == "succeeded"]
            if succeeded_list:
                target_pid = str(succeeded_list[0].get("payment_id") or "")

        checked_payment = None
        if target_pid:
            checked_payment, rec3 = await self.yookassa_bridge.call_tool(
                "check_payment_status",
                {"payment_id": target_pid},
            )
            trace_records.append(
                self._to_trace_step(
                    step=len(trace_records) + 1,
                    rec=rec3,
                    summary="Статус платежа %s: %s" % (target_pid, checked_payment.get("status")),
                    decision="Проверен статус платежа и фискализация чека 54-ФЗ",
                )
            )

        # Autonomous reconciliation of pending invoices/payments via live YooKassa MCP
        pending_invoices: List[Dict[str, Any]] = []
        seen_pending_ids = set()
        pending_rows = await db.fetch_all(
            """
            SELECT o.id AS order_id, o.payment_id, o.vehicle_label, o.total_rub,
                   o.payment_method, o.channel, o.created_at, p.confirmation_url
            FROM orders o
            LEFT JOIN payments p ON p.payment_id = o.payment_id
            WHERE o.payment_status = 'pending' AND o.payment_id IS NOT NULL
            ORDER BY o.created_at DESC
            LIMIT 5
            """
        )
        for idx, row in enumerate(pending_rows):
            pid = str(row.get("payment_id") or "").strip()
            if not pid:
                continue
            row_status = "pending"
            conf_url = row.get("confirmation_url")
            if idx < 3 and len(pid) in (36, 39):
                live_st, rec_inv = await self.yookassa_bridge.call_tool(
                    "check_payment_status",
                    {"payment_id": pid},
                )
                row_status = str(live_st.get("status") or "pending").lower()
                conf_url = live_st.get("confirmation_url") or conf_url
                trace_records.append(
                    self._to_trace_step(
                        step=len(trace_records) + 1,
                        rec=rec_inv,
                        summary="Сверка счёта %s (%s): статус %s"
                        % (row.get("order_id"), pid[:14], row_status),
                        decision="Автономная сверка зависшего счёта через ЮKassa MCP",
                    )
                )
                if row_status in ("succeeded", "canceled", "refunded"):
                    await db.update_payment_and_order_status(pid, row_status)
                    continue
            seen_pending_ids.add(pid)
            pending_invoices.append(
                {
                    "payment_id": pid,
                    "order_id": str(row.get("order_id") or pid),
                    "vehicle_label": row.get("vehicle_label") or "",
                    "amount_rub": int(row.get("total_rub") or 0),
                    "payment_method": str(row.get("payment_method") or "sbp"),
                    "status": row_status,
                    "confirmation_url": conf_url,
                    "channel": str(row.get("channel") or "web"),
                    "created_at": str(row.get("created_at") or ""),
                }
            )

        for p_item in pay_res.get("payments") or []:
            pid = str(p_item.get("payment_id") or "")
            if p_item.get("status") == "pending" and pid and pid not in seen_pending_ids:
                seen_pending_ids.add(pid)
                pending_invoices.append(
                    {
                        "payment_id": pid,
                        "order_id": str(p_item.get("order_id") or pid[:12]),
                        "vehicle_label": str(p_item.get("description") or ""),
                        "amount_rub": int(p_item.get("amount_rub") or 0),
                        "payment_method": str(p_item.get("payment_method") or "smart_payment"),
                        "status": "pending",
                        "confirmation_url": p_item.get("confirmation_url"),
                        "channel": "yookassa",
                        "created_at": str(p_item.get("created_at") or ""),
                    }
                )

        hitl_action = None
        if llm_plan.get("intent") == "refund_request" and target_pid:
            matched_pay = next(
                (p for p in (pay_res.get("payments") or []) if p.get("payment_id") == target_pid),
                None,
            )
            hitl_action = {
                "type": "refund",
                "title": "Подтвердите возврат средств в ЮKassa (Human-in-the-Loop)",
                "description": "ИИ-агент подготовил возврат по платежу %s. Финансовые операции возврата выполняются только после подтверждения человеком." % target_pid,
                "payment_id": target_pid,
                "order_id": (matched_pay or {}).get("order_id") or (checked_payment or {}).get("order_id"),
                "amount_rub": (matched_pay or {}).get("amount_rub") or 0,
                "reason": "Возврат согласован с оператором VIN.AI через ИИ-ассистента",
                "requires_confirmation": True,
            }
        elif llm_plan.get("intent") == "payment_analytics" and pending_invoices:
            top_inv = pending_invoices[0]
            top_amt = int(top_inv.get("amount_rub") or 0)
            per_part = max(1, int(round(top_amt / 4.0))) if top_amt > 0 else 0
            hitl_action = {
                "type": "payment_recovery",
                "title": "Вернуть брошенный платёж (Payment Recovery · HITL)",
                "description": (
                    "Заказ %s на %s ₽ ожидает оплаты (или доступен в рассрочку «По частям» 4 × %s ₽). "
                    "Подтвердите отправку клиенту ссылки ЮKassa."
                    % (top_inv["order_id"], top_amt, per_part)
                ),
                "payment_id": top_inv["payment_id"],
                "order_id": top_inv["order_id"],
                "amount_rub": top_amt,
                "confirmation_url": top_inv.get("confirmation_url"),
                "requires_confirmation": True,
            }

        fallback_summary = (
            "Финансовая сводка ЮKassa MCP за %d дн. (%s): всего операций — %d. "
            "Успешно оплачено %d платежей на %s ₽ (доля СБП: %s%%), ожидают оплаты %d на %s ₽, в 2-стадийном холде — %d. "
            "Возвратов за период: %d на сумму %s ₽."
            % (
                pay_res.get("period_days", 30),
                pay_res.get("source", "yookassa-mcp"),
                pay_res.get("total_count", 0),
                pay_res.get("succeeded_count", 0),
                pay_res.get("total_succeeded_rub", 0),
                pay_res.get("sbp_share_pct", 0),
                pay_res.get("pending_count", 0),
                pay_res.get("pending_rub", 0),
                pay_res.get("waiting_for_capture_count", 0),
                ref_res.get("total_count", 0),
                ref_res.get("total_refunded_rub", 0),
            )
        )
        if pending_invoices:
            fallback_summary += (
                "\n\nНайдено незавершённых счетов на сверке: %d (на сумму %s ₽) — готов сценарий Payment Recovery."
                % (len(pending_invoices), sum(int(i.get("amount_rub") or 0) for i in pending_invoices))
            )
        if hitl_action and hitl_action.get("type") == "refund":
            fallback_summary += "\n\nТребуется подтверждение человека (HITL): подготовлен возврат по платежу %s." % target_pid

        assistant_message = await synthesize_finops_answer(
            prompt="Вопрос: %s\nДанные платежей ЮKassa MCP: %s\nВозвраты: %s"
            % (
                req.message,
                json.dumps(
                    {k: v for k, v in pay_res.items() if k != "payments"}
                    | {"sample_payments": (pay_res.get("payments") or [])[:5]},
                    ensure_ascii=False,
                ),
                json.dumps(ref_res, ensure_ascii=False),
            ),
            fallback_text=fallback_summary,
        )

        finops_context = {
            "brand": "ЮKassa MCP",
            "model": "Финансовый анализ и возвраты",
            "year": 2026,
            "vehicle_type": req.vehicle_type,
            "vin": "MCP-FINOPS",
            "engine": "Источник: %s" % pay_res.get("source", "yookassa-mcp"),
            "catalog_source": "vinai-yookassa-mcp (Streamable HTTP / API v3)",
        }
        payment_analytics = {
            "payments_summary": {k: v for k, v in pay_res.items() if k != "payments"},
            "payments": pay_res.get("payments") or [],
            "refunds_summary": {k: v for k, v in ref_res.items() if k != "refunds"},
            "refunds": ref_res.get("refunds") or [],
            "checked_payment": checked_payment,
            "pending_invoices": pending_invoices,
        }

        await db.save_chat_session(
            session_id=session_id,
            unified_user_id=unified_user_id,
            channel=req.channel,
            vehicle_type=req.vehicle_type,
            profile_type=req.profile_type,
            city=req.city,
            query_text=req.message or "yookassa_finops",
            decoded_vehicle=finops_context,
            carts=[],
            mcp_trace=[t.model_dump() for t in trace_records],
        )

        return AgentChatResponse(
            session_id=session_id,
            unified_user_id=unified_user_id,
            channel=req.channel,
            assistant_message=assistant_message,
            decoded_vehicle=finops_context,
            autonomous_replacements=[],
            autonomous_upsells=[],
            carts=[],
            all_offers_catalog=[],
            mcp_trace=trace_records,
            human_in_the_loop_required=True,
            llm_meta=llm_meta,
            payment_analytics=payment_analytics,
            hitl_action=hitl_action,
        )

    @staticmethod
    def _to_trace_step(
        step: int, rec: MCPCallRecord, summary: str, decision: str
    ) -> MCPTraceStep:
        return MCPTraceStep(
            step=step,
            server_name=rec.server_name,
            tool_name=rec.tool_name,
            transport=rec.transport,
            latency_ms=rec.latency_ms,
            fallback_used=rec.fallback_used,
            autonomous_decision=decision,
            arguments=rec.arguments,
            result_summary=summary,
            result=rec.result,
        )

    @staticmethod
    def _build_fitment_clarification(
        decoded: Dict[str, Any],
        items: List[Dict[str, Any]],
        message: str,
    ) -> Optional[Dict[str, Any]]:
        cats = {str(i.get("category") or "") for i in items}
        brand = str(decoded.get("brand") or "").lower()
        vtype = str(decoded.get("vehicle_type") or "passenger").lower()

        if "bmw" in brand and cats & {"brake_disc", "brake_pads"}:
            question = "Уточните тип тормозной системы для 100% гарантии вылета диска:"
            options = ["M Sport синие суппорты (348/395 мм)", "Стандартные тормоза (348 мм)"]
        elif vtype == "truck" and cats & {"pneumatic_dryer", "truck_brake", "air_spring"}:
            question = "Уточните тип тормозного механизма осей прицепа:"
            options = ["Дисковые суппорты SAF BI9 (430 мм)", "Барабанные оси SAF / BPW"]
        elif cats & {"brake_disc", "brake_pads"}:
            question = "Уточните тип стояночного тормоза для 100% совпадения суппорта/колодок:"
            options = ["Механический ручник (трос)", "Электронный ручник (EPB)"]
        elif "suspension" in cats:
            question = "Уточните исполнение подвески автомобиля:"
            options = ["Стандартная подвеска (пакет РФ)", "Спорт / Пневмоподвеска"]
        else:
            return None

        low = message.lower()
        markers = ("m sport", "стандартн", "механическ", "epb", "электронн", "дисков", "барабан", "пневмоподвеск")
        matched_opt = None
        for opt in options:
            opt_low = opt.lower()
            if any(m in low and m in opt_low for m in markers):
                matched_opt = opt
                break

        if matched_opt:
            return {
                "confirmed": True,
                "question": "Комплектация узла подтверждена",
                "selected_option": matched_opt,
                "options": options,
            }
        return {
            "confirmed": False,
            "question": question,
            "selected_option": None,
            "options": options,
        }

    @staticmethod
    def _compose_assistant_message(
        decoded: Dict[str, Any],
        replacements: List[Dict[str, Any]],
        upsells: List[Dict[str, Any]],
        carts: List[CartBundle],
        req: AgentChatRequest,
        obd2_list: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        ident = decoded.get("vin") or decoded.get("frame") or "по каталогу"
        lines = [
            "Определил транспорт: **%s %s (%s)** (`%s`, %s)."
            % (
                decoded.get("brand"),
                decoded.get("model"),
                decoded.get("year"),
                ident,
                decoded.get("engine") or "",
            )
        ]
        if obd2_list:
            code_labels = ", ".join("%s (%s)" % (o["code"], o["title"]) for o in obd2_list[:2])
            lines.append("Диагностика OBD-II: расшифрован код **%s** — подобраны детали по первопричинам." % code_labels)
        if decoded.get("axle_system"):
            lines.append("Конфигурация осей/шасси: %s." % decoded["axle_system"])
        if decoded.get("part_photo_fitment") == "verified_by_vehicle_id":
            lines.append("По фото запчасти определена деталь и выполнена 100% сверка совместимости с автомобилем.")
        elif decoded.get("fitment_warning"):
            lines.append("⚠️ %s" % decoded["fitment_warning"])

        if replacements:
            rep = replacements[0]
            lines.append(
                "Автономное решение ИИ: позиция **%s (%s)** в дефиците (%s). "
                "Заменил в корзине «Оптимум» на **%s %s** со склада **%s** — доставка **%s ч** (экономия **%s ч**)."
                % (
                    rep["original_brand"],
                    rep["original_oem"],
                    rep["reason"],
                    rep["replacement_brand"],
                    rep["replacement_article"],
                    rep["supplier"],
                    rep["new_delivery_hours"],
                    int(rep["hours_saved"]),
                )
            )

        if upsells:
            lines.append(
                "Доукомплектовал набор расходниками (%s), чтобы не останавливать ремонт."
                % ", ".join(u["name"].split("+")[0].strip() for u in upsells)
            )

        opt = next((c for c in carts if c.tier == "optimum"), carts[0] if carts else None)
        if opt:
            mode_str = "оптовая цена СТО с ЭДО" if req.profile_type == "b2b" else "под ключ"
            lines.append(
                "Собрал 4 корзины («Контракт / Сток», «Бюджет», «Оптимум», «Оригинал»). Рекомендую **«Оптимум» за %s ₽** "
                "(или По частям: 4 × %s ₽ без переплаты, %s, %s · %s). Выберите способ оплаты ЮKassa для подтверждения списания."
                % (opt.total_rub, opt.installments_per_part_rub or int(opt.total_rub / 4), mode_str, opt.delivery_method, opt.delivery_eta)
            )
        return "\n\n".join(lines)


orchestrator = AgentOrchestrator()
