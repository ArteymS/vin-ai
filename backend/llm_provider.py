"""Multi-provider LLM Adapter for VIN.AI (GigaChat, YandexGPT, Qwen/Cloud.ru, Gemini, OpenAI).

Supports 152-ФЗ-compliant Russian cloud LLM providers as well as deterministic fallback
when credentials are absent or outbound network calls are disabled.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import Any, Dict, List, Optional

import httpx

from backend.config import settings


_GIGACHAT_TOKEN_CACHE: Dict[str, Any] = {"token": None, "expires_at": 0.0}


def get_active_llm_info() -> Dict[str, Any]:
    """Return safe, secret-free configuration status for all supported LLM providers."""
    provider = settings.llm_provider
    configured = False
    compliance_152fz = True

    if provider == "gigachat":
        configured = bool(settings.gigachat_credentials)
        model = settings.gigachat_model
    elif provider == "yandexgpt":
        configured = bool(settings.yandex_cloud_api_key and settings.yandex_folder_id)
        model = settings.yandex_gpt_model
    elif provider == "cloudru_qwen":
        configured = bool(settings.cloudru_api_key)
        model = settings.llm_model
    elif provider == "gemini":
        configured = bool(settings.gemini_api_key)
        model = settings.llm_model
        compliance_152fz = False
    elif provider == "openai":
        configured = bool(settings.openai_api_key)
        model = settings.llm_model
        compliance_152fz = False
    else:
        provider = "deterministic"
        configured = True
        model = "vinai-mcp-deterministic-v1"

    return {
        "active_provider": provider,
        "configured": configured,
        "model": model,
        "rf_152fz_compliant": compliance_152fz,
        "available_providers": {
            "gigachat": bool(settings.gigachat_credentials),
            "yandexgpt": bool(settings.yandex_cloud_api_key and settings.yandex_folder_id),
            "cloudru_qwen": bool(settings.cloudru_api_key),
            "gemini": bool(settings.gemini_api_key),
            "openai": bool(settings.openai_api_key),
        },
    }


async def _fetch_gigachat_token() -> Optional[str]:
    if not settings.gigachat_credentials:
        return None
    now = time.time()
    if _GIGACHAT_TOKEN_CACHE.get("token") and float(_GIGACHAT_TOKEN_CACHE.get("expires_at") or 0) > now + 60:
        return str(_GIGACHAT_TOKEN_CACHE["token"])
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
        "RqUID": str(uuid.uuid4()),
        "Authorization": "Basic %s" % settings.gigachat_credentials,
    }
    # Sber GigaChat uses Russian Ministry of Digital Development TLS chain
    async with httpx.AsyncClient(timeout=8.0, verify=False, trust_env=False) as client:
        resp = await client.post(
            "https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
            headers=headers,
            data={"scope": settings.gigachat_scope or "GIGACHAT_API_B2B"},
        )
        if resp.status_code == 200:
            data = resp.json()
            tok = data.get("access_token")
            if tok:
                _GIGACHAT_TOKEN_CACHE["token"] = tok
                _GIGACHAT_TOKEN_CACHE["expires_at"] = now + 25 * 60
                return tok
    return None


async def _call_active_llm(
    system_prompt: str, user_prompt: str, max_tokens: int = 380, temperature: float = 0.2
) -> Optional[str]:
    """Unified call across GigaChat, YandexGPT, Cloud.ru Qwen, OpenAI/OpenRouter, and Gemini."""
    provider = settings.llm_provider
    if provider == "deterministic":
        return None

    try:
        if provider == "gigachat" and settings.gigachat_credentials:
            token = await _fetch_gigachat_token()
            if not token:
                return None
            async with httpx.AsyncClient(timeout=15.0, verify=False, trust_env=False) as client:
                resp = await client.post(
                    "https://gigachat.devices.sberbank.ru/api/v1/chat/completions",
                    headers={"Authorization": "Bearer %s" % token, "Content-Type": "application/json"},
                    json={
                        "model": settings.gigachat_model or "GigaChat-2-Pro",
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    choices = resp.json().get("choices") or []
                    if choices:
                        return choices[0].get("message", {}).get("content") or None

        elif provider == "yandexgpt" and settings.yandex_cloud_api_key and settings.yandex_folder_id:
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.post(
                    "https://llm.api.cloud.yandex.net/foundationModels/v1/completion",
                    headers={"Authorization": "Api-Key %s" % settings.yandex_cloud_api_key},
                    json={
                        "modelUri": "gpt://%s/%s" % (settings.yandex_folder_id, settings.yandex_gpt_model or "yandexgpt/latest"),
                        "completionOptions": {
                            "stream": False,
                            "temperature": temperature,
                            "maxTokens": str(max_tokens),
                        },
                        "messages": [
                            {"role": "system", "text": system_prompt},
                            {"role": "user", "text": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    alts = resp.json().get("result", {}).get("alternatives") or []
                    if alts:
                        return alts[0].get("message", {}).get("text") or None

        elif provider in ("cloudru_qwen", "openai"):
            api_key = settings.cloudru_api_key if provider == "cloudru_qwen" else settings.openai_api_key
            base_url = settings.cloudru_base_url if provider == "cloudru_qwen" else settings.openai_base_url
            if api_key:
                async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                    resp = await client.post(
                        "%s/chat/completions" % base_url.rstrip("/"),
                        headers={"Authorization": "Bearer %s" % api_key},
                        json={
                            "model": settings.llm_model,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                        },
                    )
                    if resp.status_code == 200:
                        choices = resp.json().get("choices") or []
                        if choices:
                            return choices[0].get("message", {}).get("content") or None

        elif provider == "gemini" and settings.gemini_api_key:
            model_name = settings.llm_model if "gemini" in (settings.llm_model or "").lower() else "gemini-2.5-flash"
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
                % (model_name, settings.gemini_api_key)
            )
            async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
                resp = await client.post(
                    url,
                    json={
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
                    },
                )
                if resp.status_code == 200:
                    cands = resp.json().get("candidates") or []
                    if cands:
                        parts = (cands[0].get("content") or {}).get("parts") or []
                        if parts:
                            return parts[0].get("text") or None
    except Exception:
        return None
    return None


def _deterministic_intent_plan(message: str, context: Dict[str, Any]) -> Dict[str, Any]:
    low = (message or "").lower()
    order_match = re.search(r"ORD-[A-Z0-9-]+", (message or "").upper())
    pay_match = re.search(r"(?:yk_[a-zA-Z0-9_]+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", message or "")

    status_filter = ""
    if any(w in low for w in ("неоплачен", "pending", "ждет оплат", "ожида")):
        status_filter = "pending"
    elif any(w in low for w in ("холд", "заморож", "waiting_for_capture")):
        status_filter = "waiting_for_capture"
    elif any(w in low for w in ("оплачен", "успешн", "succeeded", "выручк")):
        status_filter = "succeeded"

    method_filter = ""
    if "сбп" in low or "sbp" in low:
        method_filter = "sbp"
    elif "карт" in low:
        method_filter = "bank_card"

    if re.search(r"(верн|возврат|refund|отмен.*платеж|отмен.*заказ)", low) and not any(
        w in low for w in ("проанализ", "истори", "риск возврат", "сводк", "сколько")
    ):
        intent = "refund_request"
        planned = ["list_yookassa_payments", "list_yookassa_refunds", "create_refund (HITL)"]
        reasoning = "Распознан запрос на возврат средств ЮKassa — сначала проверяем платёж через MCP, затем запрашиваем подтверждение человека (HITL)."
    elif any(
        w in low
        for w in (
            "платеж",
            "анализ",
            "выручк",
            "неоплачен",
            "статистик",
            "истори",
            "возврат",
            "транзакц",
            "сводк",
            "проверь оплат",
            "статус заказа",
        )
    ):
        intent = "payment_analytics"
        planned = ["list_yookassa_payments", "list_yookassa_refunds"]
        if order_match or pay_match:
            planned.append("check_payment_status")
        reasoning = "Распознан финансово-аналитический запрос — агент вызывает инструменты аналитики платежей и возвратов ЮKassa MCP."
    elif re.search(r"(выстав.*счет|созда.*счет|счет на оплат|инвойс)", low):
        intent = "invoice_request"
        planned = [
            "decode_vin_or_sts",
            "search_parts_catalog",
            "query_suppliers_offers",
            "calculate_dynamic_pricing",
            "create_yookassa_invoice (HITL)",
        ]
        reasoning = "Пользователь просит выставить счёт ЮKassa — подбираем запчасти и готовим счёт на подтверждение."
    else:
        intent = "procurement"
        planned = [
            "decode_vin_or_sts",
            "search_parts_catalog",
            "query_suppliers_offers",
            "autonomous_replacement_check",
            "autonomous_upsell_bundle",
            "calculate_dynamic_pricing",
        ]
        reasoning = "Запрос на подбор запчастей: выполняем дешифровку авто, проценку складов, автозамену дефицита и расчёт 4 корзин с НДС 5%."

    return {
        "intent": intent,
        "extracted_vehicle": {
            "brand": None,
            "model": None,
            "vin": context.get("vin_or_frame"),
            "plate": context.get("plate_number"),
        },
        "extracted_parts": [],
        "payment_filters": {
            "status": status_filter,
            "payment_method": method_filter,
            "days": 30,
            "payment_id": pay_match.group(0) if pay_match else "",
            "order_id": order_match.group(0) if order_match else "",
        },
        "planned_mcp_tools": planned,
        "reasoning": reasoning,
        "used_live_llm": False,
        "provider": "deterministic",
        "model": "vinai-mcp-deterministic-v1",
    }


def _extract_json_block(text: str) -> Optional[Dict[str, Any]]:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group(0))
                return parsed if isinstance(parsed, dict) else None
            except Exception:
                return None
    return None


async def analyze_user_request_with_llm(
    message: str, context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Use configured LLM for intent routing, entity extraction & MCP tool planning with deterministic fallback."""
    ctx = context or {}
    fallback = _deterministic_intent_plan(message, ctx)
    info = get_active_llm_info()
    if info["active_provider"] == "deterministic" or not info["configured"]:
        return fallback

    sys_prompt = (
        "Ты оркестратор ИИ-агента VIN.AI с доступом к MCP-серверам (vinai-catalog-mcp, "
        "vinai-suppliers-pricing-mcp, vinai-yookassa-mcp).\n"
        "Проанализируй запрос пользователя и верни СТРОГО валидный JSON без пояснений вокруг:\n"
        "{\n"
        '  "intent": "procurement" | "payment_analytics" | "refund_request" | "invoice_request",\n'
        '  "extracted_vehicle": {"brand": string|null, "model": string|null, "vin": string|null, "plate": string|null},\n'
        '  "extracted_parts": [строки ключевых слов деталей или симптомов на русском, например "колод", "свеч", "масл", "амортиз"],\n'
        '  "payment_filters": {"status": ""|"pending"|"waiting_for_capture"|"succeeded"|"refunded", "payment_method": ""|"sbp"|"bank_card", "days": 30, "payment_id": "", "order_id": ""},\n'
        '  "planned_mcp_tools": [имена MCP-инструментов из списка: decode_vin_or_sts, search_parts_catalog, query_suppliers_offers, autonomous_replacement_check, autonomous_upsell_bundle, calculate_dynamic_pricing, create_yookassa_payment, create_yookassa_invoice, list_yookassa_payments, list_yookassa_refunds, check_payment_status, create_refund],\n'
        '  "reasoning": "1-2 коротких предложения на русском, зачем выбраны эти MCP-инструменты"\n'
        "}"
    )
    user_prompt = "Запрос: %s\nКонтекст: %s" % (
        message or "",
        json.dumps(
            {
                "vehicle_type": ctx.get("vehicle_type"),
                "profile_type": ctx.get("profile_type"),
                "vin_or_frame": ctx.get("vin_or_frame"),
                "plate_number": ctx.get("plate_number"),
                "attachment_text": (ctx.get("attachment_text") or "")[:300],
            },
            ensure_ascii=False,
        ),
    )
    raw = await _call_active_llm(sys_prompt, user_prompt, max_tokens=360, temperature=0.1)
    parsed = _extract_json_block(raw or "")
    if not parsed:
        return fallback

    valid_intents = {"procurement", "payment_analytics", "refund_request", "invoice_request"}
    intent = str(parsed.get("intent") or fallback["intent"])
    if intent not in valid_intents:
        intent = fallback["intent"]

    # Guardrail: clear FinOps queries should stay in FinOps mode even if LLM leans procurement
    if fallback["intent"] in ("payment_analytics", "refund_request") and intent == "procurement":
        intent = fallback["intent"]

    return {
        "intent": intent,
        "extracted_vehicle": parsed.get("extracted_vehicle") or fallback["extracted_vehicle"],
        "extracted_parts": parsed.get("extracted_parts") or [],
        "payment_filters": {**fallback["payment_filters"], **(parsed.get("payment_filters") or {})},
        "planned_mcp_tools": parsed.get("planned_mcp_tools") or fallback["planned_mcp_tools"],
        "reasoning": str(parsed.get("reasoning") or fallback["reasoning"])[:280],
        "used_live_llm": True,
        "provider": info["active_provider"],
        "model": info["model"],
    }


async def enhance_summary_if_configured(prompt: str, fallback_text: str) -> str:
    """Optionally polish or enrich assistant response using the configured LLM provider."""
    sys_prompt = "Ты ИИ-снабженец автозапчастей VIN.AI. Отвечай кратко, по делу и строго по переданным MCP-данным без выдуманных цен."
    res = await _call_active_llm(sys_prompt, prompt, max_tokens=350, temperature=0.2)
    return res or fallback_text


async def synthesize_finops_answer(prompt: str, fallback_text: str) -> str:
    """Summarize YooKassa MCP payments/refunds analytics via LLM with deterministic fallback."""
    sys_prompt = (
        "Ты ИИ-финаналитик ЮKassa в платформе VIN.AI. Кратко (3-4 предложения) подведи итоги "
        "по реальным платежам и возвратам из MCP-ответа и предложи безопасное действие с подтверждением человека (HITL)."
    )
    res = await _call_active_llm(sys_prompt, prompt, max_tokens=320, temperature=0.2)
    return res or fallback_text
