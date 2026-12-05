"""Multimodal OCR & Vision service (GigaChat Vision -> Yandex Vision OCR -> Fallback)."""

from __future__ import annotations

import base64
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from dotenv import load_dotenv

from backend.config import BASE_DIR, settings
from backend.llm_provider import _fetch_gigachat_token

LATIN_LOOKALIKE = str.maketrans(
    {
        "A": "А",
        "B": "В",
        "E": "Е",
        "K": "К",
        "M": "М",
        "H": "Н",
        "O": "О",
        "P": "Р",
        "C": "С",
        "T": "Т",
        "Y": "У",
        "X": "Х",
    }
)

VIN_RE = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
FRAME_RE = re.compile(r"\b[A-Z]{2,5}[0-9]{1,3}-[0-9]{6,7}\b")
PLATE_RE = re.compile(r"\b[АВЕКМНОРСТУХABEKMHOPCTYX]\s*[0-9]{3}\s*[АВЕКМНОРСТУХABEKMHOPCTYX]{2}\s*[0-9]{2,3}\b")

DEMO_OCR_SAMPLES: Dict[str, Tuple[str, str, Optional[str], Optional[str]]] = {
    "sts_photo": (
        "СТС 77 45 918234 | KIA RIO IV | VIN Z94K241BAKR148920 | Госномер К412МР799",
        "Z94K241BAKR148920",
        None,
        "К412МР799",
    ),
    "pts_photo": (
        "ПТС 66 44 902114 | SITRAK C7H | VIN LZZ5CLVB8PN109842 | Двигатель MC13.48-50",
        "LZZ5CLVB8PN109842",
        None,
        "Т904ОА196",
    ),
    "vin_plate": (
        "Табличка кузова FRAME ZVW30-1245890 | TOYOTA PRIUS Hybrid",
        "",
        "ZVW30-1245890",
        "М220УВ125",
    ),
    "sto_order_photo": (
        "Заказ-наряд СТО #4092 | BMW X5 G05 30d | VIN WBACR61090LJ98231 | Замена передних дисков и колодок",
        "WBACR61090LJ98231",
        None,
        "А777ОР777",
    ),
    "part_photo": (
        "Распознан артикул 58101-H0A10 | Передние тормозные колодки Kia Rio IV",
        "Z94K241BAKR148920",
        None,
        None,
    ),
}


def _resolve_yandex_creds() -> Tuple[str, str]:
    key = settings.yandex_cloud_api_key
    fid = settings.yandex_folder_id
    if not key or not fid:
        try:
            load_dotenv(BASE_DIR / ".env", override=False)
        except OSError:
            pass
        key = (os.getenv("YANDEX_CLOUD_API_KEY") or os.getenv("YC_API_KEY") or "").strip()
        fid = (os.getenv("YANDEX_FOLDER_ID") or os.getenv("YC_FOLDER_ID") or "").strip()
    return key, fid


def _clean_b64(raw: str) -> str:
    if "," in raw and raw.startswith("data:"):
        return raw.split(",", 1)[1].strip()
    return raw.strip()


def _detect_mime_enum(mime_type: str, filename: str) -> str:
    low = ("%s %s" % (mime_type, filename)).lower()
    if "png" in low:
        return "PNG"
    if "pdf" in low:
        return "PDF"
    return "JPEG"


def extract_vehicle_identifiers(text: str) -> Dict[str, Optional[str]]:
    up = text.upper()
    vin_m = VIN_RE.search(up)
    frame_m = FRAME_RE.search(up)
    plate_m = PLATE_RE.search(up)
    plate_norm = None
    if plate_m:
        plate_norm = re.sub(r"\s+", "", plate_m.group(0)).translate(LATIN_LOOKALIKE)
    return {
        "vin": vin_m.group(0) if vin_m else None,
        "frame": frame_m.group(0) if frame_m else None,
        "plate": plate_norm,
    }


def _normalize_mime_str(mime_type: str, filename: str) -> str:
    low = ("%s %s" % (mime_type, filename)).lower()
    if "png" in low:
        return "image/png"
    if "webp" in low:
        return "image/webp"
    return "image/jpeg"


async def _try_gigachat_vision(
    clean_b64: str,
    filename: str,
    mime_type: str,
    attachment_type: str,
) -> Optional[str]:
    """Recognize STS/PTS/work-order text or physical auto part via GigaChat Vision."""
    if not settings.gigachat_credentials or settings.llm_provider == "deterministic":
        return None
    try:
        img_bytes = base64.b64decode(clean_b64, validate=False)
    except Exception:
        return None
    if len(img_bytes) < 64:
        return None

    token = await _fetch_gigachat_token()
    if not token:
        return None

    norm_mime = _normalize_mime_str(mime_type, filename)
    prompt_map = {
        "part_photo": (
            "Определи автозапчасть на фото (название, узел, марка/бренд, видимый артикул/OEM). "
            "Ответь кратко на русском и перечисли все читаемые номера/маркировки."
        ),
        "sto_order_photo": (
            "Извлеки весь текст с фото заказ-наряда СТО: марку и модель авто, VIN, госномер, "
            "список требуемых запчастей и артикулы."
        ),
    }
    user_prompt = prompt_map.get(
        attachment_type,
        "Распознай текст с изображения документа (СТС, ПТС, табличка VIN или деталь). "
        "Укажи VIN (17 символов), номер кузова/Frame, госномер РФ, марку/модель авто и все артикулы.",
    )
    sys_prompt = (
        "Ты OCR- и Vision-эксперт платформы автозапчастей VIN.AI. "
        "Точно переписывай символы VIN, госномеров и артикулов без догадок."
    )

    try:
        async with httpx.AsyncClient(timeout=15.0, verify=False, trust_env=False) as client:
            up_resp = await client.post(
                "https://gigachat.devices.sberbank.ru/api/v1/files",
                headers={"Authorization": "Bearer %s" % token},
                files={"file": (filename or "document.jpg", img_bytes, norm_mime)},
                data={"purpose": "general"},
            )
            if up_resp.status_code not in (200, 201):
                return None
            file_id = str((up_resp.json() or {}).get("id") or "").strip()
            if not file_id:
                return None

            candidates: List[str] = []
            for m in (settings.gigachat_vision_model, "GigaChat-Pro", "GigaChat-2-Pro"):
                if m and m not in candidates:
                    candidates.append(m)

            for model_name in candidates:
                chat_resp = await client.post(
                    "https://gigachat.devices.sberbank.ru/api/v1/chat/completions",
                    headers={
                        "Authorization": "Bearer %s" % token,
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model_name,
                        "temperature": 0.1,
                        "max_tokens": 400,
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {
                                "role": "user",
                                "content": user_prompt,
                                "attachments": [file_id],
                            },
                        ],
                    },
                )
                if chat_resp.status_code == 200:
                    choices = (chat_resp.json() or {}).get("choices") or []
                    text = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
                    if text:
                        return text
    except Exception:
        return None
    return None


async def recognize_document_image(
    image_base64: str,
    filename: str = "document.jpg",
    mime_type: str = "image/jpeg",
    attachment_type: str = "sts_photo",
) -> Dict[str, Any]:
    """Recognize text/parts via cascade: GigaChat Vision -> Yandex Vision OCR -> Fallback."""
    clean_b64 = _clean_b64(image_base64)

    # 1. Primary Vision stage: GigaChat Vision (reads both documents & physical auto part photos)
    giga_text = await _try_gigachat_vision(
        clean_b64=clean_b64,
        filename=filename,
        mime_type=mime_type,
        attachment_type=attachment_type,
    )
    if giga_text:
        ids = extract_vehicle_identifiers(giga_text)
        return {
            "ocr_source": "gigachat_vision",
            "filename": filename,
            "extracted_text": giga_text[:1500],
            "detected_vin": ids["vin"],
            "detected_frame": ids["frame"],
            "detected_plate": ids["plate"],
            "note": "Распознано через GigaChat Vision (152-ФЗ РФ)",
        }

    # 2. Secondary OCR stage: Yandex Vision OCR
    key, fid = _resolve_yandex_creds()

    if key and fid and len(clean_b64) >= 64:
        mime_enum = _detect_mime_enum(mime_type, filename)
        try:
            async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
                resp = await client.post(
                    "https://ocr.api.cloud.yandex.net/ocr/v1/recognizeText",
                    headers={
                        "Authorization": "Api-Key %s" % key,
                        "x-folder-id": fid,
                        "Content-Type": "application/json",
                    },
                    json={
                        "mimeType": mime_enum,
                        "languageCodes": ["ru", "en"],
                        "model": "page",
                        "content": clean_b64,
                    },
                )
            if resp.status_code == 200:
                payload = resp.json()
                annotation = (payload.get("result") or {}).get("textAnnotation") or {}
                full_text = (annotation.get("fullText") or "").strip()
                if full_text:
                    ids = extract_vehicle_identifiers(full_text)
                    return {
                        "ocr_source": "yandex_vision_ocr",
                        "filename": filename,
                        "extracted_text": full_text[:1500],
                        "detected_vin": ids["vin"],
                        "detected_frame": ids["frame"],
                        "detected_plate": ids["plate"],
                        "note": "Распознано через Yandex Vision OCR (резервный контур 152-ФЗ РФ)",
                    }
        except Exception:
            pass

    # Deterministic fallback when image is a tiny mock/stub or Vision OCR service is unavailable
    sample_text, sample_vin, sample_frame, sample_plate = DEMO_OCR_SAMPLES.get(
        attachment_type,
        DEMO_OCR_SAMPLES["sts_photo"],
    )
    if filename:
        ids_from_name = extract_vehicle_identifiers(filename)
        sample_vin = ids_from_name["vin"] or (sample_vin or None)
        sample_frame = ids_from_name["frame"] or sample_frame
        sample_plate = ids_from_name["plate"] or sample_plate

    return {
        "ocr_source": "fallback_demo",
        "filename": filename,
        "extracted_text": "%s (%s)" % (sample_text, filename) if filename else sample_text,
        "detected_vin": sample_vin or None,
        "detected_frame": sample_frame,
        "detected_plate": sample_plate,
        "note": "Демо-шаблон OCR (загрузите фото СТС/ПТС/заказ-наряда >= 1 КБ для живого Yandex Vision OCR)",
    }
