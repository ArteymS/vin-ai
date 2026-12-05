"""Yandex.Direct Commander CSV Generator for VIN.AI from Collected Live Wordstat Data.

Reads `wordstat_nested_phrases.csv` and `wordstat_part_types_nested.csv`, cleans off-topic/junk
queries, maps each keyword to its optimal campaign, UTM landing URL, and Yandex.Direct-compliant
ad copy (Title1 <= 56, Title2 <= 30, Text <= 81), and writes:
  - backend/data/yandex_direct_commander_vinai.csv (UTF-8-SIG, ';' delimiter)

Usage:
    python3 scripts/build_direct_campaign.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, List, Set, Tuple


ROOT = Path(__file__).resolve().parents[1]
NESTED_MAIN_CSV = ROOT / "backend" / "data" / "wordstat_nested_phrases.csv"
NESTED_PARTS_CSV = ROOT / "backend" / "data" / "wordstat_part_types_nested.csv"
OUT_CSV = ROOT / "backend" / "data" / "yandex_direct_commander_vinai.csv"

STOP_SUBSTRS: Tuple[str, ...] = (
    "стиральн", "котла", "котлов", "комнатный", "газонокосил", "отопления",
    "мтз", "вагона", "иж ", "урал ", "авито", "дром", "озон", "валберис", "wildberries",
    "форум", "драйв2", "видео", "своими руками", "отзывы", "как поменять", "книга",
    "скачать", "чертеж", "схема", "принцип работы", "би би", "стоит ", "лучше",
    "какой ", "какие ", "где ",
)

CAMPAIGN_TEMPLATES: Dict[str, Dict[str, str]] = {
    "VIN_Poisk_RF": {
        "title1": "Подбор автозапчастей по VIN и СТС за 10 сек",
        "title2": "4 корзины · ЮKassa СБП",
        "text": "ИИ расшифрует VIN, Frame и госномер. 4 варианта от Контракта до OEM. НДС 5%, ЭДО.",
        "path": "/vin",
        "minus": "-форум -бесплатно -скачать -торрент -драйв2",
    },
    "Zapchasti_TO_Podveska": {
        "title1": "Автозапчасти для ТО и подвески — доставка сегодня",
        "title2": "Гарантия · Оплата По частям",
        "text": "Фильтры, амортизаторы, колодки, ГРМ со складов Rossko/Berg. 2-стадийный холд ЮKassa.",
        "path": "/moskva",
        "minus": "-бу -своими -руками -видео -авито -ваз2106",
    },
    "Gruzovye_SITRAK_KAMAZ_SAF": {
        "title1": "Грузовые запчасти SITRAK, КАМАЗ, Shacman, SAF",
        "title2": "В наличии · Срочно в рейс",
        "text": "Осушители WABCO, колодки SAF, ДВС MC13/WP12. Отгрузка в день заказа, ЭДО, НДС 5%.",
        "path": "/moskva/gruzovye",
        "minus": "-игрушка -моделька -аренда -вакансии -работа",
    },
    "Kontraktnye_DVS_AKPP": {
        "title1": "Контрактные ДВС, АКПП и узлы OEM с гарантией",
        "title2": "Проверка 30 дн · Безопасная сделка",
        "text": "Проверенные агрегаты без пробега по РФ. Холд оплаты ЮKassa до резерва. Доставка ТК.",
        "path": "/novosibirsk/kontraktnye",
        "minus": "-капиталка -разбор -гараж -книга -чертеж",
    },
    "B2B_STO_Opt_NDS5": {
        "title1": "Оптовый портал запчастей для СТО и парков",
        "title2": "Одно окно · УПД ЭДО НДС 5%",
        "text": "Rossko, Berg, Armtek и 1С в одном окне. Доставка к подъёмнику за 1.5 ч. Ссылки клиенту.",
        "path": "/b2b",
        "minus": "-вакансия -работа -франшиза -бесплатно -форум",
    },
}


def _classify_campaign(cluster: str, phrase: str) -> str:
    pl = phrase.lower()
    if any(w in pl for w in ("оптом", "сто", "автосервис", "поставщ", "проценк", "1с", "эдо", "безнал")):
        return "B2B_STO_Opt_NDS5"
    if any(w in pl for w in ("груз", "ситрак", "sitrak", "shacman", "камаз", "saf", "wabco", "knorr", "газель", "cummins", "тягач", "энергоаккум", "пневморессор", "volvo fh")):
        return "Gruzovye_SITRAK_KAMAZ_SAF"
    if any(w in pl for w in ("контракт", "акпп", "вариатор")) and ("фильтр акпп" not in pl and "масло в акпп" not in pl):
        return "Kontraktnye_ДВС_AKPP".replace("ДВС", "DVS")
    if cluster == "vin_plate_lookup" or any(w in pl for w in ("вин", "vin", "госномер", "стс", "кузов")):
        return "VIN_Poisk_RF"
    return "Zapchasti_TO_Podveska"


def _clamp(s: str, max_len: int) -> str:
    if len(s) <= max_len:
        return s
    cut = s[:max_len].rsplit(" ", 1)[0].strip()
    return cut if len(cut) >= 10 else s[:max_len]


def build_direct_csv() -> Tuple[Path, Dict[str, int]]:
    domain = "https://vinai-parts.ru"
    collected: Dict[str, Tuple[int, str, str]] = {}

    for src_path in (NESTED_MAIN_CSV, NESTED_PARTS_CSV):
        if not src_path.is_file():
            continue
        with src_path.open("r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                phrase = " ".join(str(row.get("phrase") or "").split()).strip()
                if not phrase or len(phrase.split()) < 2:
                    continue
                pl = phrase.lower()
                if any(st in pl for st in STOP_SUBSTRS):
                    continue
                cnt = int(row.get("count") or 0)
                if cnt < 25:
                    continue
                cluster = str(row.get("cluster") or row.get("system_group") or "")
                prev = collected.get(pl)
                if not prev or cnt > prev[0]:
                    collected[pl] = (cnt, phrase, cluster)

    sorted_items = sorted(collected.values(), key=lambda x: -x[0])

    # Pick top 450 high-intent clean commercial keywords across the 5 campaigns
    rows_out: List[Dict[str, str]] = []
    camp_counts: Dict[str, int] = {k: 0 for k in CAMPAIGN_TEMPLATES}
    seen_groups: Set[str] = set()

    for cnt, phrase, cluster in sorted_items:
        camp = _classify_campaign(cluster, phrase)
        if camp_counts[camp] >= 120:
            continue
        tpl = CAMPAIGN_TEMPLATES[camp]
        camp_counts[camp] += 1
        grp_name = "%s_%03d" % (camp, (camp_counts[camp] - 1) // 10 + 1)
        seen_groups.add(grp_name)

        utm = (
            "%s%s?utm_source=yandex&utm_medium=cpc&utm_campaign=%s&utm_term={keyword}"
            % (domain, tpl["path"], camp)
        )
        rows_out.append(
            {
                "Кампания": camp,
                "Группа": grp_name,
                "Фраза (с минус-словами)": phrase,
                "Минус-слова на группу": tpl["minus"],
                "Частотность_Wordstat": str(cnt),
                "Заголовок 1": _clamp(tpl["title1"], 56),
                "Заголовок 2": _clamp(tpl["title2"], 30),
                "Текст объявления": _clamp(tpl["text"], 81),
                "Отображаемая ссылка": "подбор-по-VIN",
                "Ссылка с UTM": utm,
                "Регион_показов": "Топ-15 городов РФ (Tier 1)",
            }
        )
        if len(rows_out) >= 450:
            break

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as fh:
        fieldnames = [
            "Кампания",
            "Группа",
            "Фраза (с минус-словами)",
            "Минус-слова на группу",
            "Частотность_Wordstat",
            "Заголовок 1",
            "Заголовок 2",
            "Текст объявления",
            "Отображаемая ссылка",
            "Ссылка с UTM",
            "Регион_показов",
        ]
        writer = csv.DictWriter(fh, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows_out)

    print("Generated %d clean Direct keywords -> %s" % (len(rows_out), OUT_CSV))
    print("Campaign breakdown:", json.dumps(camp_counts, ensure_ascii=False))
    return OUT_CSV, camp_counts


if __name__ == "__main__":
    build_direct_csv()
