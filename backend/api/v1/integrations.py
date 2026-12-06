"""1C:Автосервис / Альфа-Авто MCP Connector & Supplier Pricelist Importer API v1."""

from __future__ import annotations

from typing import Any, Dict
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException

from backend.agent_orchestrator import orchestrator
from backend.config import settings
from backend.database import db
from backend.llm_provider import (
    get_active_llm_info,
    test_live_llm_ping,
    update_runtime_llm_settings,
)
from backend.schemas import (
    Erp1cWorkOrderRequest,
    LlmRuntimeConfigRequest,
    PricelistImportRequest,
    TenantConfigRequest,
    YooKassaMcpTestRequest,
)
from backend.security import (
    require_non_production,
    require_operator_in_production,
    validate_mcp_endpoint_url,
)
from mcp_servers.adapters import get_suppliers_connector_status
from mcp_servers.adapters.aggregator import ping_suppliers_live

router = APIRouter(prefix="/integrations", tags=["1C & External MCP Connector"])


@router.get("/llm-status", summary="Статус подключённых ИИ-провайдеров (GigaChat / YandexGPT / Qwen / 152-ФЗ)")
async def get_llm_provider_status() -> Dict[str, Any]:
    return get_active_llm_info()


@router.post("/llm/test", summary="Проверить живой ответ активной нейросети (GigaChat / каскад) и измерить задержку")
async def ping_live_llm() -> Dict[str, Any]:
    return await test_live_llm_ping()


@router.post("/llm/config", summary="Переключить нейросеть / модель / API-ключ в runtime (для демо)")
async def configure_runtime_llm(
    req: LlmRuntimeConfigRequest,
    _: None = Depends(require_operator_in_production),
) -> Dict[str, Any]:
    info = update_runtime_llm_settings(req.model_dump())
    return {"ok": True, "llm": info}


@router.get("/suppliers-status", summary="Статус прямых API-подключений оптовиков (Berg / Rossko / Armtek)")
async def get_wholesalers_status() -> Dict[str, Any]:
    return get_suppliers_connector_status()


@router.post("/suppliers/ping", summary="Проверить пинг и готовность боевых коннекторов Rossko / Армтек / Берг + кэш прайсов")
async def ping_wholesalers_live() -> Dict[str, Any]:
    ping_res = await ping_suppliers_live("W811/80")
    cached_row = await db.fetch_one("SELECT COUNT(*) AS cnt FROM supplier_pricelist_cache")
    ping_res["cached_skus_count"] = int((cached_row or {}).get("cnt") or 0)
    ping_res["yookassa_mcp_ready"] = bool(orchestrator.yookassa_bridge.bearer_token)
    ping_res["llm_info"] = get_active_llm_info()
    return ping_res


@router.get("/mcp-config", summary="Готовые конфиги подключения внешних MCP-клиентов (1С, Cursor, Claude, IDE)")
async def get_mcp_connector_config() -> Dict[str, Any]:
    return {
        "streamable_http_endpoint": "%s/api/v1/mcp/rpc" % settings.frontend_url.rstrip("/"),
        "direct_backend_http_endpoint": "http://localhost:%s/api/v1/mcp/rpc" % settings.backend_port,
        "mcp_servers_json": {
            "mcpServers": {
                "vinai-catalog": {
                    "command": "python3",
                    "args": ["-m", "mcp_servers.catalog_mcp", "--stdio"],
                },
                "vinai-pricing": {
                    "command": "python3",
                    "args": ["-m", "mcp_servers.suppliers_pricing_mcp", "--stdio"],
                },
                "vinai-yookassa": {
                    "command": "python3",
                    "args": ["-m", "mcp_servers.yookassa_mcp", "--stdio"],
                },
                "vinai-erp-1c": {
                    "command": "python3",
                    "args": ["-m", "mcp_servers.erp_1c_mcp", "--stdio"],
                },
            }
        },
        "bsl_1c_snippet": (
            "// 1С:Предприятие 8.3 (Альфа-Авто / 1С:Автосервис) -> VIN.AI MCP Шлюз\n"
            "HTTP = Новый HTTPСоединение(\"localhost\", 8000);\n"
            "Запрос = Новый HTTPЗапрос(\"/api/v1/integrations/1c/work-order\");\n"
            "Запрос.Заголовки.Вставить(\"Content-Type\", \"application/json\");\n"
            "Запрос.УстановитьТелоИзСтроки(JSONЗаказНаряда);\n"
            "Ответ = HTTP.ОтправитьДляОбработки(Запрос);"
        ),
    }


@router.post("/1c/work-order", summary="Принять заказ-наряд из 1С:Автосервис / Альфа-Авто через MCP")
async def sync_1c_work_order(req: Erp1cWorkOrderRequest) -> Dict[str, Any]:
    res, call_rec = await orchestrator.erp_1c_bridge.call_tool(
        "sync_1c_work_order",
        req.model_dump(),
    )
    return {
        "sync_result": res,
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "transport": call_rec.transport,
            "latency_ms": call_rec.latency_ms,
        },
    }


@router.get("/1c/orders/{order_id}/export", summary="Экспортировать заказ в формате 1С:EnterpriseData 1.15 XML")
async def export_order_to_1c(order_id: str) -> Dict[str, Any]:
    order = await db.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    res, call_rec = await orchestrator.erp_1c_bridge.call_tool(
        "export_1c_accounting_bundle",
        {
            "order_id": order["id"],
            "total_rub": order["total_rub"],
            "inn": "7724398120",
            "payment_id": order.get("payment_id") or "",
            "edo_doc_number": order.get("edo_doc_number") or "",
            "items": order["items"],
        },
    )
    return {"export": res, "mcp_call": {"server": call_rec.server_name, "tool": call_rec.tool_name}}


@router.post("/pricelist/import", summary="Импортировать прайс-лист оптовика (Rossko/Berg/Armtek) в кэш БД")
async def import_supplier_pricelist(req: PricelistImportRequest) -> Dict[str, Any]:
    res, call_rec = await orchestrator.erp_1c_bridge.call_tool(
        "import_supplier_pricelist",
        req.model_dump(),
    )
    saved_count = await db.upsert_pricelist_rows(res.get("normalized_rows") or [])
    return {
        "supplier": res.get("supplier"),
        "city": res.get("city"),
        "saved_to_db": saved_count,
        "normalized_rows": res.get("normalized_rows"),
        "mcp_call": {"server": call_rec.server_name, "tool": call_rec.tool_name},
    }


@router.get("/tenant-config", summary="Текущая конфигурация клиента/бизнеса (мультитенант + MCP ЮKassa)")
async def get_tenant_config() -> Dict[str, Any]:
    tenant = await db.get_tenant_settings()
    yk_bridge = orchestrator.yookassa_bridge
    llm_info = get_active_llm_info()
    return {
        "tenant": tenant,
        "connections": {
            "yookassa_mcp_url": yk_bridge.external_url or "https://mcp.yookassa.ru",
            "yookassa_mcp_token_set": bool(yk_bridge.bearer_token),
            "yookassa_api_keys_set": bool(settings.yookassa_shop_id and settings.yookassa_secret_key),
            "llm_provider": llm_info["active_provider"],
            "llm_model": llm_info["model"],
            "llm_configured": llm_info["configured"],
        },
    }


@router.post("/tenant-config", summary="Подключить и настроить нового клиента (СТО / магазин) без перезапуска")
async def update_tenant_config(
    req: TenantConfigRequest,
    _: None = Depends(require_operator_in_production),
) -> Dict[str, Any]:
    if req.yookassa_mcp_url is not None and req.yookassa_mcp_url.strip():
        validate_mcp_endpoint_url(req.yookassa_mcp_url)
    updated = await db.upsert_tenant_settings(req.model_dump(exclude={"yookassa_mcp_token"}))
    settings.seller_legal_name = updated["company_name"]
    settings.seller_inn = updated["inn"]
    settings.seller_ogrnip = updated["ogrnip"]
    if req.yookassa_mcp_url is not None or req.yookassa_mcp_token:
        old_url = (orchestrator.yookassa_bridge.external_url or "").strip()
        new_url = (req.yookassa_mcp_url or old_url or "").strip()
        explicit_tok = (req.yookassa_mcp_token or "").strip()
        host_changed = bool(
            req.yookassa_mcp_url
            and urlparse(new_url).netloc.lower() != urlparse(old_url).netloc.lower()
        )
        if explicit_tok:
            new_tok = explicit_tok
        elif host_changed:
            new_tok = ""
        else:
            new_tok = (orchestrator.yookassa_bridge.bearer_token or "").strip()
        orchestrator.yookassa_bridge.update_connection(
            external_url=new_url,
            bearer_token=new_tok,
            transport_mode="auto",
        )
    if req.llm_provider and req.llm_provider in ("deterministic", "gigachat", "yandexgpt", "cloudru_qwen", "openai", "gemini"):
        settings.llm_provider = req.llm_provider

    return {
        "ok": True,
        "tenant": updated,
        "yookassa_mcp_token_set": bool(orchestrator.yookassa_bridge.bearer_token),
        "yookassa_mcp_url": orchestrator.yookassa_bridge.external_url,
        "llm_provider": settings.llm_provider,
    }


@router.post("/yookassa-mcp/test", summary="Проверить живое подключение (initialize + tools/list) к MCP ЮKassa")
async def test_yookassa_mcp_connection(req: YooKassaMcpTestRequest) -> Dict[str, Any]:
    current_url = (orchestrator.yookassa_bridge.external_url or "https://mcp.yookassa.ru").strip()
    requested_url = (req.yookassa_mcp_url or "").strip()
    url = validate_mcp_endpoint_url(requested_url or current_url)
    explicit_token = (req.yookassa_mcp_token or "").strip()
    host_changed = bool(
        requested_url and urlparse(url).netloc.lower() != urlparse(current_url).netloc.lower()
    )
    if host_changed and not explicit_token:
        return {
            "connected": False,
            "url": url,
            "tools": [],
            "tools_count": 0,
            "latency_ms": 0,
            "error": "Для проверки другого хоста MCP необходимо явно указать новый YOOKASSA_MCP_TOKEN.",
        }
    token = explicit_token or (orchestrator.yookassa_bridge.bearer_token or "").strip()
    if not token:
        return {
            "connected": False,
            "url": url,
            "tools": [],
            "tools_count": 0,
            "latency_ms": 0,
            "mode": "sandbox-local",
            "error": "Токен YOOKASSA_MCP_TOKEN не задан — используется встроенный локальный MCP-симулятор (9 инструментов ЮKassa).",
        }
    return await orchestrator.yookassa_bridge.discover_remote_tools(
        override_url=url,
        override_token=token,
    )


@router.post("/demo/reset", summary="Сбросить демо-БД до чистого начального состояния")
async def reset_demo_data() -> Dict[str, Any]:
    require_non_production("demo/reset")
    return await db.reset_demo_database()
