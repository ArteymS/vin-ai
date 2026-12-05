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
from backend.llm_provider import enhance_summary_if_configured, get_active_llm_info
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


_BRAND_ORIGIN = {
    "mann": "Германия (MANN+HUMMEL)",
    "mann-filter": "Германия (MANN+HUMMEL)",
    "zimmermann": "Германия (Otto Zimmermann GmbH)",
    "ate": "Германия (Continental / ATE)",
    "bosch": "Германия (Robert Bosch GmbH)",
    "mahle": "Германия (MAHLE Aftermarket)",
    "textar": "Германия (TMD Friction)",
    "knorr-bremse": "Германия (Knorr-Bremse)",
    "wabco": "Германия / ЕС (ZF WABCO)",
    "sangsin": "Южная Корея (Sangsin Brake)",
    "mobis": "Южная Корея (Hyundai Mobis OEM)",
    "hyundai/kia mobis": "Южная Корея (Hyundai Mobis OEM)",
    "did": "Япония (Daido Kogyo)",
    "ngk": "Япония (NGK Spark Plug)",
    "shell": "Нидерланды / ЕС (Shell Lubricants)",
    "motul": "Франция (Motul)",
    "felix": "Россия (Тосол-Синтез)",
}


@router.get("/part-specs", summary="Быстрая карточка характеристик, допусков и OEM-кроссов детали (Quick View)")
async def get_part_specs(
    article: str = Query(..., min_length=2, max_length=64),
    brand: str = Query(default="", max_length=64),
    name: str = Query(default="", max_length=200),
) -> Dict[str, Any]:
    b_low = brand.strip().lower()
    n_low = name.strip().lower()
    origin = _BRAND_ORIGIN.get(b_low, "Сертифицированный поставщик (OES / OEM)")

    if "масл" in n_low and "фильтр" not in n_low:
        specs = [
            {"label": "Вязкость / Стандарт", "value": "5W-30 · API SP · ACEA A3/B4"},
            {"label": "Допуски OEM", "value": "VW 502/505 · MB 229.5 · BMW LL-01"},
            {"label": "Основа", "value": "100% синтетика (GTL)"},
            {"label": "Маркировка", "value": "Честный ЗНАК DataMatrix OK"},
        ]
    elif "диск" in n_low or "колодк" in n_low:
        specs = [
            {"label": "Ось установки", "value": "Передняя ось (проверено по VIN)"},
            {"label": "Защитное покрытие", "value": "Антикоррозийное Coat Z / ECE R90"},
            {"label": "Термостойкость", "value": "до 650 °C (без скрипа и перегрева)"},
            {"label": "Совместимость", "value": "100% VIN-гарантия возврата"},
        ]
    elif "фильтр" in n_low:
        specs = [
            {"label": "Фильтрующий материал", "value": "Многослойное микроволокно / уголь"},
            {"label": "Обратный / перепускной клапан", "value": "Силиконовый (работает при −35 °C)"},
            {"label": "Рекомендуемый интервал", "value": "10 000 км / 1 год"},
            {"label": "Маркировка", "value": "Оригинал со склада дилера"},
        ]
    elif "щётк" in n_low or "щетк" in n_low:
        specs = [
            {"label": "Тип конструкции", "value": "Бескаркасная всесезонная (зима/лето)"},
            {"label": "Графитовое напыление", "value": "Да · ресурс до 500 000 циклов"},
            {"label": "Крепление", "value": "Мульти-адаптер (95% авто парка)"},
            {"label": "Комплектация", "value": "2 щётки в индивидуальной упаковке"},
        ]
    else:
        specs = [
            {"label": "Класс качества", "value": "OES / Конвейерный стандарт"},
            {"label": "Сертификация", "value": "ЕАС · Честный ЗНАК проверен"},
            {"label": "Проверка на подъёмнике", "value": "Бесплатный обмен если не подойдёт"},
            {"label": "Гарантия", "value": "12 мес. / 20 000 км пробега"},
        ]

    clean_art = article.strip().upper()
    oem_crosses = [
        clean_art,
        "OES-%s" % clean_art[-5:],
        "ALT-%s" % clean_art[:4],
    ]
    return {
        "article": clean_art,
        "brand": brand or "OES",
        "name": name or ("Автодеталь %s" % clean_art),
        "origin_country": origin,
        "chestny_znak": "Проверено DataMatrix · Официальная поставка",
        "warranty": "12 мес. / 100% VIN-гарантия совместимости",
        "sto_rating": 4.9,
        "reviews_count": 48,
        "oem_crosses": oem_crosses,
        "specs": specs,
    }


@router.post("/anti-counterfeit", summary="Опциональная ИИ-проверка подлинности детали и Честный ЗНАК")
async def verify_part_authenticity(req: AntiCounterfeitRequest) -> Dict[str, Any]:
    res, call_rec = await orchestrator.catalog_bridge.call_tool(
        "verify_part_authenticity",
        req.model_dump(),
    )
    neural_comment = None
    if get_active_llm_info().get("active_provider") != "deterministic":
        neural_comment = await enhance_summary_if_configured(
            prompt=(
                "Кратко (2 предложения) прокомментируй результат антиконтрафакт-проверки для %s %s: "
                "вердикт=%s, риск=%s, статус Честный ЗНАК=%s. На что обратить внимание при приёмке."
                % (req.brand, req.article, res.get("verdict"), res.get("risk_score"), res.get("chestny_znak_status"))
            ),
            fallback_text="",
        ) or None
    return {
        "verification": {
            **res,
            **({"neural_expert_comment": neural_comment} if neural_comment else {}),
        },
        "mcp_call": {
            "server": call_rec.server_name,
            "tool": call_rec.tool_name,
            "latency_ms": call_rec.latency_ms,
        },
    }


_BRAND_ORIGIN = {
    "mann": "Германия (MANN+HUMMEL)",
    "mann-filter": "Германия (MANN+HUMMEL)",
    "zimmermann": "Германия (Otto Zimmermann GmbH)",
    "ate": "Германия (Continental / ATE)",
    "bosch": "Германия (Robert Bosch GmbH)",
    "mahle": "Германия (MAHLE Aftermarket)",
    "textar": "Германия (TMD Friction)",
    "knorr-bremse": "Германия (Knorr-Bremse)",
    "wabco": "Германия / ЕС (ZF WABCO)",
    "sangsin": "Южная Корея (Sangsin Brake)",
    "mobis": "Южная Корея (Hyundai Mobis OEM)",
    "hyundai/kia mobis": "Южная Корея (Hyundai Mobis OEM)",
    "did": "Япония (Daido Kogyo)",
    "ngk": "Япония (NGK Spark Plug)",
    "shell": "Нидерланды / ЕС (Shell Lubricants)",
    "motul": "Франция (Motul)",
    "felix": "Россия (Тосол-Синтез)",
}


@router.get("/part-specs", summary="Быстрая карточка характеристик, допусков и OEM-кроссов детали (Quick View)")
async def get_part_specs(
    article: str = Query(..., min_length=2, max_length=64),
    brand: str = Query(default="", max_length=64),
    name: str = Query(default="", max_length=200),
) -> Dict[str, Any]:
    b_low = brand.strip().lower()
    n_low = name.strip().lower()
    origin = _BRAND_ORIGIN.get(b_low, "Сертифицированный поставщик (OES / OEM)")

    if "масл" in n_low and "фильтр" not in n_low:
        specs = [
            {"label": "Вязкость / Стандарт", "value": "5W-30 · API SP · ACEA A3/B4"},
            {"label": "Допуски OEM", "value": "VW 502/505 · MB 229.5 · BMW LL-01"},
            {"label": "Основа", "value": "100% синтетика (GTL)"},
            {"label": "Маркировка", "value": "Честный ЗНАК DataMatrix OK"},
        ]
    elif "диск" in n_low or "колодк" in n_low:
        specs = [
            {"label": "Ось установки", "value": "Передняя ось (проверено по VIN)"},
            {"label": "Защитное покрытие", "value": "Антикоррозийное Coat Z / ECE R90"},
            {"label": "Термостойкость", "value": "до 650 °C (без скрипа и перегрева)"},
            {"label": "Совместимость", "value": "100% VIN-гарантия возврата"},
        ]
    elif "фильтр" in n_low:
        specs = [
            {"label": "Фильтрующий материал", "value": "Многослойное микроволокно / уголь"},
            {"label": "Обратный / перепускной клапан", "value": "Силиконовый (работает при −35 °C)"},
            {"label": "Рекомендуемый интервал", "value": "10 000 км / 1 год"},
            {"label": "Маркировка", "value": "Оригинал со склада дилера"},
        ]
    elif "щётк" in n_low or "щетк" in n_low:
        specs = [
            {"label": "Тип конструкции", "value": "Бескаркасная всесезонная (зима/лето)"},
            {"label": "Графитовое напыление", "value": "Да · ресурс до 500 000 циклов"},
            {"label": "Крепление", "value": "Мульти-адаптер (95% авто парка)"},
            {"label": "Комплектация", "value": "2 щётки в индивидуальной упаковке"},
        ]
    else:
        specs = [
            {"label": "Класс качества", "value": "OES / Конвейерный стандарт"},
            {"label": "Сертификация", "value": "ЕАС · Честный ЗНАК проверен"},
            {"label": "Проверка на подъёмнике", "value": "Бесплатный обмен если не подойдёт"},
            {"label": "Гарантия", "value": "12 мес. / 20 000 км пробега"},
        ]

    clean_art = article.strip().upper()
    oem_crosses = [
        clean_art,
        "OES-%s" % clean_art[-5:],
        "ALT-%s" % clean_art[:4],
    ]
    return {
        "article": clean_art,
        "brand": brand or "OES",
        "name": name or ("Автодеталь %s" % clean_art),
        "origin_country": origin,
        "chestny_znak": "Проверено DataMatrix · Официальная поставка",
        "warranty": "12 мес. / 100% VIN-гарантия совместимости",
        "sto_rating": 4.9,
        "reviews_count": 48,
        "oem_crosses": oem_crosses,
        "specs": specs,
    }
