"""Pydantic v2 schemas for VIN.AI API v1 (Python 3.9+ compatible)."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


VehicleType = Literal["passenger", "truck", "lcv", "moto"]
ProfileType = Literal["b2c", "b2b"]
CartTier = Literal["contract", "budget", "optimum", "original"]
AttachmentType = Literal["text", "sts_photo", "pts_photo", "vin_plate", "part_photo", "sto_order_photo", "voice"]
PaymentMethodType = Literal["sbp", "bank_card", "b2b_invoice", "installments"]
ChannelType = Literal["web", "max", "telegram", "vk", "android", "ios"]


class TokenRequest(BaseModel):
    unified_user_id: Optional[str] = None
    phone: Optional[str] = None
    profile_type: ProfileType = "b2c"
    channel: ChannelType = "web"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    unified_user_id: str
    profile_type: ProfileType
    expires_in_seconds: int


class AgentChatRequest(BaseModel):
    message: str = Field(default="", max_length=2000)
    vehicle_type: VehicleType = "passenger"
    profile_type: ProfileType = "b2c"
    city: str = Field(default="moskva", max_length=64)
    vin_or_frame: Optional[str] = Field(default=None, max_length=32)
    plate_number: Optional[str] = Field(default=None, max_length=24)
    attachment_type: AttachmentType = "text"
    attachment_text: Optional[str] = Field(default=None, max_length=4000)
    attachment_filename: Optional[str] = Field(default=None, max_length=255)
    urgency: Literal["standard", "urgent"] = "standard"
    quantity: int = Field(default=1, ge=1, le=50)
    channel: ChannelType = "web"
    unified_user_id: Optional[str] = None
    session_id: Optional[str] = Field(default=None, max_length=64)


class MCPTraceStep(BaseModel):
    step: int
    server_name: str
    tool_name: str
    transport: str
    latency_ms: int
    fallback_used: bool = False
    autonomous_decision: Optional[str] = None
    arguments: Dict[str, Any] = Field(default_factory=dict)
    result_summary: str
    result: Dict[str, Any] = Field(default_factory=dict)


class CartItemLine(BaseModel):
    name: str
    brand: str
    article: str
    oem_number: str
    qty: int
    unit_price_rub: int
    line_total_rub: int
    supplier: str
    stock_qty: int
    delivery_hours: float
    is_deficit: bool = False
    autonomous_note: Optional[str] = None
    is_upsell: bool = False


class CartBundle(BaseModel):
    tier: CartTier
    title: str
    subtitle: str
    badge: str
    recommended: bool
    warranty: str
    profile_type: ProfileType
    pricing_mode_label: str
    subtotal_rub: int
    bundle_discount_rub: int
    delivery_cost_rub: int
    total_rub: int
    vat_rate_pct: int = 5
    vat_amount_rub: int = 0
    labor_hours: float = 0.8
    labor_estimate_rub: int = 2000
    core_rebate_rub: int = 0
    core_eligible_label: Optional[str] = None
    oes_advisor: Optional[Dict[str, Any]] = None
    installments_per_part_rub: Optional[int] = None
    installments_label: Optional[str] = None
    delivery_method: str
    delivery_eta: str
    delivery_hours: float
    stock_status: str
    stock_label: str
    total_weight_kg: float
    is_oversized_cargo: bool
    edo_available: bool
    unit_economics: Optional[Dict[str, Any]] = None
    competitor_benchmark: Optional[Dict[str, Any]] = None
    delivery_options: Optional[List[Dict[str, Any]]] = None
    items: List[CartItemLine]


class DeliveryQuoteRequest(BaseModel):
    city: str = Field(default="moskva", max_length=64)
    address: str = Field(default="", max_length=255)
    postal_code: Optional[str] = Field(default=None, max_length=12)
    weight_kg: float = Field(default=3.5, ge=0.1, le=20000.0)
    length_cm: int = Field(default=35, ge=5, le=400)
    width_cm: int = Field(default=25, ge=5, le=250)
    height_cm: int = Field(default=15, ge=2, le=250)
    cart_total_rub: int = Field(default=6000, ge=100)
    profile_type: ProfileType = "b2c"
    vehicle_type: VehicleType = "passenger"
    is_oversized: bool = False


class OcrImageRequest(BaseModel):
    filename: str = Field(default="sts_photo.jpg", max_length=255)
    mime_type: str = Field(default="image/jpeg", max_length=64)
    image_base64: str = Field(..., min_length=4, max_length=12000000)
    attachment_type: AttachmentType = "sts_photo"


class AgentChatResponse(BaseModel):
    session_id: str
    unified_user_id: str
    channel: ChannelType
    assistant_message: str
    decoded_vehicle: Dict[str, Any]
    autonomous_replacements: List[Dict[str, Any]]
    autonomous_upsells: List[Dict[str, Any]]
    carts: List[CartBundle]
    all_offers_catalog: List[Dict[str, Any]] = Field(default_factory=list)
    mcp_trace: List[MCPTraceStep]
    human_in_the_loop_required: bool = True
    llm_meta: Optional[Dict[str, Any]] = None
    payment_analytics: Optional[Dict[str, Any]] = None
    hitl_action: Optional[Dict[str, Any]] = None
    obd2_diagnostics: List[Dict[str, Any]] = Field(default_factory=list)
    engineering_specs: Optional[Dict[str, Any]] = None
    fitment_clarification: Optional[Dict[str, Any]] = None
    mileage_advisor: Optional[Dict[str, Any]] = None
    context_inherited: bool = False
    previous_query: Optional[str] = None


class VehicleCreateRequest(BaseModel):
    vehicle_type: VehicleType = "passenger"
    brand: str = Field(..., min_length=1, max_length=64)
    model: str = Field(..., min_length=1, max_length=96)
    year: int = Field(..., ge=1980, le=2030)
    vin_or_frame: str = Field(..., min_length=5, max_length=32)
    plate: Optional[str] = Field(default=None, max_length=24)
    engine: Optional[str] = Field(default=None, max_length=128)
    axle_system: Optional[str] = Field(default=None, max_length=128)
    mileage_km: int = Field(default=0, ge=0, le=5000000)
    fleet_name: Optional[str] = Field(default=None, max_length=128)


class PaymentCreateRequest(BaseModel):
    tier: CartTier = "optimum"
    payment_method: PaymentMethodType = "sbp"
    profile_type: ProfileType = "b2c"
    vehicle_type: VehicleType = "passenger"
    vehicle_label: str = Field(default="Kia Rio IV (2019)", max_length=128)
    city: str = Field(default="moskva", max_length=64)
    delivery_method: str = Field(default="ПВЗ СДЭК", max_length=128)
    delivery_eta: str = Field(default="Сегодня · 2 ч", max_length=64)
    amount_rub: int = Field(..., ge=10)
    items: List[Dict[str, Any]] = Field(default_factory=list)
    customer_contact: str = Field(default="+79991234567", max_length=128)
    inn: Optional[str] = Field(default=None, max_length=16)
    idempotence_key: Optional[str] = Field(default=None, max_length=64)
    channel: ChannelType = "web"
    return_url: Optional[str] = None
    is_mobile: bool = False
    two_stage: bool = False
    save_payment_method: bool = False
    autopay_interval_days: Optional[int] = Field(default=None, ge=7, le=365)
    bonus_points_used: int = Field(default=0, ge=0, le=50000)
    core_tradein_selected: bool = False
    core_rebate_rub: int = Field(default=0, ge=0, le=20000)


class StoClientLinkCreateRequest(BaseModel):
    profile_type: ProfileType
    tier: CartTier = "optimum"
    vehicle_label: str = Field(..., min_length=2, max_length=128)
    city: str = Field(default="moskva", max_length=64)
    wholesale_amount_rub: int = Field(..., ge=10)
    markup_percent: float = Field(default=20.0, ge=0, le=200)
    labor_cost_rub: int = Field(default=0, ge=0)
    client_name: str = Field(default="Клиент СТО", max_length=128)
    client_phone: str = Field(default="+79990001122", max_length=64)
    sto_company_name: str = Field(default="СТО «ТехноБокс Сервис»", max_length=128)
    items: List[Dict[str, Any]] = Field(default_factory=list)


class StoLinkRecalculateRequest(BaseModel):
    selected_indices: List[int] = Field(default_factory=list)


class AutopayCreateRequest(BaseModel):
    vehicle_label: str = Field(..., min_length=2, max_length=128)
    vin_or_frame: str = Field(..., min_length=5, max_length=32)
    title: str = Field(default="Регулярное ТО и расходники", max_length=128)
    interval_days: int = Field(default=90, ge=7, le=365)
    amount_rub: int = Field(..., ge=100)
    items: List[Dict[str, Any]] = Field(default_factory=list)


class AntiCounterfeitRequest(BaseModel):
    brand: str = Field(..., min_length=1, max_length=64)
    article: str = Field(..., min_length=1, max_length=64)
    datamatrix_or_serial: Optional[str] = Field(default=None, max_length=128)
    purchase_price_rub: Optional[int] = Field(default=None, ge=1)
    supplier: Optional[str] = Field(default=None, max_length=128)
    photo_notes: Optional[str] = Field(default=None, max_length=500)


class Erp1cWorkOrderRequest(BaseModel):
    doc_number: str = Field(default="ЗН-000418", max_length=64)
    sto_inn: str = Field(default="7724398120", max_length=16)
    plate_or_vin: str = Field(default="А777ОР777", max_length=32)
    vehicle_type: VehicleType = "passenger"
    city: str = Field(default="moskva", max_length=64)
    requested_parts: str = Field(default="передние тормозные диски и колодки", max_length=500)


class PricelistImportRequest(BaseModel):
    supplier: str = Field(default="Rossko", max_length=64)
    city: str = Field(default="moskva", max_length=64)
    rows: List[Dict[str, Any]] = Field(default_factory=list)


class RefundRequest(BaseModel):
    payment_id: str
    amount_rub: Optional[float] = None
    reason: str = Field(default="Возврат товара по заявке клиента", max_length=255)
    refund_items: Optional[List[Dict[str, Any]]] = None


class OmnichannelSimulateRequest(BaseModel):
    channel: Literal["max", "telegram", "vk"]
    external_user_id: str = Field(default="demo_42", max_length=64)
    message: str = Field(..., min_length=1, max_length=1000)
    vehicle_type: VehicleType = "passenger"
    profile_type: ProfileType = "b2c"
    city: str = Field(default="moskva", max_length=64)
    attachment_type: AttachmentType = "text"


class PushDeviceRegisterRequest(BaseModel):
    platform: Literal["android", "ios"]
    token: str = Field(..., min_length=8, max_length=512)
    device_model: Optional[str] = None


class InvoiceCreateRequest(BaseModel):
    order_id: Optional[str] = None
    amount_rub: int = Field(..., ge=10)
    description: Optional[str] = Field(default=None, max_length=128)
    customer_contact: str = Field(default="snab@tehnobox.ru", max_length=128)
    expires_in_hours: int = Field(default=48, ge=1, le=720)
    vehicle_label: str = Field(default="Комплект автозапчастей VIN.AI", max_length=128)
    city: str = Field(default="moskva", max_length=64)
    profile_type: ProfileType = "b2b"
    tier: CartTier = "optimum"
    items: List[Dict[str, Any]] = Field(default_factory=list)


class TenantConfigRequest(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=128)
    inn: str = Field(default="772439812011", min_length=8, max_length=16)
    ogrnip: str = Field(default="325774600123456", max_length=24)
    city: str = Field(default="moskva", max_length=64)
    b2b_markup_pct: float = Field(default=8.0, ge=0, le=100)
    b2c_markup_pct: float = Field(default=14.0, ge=0, le=100)
    min_profit_rub: int = Field(default=400, ge=0, le=50000)
    yookassa_mcp_url: Optional[str] = Field(default="https://mcp.yookassa.ru", max_length=255)
    yookassa_mcp_token: Optional[str] = Field(default=None, max_length=512)
    llm_provider: Optional[str] = Field(default=None, max_length=32)


class YooKassaMcpTestRequest(BaseModel):
    yookassa_mcp_url: Optional[str] = Field(default="https://mcp.yookassa.ru", max_length=255)
    yookassa_mcp_token: Optional[str] = Field(default=None, max_length=512)


class GarageAutoDecodeRequest(BaseModel):
    vin_or_plate: str = Field(..., min_length=4, max_length=32)
    vehicle_type: Optional[VehicleType] = None


class VehicleMileageUpdateRequest(BaseModel):
    mileage_km: int = Field(..., ge=0, le=5000000)
    work_note: Optional[str] = Field(default=None, max_length=200)
    cost_rub: int = Field(default=0, ge=0, le=5000000)


class OrderCsiRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=500)
    issue_type: Optional[Literal["none", "wrong_fitment", "defect", "late_delivery", "other"]] = None


class ReferralClaimRequest(BaseModel):
    friend_contact: str = Field(..., min_length=3, max_length=128)
    promo_code: Optional[str] = Field(default="VIN-CLUB-777", max_length=32)


class BulkQuoteRequest(BaseModel):
    lines_text: str = Field(..., min_length=2, max_length=8000)
    city: str = Field(default="moskva", max_length=64)


class MaxBotConnectRequest(BaseModel):
    bot_token: str = Field(..., min_length=8, max_length=512)
    persist_env: bool = True


class LlmRuntimeConfigRequest(BaseModel):
    provider: Literal["gigachat", "openai", "cloudru_qwen", "gemini", "yandexgpt", "deterministic"]
    model: Optional[str] = Field(default=None, max_length=128)
    api_key: Optional[str] = Field(default=None, max_length=512)
    base_url: Optional[str] = Field(default=None, max_length=255)
    gigachat_scope: Optional[str] = Field(default=None, max_length=64)
    persist_env: bool = True
