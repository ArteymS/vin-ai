# VIN.AI Mobile Ready SDK (Android & iOS)

Директория содержит готовый интеграционный слой для нативных мобильных приложений **VIN.AI** на базе React Native / Expo (или Kotlin/Swift с аналогичными контрактами):

- [`app.config.json`](./app.config.json) — конфигурация сборок `ru.vinai.app` для **Android** (intent-filter `vinai://payment/callback`, права камеры/ASR/Push) и **iOS** (`CFBundleURLSchemes: ["vinai"]`, `aps-environment`).
- [`src/apiClient.ts`](./src/apiClient.ts) — типизированный клиент для версионированного API `/api/v1/*` с JWT Bearer-авторизацией и единым `unified_user_id`.
- [`src/deepLinkHandler.ts`](./src/deepLinkHandler.ts) — обработчик возврата из банковского приложения СБП / ЮKassa по deep link `vinai://payment/callback`.
- [`src/pushNotifications.ts`](./src/pushNotifications.ts) — регистрация токенов **FCM (Android)** и **APNs (iOS)** в `/api/v1/auth/push/register`.

Полная интерактивная документация контрактов доступна на `/docs` (Swagger UI) и `/openapi.json` после запуска backend.
