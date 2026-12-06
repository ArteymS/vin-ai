"""Russian B2B PDF Invoice generator (ИП Шатрова Виктория Игоревна · УСН Д−Р + НДС 5%)."""

from __future__ import annotations

import io
import os
from datetime import datetime
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.config import settings


_FONT_NAME = "Helvetica"
_FONT_REGISTERED = False


def _ensure_cyrillic_font() -> str:
    global _FONT_NAME, _FONT_REGISTERED
    if _FONT_REGISTERED:
        return _FONT_NAME

    candidates = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                pdfmetrics.registerFont(TTFont("VINAI_Cyrillic", path))
                _FONT_NAME = "VINAI_Cyrillic"
                break
            except Exception:
                continue
    _FONT_REGISTERED = True
    return _FONT_NAME


def generate_b2b_invoice_pdf(order: Dict[str, Any]) -> bytes:
    """Render a ready-to-pay PDF Invoice with 5% VAT highlighted for B2B / STO accounting."""
    font_name = _ensure_cyrillic_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VinTitle",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#0A1120"),
    )
    normal_style = ParagraphStyle(
        "VinBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    small_style = ParagraphStyle(
        "VinSmall",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#475569"),
    )

    order_id = str(order.get("id") or "ORD-2026-DEMO")
    created_raw = str(order.get("created_at") or datetime.utcnow().isoformat())[:10]
    total_rub = int(order.get("total_rub") or 0)
    vat_amount_rub = int(round(total_rub * 5.0 / 105.0))
    edo_doc = str(order.get("edo_doc_number") or ("УПД-ЭДО-%s" % order_id[-4:]))
    vehicle_label = str(order.get("vehicle_label") or "Автотранспорт")
    delivery_method = str(order.get("delivery_method") or "Экспресс-доставка / СДЭК")

    elements: List[Any] = []
    elements.append(
        Paragraph(
            "<b>VIN.AI — Счёт на оплату № %s от %s</b>" % (order_id, created_raw),
            title_style,
        )
    )
    elements.append(Spacer(1, 4 * mm))

    seller_name = str(order.get("seller_legal_name") or settings.seller_legal_name or "ИП Шатрова Виктория Игоревна")
    seller_inn = str(order.get("seller_inn") or settings.seller_inn or "772439812011")
    seller_ogrnip = str(order.get("seller_ogrnip") or settings.seller_ogrnip or "325774600123456")

    seller_table = Table(
        [
            [
                Paragraph(
                    "<b>Поставщик:</b> %s<br/>"
                    "ИНН: %s · ОГРНИП: %s<br/>"
                    "Система налогообложения: УСН «Доходы минус расходы» + <b>НДС 5%%</b> (п. 8 ст. 164 НК РФ)<br/>"
                    "ЭДО / Документ: %s · Оплата через ЮKassa (СБП / Карта / B2B-счёт)"
                    % (seller_name, seller_inn, seller_ogrnip, edo_doc),
                    small_style,
                )
            ],
            [
                Paragraph(
                    "<b>Заказчик / Автомобиль:</b> %s (%s)<br/>"
                    "<b>Доставка:</b> %s (%s) · Трек: %s"
                    % (
                        vehicle_label,
                        str(order.get("profile_type") or "b2b").upper(),
                        delivery_method,
                        str(order.get("delivery_eta") or ""),
                        str(order.get("tracking_code") or "формируется"),
                    ),
                    small_style,
                )
            ],
        ],
        colWidths=[178 * mm],
    )
    seller_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#94A3B8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#F8FAFC")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(seller_table)
    elements.append(Spacer(1, 5 * mm))

    items = order.get("items") or []
    table_data: List[List[Any]] = [
        [
            Paragraph("<b>№</b>", small_style),
            Paragraph("<b>Наименование товара</b>", small_style),
            Paragraph("<b>Артикул</b>", small_style),
            Paragraph("<b>Кол-во</b>", small_style),
            Paragraph("<b>Цена, ₽</b>", small_style),
            Paragraph("<b>Сумма, ₽</b>", small_style),
        ]
    ]
    for idx, item in enumerate(items, 1):
        qty = max(1, int(item.get("qty") or 1))
        unit_p = int(item.get("unit_price_rub") or 0)
        line_p = int(item.get("line_total_rub") or (unit_p * qty))
        table_data.append(
            [
                Paragraph(str(idx), small_style),
                Paragraph(str(item.get("name") or "Автозапчасть")[:75], small_style),
                Paragraph(str(item.get("article") or "OEM")[:24], small_style),
                Paragraph("%d шт." % qty, small_style),
                Paragraph("{:,}".format(unit_p).replace(",", " "), small_style),
                Paragraph("{:,}".format(line_p).replace(",", " "), small_style),
            ]
        )
    if not items:
        table_data.append(
            [
                Paragraph("1", small_style),
                Paragraph("Комплект автозапчастей (%s)" % vehicle_label, small_style),
                Paragraph("VINAI-KIT", small_style),
                Paragraph("1 шт.", small_style),
                Paragraph("{:,}".format(total_rub).replace(",", " "), small_style),
                Paragraph("{:,}".format(total_rub).replace(",", " "), small_style),
            ]
        )

    items_table = Table(
        table_data,
        colWidths=[10 * mm, 78 * mm, 32 * mm, 16 * mm, 21 * mm, 21 * mm],
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#64748B")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 5 * mm))

    total_fmt = "{:,}".format(total_rub).replace(",", " ")
    vat_fmt = "{:,}".format(vat_amount_rub).replace(",", " ")
    elements.append(Paragraph("<b>Итого к оплате: %s ₽</b>" % total_fmt, title_style))
    elements.append(
        Paragraph(
            "В том числе НДС 5%% (расчётная ставка 5/105): <b>%s ₽</b>" % vat_fmt,
            normal_style,
        )
    )
    elements.append(Spacer(1, 4 * mm))
    elements.append(
        Paragraph(
            "Примечание: для покупателей на ОСНО выделенный НДС 5%% принимается к вычету по УПД (статус 1) в ЭДО. "
            "Фискальный чек 54-ФЗ (vat_code=7) формируется автоматически при оплате через ЮKassa (ID платежа: %s)."
            % str(order.get("payment_id") or "ожидается"),
            small_style,
        )
    )

    doc.build(elements)
    return buf.getvalue()


def generate_sto_client_estimate_pdf(link: Dict[str, Any]) -> bytes:
    """Render a client-facing STO Digital Vehicle Inspection & Estimate PDF (zero wholesale leakage)."""
    font_name = _ensure_cyrillic_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DviTitle",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#0A1120"),
    )
    normal_style = ParagraphStyle(
        "DviBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    small_style = ParagraphStyle(
        "DviSmall",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#475569"),
    )

    sto_name = str(link.get("sto_company_name") or "Автосервис СТО · Партнёр VIN.AI")
    vehicle_label = str(link.get("vehicle_label") or "Автомобиль")
    client_name = str(link.get("client_name") or "Клиент")
    client_phone = str(link.get("client_phone") or "")
    link_id = str(link.get("link_id") or "")
    total_rub = int(link.get("client_total_rub") or 0)
    labor_rub = int(link.get("labor_cost_rub") or 0)
    per_part = int(link.get("installments_per_part_rub") or round(total_rub / 4.0))
    created_raw = str(link.get("created_at") or datetime.utcnow().isoformat())[:10]

    elements: List[Any] = []
    elements.append(
        Paragraph("<b>Акт осмотра и смета на ремонт № %s от %s</b>" % (link_id[-6:].upper(), created_raw), title_style)
    )
    elements.append(Spacer(1, 3 * mm))
    elements.append(
        Paragraph(
            "<b>Исполнитель:</b> %s<br/><b>Автомобиль:</b> %s<br/><b>Заказчик:</b> %s (%s)"
            % (sto_name, vehicle_label, client_name, client_phone),
            normal_style,
        )
    )
    elements.append(Spacer(1, 4 * mm))

    table_data: List[List[Any]] = [
        [
            Paragraph("<b>№</b>", small_style),
            Paragraph("<b>Узел / Позиция (Акт осмотра)</b>", small_style),
            Paragraph("<b>Статус</b>", small_style),
            Paragraph("<b>Кол-во</b>", small_style),
            Paragraph("<b>Сумма, ₽</b>", small_style),
        ]
    ]
    items = [it for it in (link.get("items") or []) if it.get("selected", True)]
    for idx, item in enumerate(items, 1):
        dvi_tag = "Критично" if item.get("dvi_status") != "recommended" else "Рекомендовано"
        line_p = int(item.get("line_total_rub") or int(item.get("unit_price_rub") or 0) * max(1, int(item.get("qty") or 1)))
        table_data.append(
            [
                Paragraph(str(idx), small_style),
                Paragraph("%s (%s %s)" % (str(item.get("name") or "Деталь")[:65], str(item.get("brand") or ""), str(item.get("article") or "")), small_style),
                Paragraph(dvi_tag, small_style),
                Paragraph("%d шт." % max(1, int(item.get("qty") or 1)), small_style),
                Paragraph("{:,}".format(line_p).replace(",", " "), small_style),
            ]
        )
    if labor_rub > 0:
        table_data.append(
            [
                Paragraph(str(len(items) + 1), small_style),
                Paragraph("Работы по замене, диагностике и регламенту СТО", small_style),
                Paragraph("Сервис СТО", small_style),
                Paragraph("1 усл.", small_style),
                Paragraph("{:,}".format(labor_rub).replace(",", " "), small_style),
            ]
        )

    items_table = Table(table_data, colWidths=[10 * mm, 88 * mm, 32 * mm, 18 * mm, 30 * mm])
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#64748B")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 5 * mm))
    elements.append(
        Paragraph("<b>Итого по согласованной смете: %s ₽</b>" % "{:,}".format(total_rub).replace(",", " "), title_style)
    )
    elements.append(
        Paragraph(
            "Доступна оплата по СБП / Картой или По частям: 4 × %s ₽ (0%%). "
            "100%% гарантия совместимости по VIN и чек 54-ФЗ через ЮKassa."
            % "{:,}".format(per_part).replace(",", " "),
            normal_style,
        )
    )
    doc.build(elements)
    return buf.getvalue()
