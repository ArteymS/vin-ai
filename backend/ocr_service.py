"""Real Yandex Vision OCR service for STS / PTS / VIN plates / STO work orders."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx
from dotenv import load_dotenv

from backend.config import BASE_DIR, settings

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


async def recognize_document_image(
    image_base64: str,
    filename: str = "document.jpg",
    mime_type: str = "image/jpeg",
    attachment_type: str = "sts_photo",
) -> Dict[str, Any]:
    """Recognize text from STS/PTS/work-order image using Yandex Vision OCR with fallback."""
    clean_b64 = _clean_b64(image_base64)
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
                        "note": "Распознано через Yandex Vision OCR (152-ФЗ РФ)",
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
