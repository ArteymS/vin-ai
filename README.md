# VIN.AI — ИИ-агент подбора запчастей и агентизации платежей (MCP ЮKassa · Трек 1)

**VIN.AI** — агентная омниканальная платформа подбора, проценки и оплаты автозапчастей (легковые, грузовые/тягачи `SITRAK`/`КАМАЗ`/`SAF`, коммерческий транспорт `LCV` и мототехника) на базе **Model Context Protocol (MCP)** и **ЮKassa MCP** (`https://mcp.yookassa.ru`).

- **Основной трек:** **Трек 1 «ИИ внутри бизнеса»** — запуск и полная агентизация собственного ИИ-интернет-магазина автозапчастей **VIN.AI** (ИП Шатрова Виктория Игоревна), доступного сразу **и для розничных клиентов (B2C), и для СТО/автопарков (B2B + B2B2C — платёжная ссылка от мастера СТО клиенту)**: ИИ с первого дня заменяет ручной отдел подбора, опрашивает оптовых поставщиков по API и закрывает весь платёжный контур через ЮKassa MCP.
- **Масштабирование (как интегратор):** любой автосервис (СТО), автопарк или магазин автозапчастей подключается за **3 минуты** через встроенный мультитенант-мастер на `/b2b` (название, ИНН, наценка, `YOOKASSA_MCP_TOKEN`).
- **Живой сайт (веб-витрина + ИИ-агент + FinOps):** [vinai.space](http://vinai.space) *(задеплоено на SpaceWeb + РФ-сервере; по мере выпуска Let's Encrypt на SpaceWeb откроется и по `https://vinai.space`)*
- **Живой бот в мессенджере MAX:** [max.ru/se14862059_1_bot](https://max.ru/se14862059_1_bot) (`@se14862059_1_bot` — работает 24/7 на сервере: фото СТС/VIN, подбор 4 корзин, оплата ЮKassa, проверка статуса и ПИН-код выдачи прямо в чате)
- **Материалы защиты (шаблон ЮKassa MCP, 12 слайдов):** [Презентация PDF](docs/VINAI_Hackathon_Pitch.pdf) · [Презентация PPTX](docs/VINAI_Hackathon_Pitch.pptx) · [Сценарий 3-минутной защиты и Q&A простыми словами](docs/HACKATHON_DEMO_GUIDE.md) · [Аватарка бота](docs/vin_ai_bot_avatar.png)

---

## Бизнес-эффект и метрики («Было → Стало»)

| Метрика процесса | Было (вручную у менеджера / СТО) | Стало (VIN.AI + LLM + MCP ЮKassa) |
|---|---|---|
| Опрос всех возможных оптовых поставщиков по API (`Rossko`, `Berg`, `Armtek`, `Шате-М`, `ТракПартс` и локальные/федеральные склады) | **25–40 минут** в десятках вкладок и по телефону | **< 150 мс** через MCP, 4 готовые корзины + каталог |
| Дефицит / долгий срок на ЦС (простой подъёмника) | Срыв ремонта, поиск аналога вручную | **Автономная замена за 1 шаг** (напр. 216 ч → **1.6 ч**) |
| Зависшие деньги при отказе склада | Деньги зависают на балансе, возврат 3–7 дней | **2-стадийный холд ЮKassa** → `reserve` → `capture` или мгновенный `cancel` |
| Убыточные заказы при скидках / НДС 5% / доставке | Ошибки ручного прайса и демпинг | **0% убыточных заказов** (Zero-Loss Guardrail после НДС 5%, УСН Д−Р 15% и эквайринга) |
| Аналитика платежей, счетов и возвратов | Ручная выгрузка из ЛК ЮKassa в таблицы | **ИИ-Финаналитик в чате**: `list_payments`, `list_refunds`, `get_payment` + HITL возврат |
| Подключение нового клиента (СТО / магазина) | Недели доработки кода | **3 минуты** в разделе `/b2b` (без перезапуска) |

---

## Зачем здесь языковая модель (LLM) и где Human-in-the-Loop (HITL)

1. **Понимание свободного запроса, фото и симптомов (`GigaChat` + `GigaChat-Pro Vision` → `Yandex OCR`):**
   - Поддержаны **Sber GigaChat (`152-ФЗ`)**, **YandexGPT (`152-ФЗ`)**, **OpenAI / OpenRouter**, **Cloud.ru Qwen** и **Gemini** с автокаскадом резервирования и детерминированным fallback.
   - Для фото СТС/ПТС/детали работает каскад **GigaChat-Pro Vision → резерв Yandex Vision OCR**.
   - Расчёт доставки идёт по API **9 служб РФ**: самовывоз, Яндекс Доставка (Экспресс + ПВЗ NDD), Ozon Доставка, СДЭК, Почта России, Деловые Линии, ПЭК и Байкал Сервис.
   - В интернет-магазине есть сквозная корзина/избранное, быстрый просмотр характеристик деталей, выбор авто из Гаража, запись на СТО, программа лояльности **«Баллы Гаража» (5% кэшбэк + 500 Б за друга)**, **CSI-забота** и поштучный возврат в ЮKassa MCP.
   - LLM различает **4 намерения**: `procurement` (подбор по симптому/VIN/фото СТС), `invoice_request` (выставление счёта), `payment_analytics` (анализ платежей, неоплаченных счетов и возвратов в ЮKassa) и `refund_request` (оформление возврата).
2. **Планирование и выбор MCP-инструментов:**
   - В режиме снабжения: `decode_vin_or_sts` → `search_parts_catalog` → `query_suppliers_offers` → `autonomous_replacement_check` → `autonomous_upsell_bundle` → `calculate_dynamic_pricing`.
   - В режиме **FinOps ЮKassa**: `list_yookassa_payments` → `list_yookassa_refunds` → `check_payment_status` + аналитический вывод LLM по реальным цифрам.
3. **Human-in-the-Loop (обоснованное участие человека):**
   - Агент **никогда не списывает и не возвращает деньги автономно**: создание платежа, подтверждение `capture`, выставление счёта и возврат `create_refund` требуют явного подтверждения человека в интерфейсе.

---

## Поддержка всех 6 возможностей официального MCP ЮKassa

Мост `MCPClientBridge` ([mcp_servers/protocol.py](mcp_servers/protocol.py)) поддерживает **Streamable HTTP (`initialize` + `Mcp-Session-Id` + `Authorization: Bearer`)** к `https://mcp.yookassa.ru`, `stdio` и REST API v3 / локальный спецификационный контур:

| Возможность ЮKassa MCP | Инструмент в `vinai-yookassa-mcp` | Что делает в VIN.AI |
|---|---|---|
| **Создавать платежи** | `create_yookassa_payment` | Разовый платёж (СБП QR, карта, По частям 4×0%, `two_stage` холд) + ссылка `confirmation_url` |
| **Создавать счета** | `create_yookassa_invoice` | Счёт с корзиной позиций, сроком действия (`expires_in_hours`) и ссылкой оплаты |
| **Анализировать платежи** | `list_yookassa_payments` | История платежей с фильтрами по статусу, способу оплаты (СБП/карта) и периоду |
| **Работать с возвратами** | `create_refund`, `list_yookassa_refunds` | История возвратов и проведение возврата с чеком 54-ФЗ строго через HITL |
| **Проверять оплату** | `check_payment_status` | Проверка статуса конкретного платежа/счёта и статуса фискализации |
| **Повторные платежи** | `manage_yookassa_autopay` | Автоподписки на регулярное ТО автопарков и доставки (`save_payment_method`) |

Всего в экосистеме **4 MCP-сервера и 23 атомарных инструмента**:
- `vinai-catalog-mcp` (4): `decode_vin_or_sts`, `search_parts_catalog`, `lookup_plate_number`, `verify_part_authenticity`
- `vinai-suppliers-pricing-mcp` (7): `query_suppliers_offers`, `autonomous_replacement_check`, `autonomous_upsell_bundle`, `calculate_dynamic_pricing`, `reserve_supplier_stock`, `monitor_competitor_prices`, `calculate_delivery_options` (Яндекс Доставка, СДЭК, Деловые Линии, ПЭК, Байкал Сервис, Ozon, Почта России)
- `vinai-yookassa-mcp` (9): `create_yookassa_payment`, `create_yookassa_invoice`, `capture_yookassa_payment`, `cancel_yookassa_payment`, `check_payment_status`, `list_yookassa_payments`, `create_refund`, `list_yookassa_refunds`, `manage_yookassa_autopay`
- `vinai-erp-1c-mcp` (3): `sync_1c_work_order`, `export_1c_accounting_bundle`, `import_supplier_pricelist`

---

## Как решение настраивается под другого клиента за 3 минуты

1. Откройте раздел **«СТО и Парки» (`/b2b`)** → блок **«Настройка под другого клиента за 3 минуты»** (или вызовите `POST /api/v1/integrations/tenant-config`).
2. Укажите **название бизнеса**, **ИНН**, **город**, **базовую наценку (%)** и **токен магазина `YOOKASSA_MCP_TOKEN`** (из ЛК ЮKassa → *Интеграция → Доступы к магазину*).
3. Нажмите **«Проверить подключение к `mcp.yookassa.ru`»** (`POST /api/v1/integrations/yookassa-mcp/test`) — система выполнит живой `initialize` + `tools/list` и покажет доступные инструменты.
4. Нажмите **«Сохранить и применить профиль клиента»** — все платежи, счета, PDF-документы (ИНН/реквизиты) и наценки мгновенно переключаются на нового клиента без перезапуска сервера.

---

## Быстрый запуск (локально / Docker / Боты)

### Вариант 1: В 1 команду (локально для демо)
```bash
chmod +x scripts/start_demo.sh
./scripts/start_demo.sh --reset-db
```
Откройте в браузере:
- Веб-приложение + PWA: `http://localhost:3000`
- Swagger / OpenAPI: `http://localhost:8000/docs`
- Единый MCP JSON-RPC 2.0 шлюз: `http://localhost:8000/api/v1/mcp/rpc`
- Список всех 23 MCP-инструментов: `http://localhost:8000/api/v1/mcp/tools`

### Вариант 2: Docker Compose (PostgreSQL + Backend + Frontend)
```bash
cp .env.example .env
docker-compose up --build
```

### Вариант 3: Омниканальные боты (MAX, Telegram, ВКонтакте)
```bash
python3 scripts/run_max_polling.py       # Бот MAX (platform-api2.max.ru)
python3 scripts/run_telegram_polling.py  # Telegram-бот
python3 scripts/run_vk_longpoll.py       # ВКонтакте Callback / Long Poll
```

### Автотесты и сквозная проверка критериев
```bash
python3 -m unittest discover -s backend/tests -v
python3 scripts/verify_mcp_hackathon.py
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

---

## Безопасность и регламент Git

- Секреты хранятся строго в локальном `.env` (добавлен в `.gitignore`, в репозиторий попадает только шаблон `.env.example`).
- Тесты изолированы во временных SQLite-директориях (`VINAI_SQLITE_PATH`) и не засоряют демонстрационную БД.
