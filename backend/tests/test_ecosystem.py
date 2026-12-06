"""Comprehensive automated test suite for VIN.AI Ecosystem (MCP + Backend + Omnichannel + 8 New Features)."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_TEST_DB_DIR = tempfile.mkdtemp(prefix="vinai_test_db_")
os.environ["VINAI_SQLITE_PATH"] = str(Path(_TEST_DB_DIR) / "test_vinai.db")
os.environ["DATABASE_URL"] = ""
os.environ["LLM_PROVIDER"] = "deterministic"
os.environ["YOOKASSA_MCP_TOKEN"] = ""
os.environ["YOOKASSA_MCP_TRANSPORT"] = "local"

from backend.main import app  # noqa: E402
from mcp_servers.catalog_mcp import catalog_mcp_server  # noqa: E402
from mcp_servers.erp_1c_mcp import erp_1c_mcp_server  # noqa: E402
from mcp_servers.protocol import MCPClientBridge  # noqa: E402
from mcp_servers.suppliers_pricing_mcp import suppliers_pricing_mcp_server  # noqa: E402
from mcp_servers.yookassa_mcp import (  # noqa: E402
    _build_54fz_receipt,
    yookassa_mcp_server,
    yookassa_remote_fallback_mapper,
    yookassa_remote_mapper,
    yookassa_remote_normalizer,
)


class TestVinAiEcosystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(_TEST_DB_DIR, ignore_errors=True)

    def test_01_health_and_mcp_tools_registry(self) -> None:
        res = self.client.get("/api/v1/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(len(body["mcp_servers"]), 4)

        tools_res = self.client.get("/api/v1/mcp/tools")
        self.assertEqual(tools_res.status_code, 200)
        servers = tools_res.json()["servers"]
        total_tools = sum(len(s["tools"]) for s in servers)
        self.assertEqual(total_tools, 23)

        # Unified Streamable HTTP /api/v1/mcp/rpc initialize + error check
        rpc_init = self.client.post(
            "/api/v1/mcp/rpc",
            json={"jsonrpc": "2.0", "id": 10, "method": "initialize", "params": {}},
        )
        self.assertEqual(rpc_init.status_code, 200)
        self.assertEqual(rpc_init.json()["result"]["serverInfo"]["name"], "vinai-mcp-gateway")

        rpc_missing = self.client.post(
            "/api/v1/mcp/rpc",
            json={"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}},
        )
        self.assertEqual(rpc_missing.status_code, 200)
        self.assertEqual(rpc_missing.json()["error"]["code"], -32601)

    def test_02_mcp_stdio_transport_subprocess(self) -> None:
        """Verify real JSON-RPC 2.0 MCP execution over stdio subprocess (catalog & 1C)."""
        init_req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        list_req = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        call_req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "decode_vin_or_sts",
                    "arguments": {"vin_or_frame": "ZVW30-1245890", "vehicle_type": "passenger"},
                },
            }
        )
        proc = subprocess.run(
            [sys.executable, "-m", "mcp_servers.catalog_mcp", "--stdio"],
            input=f"{init_req}\n{list_req}\n{call_req}\n",
            text=True,
            capture_output=True,
            cwd=str(ROOT),
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        responses = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
        self.assertEqual(len(responses), 3)
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(len(responses[1]["result"]["tools"]), 4)
        decoded = responses[2]["result"]["structuredContent"]
        self.assertEqual(decoded["brand"], "Toyota")
        self.assertIn("Prius", decoded["model"])

        # Also check erp_1c_mcp over stdio
        proc_1c = subprocess.run(
            [sys.executable, "-m", "mcp_servers.erp_1c_mcp", "--stdio"],
            input=f"{init_req}\n{list_req}\n",
            text=True,
            capture_output=True,
            cwd=str(ROOT),
            timeout=10,
        )
        self.assertEqual(proc_1c.returncode, 0, proc_1c.stderr)
        resp_1c = [json.loads(line) for line in proc_1c.stdout.strip().splitlines() if line.strip()]
        self.assertEqual(len(resp_1c[1]["result"]["tools"]), 3)

    def test_03_all_three_hackathon_demo_scenarios_with_4_carts(self) -> None:
        for sc_id in ("b2c_sts_kia_rio", "b2b_sto_urgent_bmw", "truck_fleet_sitrak_saf"):
            res = self.client.post(f"/api/v1/agent/demo/{sc_id}")
            self.assertEqual(res.status_code, 200, f"Failed scenario {sc_id}")
            data = res.json()
            self.assertEqual(len(data["carts"]), 4)
            tiers = [c["tier"] for c in data["carts"]]
            self.assertEqual(tiers, ["contract", "budget", "optimum", "original"])
            self.assertGreaterEqual(len(data.get("all_offers_catalog") or []), 1)
            for grp in data["all_offers_catalog"]:
                self.assertGreaterEqual(len(grp["variants"]), 4)
            for cart in data["carts"]:
                self.assertGreater(cart["installments_per_part_rub"], 0)
                self.assertEqual(cart["vat_rate_pct"], 5)
                self.assertGreater(cart["vat_amount_rub"], 0)
            self.assertGreaterEqual(len(data["mcp_trace"]), 6)
            self.assertTrue(data["human_in_the_loop_required"])

            if sc_id == "b2b_sto_urgent_bmw":
                self.assertGreaterEqual(len(data["autonomous_replacements"]), 1)
                self.assertEqual(data["autonomous_replacements"][0]["replacement_brand"], "Zimmermann Coat Z")

            if sc_id == "truck_fleet_sitrak_saf":
                self.assertEqual(data["decoded_vehicle"]["vehicle_type"], "truck")
                self.assertGreaterEqual(len(data["autonomous_replacements"]), 1)

    def test_04_moto_lcv_and_rf_plate_lookup(self) -> None:
        moto_res = self.client.post(
            "/api/v1/agent/chat",
            json={
                "message": "Нужны передние колодки и цепь 525 на Honda CBR600RR",
                "vehicle_type": "moto",
                "profile_type": "b2c",
                "vin_or_frame": "JH2PC4008MK401122",
            },
        )
        self.assertEqual(moto_res.status_code, 200)
        self.assertEqual(moto_res.json()["decoded_vehicle"]["vehicle_type"], "moto")

        lcv_res = self.client.post(
            "/api/v1/agent/chat",
            json={
                "message": "Фильтр масляный и топливный сепаратор на ГАЗель Next Cummins",
                "vehicle_type": "lcv",
                "profile_type": "b2b",
                "vin_or_frame": "X96A31R32P0921145",
            },
        )
        self.assertEqual(lcv_res.status_code, 200)
        self.assertEqual(lcv_res.json()["decoded_vehicle"]["vehicle_type"], "lcv")

        # RF License Plate Lookup (including Latin lookalike A777OP777 -> А777ОР777 BMW X5)
        plate_res = self.client.get("/api/v1/agent/plate-lookup?plate=A777OP777")
        self.assertEqual(plate_res.status_code, 200)
        self.assertEqual(plate_res.json()["vehicle"]["brand"], "BMW")
        self.assertEqual(plate_res.json()["vehicle"]["vin"], "WBACR61090LJ98231")

        # Chat directly by plate_number
        chat_plate = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "ТО-60000", "plate_number": "К412МР799", "vehicle_type": "passenger"},
        )
        self.assertEqual(chat_plate.status_code, 200)
        self.assertEqual(chat_plate.json()["decoded_vehicle"]["brand"], "Kia")

    def test_05_two_stage_hold_capture_cancel_and_installments(self) -> None:
        # 1. Two-stage hold -> reserve-and-capture (success)
        hold_res = self.client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "sbp",
                "profile_type": "b2c",
                "vehicle_type": "passenger",
                "vehicle_label": "BMW X5 G05",
                "amount_rub": 32400,
                "two_stage": True,
                "items": [{"name": "Диски Zimmermann", "qty": 2, "unit_price_rub": 16200}],
            },
        )
        self.assertEqual(hold_res.status_code, 200)
        p_id = hold_res.json()["payment"]["payment_id"]
        self.assertEqual(hold_res.json()["payment"]["status"], "waiting_for_capture")
        receipt = hold_res.json()["payment"]["receipt_54fz"]
        self.assertEqual(receipt["tax_system_code"], 3)
        self.assertEqual(receipt["items"][0]["vat_code"], 7)

        cap_res = self.client.post(f"/api/v1/payments/{p_id}/reserve-and-capture?simulate_out_of_stock=false")
        self.assertEqual(cap_res.status_code, 200)
        self.assertTrue(cap_res.json()["reservation"]["confirmed"])
        self.assertEqual(cap_res.json()["new_status"], "succeeded")

        # 2. Two-stage hold -> out of stock -> auto cancel
        hold2 = self.client.post(
            "/api/v1/payments/create",
            json={
                "tier": "original",
                "payment_method": "bank_card",
                "profile_type": "b2c",
                "amount_rub": 18000,
                "two_stage": True,
            },
        )
        p_id2 = hold2.json()["payment"]["payment_id"]
        cancel_res = self.client.post(f"/api/v1/payments/{p_id2}/reserve-and-capture?simulate_out_of_stock=true")
        self.assertEqual(cancel_res.status_code, 200)
        self.assertFalse(cancel_res.json()["reservation"]["confirmed"])
        self.assertEqual(cancel_res.json()["new_status"], "canceled")

        # 3. Installments («По частям» 4 × 0%)
        inst_res = self.client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "installments",
                "profile_type": "b2c",
                "amount_rub": 20000,
            },
        )
        self.assertEqual(inst_res.status_code, 200)
        plan = inst_res.json()["payment"]["installments_plan"]
        self.assertEqual(plan["parts_count"], 4)
        self.assertEqual(plan["overpayment_rub"], 0)
        self.assertEqual(plan["per_part_rub"], 5000)

    def test_06_sto_client_link_master_only_and_autopay(self) -> None:
        # B2C regular driver MUST be blocked with HTTP 403
        b2c_attempt = self.client.post(
            "/api/v1/payments/sto-client-link",
            json={
                "profile_type": "b2c",
                "vehicle_label": "Kia Rio IV",
                "wholesale_amount_rub": 5000,
                "markup_percent": 20,
                "labor_cost_rub": 1500,
            },
        )
        self.assertEqual(b2c_attempt.status_code, 403)

        # B2B JWT token vs B2C JWT token enforcement
        b2c_tok = self.client.post("/api/v1/auth/token", json={"phone": "+79991112233", "profile_type": "b2c"}).json()["access_token"]
        b2c_tok_attempt = self.client.post(
            "/api/v1/payments/sto-client-link",
            headers={"Authorization": f"Bearer {b2c_tok}"},
            json={
                "profile_type": "b2b",
                "vehicle_label": "Kia Rio IV",
                "wholesale_amount_rub": 5000,
                "markup_percent": 20,
            },
        )
        self.assertEqual(b2c_tok_attempt.status_code, 403)

        # Master STO (b2b) succeeds & public link hides wholesale/profit
        b2b_res = self.client.post(
            "/api/v1/payments/sto-client-link",
            json={
                "profile_type": "b2b",
                "tier": "optimum",
                "vehicle_label": "BMW X5 G05 (2020)",
                "wholesale_amount_rub": 28000,
                "markup_percent": 25,
                "labor_cost_rub": 4000,
                "items": [{"name": "Диск Zimmermann", "brand": "Zimmermann", "article": "150.2952.20", "qty": 2, "unit_price_rub": 14000}],
            },
        )
        self.assertEqual(b2b_res.status_code, 200)
        link_id = b2b_res.json()["link"]["link_id"]
        self.assertGreater(b2b_res.json()["link"]["sto_profit_rub"], 0)

        pub = self.client.get(f"/api/v1/payments/sto-client-link/{link_id}")
        self.assertEqual(pub.status_code, 200)
        pub_body = pub.json()
        self.assertNotIn("wholesale_amount_rub", pub_body)
        self.assertNotIn("sto_profit_rub", pub_body)
        self.assertGreater(pub_body["client_total_rub"], 28000)

        # Autopay subscription create + charge-now + toggle
        sub_res = self.client.post(
            "/api/v1/payments/subscriptions",
            json={
                "vehicle_label": "ГАЗель Next ЦМФ (2022)",
                "vin_or_frame": "X96A31R32P0921145",
                "title": "Тест Авто-ТО",
                "interval_days": 30,
                "amount_rub": 4950,
            },
        )
        self.assertEqual(sub_res.status_code, 200)
        sub_id = sub_res.json()["subscription"]["id"]
        charge = self.client.post(f"/api/v1/payments/subscriptions/{sub_id}/charge-now")
        self.assertEqual(charge.status_code, 200)
        self.assertEqual(charge.json()["payment"]["status"], "succeeded")
        self.assertTrue(charge.json()["payment"]["auto_charged"])

    def test_07_optional_anti_counterfeit_and_1c_connector(self) -> None:
        ok_check = self.client.post(
            "/api/v1/agent/anti-counterfeit",
            json={
                "brand": "MANN-FILTER",
                "article": "W811/80",
                "datamatrix_or_serial": "010460702100112221VINAI",
                "purchase_price_rub": 690,
            },
        )
        self.assertEqual(ok_check.status_code, 200)
        self.assertEqual(ok_check.json()["verification"]["verdict"], "authentic")

        fake_check = self.client.post(
            "/api/v1/agent/anti-counterfeit",
            json={
                "brand": "Hyundai/Kia Mobis",
                "article": "26300-35505",
                "datamatrix_or_serial": "FAKE-000000",
                "purchase_price_rub": 190,
            },
        )
        self.assertEqual(fake_check.status_code, 200)
        self.assertEqual(fake_check.json()["verification"]["verdict"], "counterfeit_risk")

        # 1C MCP Connector & Pricelist Import
        cfg = self.client.get("/api/v1/integrations/mcp-config")
        self.assertEqual(cfg.status_code, 200)
        self.assertIn("vinai-erp-1c", cfg.json()["mcp_servers_json"]["mcpServers"])

        llm_st = self.client.get("/api/v1/integrations/llm-status")
        self.assertEqual(llm_st.status_code, 200)
        self.assertTrue(llm_st.json()["rf_152fz_compliant"])
        self.assertIn("gigachat", llm_st.json()["available_providers"])

        sup_st = self.client.get("/api/v1/integrations/suppliers-status")
        self.assertEqual(sup_st.status_code, 200)
        self.assertIn("berg", sup_st.json()["suppliers"])
        self.assertIn("rossko", sup_st.json()["suppliers"])
        self.assertIn("armtek", sup_st.json()["suppliers"])

        analytics = self.client.get("/api/v1/analytics/overview")
        self.assertEqual(analytics.status_code, 200)
        self.assertEqual(analytics.json()["summary"]["vat_rate_pct"], 5)
        self.assertEqual(analytics.json()["summary"]["total_cities_covered"], 100)
        self.assertEqual(analytics.json()["summary"]["loss_making_orders_count"], 0)
        self.assertGreaterEqual(analytics.json()["summary"]["total_part_types_measured"], 100)
        self.assertGreaterEqual(len(analytics.json()["wordstat_city_priority"]), 15)
        self.assertGreaterEqual(len(analytics.json()["wordstat_part_types"]), 20)

        comp = self.client.get("/api/v1/analytics/competitors")
        self.assertEqual(comp.status_code, 200)
        self.assertGreaterEqual(len(comp.json()["items"]), 5)

        # Multi-Carrier Delivery Quote API checks (standard parcel vs oversized truck cargo)
        q_std = self.client.post(
            "/api/v1/delivery/quote",
            json={"city": "ekaterinburg", "address": "ул. Малышева, 10", "postal_code": "620000", "weight_kg": 3.5, "cart_total_rub": 4500},
        )
        self.assertEqual(q_std.status_code, 200)
        opts_std = {o["id"]: o for o in q_std.json()["options"]}
        self.assertEqual(len(opts_std), 9)
        self.assertTrue(opts_std["ozon_delivery"]["available"])
        self.assertTrue(opts_std["yandex_ndd"]["available"])
        self.assertTrue(opts_std["russian_post"]["available"])
        self.assertEqual(opts_std["ozon_delivery"]["client_price_rub"], opts_std["ozon_delivery"]["carrier_base_rub"] + 50)
        self.assertEqual(opts_std["pickup"]["client_price_rub"], 0)

        q_heavy = self.client.post(
            "/api/v1/delivery/quote",
            json={"city": "novosibirsk", "weight_kg": 45.0, "is_oversized": True, "vehicle_type": "truck", "cart_total_rub": 28000},
        )
        self.assertEqual(q_heavy.status_code, 200)
        opts_heavy = {o["id"]: o for o in q_heavy.json()["options"]}
        self.assertFalse(opts_heavy["russian_post"]["available"])
        self.assertFalse(opts_heavy["ozon_delivery"]["available"])
        self.assertFalse(opts_heavy["yandex_ndd"]["available"])
        self.assertFalse(opts_heavy["cdek_pvz"]["available"])
        self.assertTrue(opts_heavy["dellin_tk"]["available"])
        self.assertTrue(opts_heavy["pek_tk"]["available"])
        self.assertTrue(opts_heavy["baikal_tk"]["available"])
        self.assertEqual(opts_heavy["pek_tk"]["handling_fee_rub"], 50)
        self.assertTrue(opts_heavy["yandex_express"]["available"])

        # Real PDF Invoice download check
        pdf_res = self.client.get("/api/v1/orders/ORD-2026-8841/invoice-pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.headers["content-type"], "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF-"))

        # Image OCR endpoint check (with graceful fallback on tiny sample payload)
        ocr_res = self.client.post(
            "/api/v1/agent/ocr-image",
            json={
                "filename": "sts_kia_Z94K241BAKR148920.jpg",
                "mime_type": "image/jpeg",
                "image_base64": "dGVzdA==",
                "attachment_type": "sts_photo",
            },
        )
        self.assertEqual(ocr_res.status_code, 200)
        self.assertEqual(ocr_res.json()["detected_vin"], "Z94K241BAKR148920")

        wo = self.client.post(
            "/api/v1/integrations/1c/work-order",
            json={
                "doc_number": "ЗН-1С-418",
                "sto_inn": "7724398120",
                "plate_or_vin": "А777ОР777",
                "requested_parts": "передние тормозные диски",
            },
        )
        self.assertEqual(wo.status_code, 200)
        self.assertEqual(len(wo.json()["sync_result"]["all_carts"]), 4)

        imp = self.client.post(
            "/api/v1/integrations/pricelist/import",
            json={
                "supplier": "Rossko",
                "city": "moskva",
                "rows": [{"brand": "Mobis", "article": "26300-35505", "part_name": "Фильтр", "price_rub": 820, "stock_qty": 12}],
            },
        )
        self.assertEqual(imp.status_code, 200)
        self.assertEqual(imp.json()["saved_to_db"], 1)

    def test_08_omnichannel_yookassa_idempotence_and_direct_mcp(self) -> None:
        import uuid

        idem_key = "test-idem-key-%s" % uuid.uuid4().hex[:8]
        payload = {
            "tier": "optimum",
            "payment_method": "sbp",
            "profile_type": "b2c",
            "vehicle_type": "passenger",
            "vehicle_label": "Kia Rio IV (2019)",
            "city": "moskva",
            "amount_rub": 4850,
            "idempotence_key": idem_key,
            "items": [{"name": "Колодки передние Sangsin", "qty": 1, "unit_price_rub": 4850}],
            "is_mobile": True,
        }
        p1 = self.client.post("/api/v1/payments/create", json=payload)
        self.assertEqual(p1.status_code, 200)
        p2 = self.client.post("/api/v1/payments/create", json=payload)
        self.assertEqual(p2.json()["payment"]["payment_id"], p1.json()["payment"]["payment_id"])
        self.assertTrue(p2.json()["payment"]["idempotent_replay"])

        for ch in ("max", "telegram", "vk"):
            sim = self.client.post(
                "/api/v1/channels/simulate",
                json={"channel": ch, "external_user_id": f"{ch}_u_99", "message": "Нужны колодки на Kia Rio"},
            )
            self.assertEqual(sim.status_code, 200)
            self.assertEqual(sim.json()["carts_count"], 4)

        async def _check() -> None:
            res_city = await suppliers_pricing_mcp_server.call_tool(
                "query_suppliers_offers",
                {"items": [{"oem_number": "26300-35505", "name": "Фильтр"}], "city": "tyumen", "vehicle_type": "passenger"},
            )
            self.assertEqual(res_city["city"], "Тюмень")

            # Verify Zero-Loss Profit Guardrail on a cheap item with B2B free shipping
            tiny_offer = {
                "name": "Дешёвая шайба",
                "oem_number": "TINY-1",
                "qty": 1,
                "weight_kg": 0.2,
                "tier_offers": {
                    "budget": {"brand": "VPL", "article": "V-1", "supplier": "Hub", "wholesale_price_rub": 300, "retail_base_rub": 380, "stock_qty": 10, "delivery_hours": 2.0},
                    "optimum": {"brand": "OES", "article": "O-1", "supplier": "Hub", "wholesale_price_rub": 300, "retail_base_rub": 380, "stock_qty": 10, "delivery_hours": 2.0},
                    "original": {"brand": "OEM", "article": "M-1", "supplier": "Hub", "wholesale_price_rub": 300, "retail_base_rub": 380, "stock_qty": 10, "delivery_hours": 2.0},
                    "contract": {"brand": "EA", "article": "C-1", "supplier": "Hub", "wholesale_price_rub": 300, "retail_base_rub": 380, "stock_qty": 10, "delivery_hours": 2.0},
                },
            }
            guarded = await suppliers_pricing_mcp_server.call_tool(
                "calculate_dynamic_pricing",
                {"offers": [tiny_offer], "upsells": [], "profile_type": "b2b", "vehicle_type": "passenger", "city": "vladikavkaz"},
            )
            self.assertEqual(guarded["city"], "Владикавказ")
            for c in guarded["carts"]:
                self.assertTrue(c["unit_economics"]["profit_guard_applied"])
                self.assertTrue(c["unit_economics"]["is_profitable"])
                self.assertGreaterEqual(c["unit_economics"]["net_profit_card_rub"], 400)

            res = await suppliers_pricing_mcp_server.call_tool(
                "autonomous_upsell_bundle",
                {"offers": [{"category": "filter_oil"}, {"category": "brake_pads"}], "vehicle_type": "passenger"},
            )
            self.assertEqual(res["upsell_count"], 2)
            st = await yookassa_mcp_server.call_tool("check_payment_status", {"payment_id": "yk_seed_8841"})
            self.assertTrue(st["paid"])
            self.assertEqual(len(catalog_mcp_server.list_tools()), 4)
            self.assertEqual(len(erp_1c_mcp_server.list_tools()), 3)
            self.assertEqual(len(yookassa_mcp_server.list_tools()), 9)

        asyncio.run(_check())

    def test_09_yookassa_invoices_history_refunds_and_54fz_exact_sum(self) -> None:
        # 1. Exact 54-FZ receipt kopek sum matching target amount (both up-diff delivery & down-diff discount)
        rec_up = _build_54fz_receipt(
            [{"name": "Колодки", "qty": 2, "unit_price_rub": 1200}],
            customer_contact="client@vin.ai",
            target_amount_rub=2750,
        )
        sum_up = sum(
            int(round(float(it["amount"]["value"]) * 100)) * int(float(it["quantity"]))
            for it in rec_up["items"]
        )
        self.assertEqual(sum_up, 275000)

        rec_down = _build_54fz_receipt(
            [
                {"name": "Диск", "qty": 2, "unit_price_rub": 5000},
                {"name": "Колодки", "qty": 1, "unit_price_rub": 3000},
            ],
            customer_contact="+79991112233",
            target_amount_rub=11950,
        )
        sum_down = sum(
            int(round(float(it["amount"]["value"]) * 100)) * int(float(it["quantity"]))
            for it in rec_down["items"]
        )
        self.assertEqual(sum_down, 1195000)

        # 2. Invoice, payment history & refunds endpoints via YooKassa MCP
        inv = self.client.post(
            "/api/v1/payments/invoice",
            json={
                "amount_rub": 18400,
                "vehicle_label": "BMW X5 G05",
                "items": [{"name": "Диски Zimmermann", "qty": 2, "unit_price_rub": 9200}],
            },
        )
        self.assertEqual(inv.status_code, 200)
        self.assertIn("invoice_id", inv.json()["invoice"])

        hist = self.client.get("/api/v1/payments/history?days=30")
        self.assertEqual(hist.status_code, 200)
        self.assertGreaterEqual(hist.json()["analytics"]["total_count"], 1)

        rf_hist = self.client.get("/api/v1/payments/refunds?days=30")
        self.assertEqual(rf_hist.status_code, 200)
        self.assertIn("refunds", rf_hist.json()["refunds"])

    def test_10_finops_agent_hitl_expanded_catalog_and_tenant_config(self) -> None:
        # 1. FinOps demo scenario (4th scenario)
        fin = self.client.post("/api/v1/agent/demo/yookassa_mcp_finops?city=kazan")
        self.assertEqual(fin.status_code, 200)
        fin_data = fin.json()
        self.assertIsNotNone(fin_data.get("payment_analytics"))
        self.assertEqual(fin_data["llm_meta"]["intent"], "payment_analytics")
        self.assertGreaterEqual(len(fin_data["mcp_trace"]), 2)

        # 2. Refund intent triggers Human-in-the-Loop confirmation without auto-refunding
        ref_chat = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "Оформи возврат платежа по заказу ORD-2026-8841"},
        )
        self.assertEqual(ref_chat.status_code, 200)
        ref_data = ref_chat.json()
        self.assertEqual(ref_data["llm_meta"]["intent"], "refund_request")
        self.assertIsNotNone(ref_data.get("hitl_action"))
        self.assertEqual(ref_data["hitl_action"]["type"], "refund")
        self.assertTrue(ref_data["hitl_action"]["requires_confirmation"])

        # 3. Expanded catalog models (Toyota Camry, Geely Monjaro, Lada Vesta)
        camry = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "Стучит подвеска, нужны амортизаторы и колодки на Toyota Camry"},
        )
        self.assertEqual(camry.status_code, 200)
        self.assertEqual(camry.json()["decoded_vehicle"]["brand"], "Toyota")
        self.assertIn("Camry", camry.json()["decoded_vehicle"]["model"])

        # 4. Multi-tenant client onboarding & demo reset
        cfg_save = self.client.post(
            "/api/v1/integrations/tenant-config",
            json={
                "company_name": "СТО «УралМоторс»",
                "inn": "6671099887",
                "city": "ekaterinburg",
                "b2b_markup_pct": 10,
                "yookassa_mcp_url": "https://mcp.yookassa.ru",
            },
        )
        self.assertEqual(cfg_save.status_code, 200)
        self.assertEqual(cfg_save.json()["tenant"]["company_name"], "СТО «УралМоторс»")

        reset_res = self.client.post("/api/v1/integrations/demo/reset")
        self.assertEqual(reset_res.status_code, 200)
        self.assertEqual(reset_res.json()["orders_count"], 4)

    def test_11_streamable_http_mcp_handshake_and_sse_mapping(self) -> None:
        import httpx
        from unittest.mock import patch

        seen_headers = []
        seen_calls = []
        init_count = {"n": 0}
        sample_uuid = "2f4a8b10-000f-5000-b000-1234567890ab"

        def _mock_handler(request: httpx.Request) -> httpx.Response:
            seen_headers.append(dict(request.headers))
            body = json.loads(request.content.decode("utf-8"))
            method = body.get("method")
            if method == "initialize":
                init_count["n"] += 1
                return httpx.Response(
                    200,
                    headers={"Content-Type": "application/json"},
                    json={
                        "jsonrpc": "2.0",
                        "id": body["id"],
                        "result": {"protocolVersion": "2025-11-25", "serverInfo": {"name": "YooKassa MCP server"}},
                    },
                )
            if method == "notifications/initialized":
                return httpx.Response(202)
            if method == "tools/list":
                return httpx.Response(
                    200,
                    headers={"Content-Type": "application/json"},
                    json={
                        "jsonrpc": "2.0",
                        "id": body["id"],
                        "result": {
                            "tools": [
                                {"name": "create_payment", "description": "Create payment"},
                                {"name": "get_payment", "description": "Get payment"},
                                {"name": "get_payments", "description": "Get payments"},
                                {"name": "create_invoice", "description": "Create invoice"},
                                {"name": "get_invoice", "description": "Get invoice"},
                                {"name": "get_refunds", "description": "Get refunds"},
                                {"name": "get_refund", "description": "Get refund"},
                            ]
                        },
                    },
                )
            if method == "tools/call":
                params = body.get("params") or {}
                tname = params.get("name")
                targs = params.get("arguments") or {}
                seen_calls.append((tname, targs))
                if tname == "create_payment":
                    if (targs.get("amount") or {}).get("value") == "100.00":
                        return httpx.Response(
                            200,
                            headers={"Content-Type": "application/json"},
                            json={
                                "jsonrpc": "2.0",
                                "id": body["id"],
                                "result": {
                                    "content": [
                                        {"type": "text", "text": "invalid_request"},
                                        {"type": "text", "text": "Receipt is missing or illegal"},
                                        {"type": "text", "text": "receipt"},
                                    ],
                                    "isError": True,
                                },
                            },
                        )
                    sse_body = (
                        "event: message\n"
                        'data: {"jsonrpc":"2.0","id":'
                        + str(body["id"])
                        + ',"result":{"structuredContent":{"id":"'
                        + sample_uuid
                        + '","status":"pending","amount":{"value":"5500.00","currency":"RUB"},"confirmation_url":"https://yoomoney.ru/checkout/payments/v2/contract?orderId='
                        + sample_uuid
                        + '"}}}\n\n'
                    )
                    return httpx.Response(
                        200,
                        headers={"Content-Type": "text/event-stream"},
                        text=sse_body,
                    )
                if tname == "create_invoice":
                    inv_id = "inv-39chars-1234567890-1234567890-12345"
                    return httpx.Response(
                        200,
                        headers={"Content-Type": "application/json"},
                        json={
                            "jsonrpc": "2.0",
                            "id": body["id"],
                            "result": {
                                "structuredContent": {
                                    "id": inv_id,
                                    "status": "pending",
                                    "amount": targs["amount"],
                                    "url": "https://yoomoney.ru/invoices/" + inv_id,
                                    "expires_at": targs["expires_at"],
                                }
                            },
                        },
                    )
                if tname == "get_payment":
                    return httpx.Response(
                        200,
                        headers={"Content-Type": "application/json"},
                        json={
                            "jsonrpc": "2.0",
                            "id": body["id"],
                            "result": {
                                "structuredContent": {
                                    "id": targs["id"],
                                    "status": "pending",
                                    "amount": {"value": "5500.00", "currency": "RUB"},
                                }
                            },
                        },
                    )
                if tname == "get_refunds":
                    return httpx.Response(
                        200,
                        headers={"Content-Type": "application/json"},
                        json={
                            "jsonrpc": "2.0",
                            "id": body["id"],
                            "result": {
                                "content": [{"type": "text", "text": "forbidden"}],
                                "isError": True,
                            },
                        },
                    )
            return httpx.Response(404)

        mock_transport = httpx.MockTransport(_mock_handler)
        real_client_cls = httpx.AsyncClient

        class _PatchedClient(real_client_cls):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = mock_transport
                super().__init__(*args, **kwargs)

        bridge = MCPClientBridge(
            server_name="vinai-yookassa-mcp",
            local_server=yookassa_mcp_server,
            transport_mode="http",
            external_url="https://mcp.yookassa.ru",
            bearer_token="test-mcp-bearer",
            remote_mapper=yookassa_remote_mapper,
            remote_normalizer=yookassa_remote_normalizer,
            remote_fallback_mapper=yookassa_remote_fallback_mapper,
        )

        async def _run() -> None:
            with patch("mcp_servers.protocol.httpx.AsyncClient", _PatchedClient):
                # 1. create_payment: NO return_url passed
                res, rec = await bridge.call_tool(
                    "create_yookassa_payment",
                    {
                        "order_id": "ORD-MOCK-1",
                        "amount_rub": 5500,
                        "return_url": "http://localhost:3000/orders",
                        "idempotence_key": "k1",
                    },
                )
                self.assertEqual(rec.transport, "streamable-http")
                self.assertFalse(rec.fallback_used)
                self.assertEqual(res["payment_id"], sample_uuid)
                self.assertEqual(res["mode"], "yookassa-official-mcp")
                self.assertNotIn("return_url", seen_calls[0][1])

                # 2. create_invoice: kopek-balanced cart + expires_at UTC Z + top-level url
                inv_res, inv_rec = await bridge.call_tool(
                    "create_yookassa_invoice",
                    {
                        "order_id": "ORD-INV-1",
                        "amount_rub": 11950,
                        "items": [
                            {"name": "Диск", "qty": 2, "unit_price_rub": 5000},
                            {"name": "Колодки", "qty": 1, "unit_price_rub": 3000},
                        ],
                    },
                )
                self.assertEqual(inv_rec.transport, "streamable-http")
                self.assertTrue(inv_res["invoice_url"].startswith("https://yoomoney.ru/invoices/"))
                inv_args = seen_calls[1][1]
                self.assertTrue(inv_args["expires_at"].endswith("Z"))
                cart_kopeks = sum(
                    int(round(float(c["price"]["value"]) * 100)) * int(c["quantity"])
                    for c in inv_args["cart"]
                )
                self.assertEqual(cart_kopeks, 1195000)

                # 3. check_payment_status: 36-char UUID calls get_payment({"id": ...}), short local skips cleanly
                st_res, st_rec = await bridge.call_tool("check_payment_status", {"payment_id": sample_uuid})
                self.assertEqual(st_rec.transport, "streamable-http")
                self.assertEqual(seen_calls[2], ("get_payment", {"id": sample_uuid}))
                self.assertEqual(st_res["mode"], "yookassa-official-mcp")

                loc_res, loc_rec = await bridge.call_tool("check_payment_status", {"payment_id": "yk_seed_8841"})
                self.assertEqual(loc_rec.transport, "local-mcp-fallback")
                self.assertTrue(loc_res["paid"])

                # 4. get_refunds returning isError=true falls back without resetting _http_initialized
                rf_res, rf_rec = await bridge.call_tool("list_yookassa_refunds", {"limit": 10})
                self.assertEqual(rf_rec.transport, "local-mcp-fallback")
                self.assertIn("refunds", rf_res)
                self.assertTrue(bridge._http_initialized)

                # 5. Receipt required on create_payment -> auto-upgrade to create_invoice over streamable-http
                fb_res, fb_rec = await bridge.call_tool(
                    "create_yookassa_payment",
                    {
                        "order_id": "ORD-FB-1",
                        "amount_rub": 100,
                        "payment_method": "sbp",
                        "idempotence_key": "k-fb-1",
                        "items": [{"name": "Шайба сливной пробки", "qty": 1, "unit_price_rub": 100}],
                    },
                )
                self.assertEqual(fb_rec.transport, "streamable-http")
                self.assertFalse(fb_rec.fallback_used)
                self.assertEqual(fb_res["mode"], "yookassa-official-mcp")
                self.assertTrue(fb_res["confirmation_url"].startswith("https://yoomoney.ru/"))
                self.assertEqual(fb_rec.notes, ["Remote tool: create_invoice"])
                self.assertEqual(init_count["n"], 1)

        asyncio.run(_run())

    def test_12_live_status_sync_and_payment_recovery(self) -> None:
        import uuid

        idem = "recov-%s" % uuid.uuid4().hex[:8]
        created = self.client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "sbp",
                "amount_rub": 6400,
                "vehicle_label": "Toyota Camry XV70",
                "idempotence_key": idem,
                "items": [{"name": "Передние колодки Camry", "qty": 1, "unit_price_rub": 6400}],
            },
        )
        self.assertEqual(created.status_code, 200)
        pid = created.json()["payment"]["payment_id"]

        # FinOps reconciliation should discover the pending order & propose payment_recovery HITL
        fin = self.client.post("/api/v1/agent/demo/yookassa_mcp_finops?city=moskva")
        self.assertEqual(fin.status_code, 200)
        fin_body = fin.json()
        pending_list = fin_body["payment_analytics"].get("pending_invoices") or []
        self.assertTrue(any(p["payment_id"] == pid for p in pending_list))
        self.assertEqual(fin_body["hitl_action"]["type"], "payment_recovery")

        # Send HITL Payment Recovery reminder
        recov = self.client.post(f"/api/v1/payments/{pid}/send-recovery")
        self.assertEqual(recov.status_code, 200)
        self.assertTrue(recov.json()["ok"])
        self.assertIn("По частям", recov.json()["message"])

        # Mark sandbox payment succeeded & verify GET /status syncs DB automatically
        from mcp_servers.yookassa_mcp import update_sandbox_payment_status

        update_sandbox_payment_status(pid, "succeeded")
        st = self.client.get(f"/api/v1/payments/{pid}/status")
        self.assertEqual(st.status_code, 200)
        self.assertEqual(st.json()["status"], "succeeded")
        self.assertEqual(st.json()["synced_order"]["payment_status"], "succeeded")

    def test_13_security_hardening_and_messenger_callbacks(self) -> None:
        import base64
        from backend.security import create_access_token, decode_access_token

        # 1. SSRF URL guard on YooKassa MCP test endpoint
        ssrf = self.client.post(
            "/api/v1/integrations/yookassa-mcp/test",
            json={"yookassa_mcp_url": "http://127.0.0.1:8000", "yookassa_mcp_token": "abc"},
        )
        self.assertEqual(ssrf.status_code, 400)

        # 2. JWT alg: none tamper rejection
        tok = create_access_token("usr_sec_1", profile_type="b2b")
        _, payload_b64, sig_b64 = tok.split(".")
        none_hdr = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').rstrip(b"=").decode("ascii")
        with self.assertRaises(ValueError):
            decode_access_token(f"{none_hdr}.{payload_b64}.{sig_b64}")

        # 3. Telegram message -> no http web_app -> callback_query payment
        tg_msg = self.client.post(
            "/api/v1/channels/telegram/webhook",
            json={"message": {"from": {"id": 9001}, "chat": {"id": 9001}, "text": "Нужны колодки на Kia Rio"}},
        )
        self.assertEqual(tg_msg.status_code, 200)
        tg_kb = tg_msg.json()["telegram_sendMessage"]["reply_markup"]["inline_keyboard"]
        self.assertFalse(any("web_app" in btn for row in tg_kb for btn in row))
        cb_data = tg_kb[0][0]["callback_data"]
        tg_pay = self.client.post(
            "/api/v1/channels/telegram/webhook",
            json={
                "callback_query": {
                    "id": "cb_tg_1",
                    "from": {"id": 9001},
                    "message": {"chat": {"id": 9001}},
                    "data": cb_data,
                }
            },
        )
        self.assertEqual(tg_pay.status_code, 200)
        self.assertTrue(tg_pay.json()["order_id"].startswith("ORD-TG-"))
        self.assertEqual(tg_pay.json()["callback_query_id"], "cb_tg_1")

        # 4. VK message_new -> payload has session id -> message_event creates payment
        vk_msg = self.client.post(
            "/api/v1/channels/vk/webhook",
            json={"type": "message_new", "object": {"message": {"from_id": 7001, "text": "Колодки Kia Rio"}}},
        )
        self.assertEqual(vk_msg.status_code, 200)
        vk_payload_str = vk_msg.json()["vk_messages_send"]["keyboard"]["buttons"][0][0]["action"]["payload"]
        vk_pay = self.client.post(
            "/api/v1/channels/vk/webhook",
            json={
                "type": "message_event",
                "object": {
                    "event_id": "vk_ev_1",
                    "user_id": 7001,
                    "peer_id": 7001,
                    "payload": vk_payload_str,
                },
            },
        )
        self.assertEqual(vk_pay.status_code, 200)
        self.assertTrue(vk_pay.json()["order_id"].startswith("ORD-VK-"))
        self.assertEqual(vk_pay.json()["vk_event_answer"]["event_id"], "vk_ev_1")

    def test_14_gigachat_vision_and_yandex_ocr_cascade(self) -> None:
        import base64
        import httpx
        from unittest.mock import AsyncMock, patch
        import backend.ocr_service as ocr_mod

        fake_img_b64 = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 120).decode("ascii")
        real_client_cls = httpx.AsyncClient

        # Case 1: GigaChat Vision succeeds cleanly
        def _giga_ok_handler(request: httpx.Request) -> httpx.Response:
            u = str(request.url)
            if "/api/v1/files" in u:
                return httpx.Response(200, json={"id": "file_giga_1"})
            if "/api/v1/chat/completions" in u:
                return httpx.Response(
                    200,
                    json={
                        "choices": [
                            {
                                "message": {
                                    "content": "СТС Toyota Camry XV70 VIN XW7BF4FK10S123456 Госномер А777ОР777"
                                }
                            }
                        ]
                    },
                )
            return httpx.Response(404)

        class _GigaClient(real_client_cls):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(_giga_ok_handler)
                super().__init__(*args, **kwargs)

        # Case 2: GigaChat fails -> falls back to Yandex Vision OCR
        def _giga_fail_yandex_ok(request: httpx.Request) -> httpx.Response:
            u = str(request.url)
            if "gigachat" in u:
                return httpx.Response(500, text="GigaChat Vision temporary error")
            if "ocr.api.cloud.yandex.net" in u:
                return httpx.Response(
                    200,
                    json={"result": {"textAnnotation": {"fullText": "KIA RIO VIN Z94K241BAKR148920"}}},
                )
            return httpx.Response(404)

        class _YandexClient(real_client_cls):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(_giga_fail_yandex_ok)
                super().__init__(*args, **kwargs)

        async def _run() -> None:
            with patch.object(ocr_mod.settings, "llm_provider", "gigachat"), patch.object(
                ocr_mod.settings, "gigachat_credentials", "mock-creds"
            ), patch.object(ocr_mod.settings, "yandex_cloud_api_key", "yk-mock"), patch.object(
                ocr_mod.settings, "yandex_folder_id", "folder-mock"
            ), patch.object(
                ocr_mod, "_fetch_gigachat_token", new=AsyncMock(return_value="giga-tok")
            ):
                with patch("backend.ocr_service.httpx.AsyncClient", _GigaClient):
                    res1 = await ocr_mod.recognize_document_image(
                        fake_img_b64, filename="sts.jpg", mime_type="image/jpeg"
                    )
                self.assertEqual(res1["ocr_source"], "gigachat_vision")
                self.assertEqual(res1["detected_vin"], "XW7BF4FK10S123456")
                self.assertEqual(res1["detected_plate"], "А777ОР777")

                with patch("backend.ocr_service.httpx.AsyncClient", _YandexClient):
                    res2 = await ocr_mod.recognize_document_image(
                        fake_img_b64, filename="sts.jpg", mime_type="image/jpeg"
                    )
                self.assertEqual(res2["ocr_source"], "yandex_vision_ocr")
                self.assertEqual(res2["detected_vin"], "Z94K241BAKR148920")

        asyncio.run(_run())

    def test_15_loyalty_csi_and_smart_garage(self) -> None:
        # 1. Loyalty balance starts with demo points (> 0)
        loy_res = self.client.get("/api/v1/garage/loyalty")
        self.assertEqual(loy_res.status_code, 200)
        start_pts = loy_res.json()["balance_points"]
        self.assertGreaterEqual(start_pts, 500)

        # 2. 1-click Auto-decode for Garage by RF Plate and by VIN
        dec_plate = self.client.post("/api/v1/garage/decode-auto", json={"vin_or_plate": "А777ОР777"})
        self.assertEqual(dec_plate.status_code, 200)
        self.assertEqual(dec_plate.json()["vehicle"]["brand"], "BMW")

        dec_vin = self.client.post("/api/v1/garage/decode-auto", json={"vin_or_plate": "Z94K241BAKR148920"})
        self.assertEqual(dec_vin.status_code, 200)
        self.assertEqual(dec_vin.json()["vehicle"]["brand"], "Kia")

        # 3. Mileage update (without resetting last service) & maintenance forecast recalculation
        mil_res = self.client.patch(
            "/api/v1/garage/vehicles/veh_kia_rio/mileage",
            json={"mileage_km": 61950},
        )
        self.assertEqual(mil_res.status_code, 200)
        veh_data = mil_res.json()
        self.assertEqual(veh_data["mileage_km"], 61950)
        self.assertIn("maintenance_forecast", veh_data)
        self.assertEqual(veh_data["maintenance_forecast"]["urgency"], "soon")
        self.assertEqual(veh_data["maintenance_forecast"]["remaining_km"], 150)

        # Adding a service work entry logs to service book & resets next TO interval
        svc_res = self.client.patch(
            "/api/v1/garage/vehicles/veh_kia_rio/mileage",
            json={"mileage_km": 62000, "work_note": "Плановое ТО-60000", "cost_rub": 4950},
        )
        self.assertEqual(svc_res.status_code, 200)
        self.assertEqual(svc_res.json()["maintenance_forecast"]["urgency"], "ok")

        # 4. Bonus points redemption on payment + 5% cashback on payment completion
        pay_res = self.client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "sbp",
                "profile_type": "b2c",
                "vehicle_type": "passenger",
                "vehicle_label": "Kia Rio IV (2019)",
                "city": "moskva",
                "amount_rub": 4000,
                "bonus_points_used": 200,
                "items": [{"name": "Фильтр MANN", "article": "W811/80", "qty": 1, "unit_price_rub": 4000}],
            },
        )
        self.assertEqual(pay_res.status_code, 200)
        pdata = pay_res.json()
        self.assertEqual(pdata["bonus_points_redeemed"], 200)
        pid = pdata["payment"]["payment_id"]
        oid = pdata["order"]["id"]

        wh = self.client.post(f"/api/v1/payments/{pid}/simulate-webhook?event=payment.succeeded")
        self.assertEqual(wh.status_code, 200)
        loy_after = self.client.get("/api/v1/garage/loyalty").json()["balance_points"]
        # Redeemed 200, awarded 5% of 4000 = 200 -> back to start_pts
        self.assertEqual(loy_after, start_pts)

        # 5. CSI 5-star review awards +50 points; 2-star wrong_fitment escalates Care ticket
        csi_ok = self.client.post(
            f"/api/v1/orders/{oid}/csi",
            json={"rating": 5, "comment": "Всё привезли вовремя!", "issue_type": "none"},
        )
        self.assertEqual(csi_ok.status_code, 200)
        self.assertEqual(csi_ok.json()["review"]["bonus_awarded_rub"], 50)
        self.assertEqual(csi_ok.json()["loyalty_balance"], start_pts + 50)

        csi_bad = self.client.post(
            "/api/v1/orders/ORD-2026-8841/csi",
            json={"rating": 2, "comment": "Нужен другой диаметр", "issue_type": "wrong_fitment"},
        )
        self.assertEqual(csi_bad.status_code, 200)
        self.assertEqual(csi_bad.json()["review"]["escalated"], 1)
        self.assertIsNotNone(csi_bad.json()["care_resolution"])
        self.assertTrue(csi_bad.json()["care_resolution"]["ticket_id"].startswith("CARE-"))

    def test_16_partial_refund_referral_bulk_b2b_and_tracking(self) -> None:
        # 1. Part specs Quick View
        specs_res = self.client.get(
            "/api/v1/agent/part-specs",
            params={"article": "150.2952.20", "brand": "Zimmermann", "name": "Диск тормозной передний"},
        )
        self.assertEqual(specs_res.status_code, 200)
        self.assertIn("Германия", specs_res.json()["origin_country"])
        self.assertGreaterEqual(len(specs_res.json()["specs"]), 3)

        # 2. Public order tracking & PIN
        trk_res = self.client.get("/api/v1/orders/ORD-2026-8841/tracking")
        self.assertEqual(trk_res.status_code, 200)
        trk = trk_res.json()
        self.assertEqual(len(trk["pickup_pin"]), 4)
        self.assertEqual(len(trk["timeline"]), 4)

        # 3. Referral program (+500 points, idempotent per friend)
        before_pts = self.client.get("/api/v1/garage/loyalty").json()["balance_points"]
        ref1 = self.client.post("/api/v1/garage/referral/claim", json={"friend_contact": "@club_driver_77"})
        self.assertEqual(ref1.status_code, 200)
        self.assertEqual(ref1.json()["awarded_points"], 500)
        self.assertEqual(ref1.json()["loyalty"]["balance_points"], before_pts + 500)

        ref_dup = self.client.post("/api/v1/garage/referral/claim", json={"friend_contact": "@club_driver_77"})
        self.assertEqual(ref_dup.status_code, 200)
        self.assertTrue(ref_dup.json()["already_claimed"])
        self.assertEqual(ref_dup.json()["loyalty"]["balance_points"], before_pts + 500)

        # 4. B2B Bulk wholesale quote
        bulk_res = self.client.post(
            "/api/v1/b2b/bulk-quote",
            json={"lines_text": "W811/80 ; 10\nSP1849 ; 5", "city": "moskva"},
        )
        self.assertEqual(bulk_res.status_code, 200)
        bulk = bulk_res.json()
        self.assertEqual(bulk["matched_lines"], 2)
        self.assertEqual(bulk["total_units"], 15)
        self.assertEqual(bulk["cart"]["profile_type"], "b2b")

        # 5. Partial item-level refund sets status='partially_refunded' (full refund keeps 'refunded')
        pay_res = self.client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "sbp",
                "profile_type": "b2c",
                "vehicle_type": "passenger",
                "vehicle_label": "Kia Rio IV (2019)",
                "city": "moskva",
                "amount_rub": 5000,
                "items": [
                    {"name": "Фильтр MANN", "article": "W811/80", "qty": 1, "unit_price_rub": 1000},
                    {"name": "Колодки Sangsin", "article": "SP1849", "qty": 1, "unit_price_rub": 4000},
                ],
            },
        )
        self.assertEqual(pay_res.status_code, 200)
        pid = pay_res.json()["payment"]["payment_id"]
        oid = pay_res.json()["order"]["id"]
        self.client.post(f"/api/v1/payments/{pid}/simulate-webhook?event=payment.succeeded")

        part_ref = self.client.post(
            "/api/v1/payments/refund",
            json={
                "payment_id": pid,
                "reason": "Лишний фильтр после ТО",
                "refund_items": [{"name": "Фильтр MANN", "article": "W811/80", "qty": 1, "unit_price_rub": 1000}],
            },
        )
        self.assertEqual(part_ref.status_code, 200)
        pdata = part_ref.json()
        self.assertTrue(pdata["is_partial"])
        self.assertEqual(pdata["refunded_amount_rub"], 1000)
        self.assertEqual(self.client.get(f"/api/v1/orders/{oid}").json()["payment_status"], "partially_refunded")

    def test_17_max_poller_https_links_and_llm_cascade(self) -> None:
        from unittest.mock import patch
        import httpx
        from backend.channels.max_adapter import max_adapter
        from backend.channels.max_poller import max_poller

        # 1. Welcome payload + demo callback + HTTPS-only link button guardrail
        welcome = max_adapter.build_welcome_payload()
        btns = welcome["attachments"][0]["payload"]["buttons"]
        self.assertEqual(len(btns), 5)

        demo_cb = self.client.post(
            "/api/v1/channels/max/webhook",
            json={
                "update_type": "message_callback",
                "callback": {"callback_id": "cb_demo_1", "user": {"user_id": 5001}, "payload": "demo:b2b_sto_urgent_bmw"},
            },
        )
        self.assertEqual(demo_cb.status_code, 200)
        cb_body = demo_cb.json()
        self.assertEqual(cb_body["callback_id"], "cb_demo_1")
        # Default FRONTEND_URL=http://localhost:3000 must NOT emit an invalid http:// type='link' button
        kb_btns = cb_body["max_api_payload"]["attachments"][0]["payload"]["buttons"]
        for row in kb_btns:
            for b in row:
                if b.get("type") == "link":
                    self.assertTrue(str(b.get("url") or "").startswith("https://"))

        # 2. MAX status endpoint + mocked verify_token against platform-api2.max.ru
        st = self.client.get("/api/v1/channels/max/status")
        self.assertEqual(st.status_code, 200)
        self.assertIn("running", st.json())

        real_client = httpx.AsyncClient

        def _max_me_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/me") and request.headers.get("Authorization") == "max_secret_tok":
                return httpx.Response(200, json={"user_id": 777, "first_name": "VIN.AI Bot", "username": "vinai_test_bot"})
            return httpx.Response(401, text="Unauthorized")

        class _MockMaxClient(real_client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(_max_me_handler)
                super().__init__(*args, **kwargs)

        async def _verify() -> None:
            with patch("backend.channels.max_poller.httpx.AsyncClient", _MockMaxClient):
                res = await max_poller.verify_token("max_secret_tok")
                self.assertTrue(res["ok"])
                self.assertEqual(res["bot"]["username"], "vinai_test_bot")
                self.assertEqual(res["bot"]["url"], "https://max.ru/vinai_test_bot")

        asyncio.run(_verify())
        # Reset bot_info mock side-effect
        max_poller.bot_info = None

        # 3. LLM ping endpoint works cleanly (live or deterministic fallback in test sandbox)
        ping = self.client.post("/api/v1/integrations/llm/test")
        self.assertEqual(ping.status_code, 200)
        self.assertIn("latency_ms", ping.json())
        self.assertIn("provider", ping.json())

    def test_18_max_in_chat_status_check_orders_and_garage(self) -> None:
        # 1. Start welcome payload includes orders & garage buttons
        start_res = self.client.post(
            "/api/v1/channels/max/webhook",
            json={"message": {"sender": {"user_id": 5002}, "body": {"text": "/start"}}},
        )
        self.assertEqual(start_res.status_code, 200)
        btns = start_res.json()["max_api_payload"]["attachments"][0]["payload"]["buttons"]
        self.assertEqual(len(btns), 5)

        # 2. Run procurement via MAX -> pay via callback -> check pending -> simulate webhook -> check succeeded + PIN
        msg_res = self.client.post(
            "/api/v1/channels/max/webhook",
            json={"message": {"sender": {"user_id": 5002}, "body": {"text": "Колодки Kia Rio"}}},
        )
        self.assertEqual(msg_res.status_code, 200)
        first_pay_cb = msg_res.json()["max_api_payload"]["attachments"][0]["payload"]["buttons"][0][0]["payload"]
        self.assertTrue(first_pay_cb.startswith("pay:"))

        pay_res = self.client.post(
            "/api/v1/channels/max/webhook",
            json={
                "update_type": "message_callback",
                "callback": {"callback_id": "cb_pay_m", "user": {"user_id": 5002}, "payload": first_pay_cb},
            },
        )
        self.assertEqual(pay_res.status_code, 200)
        pay_data = pay_res.json()
        pid = pay_data["payment"]["payment_id"]
        oid = pay_data["order_id"]
        pay_btns = pay_data["max_api_payload"]["attachments"][0]["payload"]["buttons"]
        check_btns = [b["payload"] for row in pay_btns for b in row if str(b.get("payload", "")).startswith("check:")]
        self.assertEqual(len(check_btns), 1)

        # Check while pending
        chk_pending = self.client.post(
            "/api/v1/channels/max/webhook",
            json={
                "update_type": "message_callback",
                "callback": {"callback_id": "cb_chk_1", "user": {"user_id": 5002}, "payload": check_btns[0]},
            },
        )
        self.assertEqual(chk_pending.status_code, 200)
        self.assertEqual(chk_pending.json()["payment_status"], "pending")

        # Mark succeeded via webhook, then re-check inside MAX -> PIN & cashback message
        self.client.post(f"/api/v1/payments/{pid}/simulate-webhook?event=payment.succeeded")
        chk_ok = self.client.post(
            "/api/v1/channels/max/webhook",
            json={
                "update_type": "message_callback",
                "callback": {"callback_id": "cb_chk_2", "user": {"user_id": 5002}, "payload": check_btns[0]},
            },
        )
        self.assertEqual(chk_ok.status_code, 200)
        self.assertEqual(chk_ok.json()["payment_status"], "succeeded")
        self.assertIn("ПИН-код приёмки заказа", chk_ok.json()["max_api_payload"]["text"])
        self.assertIn(oid, chk_ok.json()["max_api_payload"]["text"])

        # 3. Orders & Garage menu callbacks
        ord_menu = self.client.post(
            "/api/v1/channels/max/webhook",
            json={"update_type": "message_callback", "callback": {"user": {"user_id": 5002}, "payload": "menu:orders"}},
        )
        self.assertEqual(ord_menu.status_code, 200)
        self.assertIn("Ваши заказы VIN.AI", ord_menu.json()["max_api_payload"]["text"])

        gar_menu = self.client.post(
            "/api/v1/channels/max/webhook",
            json={"update_type": "message_callback", "callback": {"user": {"user_id": 5002}, "payload": "menu:garage"}},
        )
        self.assertEqual(gar_menu.status_code, 200)
        self.assertIn("Мой Гараж и Баллы", gar_menu.json()["max_api_payload"]["text"])

    def test_19_unified_omnibox_single_field_parsing(self) -> None:
        # 1. Spaced Cyrillic RF plate inside single message -> Kia Rio IV
        res_plate = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "К 412 МР 799 комплект ТО-60000 и передние колодки"},
        )
        self.assertEqual(res_plate.status_code, 200)
        data_plate = res_plate.json()
        self.assertEqual(data_plate["decoded_vehicle"]["brand"], "Kia")
        self.assertEqual(data_plate["decoded_vehicle"]["vin"], "Z94K241BAKR148920")
        self.assertEqual(data_plate["decoded_vehicle"]["parsed_from"], "plate_number")
        self.assertEqual(len(data_plate["carts"]), 4)

        # 2. Latin lookalike plate + urgent + B2B + city inside single message -> BMW X5 G05 + Zimmermann
        res_bmw = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "A777OP777 передние диски и колодки срочно для СТО в Екатеринбурге"},
        )
        self.assertEqual(res_bmw.status_code, 200)
        data_bmw = res_bmw.json()
        self.assertEqual(data_bmw["decoded_vehicle"]["brand"], "BMW")
        self.assertEqual(data_bmw["carts"][0]["profile_type"], "b2b")
        self.assertIn("Екатеринбург", data_bmw["mcp_trace"][2]["result_summary"])
        self.assertGreaterEqual(len(data_bmw["autonomous_replacements"]), 1)
        self.assertEqual(data_bmw["autonomous_replacements"][0]["replacement_brand"], "Zimmermann Coat Z")

        # 3. Truck plate + fleet quantity inside single message -> SITRAK, qty == 3
        res_truck = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "Т904ОА196 осушитель WABCO и колодки SAF на 3 сцепки"},
        )
        self.assertEqual(res_truck.status_code, 200)
        data_truck = res_truck.json()
        self.assertEqual(data_truck["decoded_vehicle"]["brand"], "SITRAK")
        self.assertEqual(data_truck["decoded_vehicle"]["vehicle_type"], "truck")
        self.assertEqual(data_truck["carts"][0]["items"][0]["qty"], 3)

        # 4. Pure OEM articles inside single message -> Kia Rio IV oil filter & pads (not Prius Frame)
        res_art = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "26300-35505 и 58101-H0A10"},
        )
        self.assertEqual(res_art.status_code, 200)
        data_art = res_art.json()
        self.assertEqual(data_art["decoded_vehicle"]["brand"], "Kia")
        self.assertIsNone(data_art["decoded_vehicle"].get("frame"))
        oems = {line["oem_number"] for line in data_art["carts"][0]["items"]}
        self.assertIn("26300-35505", oems)
        self.assertIn("58101-H0A10", oems)

    def test_20_part_photo_search_with_and_without_vehicle_id(self) -> None:
        import base64

        fake_img_b64 = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 120).decode("ascii")

        # 1. OCR on worn part photo without VIN -> requires_vehicle_id == True, detected_vin is None
        ocr_res = self.client.post(
            "/api/v1/agent/ocr-image",
            json={
                "filename": "worn_pads.jpg",
                "mime_type": "image/jpeg",
                "image_base64": fake_img_b64,
                "attachment_type": "part_photo",
            },
        )
        self.assertEqual(ocr_res.status_code, 200)
        ocr_data = ocr_res.json()
        self.assertTrue(ocr_data["requires_vehicle_id"])
        self.assertIsNone(ocr_data["detected_vin"])
        self.assertEqual(ocr_data["detected_part_name"], "Тормозные колодки")

        # 2. Chat with part_photo + RF plate in single message -> verified_by_vehicle_id
        chat_with_id = self.client.post(
            "/api/v1/agent/chat",
            json={
                "attachment_type": "part_photo",
                "attachment_text": "Фото запчасти: передние тормозные диски и колодки",
                "message": "А777ОР777 · Тормозные диски и колодки (по фото детали)",
            },
        )
        self.assertEqual(chat_with_id.status_code, 200)
        data_ok = chat_with_id.json()
        self.assertEqual(data_ok["decoded_vehicle"]["brand"], "BMW")
        self.assertEqual(data_ok["decoded_vehicle"]["part_photo_fitment"], "verified_by_vehicle_id")
        self.assertEqual(len(data_ok["carts"]), 4)

        # 3. Chat with part_photo without VIN/plate -> approx warning in decoded_vehicle & assistant_message
        chat_no_id = self.client.post(
            "/api/v1/agent/chat",
            json={
                "attachment_type": "part_photo",
                "message": "Тормозные колодки по фото",
            },
        )
        self.assertEqual(chat_no_id.status_code, 200)
        data_warn = chat_no_id.json()
        self.assertIn("fitment_warning", data_warn["decoded_vehicle"])
        self.assertIn("VIN или Госномер РФ авто не указан", data_warn["assistant_message"])

    def test_21_seven_global_leader_features_end_to_end(self) -> None:
        # 1. OBD-II fault code P0302 + RF plate -> obd2_diagnostics + DIY specs + labor estimate
        res_obd = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "К412МР799 ошибка P0302 троит"},
        )
        self.assertEqual(res_obd.status_code, 200)
        d_obd = res_obd.json()
        self.assertEqual(d_obd["decoded_vehicle"]["brand"], "Kia")
        self.assertGreaterEqual(len(d_obd.get("obd2_diagnostics") or []), 1)
        self.assertEqual(d_obd["obd2_diagnostics"][0]["code"], "P0302")
        self.assertIsNotNone(d_obd.get("engineering_specs"))
        self.assertEqual(d_obd["engineering_specs"]["oil_capacity_l"], 3.6)
        self.assertFalse(d_obd["engineering_specs"]["needs_extra_liter"])
        self.assertGreater(d_obd["carts"][0]["labor_hours"], 0)
        self.assertGreater(d_obd["carts"][0]["labor_estimate_rub"], 0)

        # 2. BMW X5 urgent brake query -> unconfirmed fitment_clarification + needs_extra_liter + core rebate
        res_bmw = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "А777ОР777 передние диски и колодки срочно"},
        )
        self.assertEqual(res_bmw.status_code, 200)
        d_bmw = res_bmw.json()
        self.assertEqual(d_bmw["decoded_vehicle"]["brand"], "BMW")
        self.assertIsNotNone(d_bmw.get("fitment_clarification"))
        self.assertFalse(d_bmw["fitment_clarification"]["confirmed"])
        self.assertGreaterEqual(len(d_bmw["fitment_clarification"]["options"]), 2)
        self.assertTrue(d_bmw["engineering_specs"]["needs_extra_liter"])
        self.assertGreaterEqual(d_bmw["carts"][0]["core_rebate_rub"], 800)

        # 3. Follow-up confirming brake option -> fitment_clarification confirmed == True
        chosen_opt = d_bmw["fitment_clarification"]["options"][0]
        res_conf = self.client.post(
            "/api/v1/agent/chat",
            json={"message": f"А777ОР777 передние диски и колодки {chosen_opt}"},
        )
        self.assertEqual(res_conf.status_code, 200)
        self.assertTrue(res_conf.json()["fitment_clarification"]["confirmed"])

        # 4. Core Charge Trade-In claim endpoint on a created payment
        pay_res = self.client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "sbp",
                "profile_type": "b2c",
                "vehicle_type": "passenger",
                "vehicle_label": "BMW X5 G05 30d (2020)",
                "amount_rub": 18400,
                "core_tradein_selected": True,
                "core_rebate_rub": 1500,
            },
        )
        self.assertEqual(pay_res.status_code, 200)
        pid = pay_res.json()["payment"]["payment_id"]
        self.assertTrue(pay_res.json()["core_tradein"]["enabled"])

        claim_res = self.client.post(f"/api/v1/payments/{pid}/core-tradein-claim?rebate_rub=1500")
        self.assertEqual(claim_res.status_code, 200)
        claim_data = claim_res.json()
        self.assertTrue(claim_data["ok"])
        self.assertTrue(claim_data["return_pass_code"].startswith("CORE-"))
        self.assertEqual(claim_data["rebate_amount_rub"], 1500)

    def test_22_dvi_recalc_tires_battery_oes_pdf_and_tsb(self) -> None:
        # 1. Tires + Battery single-field query -> tires_kit (oversized), battery_akb, OES advisor, TSB advisor
        res = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "К412МР799 зимние шины 205/55 R16 и аккумулятор 60 Ач"},
        )
        self.assertEqual(res.status_code, 200)
        d = res.json()
        self.assertEqual(d["decoded_vehicle"]["brand"], "Kia")
        opt_cart = next(c for c in d["carts"] if c["tier"] == "optimum")
        self.assertTrue(opt_cart["is_oversized_cargo"])
        item_names = " ".join(i["name"].lower() for i in opt_cart["items"])
        self.assertIn("205/55 r16", item_names)
        self.assertIn("аккумулятор", item_names)
        self.assertIsNotNone(opt_cart.get("oes_advisor"))
        self.assertGreaterEqual(opt_cart["oes_advisor"]["savings_pct"], 5)
        self.assertIsNotNone(d.get("mileage_advisor"))
        self.assertGreaterEqual(len(d["mileage_advisor"]["checkpoints"]), 3)
        self.assertIn("R15", d["engineering_specs"]["oem_tire_sizes"])
        self.assertIn("60", d["engineering_specs"]["battery_spec"])

        # 2. Create STO client link -> DVI tagging, wholesale hidden, recalculate & customer estimate PDF
        create_res = self.client.post(
            "/api/v1/payments/sto-client-link",
            json={
                "profile_type": "b2b",
                "tier": "optimum",
                "vehicle_label": "BMW X5 G05 (2020)",
                "wholesale_amount_rub": 20000,
                "markup_percent": 20,
                "labor_cost_rub": 3000,
                "items": [
                    {"name": "Диск Zimmermann", "brand": "Zimmermann", "article": "150.2952.20", "qty": 1, "unit_price_rub": 15000},
                    {"name": "Фильтр салона", "brand": "MANN", "article": "CUK24013", "qty": 1, "unit_price_rub": 1000},
                ],
            },
        )
        self.assertEqual(create_res.status_code, 200)
        link_id = create_res.json()["link"]["link_id"]
        old_pay_id = create_res.json()["link"]["payment_id"]

        pub = self.client.get(f"/api/v1/payments/sto-client-link/{link_id}")
        self.assertEqual(pub.status_code, 200)
        pub_data = pub.json()
        self.assertNotIn("wholesale_amount_rub", pub_data)
        self.assertNotIn("wholesale_unit_rub", pub_data["items"][0])
        self.assertEqual(pub_data["items"][0]["dvi_status"], "critical")
        self.assertEqual(pub_data["items"][-1]["dvi_status"], "recommended")
        self.assertFalse(pub_data["items"][-1]["selected"])

        # Enable all recommended items including the optional DVI wiper kit (+1490 RUB)
        all_indices = list(range(len(pub_data["items"])))
        recalc = self.client.post(
            f"/api/v1/payments/sto-client-link/{link_id}/recalculate",
            json={"selected_indices": all_indices},
        )
        self.assertEqual(recalc.status_code, 200)
        rec_data = recalc.json()
        self.assertEqual(rec_data["client_total_rub"], pub_data["client_total_rub"] + 1490)
        self.assertNotEqual(rec_data["payment_id"], old_pay_id)
        self.assertNotIn("wholesale_amount_rub", rec_data)

        pdf_res = self.client.get(f"/api/v1/payments/sto-client-link/{link_id}/estimate-pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.headers["content-type"], "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))

    def test_23_wave5_multiturn_max_vinpass_and_diagnostics(self) -> None:
        # 1. Neutral seller legal entity in health & invoice PDF
        health = self.client.get("/api/v1/health")
        self.assertEqual(health.status_code, 200)
        self.assertNotIn("Шатров", str(health.json().get("active_tenant") or ""))

        # 2. Multi-turn conversational memory via session_id without re-entering plate/VIN
        turn1 = self.client.post(
            "/api/v1/agent/chat",
            json={"message": "А777ОР777 передние тормозные диски"},
        )
        self.assertEqual(turn1.status_code, 200)
        d1 = turn1.json()
        self.assertEqual(d1["decoded_vehicle"]["brand"], "BMW")
        sid1 = d1["session_id"]

        turn2 = self.client.post(
            "/api/v1/agent/chat",
            json={
                "session_id": sid1,
                "message": "добавь сюда антифриз и замени колодки на керамику без пыли",
            },
        )
        self.assertEqual(turn2.status_code, 200)
        d2 = turn2.json()
        self.assertTrue(d2["context_inherited"])
        self.assertEqual(d2["decoded_vehicle"]["brand"], "BMW")
        self.assertGreaterEqual(len(d2["carts"][0]["items"]), 2)

        # 3. Enriched MAX bot reply + B2B2C stolink callback
        max_msg = self.client.post(
            "/api/v1/channels/max/webhook",
            json={
                "update_type": "message_created",
                "user_id": "max_w5_test_1",
                "text": "К412МР799 ошибка P0302 троит",
            },
        )
        self.assertEqual(max_msg.status_code, 200)
        m_data = max_msg.json()
        md_text = m_data["max_api_payload"]["text"]
        self.assertIn("OBD-II", md_text)
        self.assertIn("Шпаргалка ТО", md_text)
        btn_payloads = [
            b.get("payload", "")
            for row in m_data["max_api_payload"]["attachments"][0]["payload"]["buttons"]
            for b in row
        ]
        stolink_cb = next((p for p in btn_payloads if p.startswith("stolink:")), None)
        self.assertIsNotNone(stolink_cb)

        sto_cb_res = self.client.post(
            "/api/v1/channels/max/webhook",
            json={
                "update_type": "message_callback",
                "callback": {
                    "callback_id": "cb_sto_1",
                    "payload": stolink_cb,
                    "user": {"user_id": "max_w5_test_1"},
                },
            },
        )
        self.assertEqual(sto_cb_res.status_code, 200)
        self.assertIn("/pay/lnk_", sto_cb_res.json()["max_api_payload"]["text"])

        # 4. VinPass PDF from Garage + Enriched Order Tracking + Distributor Ping + B2B Invoice PDF
        vehs = self.client.get("/api/v1/garage/vehicles")
        self.assertEqual(vehs.status_code, 200)
        vid = vehs.json()[0]["id"]
        vp = self.client.get(f"/api/v1/garage/vehicles/{vid}/vinpass-pdf")
        self.assertEqual(vp.status_code, 200)
        self.assertEqual(vp.headers["content-type"], "application/pdf")
        self.assertTrue(vp.content.startswith(b"%PDF"))
        self.assertGreater(len(vp.content), 1200)

        orders = self.client.get("/api/v1/orders")
        self.assertEqual(orders.status_code, 200)
        oid = orders.json()[0]["id"]
        trk = self.client.get(f"/api/v1/orders/{oid}/tracking")
        self.assertEqual(trk.status_code, 200)
        trk_data = trk.json()
        self.assertIn("route_map", trk_data)
        self.assertIn("progress_pct", trk_data["route_map"])
        self.assertIn("packing_proof", trk_data)
        self.assertIn("box_seal_code", trk_data["packing_proof"])

        inv = self.client.get(f"/api/v1/orders/{oid}/invoice-pdf")
        self.assertEqual(inv.status_code, 200)
        self.assertTrue(inv.content.startswith(b"%PDF"))

        ping = self.client.post("/api/v1/integrations/suppliers/ping")
        self.assertEqual(ping.status_code, 200)
        pdata = ping.json()
        self.assertIn("berg", pdata["suppliers"])
        self.assertIn("rossko", pdata["suppliers"])
        self.assertIn("armtek", pdata["suppliers"])


if __name__ == "__main__":
    unittest.main()
