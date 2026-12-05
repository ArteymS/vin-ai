"""Build 100 Ranked Russian Cities dataset directly from collected Wordstat /regions CSV.

Uses `backend/data/wordstat_regions_raw.csv` (0 additional Wordstat API calls!), filters out
non-RF countries, oblasts/krais/okrugs and municipal districts ("...ский район"), ranks top 100
Russian cities by composite 6-probe Wordstat demand, and writes:
  - backend/data/cities_wordstat_priority.csv
  - backend/data/cities_100.json
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, List, Set, Tuple


ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "backend" / "data" / "wordstat_regions_raw.csv"
OUT_CSV = ROOT / "backend" / "data" / "cities_wordstat_priority.csv"
OUT_JSON = ROOT / "backend" / "data" / "cities_100.json"

TRANSLIT: Dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "j", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}

SPECIAL_SLUGS: Dict[str, str] = {
    "Москва": "moskva",
    "Санкт-Петербург": "spb",
    "Нижний Новгород": "nizhny-novgorod",
    "Ростов-на-Дону": "rostov-na-donu",
    "Набережные Челны": "naberezhnye-chelny",
    "Великий Новгород": "veliky-novgorod",
    "Южно-Сахалинск": "yuzhno-sakhalinsk",
    "Улан-Удэ": "ulan-ude",
    "Нижний Тагил": "nizhny-tagil",
    "Старый Оскол": "stary-oskol",
    "Петропавловск-Камчатский": "petropavlovsk-kamchatsky",
    "Комсомольск-на-Амуре": "komsomolsk-na-amure",
    "Йошкар-Ола": "yoshkar-ola",
    "Орехово-Зуево": "orekhovo-zuevo",
    "Сергиев Посад": "sergiev-posad",
    "Новый Уренгой": "novy-urengoy",
    "Наро-Фоминск": "naro-fominsk",
}

IN_CITY_OVERRIDES: Dict[str, str] = {
    "Москва": "в Москве",
    "Санкт-Петербург": "в Санкт-Петербурге",
    "Ростов-на-Дону": "в Ростове-на-Дону",
    "Нижний Новгород": "в Нижнем Новгороде",
    "Владивосток": "во Владивостоке",
    "Набережные Челны": "в Набережных Челнах",
    "Кемерово": "в Кемерово",
    "Сочи": "в Сочи",
    "Чита": "в Чите",
    "Пермь": "в Перми",
    "Тверь": "в Твери",
    "Рязань": "в Рязани",
    "Казань": "в Казани",
    "Астрахань": "в Астрахани",
    "Тюмень": "в Тюмени",
    "Тула": "в Туле",
    "Самара": "в Самаре",
    "Уфа": "в Уфе",
    "Пенза": "в Пензе",
    "Кострома": "в Костроме",
    "Калуга": "в Калуге",
    "Вологда": "в Вологде",
    "Махачкала": "в Махачкале",
    "Улан-Удэ": "в Улан-Удэ",
    "Йошкар-Ола": "в Йошкар-Оле",
    "Комсомольск-на-Амуре": "в Комсомольске-на-Амуре",
    "Великий Новгород": "в Великом Новгороде",
    "Нижний Тагил": "в Нижнем Тагиле",
    "Старый Оскол": "в Старом Осколе",
    "Электросталь": "в Электростали",
    "Сызрань": "в Сызрани",
    "Керчь": "в Керчи",
    "Ессентуки": "в Ессентуках",
    "Люберцы": "в Люберцах",
    "Мытищи": "в Мытищах",
    "Химки": "в Химках",
    "Чебоксары": "в Чебоксарах",
    "Березники": "в Березниках",
    "Шахты": "в Шахтах",
    "Великие Луки": "в Великих Луках",
    "Минеральные Воды": "в Минеральных Водах",
    "Новочебоксарск": "в Новочебоксарске",
    "Тольятти": "в Тольятти",
    "Нальчик": "в Нальчике",
    "Иваново": "в Иваново",
    "Одинцово": "в Одинцово",
    "Домодедово": "в Домодедово",
    "Балаково": "в Балаково",
    "Колпино": "в Колпино",
    "Щёлково": "в Щёлково",
    "Жуковский": "в Жуковском",
    "Раменское": "в Раменском",
    "Орёл": "в Орле",
    "Череповец": "в Череповце",
    "Благовещенск": "в Благовещенске",
    "Энгельс": "в Энгельсе",
}

EXCLUDE_NAMES: Set[str] = {
    "Минск", "Гомель", "Брест", "Витебск", "Могилёв", "Гродно", "Барановичи", "Бобруйск",
    "Борисов", "Орша", "Пинск", "Солигорск", "Алматы", "Астана", "Шымкент", "Караганда",
    "Актобе", "Атырау", "Павлодар", "Усть-Каменогорск", "Костанай", "Ташкент", "Самарканд",
    "Киев", "Харьков", "Одесса", "Днепр", "Львов", "Ереван", "Тбилиси", "Баку", "Бишкек",
    "Душанбе", "Кишинёв",
}

EXCLUDE_PARENT_SUBSTRS: Tuple[str, ...] = (
    "Беларус", "Минск и область", "Гомель и область", "Брест и область", "Витебск и область",
    "Могилёв и область", "Гродно и область", "Казахстан", "Узбекистан", "Украина", "Армения",
    "Грузия", "Азербайджан", "Кыргызстан", "Таджикистан", "Молдова", "Мир", "СНГ", "Европа", "Азия",
)

SKIP_SUBSTRS: Tuple[str, ...] = (
    "область", "край", "республика", "округ", "район", "россия", "центр", "северо-запад",
    "поволжье", "урал", "сибирь", "дальний восток", "юг", "северный кавказ", "автоном",
)


def make_slug(name: str) -> str:
    if name in SPECIAL_SLUGS:
        return SPECIAL_SLUGS[name]
    out: List[str] = []
    for ch in name.lower():
        if ch in (" ", "-", "/"):
            out.append("-")
        elif ch in TRANSLIT:
            out.append(TRANSLIT[ch])
        elif ch.isalnum():
            out.append(ch)
    slug = "".join(out)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")


def make_in_city(name: str) -> str:
    if name in IN_CITY_OVERRIDES:
        return IN_CITY_OVERRIDES[name]
    if " " in name and "-" not in name:
        # Fallback simple rule
        return "в г. %s" % name
    if name.endswith("а"):
        return "в " + name[:-1] + "е"
    if name.endswith("я"):
        return "в " + name[:-1] + "и"
    if name.endswith("й"):
        return "в " + name[:-1] + "ом" if name.endswith("ий") else "в " + name[:-1] + "е"
    if name.endswith(("о", "е", "и", "у", "ю", "э")):
        return "в " + name
    if name.endswith("ь"):
        return "в " + name[:-1] + "и"
    return "в " + name + "е"


def build_100_cities() -> List[Dict[str, object]]:
    with RAW_CSV.open("r", encoding="utf-8") as fh:
        raw_rows = list(csv.DictReader(fh))

    agg: Dict[int, Dict[str, object]] = {}
    for r in raw_rows:
        rid = int(r["region_id"])
        name = str(r.get("region_name") or "").strip()
        parent = str(r.get("parent_name") or "").strip()
        probe = str(r.get("probe_key") or "").strip()
        cnt = int(r.get("count") or 0)
        aff = float(r.get("affinity_index") or 0.0)

        if not name or name in EXCLUDE_NAMES:
            continue
        nl = name.lower()
        if any(s in nl for s in SKIP_SUBSTRS):
            continue
        if not parent or any(ps in parent for ps in EXCLUDE_PARENT_SUBSTRS):
            continue

        if rid not in agg:
            agg[rid] = {
                "rid": rid,
                "name": name,
                "parent": parent,
                "general": 0,
                "vin": 0,
                "truck": 0,
                "b2b": 0,
                "contract": 0,
                "moto": 0,
                "affs": [],
            }
        agg[rid][probe] = cnt
        if aff > 0 and probe in ("general", "vin", "truck", "b2b"):
            agg[rid]["affs"].append(aff)  # type: ignore[attr-defined]

    candidates: List[Dict[str, object]] = []
    seen_names: Set[str] = set()
    for entry in agg.values():
        total = (
            int(entry["general"])  # type: ignore[arg-type]
            + int(entry["vin"])  # type: ignore[arg-type]
            + int(entry["truck"])  # type: ignore[arg-type]
            + int(entry["b2b"])  # type: ignore[arg-type]
            + int(entry["contract"])  # type: ignore[arg-type]
            + int(entry["moto"])  # type: ignore[arg-type]
        )
        if total <= 0:
            continue
        affs: List[float] = entry["affs"]  # type: ignore[assignment]
        avg_aff = round(sum(affs) / len(affs), 1) if affs else 100.0
        entry["total_demand"] = total
        entry["avg_affinity_index"] = avg_aff
        candidates.append(entry)

    candidates.sort(key=lambda e: (-int(e["total_demand"]), -int(e["truck"]), str(e["name"])))  # type: ignore[arg-type]

    top_100: List[Dict[str, object]] = []
    used_slugs: Set[str] = set()
    for c in candidates:
        name = str(c["name"])
        if name in seen_names:
            continue
        seen_names.add(name)
        slug = make_slug(name)
        if slug in used_slugs:
            slug = "%s-%d" % (slug, int(c["rid"]))  # type: ignore[arg-type]
        used_slugs.add(slug)

        rank = len(top_100) + 1
        if rank <= 15:
            tier = 1
            tier_label = "Tier 1"
            strategy = "Собственный экспресс-хаб 1.5-2 ч + Rossko/Berg/Armtek + B2B СТО"
        elif rank <= 45:
            tier = 2
            tier_label = "Tier 2"
            strategy = "Партнёрский хаб + Яндекс Доставка СТО / СДЭК + B2B/Truck"
        else:
            tier = 3
            tier_label = "Tier 3"
            strategy = "Кросс-докинг от ближайшего федерального хаба (СДЭК / ТК ДЛ)"

        hub_note = "%s · %s · Affinity %s%%" % (
            tier_label,
            str(c["parent"]),
            c["avg_affinity_index"],
        )

        top_100.append(
            {
                "rank": rank,
                "slug": slug,
                "name": name,
                "in_city": make_in_city(name),
                "yandex_region_id": int(c["rid"]),  # type: ignore[arg-type]
                "scope_note": "city",
                "total_demand": int(c["total_demand"]),  # type: ignore[arg-type]
                "general_count": int(c["general"]),  # type: ignore[arg-type]
                "vin_count": int(c["vin"]),  # type: ignore[arg-type]
                "truck_count": int(c["truck"]),  # type: ignore[arg-type]
                "b2b_count": int(c["b2b"]),  # type: ignore[arg-type]
                "contract_count": int(c["contract"]),  # type: ignore[arg-type]
                "moto_count": int(c["moto"]),  # type: ignore[arg-type]
                "avg_affinity_index": float(c["avg_affinity_index"]),  # type: ignore[arg-type]
                "priority_tier": tier_label,
                "tier_num": tier,
                "hub_note": hub_note,
                "recommended_hub_strategy": strategy,
            }
        )
        if len(top_100) >= 100:
            break

    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        fieldnames = [
            "rank", "slug", "name", "in_city", "yandex_region_id", "scope_note",
            "total_demand", "general_count", "vin_count", "truck_count",
            "b2b_count", "contract_count", "moto_count", "avg_affinity_index",
            "priority_tier", "recommended_hub_strategy",
        ]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in top_100:
            writer.writerow({k: row[k] for k in fieldnames})

    with OUT_JSON.open("w", encoding="utf-8") as fh:
        json.dump(top_100, fh, ensure_ascii=False, indent=2)

    print("Generated %d ranked RF cities -> %s and %s" % (len(top_100), OUT_CSV, OUT_JSON))
    return top_100


if __name__ == "__main__":
    rows = build_100_cities()
    for r in rows[:15]:
        print("  #%s %s (%s) total=%s aff=%s%%" % (r["rank"], r["name"], r["slug"], r["total_demand"], r["avg_affinity_index"]))
    print("  ...")
    for r in rows[-5:]:
        print("  #%s %s (%s) total=%s aff=%s%%" % (r["rank"], r["name"], r["slug"], r["total_demand"], r["avg_affinity_index"]))
