#!/usr/bin/env python3
"""Generate VIN.AI Hackathon 11-slide Pitch Deck in HTML, PDF, and PPTX (16:9).

Uses live captured screenshots from docs/pitch/screens/ when present.
Produces:
- docs/pitch/VINAI_Hackathon_Presentation.html (standalone portable deck)
- docs/pitch/VINAI_Hackathon_Presentation.pdf (11-page 16:9 vector PDF via Chrome)
- docs/pitch/VINAI_Hackathon_Presentation.pptx (16:9 OOXML presentation with speaker notes)
"""

from __future__ import annotations

import base64
import hashlib
import html
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Dict, List
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parents[1]
PITCH_DIR = ROOT / "docs" / "pitch"
SCREENS_DIR = PITCH_DIR / "screens"
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def img_data_uri(filename: str) -> str:
    p = SCREENS_DIR / filename
    if not p.is_file():
        return ""
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return "data:image/png;base64,%s" % b64


def screen_box(filename: str, caption: str) -> str:
    uri = img_data_uri(filename)
    if not uri:
        return '<div class="screen-placeholder">%s</div>' % html.escape(caption)
    return (
        '<div class="screen-frame">'
        '<img src="%s" alt="%s" />'
        '<div class="screen-caption">%s</div>'
        "</div>"
    ) % (uri, html.escape(caption), html.escape(caption))


def build_slides_data() -> List[Dict[str, str]]:
    """Build 11 HTML slide bodies and speaker notes."""
    slides: List[Dict[str, str]] = [
        # 1. Title
        {
            "notes": "Слайд 1: Представление VIN.AI — автономный ИИ-снабженец автозапчастей для B2C, СТО и автопарков на базе Model Context Protocol (20 инструментов) и ЮKassa.",
            "html": """
            <div class="slide slide-hero">
              <div class="pill">ЮKassa MCP Hackathon · Протокол JSON-RPC 2.0 + 54-ФЗ</div>
              <div class="hero-grid">
                <div class="hero-left">
                  <h1>VIN.<span class="accent">AI</span></h1>
                  <p class="hero-sub">Автономный ИИ-снабженец автозапчастей для водителей, автосервисов (СТО) и коммерческих автопарков</p>
                  <div class="chips-row">
                    <span class="chip">Легковые (B2C / СТО)</span>
                    <span class="chip">Грузовые SITRAK / КАМАЗ / SAF</span>
                    <span class="chip">LCV · ГАЗель Next</span>
                    <span class="chip">Мототехника</span>
                  </div>
                  <div class="kpi-strip">
                    <div class="kpi"><div class="kpi-val">4 сервера / 20</div><div class="kpi-lbl">Атомарных MCP tools</div></div>
                    <div class="kpi"><div class="kpi-val">1.2 сек</div><div class="kpi-lbl">Вместо 25 мин в 5 порталах</div></div>
                    <div class="kpi"><div class="kpi-val">0 убытков</div><div class="kpi-lbl">Zero-Loss Guardrail + НДС 5%</div></div>
                    <div class="kpi"><div class="kpi-val">2.21M/мес</div><div class="kpi-lbl">Вордстат · 100 городов РФ</div></div>
                  </div>
                </div>
                <div class="hero-right">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>ИП Шатрова Виктория Игоревна · УСН Д−Р + НДС 5% · 152-ФЗ РФ</span><span>01 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("01_home_b2c_4carts.png", "Живой интерфейс VIN.AI · B2C 4 корзины за 1 клик")),
        },
        # 2. Problem
        {
            "notes": "Слайд 2: Почему рынок на 4.8 трлн рублей страдает — ошибки подбора у частников, простой подъёмников в СТО 40 минут и заморозка денег на балансе агрегаторов при отказе склада.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Проблема рынка РФ · 4.8 трлн ₽/год</span>
                <h2>Почему подбор и закупка запчастей тормозят бизнес</h2>
              </div>
              <div class="cards-3">
                <div class="card card-warn">
                  <div class="card-num">01 · Частный водитель (B2C)</div>
                  <h3>Страх ошибки и контрафакта</h3>
                  <ul>
                    <li>До <b>28% возвратов</b> из-за несовпадения модификации тормозных дисков, датчиков и рестайлинга по VIN.</li>
                    <li>Непонятно, где честный аналог (ATE / Zimmermann / Sangsin), а где переплата за коробку OEM.</li>
                    <li>Оплата вслепую — деньги зависают при отказе склада.</li>
                  </ul>
                </div>
                <div class="card card-warn">
                  <div class="card-num">02 · Мастер СТО и автопарки (B2B)</div>
                  <h3>Простой подъёмника = потеря 4–8 тыс. ₽/час</h3>
                  <ul>
                    <li>Снабженец вручную проверяет <b>5 порталов оптовиков</b> (Rossko, Berg, Шате-М, Армтек) по 25–40 минут.</li>
                    <li>Поставщик задерживает редкую позицию (9 дней) — клиент СТО не хочет ждать.</li>
                    <li>Мастеру неудобно принимать оплату от клиента без «засветки» оптовой цены.</li>
                  </ul>
                </div>
                <div class="card card-warn">
                  <div class="card-num">03 · Классические агрегаторы</h3>
                  <h3>Зависший баланс и демпинг</h3>
                  <ul>
                    <li>При отмене заказа деньги возвращаются на «баланс ЛК», а не клиенту.</li>
                    <li>Не учитываются налоговые реалии ИП на <b>УСН Д−Р + НДС 5%</b> и комиссия эквайринга — скидки и бесплатная доставка сжирают маржу в минус.</li>
                  </ul>
                </div>
              </div>
              <div class="bottom-callout">
                <b>Решение VIN.AI:</b> единый автономный MCP-оркестратор связывает каталоги, прямых оптовиков, 7 служб доставки и двухстадийную оплату ЮKassa за <b>~1 секунду</b>.
              </div>
              <div class="slide-foot"><span>VIN.AI · Автономный снабженец</span><span>02 / 11</span></div>
            </div>
            """,
        },
        # 3. Solution: Multimodal -> 4 Carts + Catalog Explorer
        {
            "notes": "Слайд 3: За 10 секунд клиент получает 4 готовые корзины и может раскрыть полный каталог всех предложений поставщиков для ручной сборки.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Решение · Мультимодальный вход</span>
                <h2>4 готовые корзины за 10 секунд + полный каталог поставщиков</h2>
              </div>
              <div class="split-2">
                <div class="col-text">
                  <div class="mini-card">
                    <h4>1. Любой вход данных</h4>
                    <p>17-значный <b>VIN</b>, праворульный <b>Frame</b>, <b>Госномер РФ</b> (автонормализация), фото СТС/ПТС/заказ-наряда через <b>Yandex Vision OCR (152-ФЗ)</b> и голос (ASR).</p>
                  </div>
                  <div class="mini-card">
                    <h4>2. Сверхбыстрый выбор: 4 готовые корзины</h4>
                    <p><b>«Контракт / Сток»</b> (до −55%) · <b>«Бюджет / СТМ»</b> · <b>«Оптимум (Выбор ИИ)»</b> · <b>«Оригинал OEM»</b> — с НДС 5%, По частям 4×0% и ценой vs Exist/Autodoc.</p>
                  </div>
                  <div class="mini-card">
                    <h4>3. Полный выбор без ограничений</h4>
                    <p>Под 4 корзинами можно развернуть <b>все предложения поставщиков</b>, отфильтровать по бренду/сроку («Сегодня ≤ 6 ч») и собрать свою корзину вручную в ЮKassa.</p>
                  </div>
                </div>
                <div class="col-visual">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>Быстро для новичка · Гибко для снабженца СТО</span><span>03 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("02_all_offers_expanded.png", "Раскрытый каталог всех предложений поставщиков + своя сборка")),
        },
        # 4. MCP Architecture
        {
            "notes": "Слайд 4: Архитектура Model Context Protocol — 4 специализированных сервера и 20 атомарных инструментов по спецификации JSON-RPC 2.0 2024-11-05.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Model Context Protocol · Спецификация 2024-11-05</span>
                <h2>Архитектура MCP: 4 сервера · 20 атомарных инструментов</h2>
              </div>
              <div class="split-2">
                <div class="col-text">
                  <div class="mcp-grid">
                    <div class="mcp-box">
                      <div class="mcp-title">1. vinai-catalog-mcp <span>(4 tools)</span></div>
                      <p><code>decode_vin_or_sts</code> · <code>search_parts_catalog</code> · <code>lookup_plate_number</code> · <code>verify_part_authenticity</code> (Честный ЗНАК)</p>
                    </div>
                    <div class="mcp-box">
                      <div class="mcp-title">2. vinai-suppliers-pricing-mcp <span>(7 tools)</span></div>
                      <p><code>query_suppliers_offers</code> (Berg/Rossko/Armtek) · <code>autonomous_replacement_check</code> · <code>autonomous_upsell_bundle</code> · <code>calculate_dynamic_pricing</code> · <code>reserve_supplier_stock</code> · <code>monitor_competitor_prices</code> · <code>calculate_delivery_options</code></p>
                    </div>
                    <div class="mcp-box mcp-yoo">
                      <div class="mcp-title">3. vinai-yookassa-mcp <span>(6 tools)</span></div>
                      <p><code>create_yookassa_payment</code> · <code>capture_yookassa_payment</code> · <code>cancel_yookassa_payment</code> · <code>check_payment_status</code> · <code>create_refund</code> · <code>manage_yookassa_autopay</code></p>
                    </div>
                    <div class="mcp-box">
                      <div class="mcp-title">4. vinai-erp-1c-mcp <span>(3 tools)</span></div>
                      <p><code>sync_1c_work_order</code> · <code>export_1c_accounting_bundle</code> (EnterpriseData 1.15 XML) · <code>import_supplier_pricelist</code></p>
                    </div>
                  </div>
                  <div class="mini-card">
                    <b>3 транспорта:</b> <code>stdio</code> для Claude/Cursor, <b>Streamable HTTP / SSE</b> шлюз <code>/api/v1/mcp/rpc</code> и детерминированный fallback.
                  </div>
                </div>
                <div class="col-visual">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>Полная прозрачность: каждый шаг оркестратора виден в MCP Trace &amp; Live Inspector</span><span>04 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("06_mcp_trace_and_inspector.png", "Живой MCP Trace + MCP Live Inspector JSON-RPC 2.0")),
        },
        # 5. Deep YooKassa Integration + HITL + B2B2C
        {
            "notes": "Слайд 5: Глубокая интеграция ЮKassa — двухстадийный холд защищает клиента и сервис при отказе склада, B2B2C-ссылка защищает маржу СТО.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">ЮKassa MCP · Безопасность транзакций и 54-ФЗ</span>
                <h2>Human-in-the-Loop, 2-стадийный холд и B2B2C-ссылка СТО</h2>
              </div>
              <div class="split-2">
                <div class="col-text">
                  <div class="mini-card card-accent">
                    <h4>2-стадийный холд (<code>capture: false</code>) против отказов склада</h4>
                    <p>Клиент подтверждает платёж → сумма замораживается (<code>waiting_for_capture</code>) → MCP резервирует склад (<code>reserve_supplier_stock</code>) → успех = <code>capture</code>, отказ = мгновенный <code>cancel</code> без возврата по 3 дня.</p>
                  </div>
                  <div class="mini-card">
                    <h4>4 метода оплаты + Автоподписки + 54-ФЗ (НДС 5%)</h4>
                    <p><b>СБП QR</b> (0.7%), <b>Карта РФ</b>, <b>По частям 4×0%</b>, <b>B2B-счёт ЭДО + PDF-счёт</b>. Чеки 54-ФЗ автоматически формируются с <code>tax_system_code=3</code> и <code>vat_code=7</code>.</p>
                  </div>
                  <div class="mini-card">
                    <h4>B2B2C-ссылка мастера СТО (строгий ACL)</h4>
                    <p>Доступна <b>только профилю B2B</b> (B2C получает <code>HTTP 403</code>). Клиент открывает <code>/pay/[link_id]</code>, оплачивает запчасти с наценкой + работы СТО — оптовая закупка скрыта.</p>
                  </div>
                </div>
                <div class="col-visual">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>ИИ никогда не списывает деньги без подтверждения человека</span><span>05 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("05_yookassa_hold_actions.png", "Статус waiting_for_capture: резерв склада → Capture или мгновенный Cancel")),
        },
        # 6. Autonomy & 7 Delivery Carriers
        {
            "notes": "Слайд 6: Автономное решение проблем — замена дефицита за 1.6 часа вместо 9 дней на ЦС и расчёт 7 служб доставки по API с контролем габаритов.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Автономность ИИ + Логистика РФ</span>
                <h2>Автозамена дефицита и 7 служб доставки (тариф API + 50 ₽)</h2>
              </div>
              <div class="split-2">
                <div class="col-text">
                  <div class="mini-card">
                    <h4>Спасение подъёмника СТО и рейсов</h4>
                    <p>Если на ЦС BMW или у транзитного дистрибьютора SITRAK срок &gt; 4 ч, <code>autonomous_replacement_check</code> сам переносит позицию в «Оптимум» на ближайший хаб (экономия до <b>214 часов</b>) и добавляет смазку / датчик износа / ремкомплект SAF.</p>
                  </div>
                  <div class="mini-card">
                    <h4>7 способов доставки с честным буфером +50 ₽</h4>
                    <p><b>Самовывоз (0 ₽)</b>, <b>Яндекс Экспресс</b>, <b>Яндекс Доставка ПВЗ (NDD ≤ 30 кг)</b>, <b>Ozon ПВЗ (50 000+ точек ≤ 25 кг)</b>, <b>СДЭК</b>, <b>Почта России (по индексу)</b> и <b>ТК Деловые Линии</b>.</p>
                  </div>
                  <div class="mini-card">
                    <h4>Контроль веса и габаритов</h4>
                    <p>Для грузовых заказов &gt; 30 кг система сама блокирует неподходящие ПВЗ и оставляет ТК Деловые Линии + Экспресс-борт.</p>
                  </div>
                </div>
                <div class="col-visual">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>Умная логистика от тормозных колодок до пневмосистем тягачей</span><span>06 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("04_yookassa_checkout_7carriers.png", "7 служб доставки в оформлении ЮKassa · расчёт по городу, весу и индексу")),
        },
        # 7. Unit Economics + Zero-Loss Guardrail
        {
            "notes": "Слайд 7: Налогово-выверенная юнит-экономика для ИП Шатрова В.И. — УСН Д-Р 15% и НДС 5%, плюс стоп-кран убытков и мониторинг конкурентов.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Экономика ИП (УСН Д−Р 15% + НДС 5%)</span>
                <h2>Zero-Loss Guardrail: 0 убыточных заказов с учётом налогов и доставки</h2>
              </div>
              <div class="econ-layout">
                <div class="card">
                  <h3>Пример расчёта корзины «Оптимум» (B2C · Карта РФ)</h3>
                  <div class="waterfall">
                    <div class="wf-row"><span>Цена на сайте (с НДС 5%)</span><b>8 950 ₽</b></div>
                    <div class="wf-row wf-minus"><span>− НДС 5% в бюджет (5 / 105)</span><span>−426 ₽</span></div>
                    <div class="wf-row wf-minus"><span>− Закупка у Berg / Rossko (опт)</span><span>−6 350 ₽</span></div>
                    <div class="wf-row wf-minus"><span>− Эквайринг ЮKassa (Карта 2.8% / СБП 0.7%)</span><span>−251 ₽ / −63 ₽</span></div>
                    <div class="wf-row wf-minus"><span>− Налог УСН «Доходы − Расходы» (15%)</span><span>−288 ₽</span></div>
                    <div class="wf-row wf-plus"><span>Доставка ПВЗ / Курьер (тариф API + 50 ₽ сервис)</span><span>Оплачивает клиент</span></div>
                    <div class="wf-total"><span>Чистая прибыль на счёт ИП (СБП / Карта):</span><b>1 794 ₽ (20%) / 1 635 ₽ (18.3%)</b></div>
                  </div>
                </div>
                <div class="card">
                  <h3>3 встроенных уровня финансовой защиты</h3>
                  <ul>
                    <li><b>Входной буфер НДС 5%:</b> целевая наценка умножается на <code>×1.05</code>, чтобы налог с оборота не съедал маржу.</li>
                    <li><b>Zero-Loss Stop-Crane:</b> алгоритм не пропустит чек с прибылью ниже <b>500 ₽ / 7% (B2C)</b> и <b>400 ₽ / 5% (B2B)</b> даже на мелких фильтрах и при оплате картой.</li>
                    <li><b>Анти-демпинг <code>monitor_competitor_prices</code>:</b> сравниваем с Exist, Autodoc, Emex, ZZAP, Ozon, но не снижаем цену ниже точки безубыточности.</li>
                  </ul>
                  <div class="pill-ok">B2B-выгода: выдаём УПД 5% по ЭДО и чистый PDF-счёт с НДС</div>
                </div>
              </div>
              <div class="slide-foot"><span>Проверено интерактивным калькулятором в /analytics</span><span>07 / 11</span></div>
            </div>
            """,
        },
        # 8. Proven Demand (Wordstat)
        {
            "notes": "Слайд 8: Реально собранные данные Яндекс.Вордстат — 100 городов РФ и 111 категорий запчастей общим спросом 2.21 млн показов в месяц.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Живые данные Яндекс.Вордстат (Cloud Search API v2)</span>
                <h2>100 городов РФ · 111 категорий запчастей · 2,21 млн показов/мес</h2>
              </div>
              <div class="split-2">
                <div class="col-text">
                  <div class="mini-card">
                    <h4>География всей РФ + Умная приоритезация</h4>
                    <p>Отранжировано <b>100 городов</b> (<code>Tier 1</code> Топ-15, <code>Tier 2</code>, <code>Tier 3</code>): Москва, СПб, Екатеринбург, Новосибирск (хаб контрактных агрегатов), Краснодар, Казань, Дальний Восток.</p>
                  </div>
                  <div class="mini-card">
                    <h4>111 категорий по 12 системам авто</h4>
                    <p>Тормоза, фильтра, ГРМ, сцепление, подвеска, электрика, АКПП, кузов, автосвет, грузовой пневмоконтур и контрактные ДВС. Просканировано <b>2 255 вложенных фраз</b>.</p>
                  </div>
                  <div class="mini-card">
                    <h4>Готовая рекламная кампания в Яндекс.Директ</h4>
                    <p>Экспортировано <b>450 коммерческих ключей</b> с высокой частотностью в <code>yandex_direct_commander_vinai.csv</code> + SEO-генератор на ~24 000 страниц в <code>sitemap.xml</code>.</p>
                  </div>
                </div>
                <div class="col-visual">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>Закупки под мини-склады и СТМ рассчитываются на основе реального дефицита</span><span>08 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("09_analytics_wordstat.png", "Кабинет /analytics · Вордстат, Zero-Loss и мониторинг конкурентов")),
        },
        # 9. Omnichannel + 1C + Truck demo
        {
            "notes": "Слайд 9: Единое ядро обслуживает сайт, PWA, ботов MAX, Telegram Mini App, ВКонтакте и 1С:Автосервис без дублирования бизнес-логики.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">API-First + Omnichannel + 1C ERP</span>
                <h2>Единый <code>unified_user_id</code> во всех мессенджерах, PWA и 1С</h2>
              </div>
              <div class="split-2">
                <div class="col-text">
                  <div class="mini-card">
                    <h4>MAX + Telegram Mini App + ВКонтакте</h4>
                    <p>Клиент начал подбор по фото СТС в MAX или VK — гараж, 4 корзины и история заказов ЮKassa тут же видны на сайте и в мобильном API (<code>vinai://payment/callback</code>).</p>
                  </div>
                  <div class="mini-card">
                    <h4>Боевые раннеры ботов готовы к запуску</h4>
                    <p>В комплекте готовые <code>run_telegram_polling.py</code>, <code>run_vk_longpoll.py</code> и адаптер <b>MAX</b> с единой маршрутизацией в MCP-оркестратор.</p>
                  </div>
                  <div class="mini-card">
                    <h4>Сквозная выгрузка в 1С:Бухгалтерия / Альфа-Авто</h4>
                    <p>MCP-сервер <code>vinai-erp-1c-mcp</code> автоматически формирует XML-пакет <b>EnterpriseData 1.15</b> с НДС 5% после каждого подтверждённого платежа.</p>
                  </div>
                </div>
                <div class="col-visual">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>Один бэкенд — 5 клиентских витрин и прямой выход в учетную систему СТО</span><span>09 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("08_channels_inspector.png", "Раздел /channels · Боты MAX / TG / VK и живой JSON-RPC 2.0 инспектор")),
        },
        # 10. Business Model & Scaling
        {
            "notes": "Слайд 10: Три драйвера роста — B2B/B2C оборот с НДС 5% и ЭДО, запуск собственной торговой марки VIN.AI ProLine с маржой 29-34.5% и сеть мини-складов.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Бизнес-модель и Масштабирование</span>
                <h2>Три источника прибыли с высокой оборачиваемостью капитала</h2>
              </div>
              <div class="cards-3">
                <div class="card card-accent">
                  <div class="card-num">1 · Транзакционная маржа</div>
                  <h3>B2C + B2B опт через ЮKassa</h3>
                  <ul>
                    <li><b>B2C маржа:</b> 14–18% чистыми после НДС 5% и УСН.</li>
                    <li><b>B2B СТО / парки:</b> 8%+ за счёт оборота и ЭДО (УПД с НДС 5%).</li>
                    <li><b>Автоподписки ТО:</b> предсказуемый LTV на такси, каршеринге и доставке LCV.</li>
                  </ul>
                </div>
                <div class="card card-accent">
                  <div class="card-num">2 · Собственная марка (СТМ)</div>
                  <h3>VIN.AI ProLine</h3>
                  <ul>
                    <li>Фильтра, тормозные колодки и пневмокомпоненты под своей маркой в корзине <b>«Бюджет»</b>.</li>
                    <li>Валовая маржа <b>29–34.5%</b> вместо 8–12% на перепродаже.</li>
                    <li>Выбор SKU строго по лидерам Вордстата и безотказным артикулам.</li>
                  </ul>
                </div>
                <div class="card card-accent">
                  <div class="card-num">3 · Data-Driven Мини-склады</div>
                  <h3>Фокус на дефицит и Truck</h3>
                  <ul>
                    <li>Локальные мини-хабы открываются только там, где аналитика фиксирует срыв SLA (&gt; 24 ч) и частые <code>zero_stock</code>-запросы.</li>
                    <li><b>SITRAK / КАМАЗ / SAF:</b> высокий средний чек и острая срочность ремонта в рейсе.</li>
                  </ul>
                </div>
              </div>
              <div class="bottom-callout">
                <b>Юридическая и операционная готовность:</b> готовы чеклисты договоров со всеми поставщиками и перевозчиками (<code>CONTRACTS_CHECKLIST.md</code>) и оферта с НДС 5%.
              </div>
              <div class="slide-foot"><span>Масштабирование без лишних заморозок денег в неликвид</span><span>10 / 11</span></div>
            </div>
            """,
        },
        # 11. MVP Readiness
        {
            "notes": "Слайд 11: Итог — всё проверено автотестами и готово к запуску пилота на российском VPS в соответствии с 152-ФЗ.",
            "html": """
            <div class="slide">
              <div class="slide-head">
                <span class="badge-tag">Итоги · Проверенный MVP (10/10 Smoke-Checks)</span>
                <h2>VIN.AI полностью готов к пилоту с СТО и продакшн-деплою</h2>
              </div>
              <div class="split-2">
                <div class="col-text">
                  <div class="card">
                    <h3>Подтверждено автоматическими проверками</h3>
                    <ul class="check-list">
                      <li>✓ <b>MCP протокол:</b> <code>stdio</code> + Streamable HTTP <code>/api/v1/mcp/rpc</code>, 4 сервера, 20 инструментов.</li>
                      <li>✓ <b>ЮKassa MCP:</b> СБП, Карты, По частям 4×0%, 2-стадийный холд (<code>capture</code> / <code>cancel</code>), чек 54-ФЗ (<code>tax_system_code=3</code>, <code>vat_code=7</code>), B2B2C ACL <code>403</code>.</li>
                      <li>✓ <b>Прямые API и OCR:</b> Berg, Rossko, Armtek, Yandex Vision OCR (152-ФЗ), 7 служб доставки.</li>
                      <li>✓ <b>Продакшн-деплой РФ:</b> Docker Compose + PostgreSQL 16 + Nginx SSL + автобэкап (<code>deploy/DEPLOY_VPS_152FZ.md</code>).</li>
                      <li>✓ <b>Юнит-тесты и сборка:</b> 8/8 <code>unittest</code> + 10/10 <code>verify_mcp_hackathon.py</code> + чистый <code>next build</code>.</li>
                    </ul>
                  </div>
                </div>
                <div class="col-visual">
                  __SCREEN__
                </div>
              </div>
              <div class="slide-foot"><span>VIN.AI · Контакты команды и live-репозиторий для жюри хакатона ЮKassa</span><span>11 / 11</span></div>
            </div>
            """.replace("__SCREEN__", screen_box("07_truck_sitrak.png", "Грузовой автопарк SITRAK C7H + оси SAF · автозамена WABCO → Knorr-Bremse")),
        },
    ]
    return slides


def generate_html(slides: List[Dict[str, str]], out_html: Path) -> None:
    sections = "\n".join(s["html"] for s in slides)
    doc = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VIN.AI — Презентация для MCP-хакатона ЮKassa</title>
  <style>
    :root {
      --bg: #0A1120;
      --surface: #111C33;
      --elevated: #162442;
      --border: rgba(148, 163, 184, 0.22);
      --text: #F1F5F9;
      --muted: #94A3B8;
      --accent: #38BDF8;
      --emerald: #10B981;
      --amber: #F59E0B;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      background: #060B16;
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      -webkit-font-smoothing: antialiased;
    }
    .deck-controls {
      position: fixed;
      top: 14px;
      right: 18px;
      z-index: 999;
      display: flex;
      gap: 8px;
      background: rgba(17, 28, 51, 0.92);
      border: 1px solid var(--border);
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 13px;
      backdrop-filter: blur(8px);
    }
    .deck-controls button {
      background: var(--elevated);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 4px 12px;
      cursor: pointer;
      font-weight: 600;
    }
    .deck-controls button:hover { border-color: var(--accent); color: var(--accent); }
    .slide {
      width: 1920px;
      height: 1080px;
      margin: 24px auto;
      padding: 58px 72px 76px;
      background: radial-gradient(circle at 88% 12%, rgba(56, 189, 248, 0.14), transparent 36%),
                  radial-gradient(circle at 12% 88%, rgba(16, 185, 129, 0.10), transparent 38%),
                  linear-gradient(160deg, #0A1120 0%, #0E182E 100%);
      border: 1px solid var(--border);
      border-radius: 18px;
      position: relative;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .pill {
      display: inline-block;
      align-self: flex-start;
      padding: 8px 18px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.45);
      color: #7DD3FC;
      font-size: 18px;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }
    .badge-tag {
      display: inline-block;
      padding: 6px 14px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.38);
      color: #7DD3FC;
      font-size: 16px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 12px;
    }
    .slide-head h2 {
      font-size: 46px;
      line-height: 1.15;
      font-weight: 800;
      letter-spacing: -0.02em;
    }
    .slide-head code {
      background: var(--elevated);
      padding: 2px 10px;
      border-radius: 8px;
      color: var(--accent);
      font-size: 40px;
    }
    .hero-grid {
      display: grid;
      grid-template-columns: 1.05fr 0.95fr;
      gap: 48px;
      align-items: center;
      margin: auto 0;
    }
    .hero-left h1 {
      font-size: 98px;
      line-height: 1;
      font-weight: 900;
      letter-spacing: -0.04em;
    }
    .accent { color: var(--accent); }
    .hero-sub {
      margin-top: 20px;
      font-size: 28px;
      line-height: 1.38;
      color: #CBD5E1;
    }
    .chips-row {
      margin-top: 26px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .chip {
      padding: 9px 16px;
      border-radius: 12px;
      background: var(--elevated);
      border: 1px solid var(--border);
      font-size: 18px;
      font-weight: 600;
      color: #E2E8F0;
    }
    .kpi-strip {
      margin-top: 34px;
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 16px;
    }
    .kpi {
      background: rgba(17, 28, 51, 0.9);
      border: 1px solid rgba(56, 189, 248, 0.32);
      border-radius: 16px;
      padding: 18px 22px;
    }
    .kpi-val { font-size: 32px; font-weight: 800; color: var(--accent); }
    .kpi-lbl { margin-top: 4px; font-size: 17px; color: var(--muted); }
    .cards-3 {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 26px;
      margin: 24px 0;
    }
    .card {
      background: rgba(17, 28, 51, 0.92);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 30px;
    }
    .card-warn { border-color: rgba(245, 158, 11, 0.35); }
    .card-accent { border-color: rgba(56, 189, 248, 0.42); }
    .card-num {
      font-size: 17px;
      font-weight: 800;
      color: var(--accent);
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 10px;
    }
    .card-warn .card-num { color: #FBBF24; }
    .card h3 { font-size: 28px; margin-bottom: 16px; line-height: 1.25; }
    .card ul { list-style: none; display: flex; flex-direction: column; gap: 14px; font-size: 21px; line-height: 1.45; color: #CBD5E1; }
    .card li b { color: #FFFFFF; }
    .check-list li { font-size: 22px; line-height: 1.45; }
    .check-list b { color: var(--emerald); }
    .bottom-callout {
      background: rgba(56, 189, 248, 0.11);
      border: 1px solid rgba(56, 189, 248, 0.36);
      border-radius: 16px;
      padding: 20px 28px;
      font-size: 22px;
      line-height: 1.4;
      color: #E2E8F0;
    }
    .split-2 {
      display: grid;
      grid-template-columns: 0.92fr 1.08fr;
      gap: 38px;
      align-items: center;
      margin: auto 0;
    }
    .col-text { display: flex; flex-direction: column; gap: 16px; }
    .mini-card {
      background: rgba(17, 28, 51, 0.92);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 20px 24px;
      font-size: 20px;
      line-height: 1.45;
      color: #CBD5E1;
    }
    .mini-card h4 { font-size: 22px; color: #FFFFFF; margin-bottom: 6px; }
    .mini-card code {
      background: #0A1120;
      color: #7DD3FC;
      padding: 2px 7px;
      border-radius: 6px;
      font-family: "SFMono-Regular", Menlo, monospace;
      font-size: 17px;
    }
    .mcp-grid { display: grid; grid-template-columns: 1fr; gap: 12px; }
    .mcp-box {
      background: rgba(17, 28, 51, 0.94);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 14px 18px;
    }
    .mcp-yoo { border-color: rgba(16, 185, 129, 0.55); background: rgba(16, 185, 129, 0.08); }
    .mcp-title { font-size: 19px; font-weight: 800; color: #FFFFFF; margin-bottom: 6px; }
    .mcp-title span { color: var(--accent); font-weight: 700; }
    .mcp-box p { font-size: 16px; line-height: 1.45; color: #CBD5E1; }
    .mcp-box code {
      background: #0A1120;
      color: #7DD3FC;
      padding: 1px 6px;
      border-radius: 5px;
      font-family: "SFMono-Regular", Menlo, monospace;
      font-size: 15px;
    }
    .screen-frame {
      background: #060B16;
      border: 1px solid rgba(56, 189, 248, 0.42);
      border-radius: 18px;
      overflow: hidden;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
    }
    .screen-frame img {
      display: block;
      width: 100%;
      height: auto;
      aspect-ratio: 16 / 9;
      object-fit: cover;
      object-position: top center;
    }
    .screen-caption {
      padding: 12px 18px;
      background: #111C33;
      border-top: 1px solid var(--border);
      font-size: 17px;
      font-weight: 600;
      color: #93C5FD;
    }
    .econ-layout {
      display: grid;
      grid-template-columns: 1.05fr 0.95fr;
      gap: 32px;
      margin: auto 0;
    }
    .waterfall { display: flex; flex-direction: column; gap: 12px; margin-top: 12px; }
    .wf-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 13px 16px;
      border-radius: 12px;
      background: #0A1120;
      font-size: 20px;
    }
    .wf-minus span:last-child { color: #FCA5A5; font-weight: 700; }
    .wf-plus span:last-child { color: #7DD3FC; font-weight: 700; }
    .wf-total {
      margin-top: 8px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 16px 18px;
      border-radius: 14px;
      background: rgba(16, 185, 129, 0.16);
      border: 1px solid rgba(16, 185, 129, 0.55);
      font-size: 21px;
      color: #6EE7B7;
      font-weight: 800;
    }
    .pill-ok {
      margin-top: 18px;
      padding: 12px 16px;
      border-radius: 12px;
      background: rgba(16, 185, 129, 0.14);
      border: 1px solid rgba(16, 185, 129, 0.4);
      color: #6EE7B7;
      font-size: 18px;
      font-weight: 700;
    }
    .slide-foot {
      position: absolute;
      left: 72px;
      right: 72px;
      bottom: 24px;
      display: flex;
      justify-content: space-between;
      font-size: 17px;
      color: var(--muted);
      border-top: 1px solid var(--border);
      padding-top: 12px;
    }
    @media screen and (max-width: 1940px) {
      .slide { transform-origin: top center; }
    }
    @page {
      size: 20in 11.25in;
      margin: 0;
    }
    @media print {
      html, body { width: 1920px; background: #0A1120; }
      .deck-controls { display: none !important; }
      .slide {
        margin: 0 !important;
        border: none !important;
        border-radius: 0 !important;
        page-break-after: always !important;
        break-after: page !important;
      }
      .slide:last-child { page-break-after: auto !important; break-after: auto !important; }
    }
  </style>
</head>
<body>
  <div class="deck-controls">
    <button type="button" onclick="stepSlide(-1)">← Назад</button>
    <span id="slideCounter">1 / __SLIDE_COUNT__</span>
    <button type="button" onclick="stepSlide(1)">Вперёд →</button>
    <button type="button" onclick="window.print()">PDF / Печать</button>
  </div>
  __SECTIONS__
  <script>
    let current = 0;
    const slides = Array.from(document.querySelectorAll('.slide'));
    function updateCounter() {
      const el = document.getElementById('slideCounter');
      if (el) el.textContent = (current + 1) + ' / ' + slides.length;
    }
    function stepSlide(delta) {
      current = Math.max(0, Math.min(slides.length - 1, current + delta));
      slides[current].scrollIntoView({ behavior: 'smooth', block: 'start' });
      updateCounter();
    }
    document.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' ') { e.preventDefault(); stepSlide(1); }
      if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); stepSlide(-1); }
    });
  </script>
</body>
</html>
""".replace("__SLIDE_COUNT__", str(len(slides))).replace("__SECTIONS__", sections)
    out_html.write_text(doc, encoding="utf-8")
    print("[PITCH] Saved HTML presentation: %s (%d KB)" % (out_html, out_html.stat().st_size // 1024))


def render_pdf_and_slide_pngs(
    html_path: Path, pdf_path: Path, slides: List[Dict[str, str]], tmp_png_dir: Path
) -> List[Path]:
    """Render each slide individually at 1920x1080 via Chrome --screenshot, verify uniqueness, and build 11-page PDF."""
    full_html = html_path.read_text(encoding="utf-8")
    m = re.search(r"<style>(.*?)</style>", full_html, flags=re.S)
    style_css = m.group(1) if m else ""

    chrome_profile = tmp_png_dir / "chrome_profile"
    chrome_profile.mkdir(parents=True, exist_ok=True)

    png_paths: List[Path] = []
    hashes: List[str] = []

    for idx, slide_obj in enumerate(slides, start=1):
        single_html = tmp_png_dir / ("slide_%02d.html" % idx)
        single_doc = (
            '<!DOCTYPE html><html lang="ru"><head><meta charset="UTF-8" /><style>%s\n'
            "html, body { margin: 0 !important; padding: 0 !important; overflow: hidden !important; background: #0A1120 !important; }\n"
            ".slide { margin: 0 !important; border: none !important; border-radius: 0 !important; }\n"
            "</style></head><body>%s</body></html>"
        ) % (style_css, slide_obj["html"])
        single_html.write_text(single_doc, encoding="utf-8")

        out_png = tmp_png_dir / ("slide_%02d.png" % idx)
        subprocess.run(
            [
                CHROME_BIN,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--user-data-dir=%s" % chrome_profile,
                "--window-size=1920,1080",
                "--hide-scrollbars",
                "--screenshot=%s" % out_png,
                single_html.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        if not out_png.is_file() or out_png.stat().st_size < 10_000:
            raise RuntimeError("Missing or empty PNG for slide %d" % idx)
        h = hashlib.md5(out_png.read_bytes()).hexdigest()[:12]
        hashes.append(h)
        png_paths.append(out_png)
        print("[PITCH] Rendered slide %02d/%02d (%d KB, md5=%s)" % (idx, len(slides), out_png.stat().st_size // 1024, h))

    if len(set(hashes)) != len(slides):
        raise RuntimeError("Expected %d unique slide renders, got %d" % (len(slides), len(set(hashes))))

    from reportlab.pdfgen import canvas  # type: ignore

    c = canvas.Canvas(str(pdf_path), pagesize=(960, 540))
    for png_p in png_paths:
        c.drawImage(str(png_p), 0, 0, width=960, height=540)
        c.showPage()
    c.save()
    print("[PITCH] Saved exact %d-page 16:9 PDF presentation: %s (%d KB)" % (len(slides), pdf_path, pdf_path.stat().st_size // 1024))
    return png_paths


def build_pptx_from_pngs(slide_pngs: List[Path], slides_meta: List[Dict[str, str]], out_pptx: Path) -> None:
    """Package crisp 16:9 OOXML PPTX with embedded 1920x1080 slides and speaker notes."""
    cx = 12192000  # 13.333 in in EMU (16:9 widescreen)
    cy = 6858000   # 7.5 in in EMU
    n = len(slide_pngs)

    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Default Extension="png" ContentType="image/png"/>',
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
    ]
    for i in range(1, n + 1):
        content_types.append(
            '<Override PartName="/ppt/slides/slide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' % i
        )
        content_types.append(
            '<Override PartName="/ppt/notesSlides/notesSlide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>' % i
        )
    content_types.append("</Types>")

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )

    pres_rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
    pres_rels.append('<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>')
    pres_rels.append('<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>')
    sld_id_list = []
    for i in range(1, n + 1):
        rid = "rId%d" % (i + 2)
        pres_rels.append('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide%d.xml"/>' % (rid, i))
        sld_id_list.append('<p:sldId id="%d" r:id="%s"/>' % (255 + i, rid))
    pres_rels.append("</Relationships>")

    presentation_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        '<p:sldIdLst>%s</p:sldIdLst>'
        '<p:sldSz cx="%d" cy="%d"/>'
        '<p:notesSz cx="%d" cy="%d"/>'
        "</p:presentation>"
    ) % ("".join(sld_id_list), cx, cy, cy, cx)

    theme_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="VINAI">'
        '<a:themeElements><a:clrScheme name="VINAI">'
        '<a:dk1><a:srgbClr val="0A1120"/></a:dk1><a:lt1><a:srgbClr val="F1F5F9"/></a:lt1>'
        '<a:dk2><a:srgbClr val="111C33"/></a:dk2><a:lt2><a:srgbClr val="E2E8F0"/></a:lt2>'
        '<a:accent1><a:srgbClr val="38BDF8"/></a:accent1><a:accent2><a:srgbClr val="10B981"/></a:accent2>'
        '<a:accent3><a:srgbClr val="F59E0B"/></a:accent3><a:accent4><a:srgbClr val="94A3B8"/></a:accent4>'
        '<a:accent5><a:srgbClr val="60A5FA"/></a:accent5><a:accent6><a:srgbClr val="34D399"/></a:accent6>'
        '<a:hlink><a:srgbClr val="38BDF8"/></a:hlink><a:folHlink><a:srgbClr val="7DD3FC"/></a:folHlink>'
        '</a:clrScheme><a:fontScheme name="VINAI"><a:majorFont><a:latin typeface="Arial"/></a:majorFont><a:minorFont><a:latin typeface="Arial"/></a:minorFont></a:fontScheme>'
        '<a:fmtScheme name="VINAI"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
        '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>'
        '</a:fmtScheme></a:themeElements></a:theme>'
    )

    slide_master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>'
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>'
    )
    slide_master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>"
    )
    slide_layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>'
    )
    slide_layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        "</Relationships>"
    )

    with zipfile.ZipFile(out_pptx, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "\n".join(content_types))
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/_rels/presentation.xml.rels", "\n".join(pres_rels))
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels)

        for idx, png_path in enumerate(slide_pngs, start=1):
            img_name = "image%d.png" % idx
            zf.write(png_path, "ppt/media/%s" % img_name)

            slide_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<p:cSld><p:spTree>'
                '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
                '<p:pic><p:nvPicPr><p:cNvPr id="2" name="Slide %d"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
                '<p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
                '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
                '</p:spTree></p:cSld></p:sld>'
            ) % (idx, cx, cy)
            zf.writestr("ppt/slides/slide%d.xml" % idx, slide_xml)

            slide_rels = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/%s"/>'
                '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide%d.xml"/>'
                "</Relationships>"
            ) % (img_name, idx)
            zf.writestr("ppt/slides/_rels/slide%d.xml.rels" % idx, slide_rels)

            note_txt = xml_escape(slides_meta[idx - 1].get("notes", ""))
            notes_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
                '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes Placeholder"/><p:cNvSpPr/><p:nvPr><p:ph type="body" idx="1"/></p:nvSpPr></p:nvSpPr>'
                '<p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>%s</a:t></a:r></a:p></p:txBody></p:sp>'
                '</p:spTree></p:cSld></p:notes>'
            ) % note_txt
            zf.writestr("ppt/notesSlides/notesSlide%d.xml" % idx, notes_xml)
            notes_rels = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide%d.xml"/>'
                "</Relationships>"
            ) % idx
            zf.writestr("ppt/notesSlides/_rels/notesSlide%d.xml.rels" % idx, notes_rels)

    print("[PITCH] Saved PPTX presentation: %s (%d KB)" % (out_pptx, out_pptx.stat().st_size // 1024))


def main() -> int:
    PITCH_DIR.mkdir(parents=True, exist_ok=True)
    slides = build_slides_data()
    out_html = PITCH_DIR / "VINAI_Hackathon_Presentation.html"
    out_pdf = PITCH_DIR / "VINAI_Hackathon_Presentation.pdf"
    out_pptx = PITCH_DIR / "VINAI_Hackathon_Presentation.pptx"

    generate_html(slides, out_html)

    tmp_dir = Path(tempfile.mkdtemp(prefix="vinai_slide_png_"))
    try:
        slide_pngs = render_pdf_and_slide_pngs(out_html, out_pdf, slides, tmp_dir)
        build_pptx_from_pngs(slide_pngs, slides, out_pptx)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
