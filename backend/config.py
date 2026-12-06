"""Application settings loaded strictly from environment variables (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass
class Settings:
    app_env: str
    backend_port: int
    frontend_url: str
    cors_origins: str
    database_url: str
    sqlite_path: str
    jwt_secret_key: str
    jwt_access_ttl_minutes: int
    seller_legal_name: str
    seller_inn: str
    seller_ogrnip: str
    yookassa_mcp_transport: str
    yookassa_mcp_command: str
    yookassa_mcp_url: str
    yookassa_mcp_token: str
    yookassa_tax_system_code: int
    yookassa_vat_code: int
    seller_vat_rate_pct: int
    yookassa_send_receipt: bool
    yookassa_shop_id: str
    yookassa_secret_key: str
    yookassa_webhook_secret: str
    yookassa_return_url: str
    mobile_deeplink_return_url: str
    mcp_timeout_seconds: float
    llm_provider: str
    gigachat_credentials: str
    gigachat_scope: str
    gigachat_model: str
    gigachat_vision_model: str
    yandex_cloud_api_key: str
    yandex_folder_id: str
    yandex_gpt_model: str
    cloudru_api_key: str
    cloudru_base_url: str
    openai_api_key: str
    openai_base_url: str
    gemini_api_key: str
    llm_model: str
    max_bot_token: str
    max_webhook_secret: str
    max_api_base_url: str
    telegram_bot_token: str
    telegram_mini_app_url: str
    vk_group_token: str
    vk_confirmation_code: str
    vk_secret_key: str
    vk_mini_app_id: str
    fcm_server_key: str
    apns_key_id: str
    delivery_handling_fee_rub: int
    yandex_delivery_token: str
    yandex_ndd_token: str
    ozon_delivery_client_id: str
    ozon_delivery_api_key: str
    cdek_client_id: str
    cdek_client_secret: str
    pochta_api_token: str
    pochta_api_key: str
    dellin_appkey: str
    pek_api_login: str
    pek_api_key: str
    baikal_api_key: str
    berg_api_key: str
    rossko_key1: str
    rossko_key2: str
    armtek_login: str
    armtek_password: str
    armtek_vkorg: str


def _parse_bool_env(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def get_settings() -> Settings:
    data_dir = BASE_DIR / "backend" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    sqlite_override = (os.getenv("VINAI_SQLITE_PATH") or "").strip()
    sqlite_path = sqlite_override if sqlite_override else str(data_dir / "vinai.db")
    Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)
    raw_frontend = os.getenv("FRONTEND_URL", "http://localhost:3000").strip()
    if raw_frontend.startswith("http://vinai.space"):
        raw_frontend = "https://" + raw_frontend[len("http://"):]
    raw_return = os.getenv("YOOKASSA_RETURN_URL", "http://localhost:3000/orders").strip()
    if raw_return.startswith("http://vinai.space"):
        raw_return = "https://" + raw_return[len("http://"):]
    raw_seller = os.getenv("SELLER_LEGAL_NAME", "ООО «ВИН.АИ Маркет»").strip()
    if not raw_seller or "Шатров" in raw_seller:
        raw_seller = "ООО «ВИН.АИ Маркет»"
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        backend_port=int(os.getenv("BACKEND_PORT", "8000")),
        frontend_url=raw_frontend,
        cors_origins=os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ),
        database_url=os.getenv("DATABASE_URL", ""),
        sqlite_path=sqlite_path,
        jwt_secret_key=os.getenv("JWT_SECRET_KEY", "vinai-dev-jwt-secret-change-in-prod"),
        jwt_access_ttl_minutes=int(os.getenv("JWT_ACCESS_TTL_MINUTES", "1440")),
        seller_legal_name=raw_seller,
        seller_inn=os.getenv("SELLER_INN", "772439812011"),
        seller_ogrnip=os.getenv("SELLER_OGRNIP", "325774600123456"),
        yookassa_mcp_transport=os.getenv("YOOKASSA_MCP_TRANSPORT", "auto"),
        yookassa_mcp_command=os.getenv("YOOKASSA_MCP_COMMAND", ""),
        yookassa_mcp_url=os.getenv("YOOKASSA_MCP_URL", ""),
        yookassa_mcp_token=os.getenv("YOOKASSA_MCP_TOKEN", ""),
        yookassa_tax_system_code=int(os.getenv("YOOKASSA_TAX_SYSTEM_CODE", "3")),
        yookassa_vat_code=int(os.getenv("YOOKASSA_VAT_CODE", "7")),
        seller_vat_rate_pct=int(os.getenv("SELLER_VAT_RATE_PCT", "5")),
        yookassa_send_receipt=_parse_bool_env("YOOKASSA_SEND_RECEIPT", default=True),
        yookassa_shop_id=os.getenv("YOOKASSA_SHOP_ID", ""),
        yookassa_secret_key=os.getenv("YOOKASSA_SECRET_KEY", ""),
        yookassa_webhook_secret=os.getenv("YOOKASSA_WEBHOOK_SECRET", ""),
        yookassa_return_url=raw_return,
        mobile_deeplink_return_url=os.getenv("MOBILE_DEEPLINK_RETURN_URL", "vinai://payment/callback"),
        mcp_timeout_seconds=float(os.getenv("MCP_TIMEOUT_SECONDS", "8")),
        llm_provider=os.getenv("LLM_PROVIDER", "deterministic").strip().lower(),
        gigachat_credentials=os.getenv("GIGACHAT_CREDENTIALS", ""),
        gigachat_scope=os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_B2B"),
        gigachat_model=os.getenv("GIGACHAT_MODEL", "GigaChat-2-Pro"),
        gigachat_vision_model=os.getenv("GIGACHAT_VISION_MODEL", "GigaChat-Pro"),
        yandex_cloud_api_key=(os.getenv("YANDEX_CLOUD_API_KEY") or os.getenv("YC_API_KEY") or ""),
        yandex_folder_id=(os.getenv("YANDEX_FOLDER_ID") or os.getenv("YC_FOLDER_ID") or ""),
        yandex_gpt_model=os.getenv("YANDEX_GPT_MODEL", "yandexgpt/latest"),
        cloudru_api_key=os.getenv("CLOUDRU_API_KEY", ""),
        cloudru_base_url=os.getenv("CLOUDRU_BASE_URL", "https://foundation-models.api.cloud.yandex.net/v1"),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", "GigaChat-2-Pro"),
        max_bot_token=os.getenv("MAX_BOT_TOKEN", ""),
        max_webhook_secret=os.getenv("MAX_WEBHOOK_SECRET", ""),
        max_api_base_url=os.getenv("MAX_API_BASE_URL", "https://platform-api2.max.ru"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_mini_app_url=os.getenv("TELEGRAM_MINI_APP_URL", "http://localhost:3000"),
        vk_group_token=os.getenv("VK_GROUP_TOKEN", ""),
        vk_confirmation_code=os.getenv("VK_CONFIRMATION_CODE", "vinai_vk_confirm"),
        vk_secret_key=os.getenv("VK_SECRET_KEY", ""),
        vk_mini_app_id=os.getenv("VK_MINI_APP_ID", "51990001"),
        fcm_server_key=os.getenv("FCM_SERVER_KEY", ""),
        apns_key_id=os.getenv("APNS_KEY_ID", ""),
        delivery_handling_fee_rub=int(os.getenv("DELIVERY_HANDLING_FEE_RUB", "50")),
        yandex_delivery_token=os.getenv("YANDEX_DELIVERY_TOKEN", ""),
        yandex_ndd_token=os.getenv("YANDEX_NDD_TOKEN", ""),
        ozon_delivery_client_id=os.getenv("OZON_DELIVERY_CLIENT_ID", ""),
        ozon_delivery_api_key=os.getenv("OZON_DELIVERY_API_KEY", ""),
        cdek_client_id=os.getenv("CDEK_CLIENT_ID", ""),
        cdek_client_secret=os.getenv("CDEK_CLIENT_SECRET", ""),
        pochta_api_token=os.getenv("POCHTA_API_TOKEN", ""),
        pochta_api_key=os.getenv("POCHTA_API_KEY", ""),
        dellin_appkey=os.getenv("DELLIN_APPKEY", ""),
        pek_api_login=os.getenv("PEK_API_LOGIN", ""),
        pek_api_key=os.getenv("PEK_API_KEY", ""),
        baikal_api_key=os.getenv("BAIKAL_API_KEY", ""),
        berg_api_key=os.getenv("BERG_API_KEY", ""),
        rossko_key1=os.getenv("ROSSKO_KEY1", ""),
        rossko_key2=os.getenv("ROSSKO_KEY2", ""),
        armtek_login=os.getenv("ARMTEK_LOGIN", ""),
        armtek_password=os.getenv("ARMTEK_PASSWORD", ""),
        armtek_vkorg=os.getenv("ARMTEK_VKORG", "4000"),
    )


settings = get_settings()


def reload_runtime_env() -> Settings:
    """Reload .env variables into the mutable settings singleton without breaking imports."""
    load_dotenv(BASE_DIR / ".env", override=True)
    fresh = get_settings()
    for field_name in fresh.__dataclass_fields__:
        setattr(settings, field_name, getattr(fresh, field_name))
    return settings


def get_cors_origins_list() -> list[str]:
    origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
    if settings.frontend_url and settings.frontend_url.strip() not in origins:
        origins.append(settings.frontend_url.strip())
    return origins or ["http://localhost:3000"]


def persist_env_var(key: str, value: str) -> None:
    """Safely update a key in local .env during non-production setup without logging secrets."""
    if settings.app_env == "production":
        return
    env_path = BASE_DIR / ".env"
    if not env_path.is_file():
        return
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
        updated = False
        out = []
        prefix = "%s=" % key
        clean_val = value.replace("\n", "").replace("\r", "").strip()
        for line in lines:
            if line.startswith(prefix):
                out.append("%s%s" % (prefix, clean_val))
                updated = True
            else:
                out.append(line)
        if not updated:
            out.append("%s%s" % (prefix, clean_val))
        env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    except OSError:
        pass
