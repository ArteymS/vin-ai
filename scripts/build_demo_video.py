#!/usr/bin/env python3
"""Build 1920x1080 H.264 + AAC Russian-voiced Hackathon Demo Video (MP4).

Pipeline:
1. Render 10 annotated 1920x1080 frames (Title + 8 live screenshots + Summary) via Pillow + Arial Cyrillic.
2. Synthesize natural Russian narration per scene via macOS `say -v Milena` -> `.m4a` (`afconvert`).
3. Measure exact audio durations (`afinfo`), compose video + synchronized audio via `scripts/compose_video.swift` (AVFoundation).
4. Save final video to `docs/pitch/VINAI_Hackathon_Demo.mp4`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PITCH_DIR = ROOT / "docs" / "pitch"
SCREENS_DIR = PITCH_DIR / "screens"
OBJC_SRC = ROOT / "scripts" / "compose_video.m"
OUT_MP4 = PITCH_DIR / "VINAI_Hackathon_Demo.mp4"

FONT_REGULAR = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold and Path(FONT_BOLD).exists() else FONT_REGULAR
    if Path(path).exists():
        return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    for w in words:
        trial = " ".join(cur + [w])
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def make_title_slide(title: str, subtitle: str, pills: List[str], footer: str, out_path: Path) -> None:
    img = Image.new("RGB", (1920, 1080), (10, 17, 32))
    draw = ImageDraw.Draw(img)

    # Subtle glowing accents
    draw.rectangle([(0, 0), (1920, 12)], fill=(56, 189, 248))
    draw.rounded_rectangle([(120, 120), (1800, 960)], radius=32, fill=(17, 28, 51), outline=(56, 189, 248), width=2)

    f_tag = load_font(26, bold=True)
    f_title = load_font(78, bold=True)
    f_sub = load_font(36, bold=False)
    f_pill = load_font(26, bold=True)
    f_foot = load_font(24, bold=False)

    draw.rounded_rectangle([(180, 185), (760, 242)], radius=28, fill=(14, 52, 82), outline=(56, 189, 248), width=2)
    draw.text((210, 198), "ЮKassa MCP Hackathon · Живое демо MVP", font=f_tag, fill=(125, 211, 252))

    y = 295
    for line in wrap_text(draw, title, f_title, 1520):
        draw.text((180, y), line, font=f_title, fill=(241, 245, 249))
        y += 94

    y += 18
    for line in wrap_text(draw, subtitle, f_sub, 1520):
        draw.text((180, y), line, font=f_sub, fill=(148, 163, 184))
        y += 50

    px = 180
    py = 650
    for pill in pills:
        bw = draw.textbbox((0, 0), pill, font=f_pill)[2] + 48
        if px + bw > 1740:
            px = 180
            py += 76
        draw.rounded_rectangle([(px, py), (px + bw, py + 58)], radius=14, fill=(22, 36, 66), outline=(56, 189, 248), width=1)
        draw.text((px + 24, py + 14), pill, font=f_pill, fill=(226, 232, 240))
        px += bw + 18

    draw.text((180, 885), footer, font=f_foot, fill=(110, 231, 183))
    img.save(out_path, "PNG")


def make_annotated_frame(screen_file: str, badge: str, caption: str, out_path: Path) -> None:
    src = SCREENS_DIR / screen_file
    if not src.is_file():
        make_title_slide("VIN.AI · " + badge, caption, [], "Экран демо", out_path)
        return

    base = Image.open(src).convert("RGBA").resize((1920, 1080), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Bottom caption bar + top-right step badge
    draw.rectangle([(0, 912), (1920, 1080)], fill=(6, 11, 22, 228))
    draw.rectangle([(0, 912), (1920, 916)], fill=(56, 189, 248, 220))

    f_badge = load_font(22, bold=True)
    f_cap = load_font(28, bold=False)

    bw = draw.textbbox((0, 0), badge, font=f_badge)[2] + 44
    draw.rounded_rectangle([(1872 - bw, 22), (1888, 72)], radius=24, fill=(10, 17, 32, 235), outline=(56, 189, 248, 235), width=2)
    draw.text((1872 - bw + 22, 33), badge, font=f_badge, fill=(125, 211, 252))

    y = 934
    for line in wrap_text(draw, caption, f_cap, 1800)[:3]:
        draw.text((60, y), line, font=f_cap, fill=(241, 245, 249))
        y += 40

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    composed.save(out_path, "PNG")


def synthesize_voiceover(text: str, out_m4a: Path, tmp_dir: Path) -> float:
    aiff_path = tmp_dir / (out_m4a.stem + ".aiff")
    voice_args = ["say", "-v", "Milena", "-r", "188", "-o", str(aiff_path), text]
    res = subprocess.run(voice_args, capture_output=True, text=True)
    if res.returncode != 0:
        # Fallback to system default voice if Milena is unavailable
        subprocess.run(["say", "-r", "185", "-o", str(aiff_path), text], check=True)
    subprocess.run(
        ["afconvert", "-f", "m4af", "-d", "aac", str(aiff_path), str(out_m4a)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    info = subprocess.run(["afinfo", str(out_m4a)], capture_output=True, text=True, check=True).stdout
    m = re.search(r"estimated duration:\s*([0-9.]+)\s*sec", info)
    return float(m.group(1)) if m else 6.0


def main() -> int:
    PITCH_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="vinai_video_"))
    try:
        scenes_spec: List[Dict[str, str]] = [
            {
                "kind": "title",
                "title": "VIN.AI — ИИ-снабженец автозапчастей",
                "subtitle": "От VIN, госномера или фото СТС до оплаты через ЮKassa за 10 секунд на базе Model Context Protocol.",
                "pills": "4 MCP-сервера · 20 tools|НДС 5% + УСН Д−Р|Zero-Loss Guardrail|7 служб доставки +50 ₽|100 городов РФ",
                "footer": "Демонстрация живого прототипа для жюри хакатона ЮKassa MCP",
                "voice": (
                    "Здравствуйте! Представляем проект VIN.AI — автономного ИИ-снабженца автозапчастей "
                    "для водителей, автосервисов и грузовых парков на базе Model Context Protocol и ЮКассы."
                ),
            },
            {
                "kind": "screen",
                "file": "01_home_b2c_4carts.png",
                "badge": "Шаг 1 / 8 · B2C за 10 сек",
                "caption": "Мультимодальный подбор по VIN, госномеру РФ или фото СТС (Yandex Vision OCR) → 4 готовые корзины и экономия 25 минут.",
                "voice": (
                    "На главной странице клиент вводит госномер, ВИН или загружает фото СТС. "
                    "За одну секунду агент формирует четыре готовые корзины: Контракт, Бюджет, Оптимум и Оригинал, "
                    "сразу с ценой против конкурентов и защитой от убытка."
                ),
            },
            {
                "kind": "screen",
                "file": "02_all_offers_expanded.png",
                "badge": "Шаг 2 / 8 · Все предложения",
                "caption": "После 4 быстрых корзин можно развернуть полный каталог всех складов и брендов и собрать свою корзину вручную.",
                "voice": (
                    "Если хочется полного контроля, под четырьмя быстрыми корзинами раскрывается весь каталог предложений "
                    "от десятков складов с фильтрами по наличию сегодня и ручной сборкой в ЮКассу."
                ),
            },
            {
                "kind": "screen",
                "file": "03_b2b_sto_deficit.png",
                "badge": "Шаг 3 / 8 · Автозамена СТО",
                "caption": "B2B СТО: при отказе центрального склада BMW (9 дней) агент сам переносит заказ на локальный Zimmermann за 1.6 часа.",
                "voice": (
                    "В сценарии для автосервиса агент обнаруживает задержку оригинала на девять дней, "
                    "автономно меняет его в корзине Оптимум на локальный склад со сроком полтора часа и добавляет смазку и датчик износа."
                ),
            },
            {
                "kind": "screen",
                "file": "04_yookassa_checkout_7carriers.png",
                "badge": "Шаг 4 / 8 · 7 служб доставки",
                "caption": "Оплата ЮKassa (СБП, Карта, По частям 4×0%, B2B-счёт + PDF) и выбор из 7 служб доставки по тарифу API + 50 ₽.",
                "voice": (
                    "При оформлении через ЮКассу покупатель выбирает любой из семи способов доставки: "
                    "Самовывоз, Яндекс Экспресс, Яндекс и Озон ПВЗ, СДЭК, Почту России по индексу или Деловые Линии."
                ),
            },
            {
                "kind": "screen",
                "file": "05_yookassa_hold_actions.png",
                "badge": "Шаг 5 / 8 · 2-стадийный холд",
                "caption": "Двухстадийный холд ЮKassa (capture: false): сначала жёсткий резерв склада, при отказе — мгновенная разморозка средств.",
                "voice": (
                    "Ключевая защита сделки — двухстадийный холд ЮКассы. Средства замораживаются до подтверждения склада. "
                    "При отказе поставщика деньги размораживаются мгновенно, без трёхдневного ожидания возврата."
                ),
            },
            {
                "kind": "screen",
                "file": "06_mcp_trace_and_inspector.png",
                "badge": "Шаг 6 / 8 · MCP Live Inspector",
                "caption": "Прозрачный MCP Trace из 6 шагов и встроенный MCP Live Inspector на едином шлюзе JSON-RPC 2.0 (4 сервера, 20 инструментов).",
                "voice": (
                    "Внизу видна полная трассировка работы агента и живой инспектор протокола Model Context Protocol, "
                    "который обращается к единому шлюзу на двадцать атомарных инструментов."
                ),
            },
            {
                "kind": "screen",
                "file": "07_truck_sitrak.png",
                "badge": "Шаг 7 / 8 · Грузовой парк",
                "caption": "Тягачи SITRAK C7H + оси SAF: габаритный контроль отключает ПВЗ и автоматически выбирает ТК Деловые Линии + B2B-счёт ЭДО.",
                "voice": (
                    "Для грузовых автопарков и тягачей СИТРАК система заменяет дефицитный осушитель на ближайший склад, "
                    "блокирует мелкие ПВЗ по весу и формирует B2B-счёт с НДС пять процентов в один клик."
                ),
            },
            {
                "kind": "screen",
                "file": "09_analytics_wordstat.png",
                "badge": "Шаг 8 / 8 · Вордстат и Юнит-экономика",
                "caption": "100 городов РФ и 111 категорий из живого Вордстата (2.21 млн показов/мес) + калькулятор Zero-Loss (УСН Д−Р + НДС 5%).",
                "voice": (
                    "В разделе аналитики загружены сто городов России и сто одиннадцать категорий запчастей из живого Яндекс Вордстата "
                    "объёмом более двух миллионов показов, а стоп-кран прибыли гарантирует ноль убыточных заказов."
                ),
            },
            {
                "kind": "title",
                "title": "VIN.AI готов к пилоту и деплою",
                "subtitle": "FastAPI + 20 MCP tools + Next.js 15 + PostgreSQL/SQLite · 10/10 автотестов и VPS 152-ФЗ.",
                "pills": "stdio + Streamable HTTP|54-ФЗ SNO=3 VAT=7|B2B2C ссылка СТО (403 B2C)|Боты MAX / TG / VK|PDF-счёт + 1С XML",
                "footer": "Спасибо за внимание! Команда VIN.AI готова ответить на вопросы жюри.",
                "voice": (
                    "Проект полностью собран, протестирован и готов к развёртыванию в России по 152-ФЗ. "
                    "Спасибо за внимание, готовы ответить на вопросы жюри!"
                ),
            },
        ]

        manifest_scenes: List[Dict[str, object]] = []
        for idx, sc in enumerate(scenes_spec):
            frame_png = tmp_dir / ("frame_%02d.png" % idx)
            audio_m4a = tmp_dir / ("voice_%02d.m4a" % idx)
            if sc["kind"] == "title":
                make_title_slide(
                    sc["title"],
                    sc["subtitle"],
                    sc["pills"].split("|"),
                    sc["footer"],
                    frame_png,
                )
            else:
                make_annotated_frame(sc["file"], sc["badge"], sc["caption"], frame_png)

            dur_s = synthesize_voiceover(sc["voice"], audio_m4a, tmp_dir)
            if dur_s < 0.5:
                raise RuntimeError("Voiceover generation produced empty audio (%ss) for scene %d" % (dur_s, idx + 1))
            scene_dur = round(dur_s + 0.65, 2)
            print("[VIDEO] Scene %d ready (%.2fs voice -> %.2fs frame)" % (idx + 1, dur_s, scene_dur))
            manifest_scenes.append(
                {
                    "image": str(frame_png),
                    "audio": str(audio_m4a),
                    "duration_sec": scene_dur,
                }
            )

        manifest_path = tmp_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "width": 1920,
                    "height": 1080,
                    "fps": 30,
                    "output_mp4": str(OUT_MP4),
                    "scenes": manifest_scenes,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        composer_bin = tmp_dir / "compose_video"
        subprocess.run(
            [
                "/usr/bin/clang",
                "-fobjc-arc",
                "-O2",
                str(OBJC_SRC),
                "-framework", "AVFoundation",
                "-framework", "CoreMedia",
                "-framework", "CoreVideo",
                "-framework", "CoreGraphics",
                "-framework", "ImageIO",
                "-framework", "Foundation",
                "-o", str(composer_bin),
            ],
            check=True,
        )
        res = subprocess.run(
            [str(composer_bin), str(manifest_path)],
            capture_output=True,
            text=True,
            check=True,
        )
        print("[VIDEO] %s" % res.stdout.strip())
        print("[VIDEO] Saved MP4: %s (%d KB)" % (OUT_MP4, OUT_MP4.stat().st_size // 1024))
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
