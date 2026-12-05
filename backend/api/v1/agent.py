"""AI Agent & Demo Scenarios API v1 (supports JSON & stdlib multipart/form-data upload)."""

from __future__ import annotations

from email.parser import BytesParser
from email.policy import default as email_default
import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.agent_orchestrator import orchestrator
from backend.database import db
from backend.demo_scenarios import DEMO_SCENARIOS
from backend.ocr_service import recognize_document_image
from backend.schemas import AgentChatRequest, AgentChatResponse, AntiCounterfeitRequest, OcrImageRequest
from backend.security import get_optional_user_id

router = APIRouter(prefix="/agent", tags=["AI Agent & MCP"])


def _parse_multipart_or_json(content_type: str, body: bytes) -> Dict[str, Any]:
    """Parse either JSON or multipart/form-data using Python stdlib (no python-multipart needed)."""
    if "application/json" in content_type or not body:
        return json.loads(body.decode("utf-8")) if body else {}

    if "multipart/form-data" in content_type:
        header_bytes = ("Content-Type: %s\r\nMIME-Version: 1.0\r\n\r\n" % content_type).encode("utf-8")
        msg = BytesParser(policy=email_default).parsebytes(header_bytes + body)
        fields: Dict[str, Any] = {}
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            payload = part.get_payload(decode=True) or b""
            if filename:
                fields["attachment_filename"] = filename
                fields["attachment_size_bytes"] = len(payload)
            elif name:
                fields[name] = payload.decode("utf-8", errors="ignore")
        return fields

    return json.loads(body.decode("utf-8"))


@router.post("/chat", response_model=AgentChatResponse, summary="Запуск AI-агента подбора запчастей (MCP Pipeline)")
async def run_agent_chat(
    req: AgentChatRequest,
    auth_user_id: str = Depends(get_optional_user_id),
) -> AgentChatResponse:
    uid = req.unified_user_id or auth_user_id
    if req.channel != "web":
        uid = await db.resolve_unified_user(channel=req.channel, external_user_id=uid, profile_type=req.profile_type)
    return await orchestrator.process_query(req, uid)


@router.post("/upload", response_model=AgentChatResponse, summary="Мультимодальная загрузка фото СТС / ПТС / заказ-наряда")
async def upload_multimodal_document(
    request: Request,
    auth_user_id: str = Depends(get_optional_user_id),
) -> AgentChatResponse:
    raw = await request.body()
    content_type = request.headers.get("content-type", "")
    data = _parse_multipart_or_json(content_type, raw)

    req = AgentChatRequest(
        message=str(data.get("message") or "Подберите запчасти по загруженному документу"),
        vehicle_type=str(data.get("vehicle_type") or "passenger"),  # type: ignore[arg-type]
        profile_type=str(data.get("profile_type") or "b2c"),  # type: ignore[arg-type]
        city=str(data.get("city") or "moskva"),
        vin_or_frame=data.get("vin_or_frame"),
        attachment_type=str(data.get("attachment_type") or "sts_photo"),  # type: ignore[arg-type]
        attachment_text=data.get("attachment_text") or data.get("attachment_filename"),
        attachment_filename=data.get("attachment_filename"),
        urgency=str(data.get("urgency") or "standard"),  # type: ignore[arg-type]
        quantity=int(data.get("quantity") or 1),
        channel=str(data.get("channel") or "web"),  # type: ignore[arg-type]
    )
    return await orchestrator.process_query(req, auth_user_id)


@router.post("/ocr-image", summary="Распознать фото СТС / ПТС / заказ-наряда через Yandex Vision OCR")
async def ocr_document_image(req: OcrImageRequest) -> Dict[str, Any]:
    return await recognize_document_image(
        image_base64=req.image_base64,
        filename=req.filename,
        mime_type=req.mime_type,
        attachment_type=req.attachment_type,
    )


@router.get("/demo-scenarios", summary="Список готовых демо-сценариев хакатона")
async def list_demo_scenarios() -> List[Dict[str, Any]]:
    result = []
    for key, item in DEMO_SCENARIOS.items():
        req_obj = item["request"]
        result.append(
            {
                "id": key,
                "title": item["title"],
                "subtitle": item["subtitle"],
                "badge": item["badge"],
                "vehicle_type": req_obj.vehicle_type,  # type: ignore[attr-defined]
                "profile_type": req_obj.profile_type,  # type: ignore[attr-defined]
            }
        )
    return result


@router.post("/demo/{scenario_id}", response_model=AgentChatResponse, summary="Запустить 1-клик демо-сценарий хакатона")
async def run_demo_scenario(
    scenario_id: str,
    city: Optional[str] = Query(default=None),
    auth_user_id: str = Depends(get_optional_user_id),
) -> AgentChatResponse:
    if scenario_id not in DEMO_SCENARIOS:
        raise HTTPException(status_code=404, detail="Unknown demo scenario: %s" % scenario_id)
    base_req: AgentChatRequest = DEMO_SCENARIOS[scenario_id]["request"]  # type: ignore[assignment]
    req = base_req.model_copy(update={"city": city}) if city else base_req
    return await orchestrator.process_query(req, auth_user_id)


@router.get("/plate-lookup", summary="Определить VIN/Frame и авто по государственному номеру РФ")
async def lookup_plate(
    plate: str = Query(..., min_length=4, max_length=24),
    vehicle_type: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    res, call_rec = await orchestrator.catalog_bridge.call_tool(
        "lookup_plate_number",
        {"plate_number": plate, "vehicle_type": vehicle_type or ""},
    )
    return {
        "vehicle": res,
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "latency_ms": call_rec.latency_ms,
        },
    }


@router.post("/anti-counterfeit", summary="Опциональная ИИ-проверка подлинности детали и Честный ЗНАК")
async def verify_part_authenticity(req: AntiCounterfeitRequest) -> Dict[str, Any]:
    res, call_rec = await orchestrator.catalog_bridge.call_tool(
        "verify_part_authenticity",
        req.model_dump(),
    )
    return {
        "verification": res,
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "latency_ms": call_rec.latency_ms,
        },
    }
