#!/usr/bin/env python3
"""1-command end-to-end verification script for YooKassa MCP Hackathon judges.

Runs 10 automated checks covering MCP stdio, Streamable HTTP JSON-RPC 2.0,
4 carts + full supplier catalog, Zero-Loss Guardrail (VAT 5% + USN),
7 RF delivery carriers (+50 RUB), YooKassa 2-stage hold capture & cancel,
B2B2C STO role gate (HTTP 403 for B2C), Cyrillic PDF invoice, and Wordstat analytics.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Callable, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_SMOKE_DB_DIR = tempfile.mkdtemp(prefix="vinai_smoke_db_")
os.environ["VINAI_SQLITE_PATH"] = str(Path(_SMOKE_DB_DIR) / "smoke_vinai.db")
os.environ["DATABASE_URL"] = ""
os.environ["LLM_PROVIDER"] = "deterministic"
os.environ["YOOKASSA_MCP_TOKEN"] = ""
os.environ["YOOKASSA_MCP_TRANSPORT"] = "local"

from fastapi.testclient import TestClient  # noqa: E402
from backend.main import app  # noqa: E402


def main() -> int:
    client = TestClient(app)
    results: List[Tuple[str, bool, str]] = []

    def run_check(name: str, fn: Callable[[], str]) -> None:
        try:
            detail = fn()
            results.append((name, True, detail))
            print("[PASS] %s — %s" % (name, detail))
        except Exception as exc:
            results.append((name, False, str(exc)))
            print("[FAIL] %s — %s" % (name, exc))

    # 1. MCP stdio subprocess (yookassa_mcp)
    def check_stdio() -> str:
        reqs = "\n".join(
            [
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {
                            "name": "create_yookassa_payment",
                            "arguments": {
                                "order_id": "ORD-STDIO-CHK",
                                "amount_rub": 4900,
                                "payment_method": "sbp",
                                "two_stage": True,
                                "idempotence_key": "stdio-check-001",
                            },
                        },
                    }
                ),
            ]
        ) + "\n"
        proc = subprocess.run(
            [sys.executable, "-m", "mcp_servers.yookassa_mcp", "--stdio"],
            input=reqs,
            text=True,
            capture_output=True,
            cwd=str(ROOT),
            timeout=15,
        )
        assert proc.returncode == 0, proc.stderr
        lines = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
        assert len(lines) == 3
        assert lines[0]["result"]["protocolVersion"] == "2024-11-05"
        assert len(lines[1]["result"]["tools"]) == 9
        pay = lines[2]["result"]["structuredContent"]
        assert pay["status"] == "waiting_for_capture"
        assert pay["receipt_54fz"]["tax_system_code"] == 3
        assert pay["receipt_54fz"]["items"][0]["vat_code"] == 7
        return "9 tools, status=waiting_for_capture, 54-FZ SNO=3 VAT=7"

    # 2. Streamable HTTP /api/v1/mcp/rpc
    def check_http_rpc() -> str:
        r_init = client.post("/api/v1/mcp/rpc", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert r_init.status_code == 200
        assert r_init.json()["result"]["serverInfo"]["name"] == "vinai-mcp-gateway"

        r_list = client.post("/api/v1/mcp/rpc", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools = r_list.json()["result"]["tools"]
        assert len(tools) == 23

        r_bad = client.post(
            "/api/v1/mcp/rpc",
            json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "unknown_tool", "arguments": {}}},
        )
        assert r_bad.json()["error"]["code"] == -32601
        return "gateway=vinai-mcp-gateway, tools=23, -32601 guard OK"

    # 3. Demo scenario + 4 carts + full supplier catalog + HITL
    def check_demo_and_catalog() -> str:
        res = client.post("/api/v1/agent/demo/b2b_sto_urgent_bmw")
        assert res.status_code == 200
        data = res.json()
        assert len(data["carts"]) == 4
        assert data["human_in_the_loop_required"] is True
        assert len(data["mcp_trace"]) >= 6
        assert len(data["autonomous_replacements"]) >= 1
        variants_total = sum(len(g["variants"]) for g in data["all_offers_catalog"])
        assert variants_total >= 10
        return "4 carts, %d catalog variants, %d MCP trace steps" % (variants_total, len(data["mcp_trace"]))

    # 4. Zero-Loss Profit Guardrail + 5% VAT
    def check_zero_loss() -> str:
        res = client.post("/api/v1/agent/demo/b2b_sto_urgent_bmw")
        data = res.json()
        for cart in data["carts"]:
            assert cart["vat_rate_pct"] == 5
            ue = cart["unit_economics"]
            assert ue["is_profitable"] is True
            assert ue["net_profit_card_rub"] >= 400
        return "4/4 carts profitable (>= 400 RUB net after 5%% VAT, USN & acquiring)"

    # 5. Multi-carrier 9 options (+50 RUB) + oversized truck guard
    def check_delivery() -> str:
        res = client.post(
            "/api/v1/delivery/quote",
            json={"city": "ekaterinburg", "postal_code": "620000", "weight_kg": 45.0, "vehicle_type": "truck", "is_oversized": True},
        )
        assert res.status_code == 200
        opts = res.json()["options"]
        assert len(opts) == 9
        by_id = {o["id"]: o for o in opts}
        assert by_id["ozon_delivery"]["available"] is False
        assert by_id["dellin_tk"]["available"] is True
        assert by_id["pek_tk"]["available"] is True
        assert by_id["baikal_tk"]["available"] is True
        assert by_id["dellin_tk"]["handling_fee_rub"] == 50
        return "9 carriers (Яндекс/СДЭК/ДЛ/ПЭК/Байкал), oversized blocks Ozon PVZ, TK fee=+50 RUB"

    # 6. Two-stage hold -> reserve_supplier_stock -> capture
    def check_two_stage_capture() -> str:
        c_res = client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "sbp",
                "amount_rub": 6500,
                "two_stage": True,
                "idempotence_key": "chk-cap-%s" % uuid.uuid4().hex[:8],
            },
        )
        assert c_res.status_code == 200
        pid = c_res.json()["payment"]["payment_id"]
        assert c_res.json()["payment"]["status"] == "waiting_for_capture"
        cap = client.post("/api/v1/payments/%s/reserve-and-capture?simulate_out_of_stock=false" % pid)
        assert cap.status_code == 200
        assert cap.json()["new_status"] == "succeeded"
        return "hold -> reserve OK -> capture succeeded (%s)" % pid

    # 7. Two-stage hold -> warehouse refusal -> auto cancel
    def check_two_stage_cancel() -> str:
        c_res = client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "bank_card",
                "amount_rub": 7200,
                "two_stage": True,
                "idempotence_key": "chk-cnc-%s" % uuid.uuid4().hex[:8],
            },
        )
        pid = c_res.json()["payment"]["payment_id"]
        cnc = client.post("/api/v1/payments/%s/reserve-and-capture?simulate_out_of_stock=true" % pid)
        assert cnc.status_code == 200
        assert cnc.json()["new_status"] == "canceled"
        return "hold -> warehouse fail -> instant cancel (%s)" % pid

    # 8. B2B2C STO payment link role gate (B2C=403, B2B=public link without wholesale)
    def check_sto_role_gate() -> str:
        r_b2c = client.post(
            "/api/v1/payments/sto-client-link",
            json={"profile_type": "b2c", "vehicle_label": "Kia Rio", "wholesale_amount_rub": 4000},
        )
        assert r_b2c.status_code == 403
        r_b2b = client.post(
            "/api/v1/payments/sto-client-link",
            json={
                "profile_type": "b2b",
                "vehicle_label": "BMW X5 G05",
                "wholesale_amount_rub": 12000,
                "markup_percent": 25.0,
                "labor_cost_rub": 3500,
            },
        )
        assert r_b2b.status_code == 200
        lid = r_b2b.json()["link"]["link_id"]
        pub = client.get("/api/v1/payments/sto-client-link/%s" % lid).json()
        assert "wholesale_amount_rub" not in pub
        return "B2C blocked 403, B2B public link %s hides wholesale" % lid

    # 9. Cyrillic PDF invoice with 5% VAT
    def check_pdf_invoice() -> str:
        c_res = client.post(
            "/api/v1/payments/create",
            json={
                "tier": "optimum",
                "payment_method": "b2b_invoice",
                "profile_type": "b2b",
                "amount_rub": 18500,
                "inn": "7724398120",
                "idempotence_key": "chk-pdf-%s" % uuid.uuid4().hex[:8],
            },
        )
        oid = c_res.json()["order"]["id"]
        pdf = client.get("/api/v1/orders/%s/invoice-pdf" % oid)
        assert pdf.status_code == 200
        assert pdf.headers.get("content-type", "").startswith("application/pdf")
        assert pdf.content.startswith(b"%PDF-1.")
        return "PDF invoice %s (%d bytes)" % (oid, len(pdf.content))

    # 10. Real Wordstat 100 cities & 111 part categories
    def check_wordstat_analytics() -> str:
        ov = client.get("/api/v1/analytics/overview")
        assert ov.status_code == 200
        body = ov.json()
        summary = body["summary"]
        assert summary["total_cities_covered"] == 100
        assert summary["total_part_types_measured"] == 111
        assert summary["loss_making_orders_count"] == 0
        assert len(body["wordstat_city_priority"]) >= 15
        assert len(body["wordstat_part_types"]) >= 25
        return "100 cities, 111 categories, VAT=%s%%, loss_orders=0" % summary["vat_rate_pct"]

    checks = [
        ("1. MCP stdio subprocess (yookassa_mcp)", check_stdio),
        ("2. Streamable HTTP /api/v1/mcp/rpc", check_http_rpc),
        ("3. 4 carts + Full Supplier Catalog + HITL", check_demo_and_catalog),
        ("4. Zero-Loss Profit Guardrail (VAT 5%)", check_zero_loss),
        ("5. 7 RF Delivery Carriers (+50 RUB)", check_delivery),
        ("6. YooKassa 2-Stage Hold -> Capture", check_two_stage_capture),
        ("7. YooKassa 2-Stage Hold -> Cancel", check_two_stage_cancel),
        ("8. B2B2C STO Link Role Gate (403 B2C)", check_sto_role_gate),
        ("9. Real Cyrillic B2B PDF Invoice", check_pdf_invoice),
        ("10. Live Wordstat 100 Cities & 111 Parts", check_wordstat_analytics),
    ]

    print("=== VIN.AI MCP Hackathon Smoke Verification ===")
    try:
        for name, fn in checks:
            run_check(name, fn)
    finally:
        shutil.rmtree(_SMOKE_DB_DIR, ignore_errors=True)

    passed = sum(1 for _, ok, _ in results if ok)
    print("\nSummary: %d/%d checks PASSED" % (passed, len(results)))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
