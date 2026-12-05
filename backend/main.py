"""VIN.AI FastAPI Application Entrypoint (API-First + Omnichannel + MCP)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict

from fastapi import Body, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.agent_orchestrator import orchestrator
from backend.channels.max_poller import max_poller
from backend.api.v1 import (
    agent,
    analytics,
    auth,
    b2b,
    channels_api,
    delivery,
    garage,
    integrations,
    orders,
    payments,
)
from backend.config import get_cors_origins_list, settings
from backend.database import db
from backend.llm_provider import get_active_llm_info
from mcp_servers.catalog_mcp import catalog_mcp_server
from mcp_servers.erp_1c_mcp import erp_1c_mcp_server
from mcp_servers.suppliers_pricing_mcp import suppliers_pricing_mcp_server
from mcp_servers.yookassa_mcp import yookassa_mcp_server


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await db.init()
    await max_poller.start_if_configured()
    yield
    await max_poller.stop()
    await db.close()


app = FastAPI(
    title="VIN.AI Omnichannel & MCP API",
    version="1.0.0",
    description=(
        "Единое API-First ядро интеллектуальной платформы подбора и заказа автозапчастей VIN.AI "
        "(Легковые / Грузовые и коммерция / Мото) с интеграцией Model Context Protocol (MCP) и ЮKassa."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins_list(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register versioned REST API v1 routers
API_V1_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_V1_PREFIX)
app.include_router(agent.router, prefix=API_V1_PREFIX)
app.include_router(garage.router, prefix=API_V1_PREFIX)
app.include_router(orders.router, prefix=API_V1_PREFIX)
app.include_router(payments.router, prefix=API_V1_PREFIX)
app.include_router(b2b.router, prefix=API_V1_PREFIX)
app.include_router(channels_api.router, prefix=API_V1_PREFIX)
app.include_router(analytics.router, prefix=API_V1_PREFIX)
app.include_router(integrations.router, prefix=API_V1_PREFIX)
app.include_router(delivery.router, prefix=API_V1_PREFIX)


@app.get("/api/v1/health", tags=["System"], summary="Проверка состояния ядра и БД")
async def health_check() -> Dict[str, Any]:
    await db.init()
    llm_info = get_active_llm_info()
    tenant = await db.get_tenant_settings() if hasattr(db, "get_tenant_settings") else None
    yk_bridge = orchestrator.yookassa_bridge
    if yk_bridge.external_url and yk_bridge.bearer_token:
        yk_mode = "official-mcp"
    elif settings.yookassa_shop_id and settings.yookassa_secret_key:
        yk_mode = "live-api-v3"
    else:
        yk_mode = "sandbox"
    total_tools = (
        len(catalog_mcp_server.list_tools())
        + len(suppliers_pricing_mcp_server.list_tools())
        + len(yookassa_mcp_server.list_tools())
        + len(erp_1c_mcp_server.list_tools())
    )
    return {
        "status": "ok",
        "service": "VIN.AI Core",
        "db_driver": db.driver,
        "mcp_tools_count": total_tools,
        "yookassa_mcp_transport": settings.yookassa_mcp_transport,
        "yookassa_mode": yk_mode,
        "yookassa_mcp_url": yk_bridge.external_url or "local://vinai-yookassa-mcp",
        "llm_provider": llm_info["active_provider"],
        "llm_model": llm_info["model"],
        "llm_configured": llm_info["configured"],
        "active_tenant": (tenant or {}).get("company_name") or settings.seller_legal_name,
        "mcp_servers": [
            catalog_mcp_server.name,
            suppliers_pricing_mcp_server.name,
            yookassa_mcp_server.name,
            erp_1c_mcp_server.name,
        ],
    }


@app.get("/api/v1/mcp/tools", tags=["MCP Protocol"], summary="Список всех MCP-инструментов экосистемы VIN.AI")
async def list_all_mcp_tools() -> Dict[str, Any]:
    return {
        "protocol_version": "2024-11-05",
        "servers": [
            {"name": catalog_mcp_server.name, "tools": catalog_mcp_server.list_tools()},
            {"name": suppliers_pricing_mcp_server.name, "tools": suppliers_pricing_mcp_server.list_tools()},
            {"name": yookassa_mcp_server.name, "tools": yookassa_mcp_server.list_tools()},
            {"name": erp_1c_mcp_server.name, "tools": erp_1c_mcp_server.list_tools()},
        ],
    }


@app.post("/api/v1/mcp/rpc", tags=["MCP Protocol"], summary="Единый Streamable HTTP JSON-RPC 2.0 шлюз MCP")
async def mcp_streamable_http_rpc(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    req_id = payload.get("id")
    method = str(payload.get("method") or "")
    params = payload.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "vinai-mcp-gateway", "version": "1.0.0"},
                "capabilities": {"tools": {"listChanged": False}},
            },
        }

    if method in ("notifications/initialized", "ping"):
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        tools = (
            catalog_mcp_server.list_tools()
            + suppliers_pricing_mcp_server.list_tools()
            + yookassa_mcp_server.list_tools()
            + erp_1c_mcp_server.list_tools()
        )
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        if any(t["name"] == tool_name for t in yookassa_mcp_server.list_tools()):
            try:
                data, rec = await orchestrator.yookassa_bridge.call_tool(tool_name, arguments)
                enriched = dict(data)
                enriched["_mcp_transport"] = rec.transport
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": __import__("json").dumps(enriched, ensure_ascii=False)}],
                        "structuredContent": enriched,
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": str(exc)}],
                        "isError": True,
                    },
                }
        for srv in (catalog_mcp_server, suppliers_pricing_mcp_server, erp_1c_mcp_server):
            if any(t["name"] == tool_name for t in srv.list_tools()):
                res = await srv.handle_jsonrpc(payload)
                return res or {"jsonrpc": "2.0", "id": req_id, "result": {}}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": "Tool not found: %s" % tool_name},
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": "Method not found: %s" % method},
    }
