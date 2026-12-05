"""Comprehensive Yandex Wordstat Collector across 108 Auto-Part Categories (12 Systems).

Reuses already collected counts from `wordstat_live_frequencies.csv` to save API quota,
queries remaining categories via Yandex Cloud Search API v2 (`topRequests`), checkpoints every 5
requests, and writes ranked outputs to:
  - backend/data/wordstat_part_types.csv
  - backend/data/wordstat_part_types_nested.csv

Usage:
    python3 scripts/wordstat_parts_collector.py
"""

from __future__ import annotations

import asyncio
import csv
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import httpx
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]

SEED_LIVE_CSV = ROOT / "backend" / "data" / "wordstat_live_frequencies.csv"
SEED_NESTED_CSV = ROOT / "backend" / "data" / "wordstat_nested_phrases.csv"
OUT_CSV = ROOT / "backend" / "data" / "wordstat_part_types.csv"
OUT_NESTED_CSV = ROOT / "backend" / "data" / "wordstat_part_types_nested.csv"

API_BASE = "https://searchapi.api.cloud.yandex.net/v2/wordstat"

# Each entry: (mask, slug, title, system_group, segment, wave, return_risk, chestny_znak)
PART_TYPES_MATRIX: List[Tuple[str, str, str, str, str, str, str, str]] = [
    # 1. Расходники ТО и фильтры (10)
    ("масляный фильтр купить", "maslyanyj-filtr", "Масляный фильтр", "Расходники ТО и фильтры", "passenger", "Wave 1", "low", "no"),
    ("комплект фильтров для то", "komplekt-to", "Комплект фильтров для ТО", "Расходники ТО и фильтры", "passenger", "Wave 1", "low", "no"),
    ("воздушный фильтр купить", "vozdushnyj-filtr", "Воздушный фильтр", "Расходники ТО и фильтры", "passenger", "Wave 1", "low", "no"),
    ("салонный фильтр купить", "salonnyj-filtr", "Салонный фильтр", "Расходники ТО и фильтры", "passenger", "Wave 1", "low", "no"),
    ("топливный фильтр купить", "toplivnyj-filtr", "Топливный фильтр", "Расходники ТО и фильтры", "universal", "Wave 1", "low", "no"),
    ("фильтр акпп купить", "filtr-akpp", "Фильтр АКПП и вариатора", "Расходники ТО и фильтры", "passenger", "Wave 1", "low", "no"),
    ("щетки стеклоочистителя купить", "shchetki-stekloochistitelya", "Щётки стеклоочистителя", "Расходники ТО и фильтры", "passenger", "Wave 1", "low", "no"),
    ("ремень генератора купить", "remen-generatora", "Ремень генератора / приводной", "Расходники ТО и фильтры", "universal", "Wave 1", "low", "no"),
    ("ролик натяжителя купить", "rolik-natyazhitelya", "Ролик натяжителя ремня", "Расходники ТО и фильтры", "universal", "Wave 1", "low", "no"),
    ("свечи накаливания купить", "svechi-nakalivaniya", "Свечи накаливания (дизель)", "Расходники ТО и фильтры", "universal", "Wave 2", "low", "no"),
    # 2. Масла и технические жидкости (7)
    ("моторное масло купить", "motornoe-maslo", "Моторное масло", "Масла и спецжидкости", "universal", "Wave 1", "low", "yes"),
    ("масло в акпп купить", "maslo-akpp", "Трансмиссионное масло АКПП", "Масла и спецжидкости", "passenger", "Wave 1", "low", "yes"),
    ("масло в вариатор купить", "maslo-variator", "Масло в вариатор (CVT)", "Масла и спецжидкости", "passenger", "Wave 2", "low", "yes"),
    ("трансмиссионное масло купить", "transmissionnoe-maslo", "Трансмиссионное масло МКПП/мосты", "Масла и спецжидкости", "universal", "Wave 2", "low", "yes"),
    ("антифриз купить", "antifriz", "Антифриз / охлаждающая жидкость", "Масла и спецжидкости", "universal", "Wave 1", "low", "yes"),
    ("тормозная жидкость купить", "tormoznaya-zhidkost", "Тормозная жидкость DOT-4/5.1", "Масла и спецжидкости", "universal", "Wave 2", "low", "yes"),
    ("жидкость гур купить", "zhidkost-gur", "Жидкость ГУР / CHF", "Масла и спецжидкости", "universal", "Wave 2", "low", "yes"),
    # 3. Тормозная система (9)
    ("тормозные колодки купить", "tormoznye-kolodki", "Тормозные колодки", "Тормозная система", "passenger", "Wave 1", "low", "no"),
    ("тормозные диски купить", "tormoznye-diski", "Тормозные диски", "Тормозная система", "passenger", "Wave 1", "low", "no"),
    ("суппорт тормозной купить", "support-tormoznoj", "Суппорт тормозной", "Тормозная система", "universal", "Wave 2", "medium", "no"),
    ("тормозной шланг купить", "tormoznoj-shlang", "Тормозной шланг", "Тормозная система", "universal", "Wave 2", "low", "no"),
    ("тормозной цилиндр купить", "tormoznoj-tsilindr", "Тормозной цилиндр (ГТЦ / рабочий)", "Тормозная система", "universal", "Wave 2", "medium", "no"),
    ("трос ручника купить", "tros-ruchnika", "Трос стояночного тормоза", "Тормозная система", "passenger", "Wave 2", "low", "no"),
    ("ремкомплект суппорта купить", "remkomplekt-supporta", "Ремкомплект и направляющие суппорта", "Тормозная система", "universal", "Wave 1", "low", "no"),
    ("датчик износа колодок купить", "datchik-iznosa-kolodok", "Датчик износа тормозных колодок", "Тормозная система", "passenger", "Wave 1", "low", "no"),
    ("вакуумный усилитель тормозов купить", "vakuumnyj-usilitel", "Вакуумный усилитель тормозов", "Тормозная система", "passenger", "Wave 3", "medium", "no"),
    # 4. Подвеска и рулевое управление (16)
    ("амортизаторы купить", "amortizatory", "Амортизаторы и стойки", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("ступица подшипник купить", "stupitsa-podshipnik", "Ступица и подшипник ступицы", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("пружины подвески купить", "pruzhiny-podveski", "Пружины подвески", "Подвеска и рулевое", "passenger", "Wave 2", "low", "no"),
    ("рычаг подвески купить", "rychag-podveski", "Рычаг подвески", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("шаровая опора купить", "sharovaya-opora", "Шаровая опора", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("стойка стабилизатора купить", "stojka-stabilizatora", "Стойка и втулка стабилизатора", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("сайлентблок купить", "sajlentblok", "Сайлентблоки подвески", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("опора амортизатора купить", "opora-amortizatora", "Опора и опорный подшипник стойки", "Подвеска и рулевое", "passenger", "Wave 2", "low", "no"),
    ("рулевая рейка купить", "rulevaya-rejka", "Рулевая рейка", "Подвеска и рулевое", "passenger", "Wave 2", "medium", "no"),
    ("рулевой наконечник купить", "rulevoj-nakonechnik", "Рулевой наконечник", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("рулевая тяга купить", "rulevaya-tyaga", "Рулевая тяга", "Подвеска и рулевое", "passenger", "Wave 1", "low", "no"),
    ("шрус купить", "shrus", "ШРУС наружный и внутренний", "Подвеска и рулевое", "passenger", "Wave 1", "medium", "no"),
    ("привод колеса купить", "privod-kolesa", "Приводной вал в сборе", "Подвеска и рулевое", "passenger", "Wave 2", "medium", "no"),
    ("пыльник шруса купить", "pylnik-shrusa", "Пыльник ШРУСа / рулевой рейки", "Подвеска и рулевое", "passenger", "Wave 2", "low", "no"),
    ("насос гур купить", "nasos-gur", "Насос ГУР / ЭГУР", "Подвеска и рулевое", "universal", "Wave 2", "medium", "no"),
    ("пневмобаллон купить", "pnevmoballon", "Пневмобаллон / пневмостойка", "Подвеска и рулевое", "universal", "Wave 2", "medium", "no"),
    # 5. Двигатель, ГРМ и наддув (12)
    ("ремень грм комплект купить", "remen-grm", "Комплект ремня ГРМ", "Двигатель и ГРМ", "passenger", "Wave 1", "low", "no"),
    ("цепь грм комплект купить", "tsep-grm", "Комплект цепи ГРМ", "Двигатель и ГРМ", "passenger", "Wave 1", "low", "no"),
    ("водяной насос помпа купить", "pompa-ohlazhdeniya", "Водяной насос (помпа)", "Двигатель и ГРМ", "universal", "Wave 1", "low", "no"),
    ("прокладка гбц купить", "prokladka-gbc", "Прокладка ГБЦ", "Двигатель и ГРМ", "universal", "Wave 2", "low", "no"),
    ("прокладка клапанной крышки купить", "prokladka-klapannoj-kryshki", "Прокладка клапанной крышки", "Двигатель и ГРМ", "universal", "Wave 2", "low", "no"),
    ("сальник коленвала купить", "salnik-kolenvala", "Сальник коленвала / распредвала", "Двигатель и ГРМ", "universal", "Wave 2", "low", "no"),
    ("поршни двигателя купить", "porshni-dvigatelya", "Поршни двигателя", "Двигатель и ГРМ", "universal", "Wave 3", "medium", "no"),
    ("кольца поршневые купить", "koltsa-porshnevye", "Поршневые кольца и вкладыши", "Двигатель и ГРМ", "universal", "Wave 3", "medium", "no"),
    ("подушка двигателя купить", "podushka-dvigatelya", "Опора (подушка) двигателя и КПП", "Двигатель и ГРМ", "passenger", "Wave 2", "low", "no"),
    ("масляный насос купить", "maslyanyj-nasos", "Масляный насос двигателя", "Двигатель и ГРМ", "universal", "Wave 3", "medium", "no"),
    ("гбц головка блока купить", "gbc-golovka", "Головка блока цилиндров (ГБЦ)", "Двигатель и ГРМ", "universal", "Wave 3", "high", "no"),
    ("турбина на авто купить", "turbina-dvigatelya", "Турбокомпрессор и картридж турбины", "Двигатель и ГРМ", "universal", "Wave 2", "medium", "no"),
    # 6. Охлаждение и климат (7)
    ("радиатор охлаждения купить", "radiator-ohlazhdeniya", "Радиатор охлаждения двигателя", "Охлаждение и климат", "universal", "Wave 1", "medium", "no"),
    ("радиатор кондиционера купить", "radiator-konditsionera", "Радиатор кондиционера (конденсор)", "Охлаждение и климат", "passenger", "Wave 2", "medium", "no"),
    ("радиатор печки купить", "radiator-pechki", "Радиатор отопителя салона", "Охлаждение и климат", "passenger", "Wave 2", "medium", "no"),
    ("термостат купить", "termostat", "Термостат и корпус термостата", "Охлаждение и климат", "universal", "Wave 1", "low", "no"),
    ("компрессор кондиционера купить", "kompressor-konditsionera", "Компрессор кондиционера", "Охлаждение и климат", "universal", "Wave 2", "medium", "no"),
    ("вентилятор охлаждения купить", "ventilyator-ohlazhdeniya", "Вентилятор радиатора и вискомуфта", "Охлаждение и климат", "universal", "Wave 2", "medium", "no"),
    ("расширительный бачок купить", "rasshiritelnyj-bachok", "Расширительный бачок и крышка", "Охлаждение и климат", "universal", "Wave 2", "low", "no"),
    # 7. Трансмиссия и сцепление (6)
    ("сцепление комплект купить", "stseplenie-komplekt", "Комплект сцепления", "Трансмиссия и сцепление", "universal", "Wave 1", "medium", "no"),
    ("маховик двухмассовый купить", "mahovik-dvuhmassovyj", "Маховик (двухмассовый / обычный)", "Трансмиссия и сцепление", "universal", "Wave 2", "medium", "no"),
    ("выжимной подшипник купить", "vyzhimnoj-podshipnik", "Выжимной подшипник", "Трансмиссия и сцепление", "universal", "Wave 2", "low", "no"),
    ("цилиндр сцепления купить", "tsilindr-stsepleniya", "Главный/рабочий цилиндр сцепления", "Трансмиссия и сцепление", "universal", "Wave 2", "low", "no"),
    ("карданный вал купить", "kardannyj-val", "Карданный вал", "Трансмиссия и сцепление", "universal", "Wave 2", "medium", "no"),
    ("крестовина кардана купить", "krestovina-kardana", "Крестовина кардана и подвесной", "Трансмиссия и сцепление", "universal", "Wave 2", "low", "no"),
    # 8. Электрика, АКБ и датчики (13)
    ("свечи зажигания купить", "svechi-zazhiganiya", "Свечи зажигания", "Электрика, АКБ и датчики", "passenger", "Wave 1", "low", "no"),
    ("аккумулятор автомобильный купить", "akkumulyator-akb", "Аккумулятор автомобильный (АКБ)", "Электрика, АКБ и датчики", "universal", "Wave 1", "low", "no"),
    ("генератор автомобильный купить", "generator", "Генератор и реле-регулятор", "Электрика, АКБ и датчики", "universal", "Wave 1", "medium", "no"),
    ("стартер автомобильный купить", "starter", "Стартер и втягивающее реле", "Электрика, АКБ и датчики", "universal", "Wave 1", "medium", "no"),
    ("катушка зажигания купить", "katushka-zazhiganiya", "Катушка зажигания", "Электрика, АКБ и датчики", "passenger", "Wave 1", "low", "no"),
    ("датчик abs купить", "datchik-abs", "Датчик ABS скорости колеса", "Электрика, АКБ и датчики", "universal", "Wave 2", "low", "no"),
    ("лямбда зонд купить", "lyambda-zond", "Датчик кислорода (лямбда-зонд)", "Электрика, АКБ и датчики", "passenger", "Wave 2", "medium", "no"),
    ("датчик дмрв купить", "datchik-dmrv", "Датчик массового расхода воздуха (ДМРВ)", "Электрика, АКБ и датчики", "passenger", "Wave 2", "medium", "no"),
    ("датчик положения коленвала купить", "datchik-kolenvala", "Датчик положения коленвала (ДПКВ)", "Электрика, АКБ и датчики", "passenger", "Wave 2", "low", "no"),
    ("моторчик печки купить", "motorchik-pechki", "Мотор отопителя салона", "Электрика, АКБ и датчики", "passenger", "Wave 2", "low", "no"),
    ("трапеция дворников купить", "trapetsiya-dvornikov", "Трапеция стеклоочистителя", "Электрика, АКБ и датчики", "passenger", "Wave 2", "low", "no"),
    ("стеклоподъемник купить", "steklopodemnik", "Стеклоподъёмник (механизм/мотор)", "Электрика, АКБ и датчики", "passenger", "Wave 3", "medium", "no"),
    ("высоковольтные провода купить", "vysokovoltnye-provoda", "Высоковольтные провода зажигания", "Электрика, АКБ и датчики", "passenger", "Wave 2", "low", "no"),
    # 9. Топливная система и выхлоп (7)
    ("бензонасос купить", "benzonasos", "Топливный насос / модуль бензонасоса", "Топливная система и выхлоп", "passenger", "Wave 1", "medium", "no"),
    ("тнвд купить", "tnvd", "ТНВД (топливный насос высокого давления)", "Топливная система и выхлоп", "universal", "Wave 2", "high", "no"),
    ("топливная форсунка купить", "toplivnaya-forsunka", "Топливная форсунка (бензин / дизель)", "Топливная система и выхлоп", "universal", "Wave 2", "medium", "no"),
    ("дроссельная заслонка купить", "drosselnaya-zaslonka", "Дроссельная заслонка", "Топливная система и выхлоп", "passenger", "Wave 2", "medium", "no"),
    ("глушитель купить", "glushitel", "Глушитель и резонатор выхлопа", "Топливная система и выхлоп", "universal", "Wave 2", "medium", "no"),
    ("гофра глушителя купить", "gofra-glushitelya", "Гофра и прокладки глушителя", "Топливная система и выхлоп", "universal", "Wave 2", "low", "no"),
    ("клапан egr купить", "klapan-egr", "Клапан EGR рециркуляции газов", "Топливная система и выхлоп", "universal", "Wave 3", "medium", "no"),
    # 10. Кузов, оптика и стёкла (10)
    ("бампер передний купить", "bamper-perednij", "Бампер передний", "Кузов, оптика и стёкла", "passenger", "Wave 3", "high", "no"),
    ("бампер задний купить", "bamper-zadnij", "Бампер задний", "Кузов, оптика и стёкла", "passenger", "Wave 3", "high", "no"),
    ("фара передняя купить", "fara-perednyaya", "Фара головная (LED / галоген / ксенон)", "Кузов, оптика и стёкла", "passenger", "Wave 3", "high", "no"),
    ("фонарь задний купить", "fonar-zadnij", "Фонарь задний", "Кузов, оптика и стёкла", "passenger", "Wave 3", "high", "no"),
    ("лобовое стекло купить", "lobovoe-steklo", "Лобовое стекло", "Кузов, оптика и стёкла", "universal", "Wave 3", "high", "no"),
    ("крыло переднее купить", "krylo-perednee", "Крыло переднее", "Кузов, оптика и стёкла", "passenger", "Wave 3", "high", "no"),
    ("капот купить", "kapot", "Капот", "Кузов, оптика и стёкла", "passenger", "Wave 3", "high", "no"),
    ("зеркало боковое купить", "zerkalo-bokovoe", "Зеркало боковое заднего вида", "Кузов, оптика и стёкла", "passenger", "Wave 3", "medium", "no"),
    ("решетка радиатора купить", "reshetka-radiatora", "Решётка радиатора", "Кузов, оптика и стёкла", "passenger", "Wave 3", "high", "no"),
    ("защита картера купить", "zashchita-kartera", "Защита картера двигателя", "Кузов, оптика и стёкла", "passenger", "Wave 2", "low", "no"),
    # 11. Контрактные агрегаты (3)
    ("контрактный двигатель купить", "kontraktnyj-dvigatel", "Контрактный двигатель (ДВС)", "Контрактные агрегаты OEM", "universal", "Wave 1", "high", "no"),
    ("контрактная акпп купить", "kontraktnaya-akpp", "Контрактная АКПП / МКПП", "Контрактные агрегаты OEM", "passenger", "Wave 1", "high", "no"),
    ("контрактный вариатор купить", "kontraktnyj-variator", "Контрактный вариатор (CVT)", "Контрактные агрегаты OEM", "passenger", "Wave 2", "high", "no"),
    # 12. Грузовые / Коммерция и Мото (11)
    ("пневморессора купить", "pnevmoressora", "Пневморессора тягача и полуприцепа", "Грузовые и Мото", "truck", "Wave 1", "low", "no"),
    ("энергоаккумулятор купить", "energoakkumulyator", "Энергоаккумулятор и тормозная камера", "Грузовые и Мото", "truck", "Wave 1", "low", "no"),
    ("осушитель воздуха грузовой", "pnevmosistema-saf", "Осушитель воздуха и пневмосистема SAF/WABCO", "Грузовые и Мото", "truck", "Wave 1", "low", "no"),
    ("кран тормозной грузовой", "kran-tormoznoj", "Кран тормозной и модулятор EBS", "Грузовые и Мото", "truck", "Wave 2", "medium", "no"),
    ("грузовые тормозные колодки", "gruzovye-kolodki", "Колодки и накладки грузовые (SAF/BPW/MAN)", "Грузовые и Мото", "truck", "Wave 1", "low", "no"),
    ("рессора грузовая купить", "ressora-gruzovaya", "Рессора грузовая и стремянки", "Грузовые и Мото", "truck", "Wave 2", "medium", "no"),
    ("тормозные колодки на мотоцикл", "moto-kolodki", "Тормозные колодки для мотоцикла", "Грузовые и Мото", "moto", "Wave 2", "low", "no"),
    ("цепь и звезды на мотоцикл", "tsep-i-zvezdy-moto", "Цепь приводная и звёзды мото", "Грузовые и Мото", "moto", "Wave 2", "low", "no"),
    ("аккумулятор для мотоцикла купить", "moto-akkumulyator", "Аккумулятор для мотоцикла", "Грузовые и Мото", "moto", "Wave 2", "low", "no"),
    ("моторезина купить", "moto-rezina", "Моторезина (мотошины)", "Грузовые и Мото", "moto", "Wave 3", "medium", "yes"),
    ("масляный фильтр мотоцикл", "moto-filtr", "Масляный фильтр для мотоцикла", "Грузовые и Мото", "moto", "Wave 2", "low", "no"),
]


class QuotaPerHourExceeded(RuntimeError):
    """Raised when Yandex Cloud hourly quota is exhausted."""


def _load_creds() -> Tuple[str, str]:
    load_dotenv(ROOT / ".env", override=False)
    key = (os.getenv("YANDEX_CLOUD_API_KEY") or os.getenv("YC_API_KEY") or "").strip()
    fid = (os.getenv("YANDEX_FOLDER_ID") or os.getenv("YC_FOLDER_ID") or "").strip()
    if not key or not fid:
        raise RuntimeError("Missing Yandex Cloud Wordstat credentials")
    return key, fid


async def _fetch_top(
    client: httpx.AsyncClient, phrase: str, key: str, fid: str
) -> Dict[str, Any]:
    headers = {"Authorization": "Api-Key %s" % key, "Content-Type": "application/json"}
    body = {"phrase": phrase, "folderId": fid, "numPhrases": 50, "regions": ["225"], "devices": ["DEVICE_ALL"]}
    for attempt in range(5):
        resp = await client.post("%s/topRequests" % API_BASE, headers=headers, json=body)
        if resp.status_code == 200:
            await asyncio.sleep(0.36)
            return resp.json()
        if resp.status_code in (401, 403):
            raise RuntimeError("AUTH_ERROR HTTP %d" % resp.status_code)
        if resp.status_code == 429:
            txt = resp.text[:200]
            if "PerHour" in txt or "hour" in txt.lower():
                raise QuotaPerHourExceeded(txt)
            await asyncio.sleep(min(20.0, 2.0 ** (attempt + 1)))
            continue
        if resp.status_code in (500, 502, 503, 504):
            await asyncio.sleep(min(20.0, 1.5 * (2 ** attempt)))
            continue
        raise RuntimeError("HTTP %d on %s: %s" % (resp.status_code, phrase, resp.text[:150]))
    raise RuntimeError("Retries exceeded for %s" % phrase)


def _save_outputs(rows: List[Dict[str, Any]], nested: List[Dict[str, Any]]) -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    sorted_rows = sorted(rows, key=lambda r: (-int(r["monthly_impressions"]), r["title"]))
    for idx, row in enumerate(sorted_rows, 1):
        row["rank"] = idx

    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "rank",
                "slug",
                "title",
                "mask",
                "system_group",
                "segment",
                "monthly_impressions",
                "wave",
                "return_risk",
                "chestny_znak",
                "top_5_nested",
            ],
        )
        writer.writeheader()
        writer.writerows(sorted_rows)

    with OUT_NESTED_CSV.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["slug", "mask", "system_group", "phrase", "count"],
        )
        writer.writeheader()
        writer.writerows(nested)


async def collect_parts() -> None:
    key, fid = _load_creds()

    existing_by_mask: Dict[str, Dict[str, Any]] = {}
    nested_rows: List[Dict[str, Any]] = []
    nested_seen: Set[Tuple[str, str]] = set()

    # Load previous results from OUT_CSV if resuming
    if OUT_CSV.is_file():
        with OUT_CSV.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                existing_by_mask[r["mask"]] = r
    if OUT_NESTED_CSV.is_file():
        with OUT_NESTED_CSV.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                nested_rows.append(r)
                nested_seen.add((r["mask"], r["phrase"]))

    # Pre-seed from previous live Wordstat file so we don't pay twice for already queried masks
    seed_map: Dict[str, Dict[str, Any]] = {}
    if SEED_LIVE_CSV.is_file():
        with SEED_LIVE_CSV.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                seed_map[r["mask_base"]] = r

    seed_nested_by_mask: Dict[str, List[Tuple[str, int]]] = {}
    if SEED_NESTED_CSV.is_file():
        with SEED_NESTED_CSV.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("kind") == "top":
                    seed_nested_by_mask.setdefault(r["mask_base"], []).append(
                        (r.get("phrase", ""), int(r.get("count") or 0))
                    )

    todo: List[Tuple[str, str, str, str, str, str, str, str]] = []
    for entry in PART_TYPES_MATRIX:
        mask, slug, title, sys_grp, seg, wave, risk, cz = entry
        if mask in existing_by_mask:
            continue
        if mask in seed_map:
            sr = seed_map[mask]
            existing_by_mask[mask] = {
                "rank": 0,
                "slug": slug,
                "title": title,
                "mask": mask,
                "system_group": sys_grp,
                "segment": seg,
                "monthly_impressions": int(sr.get("total_monthly_impressions") or 0),
                "wave": wave,
                "return_risk": risk,
                "chestny_znak": cz,
                "top_5_nested": sr.get("top_5_nested") or "",
            }
            for ph, cnt in seed_nested_by_mask.get(mask, [])[:15]:
                if (mask, ph) not in nested_seen:
                    nested_seen.add((mask, ph))
                    nested_rows.append(
                        {"slug": slug, "mask": mask, "system_group": sys_grp, "phrase": ph, "count": cnt}
                    )
        else:
            todo.append(entry)

    print(
        "Part categories total=%d | preloaded=%d | to fetch live=%d"
        % (len(PART_TYPES_MATRIX), len(existing_by_mask), len(todo)),
        flush=True,
    )

    if todo:
        async with httpx.AsyncClient(timeout=25.0, trust_env=False) as client:
            for idx, entry in enumerate(todo, 1):
                mask, slug, title, sys_grp, seg, wave, risk, cz = entry
                try:
                    data = await _fetch_top(client, mask, key, fid)
                except QuotaPerHourExceeded as qexc:
                    print("Hourly quota limit reached at %d/%d: %s" % (idx - 1, len(todo), qexc), flush=True)
                    _save_outputs(list(existing_by_mask.values()), nested_rows)
                    sys.exit(2)

                total = int(data.get("totalCount") or 0)
                top_items = data.get("results") or []
                top_5 = "; ".join("%s (%s)" % (x.get("phrase"), x.get("count")) for x in top_items[:5])
                existing_by_mask[mask] = {
                    "rank": 0,
                    "slug": slug,
                    "title": title,
                    "mask": mask,
                    "system_group": sys_grp,
                    "segment": seg,
                    "monthly_impressions": total,
                    "wave": wave,
                    "return_risk": risk,
                    "chestny_znak": cz,
                    "top_5_nested": top_5,
                }
                for x in top_items[:15]:
                    ph = str(x.get("phrase") or "")
                    if ph and (mask, ph) not in nested_seen:
                        nested_seen.add((mask, ph))
                        nested_rows.append(
                            {
                                "slug": slug,
                                "mask": mask,
                                "system_group": sys_grp,
                                "phrase": ph,
                                "count": int(x.get("count") or 0),
                            }
                        )
                if idx % 5 == 0 or idx == len(todo):
                    _save_outputs(list(existing_by_mask.values()), nested_rows)
                    print("  [%d/%d] %s -> %d/мес" % (idx, len(todo), mask, total), flush=True)

    _save_outputs(list(existing_by_mask.values()), nested_rows)
    print(
        "Saved %d part categories -> %s (%d nested phrases)"
        % (len(existing_by_mask), OUT_CSV, len(nested_rows)),
        flush=True,
    )


if __name__ == "__main__":
    asyncio.run(collect_parts())
