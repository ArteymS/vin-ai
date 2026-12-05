# Боевой деплой VIN.AI на российский VPS (152-ФЗ) за 10 минут

Данный пакет разворачивает полный контур **VIN.AI** (`PostgreSQL 16 + FastAPI + MCP + Next.js + Nginx HTTPS`) на российском сервере (Timeweb Cloud, Selectel, REG.RU, Yandex Cloud) для прохождения модерации **ЮKassa**, подключения ботов **MAX / VK / Telegram** и соблюдения **152-ФЗ**.

---

## 1. Минимальный сервер
- **Локация:** РФ (Москва / Санкт-Петербург / Новосибирск)
- **ОС:** Ubuntu 24.04 LTS (2 vCPU / 4 ГБ RAM / 40 ГБ NVMe SSD)
- **Домен:** направьте A-записи `@` и `www` на IP вашего VPS.

## 2. Подготовка `.env` на сервере
```bash
git clone <ваш-репозиторий> /opt/vinai && cd /opt/vinai
cp .env.example .env
nano .env
```
Обязательно заполните:
- `DOMAIN_NAME=ваш-домен.ru` и `FRONTEND_URL=https://ваш-домен.ru`
- `POSTGRES_PASSWORD=<случайный пароль>` и `JWT_SECRET_KEY=<64 символа hex>`
- `YOOKASSA_TAX_SYSTEM_CODE=3`, `YOOKASSA_VAT_CODE=7`, `SELLER_VAT_RATE_PCT=5`
- Реальные ключи ЮKassa (`YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY`, `YOOKASSA_WEBHOOK_SECRET`, `YOOKASSA_MCP_TOKEN`) — после одобрения магазина.

## 3. Выпуск бесплатного SSL-сертификата (Let's Encrypt)
```bash
docker run --rm -p 80:80 \
  -v /opt/vinai/deploy/certbot/conf:/etc/letsencrypt \
  -v /opt/vinai/deploy/certbot/www:/var/www/certbot \
  certbot/certbot certonly --standalone -d ваш-домен.ru -d www.ваш-домен.ru \
  --email support@ваш-домен.ru --agree-tos --no-eff-email
```

## 4. Запуск продакшна
```bash
cd /opt/vinai/deploy
docker compose -f docker-compose.prod.yml --env-file ../.env up -d --build
```
Проверка: `curl -s https://ваш-домен.ru/api/v1/health` → должен вернуть `"status": "ok"` и 4 MCP-сервера.

## 5. Автобэкап PostgreSQL (cron)
```bash
chmod +x /opt/vinai/deploy/backup_postgres.sh
(crontab -l 2>/dev/null; echo "0 3 * * * /opt/vinai/deploy/backup_postgres.sh") | crontab -
```

## 6. URL вебхуков после запуска HTTPS
- **ЮKassa Webhook:** `https://ваш-домен.ru/api/v1/payments/yookassa/webhook`
- **MAX Webhook:** `https://ваш-домен.ru/api/v1/channels/max/webhook`
- **VK Callback API:** `https://ваш-домен.ru/api/v1/channels/vk/webhook`
- **Telegram Webhook:** `https://ваш-домен.ru/api/v1/channels/telegram/webhook`
