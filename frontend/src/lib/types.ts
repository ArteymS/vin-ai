export type VehicleType = "passenger" | "truck" | "lcv" | "moto";
export type ProfileType = "b2c" | "b2b";
export type CartTier = "contract" | "budget" | "optimum" | "original";
export type AttachmentType =
  | "text"
  | "sts_photo"
  | "pts_photo"
  | "vin_plate"
  | "part_photo"
  | "sto_order_photo"
  | "voice";
export type PaymentMethodType = "sbp" | "bank_card" | "b2b_invoice" | "installments";

export interface MCPTraceStep {
  step: number;
  server_name: string;
  tool_name: string;
  transport: string;
  latency_ms: number;
  fallback_used: boolean;
  autonomous_decision?: string | null;
  arguments: Record<string, unknown>;
  result_summary: string;
  result: Record<string, unknown>;
}

export interface CartItemLine {
  name: string;
  brand: string;
  article: string;
  oem_number: string;
  qty: number;
  unit_price_rub: number;
  line_total_rub: number;
  supplier: string;
  stock_qty: number;
  delivery_hours: number;
  is_deficit: boolean;
  autonomous_note?: string | null;
  is_upsell: boolean;
}

export interface CartBundle {
  tier: CartTier;
  title: string;
  subtitle: string;
  badge: string;
  recommended: boolean;
  warranty: string;
  profile_type: ProfileType;
  pricing_mode_label: string;
  subtotal_rub: number;
  bundle_discount_rub: number;
  delivery_cost_rub: number;
  total_rub: number;
  vat_rate_pct?: number;
  vat_amount_rub?: number;
  labor_hours?: number;
  labor_estimate_rub?: number;
  core_rebate_rub?: number;
  core_eligible_label?: string | null;
  oes_advisor?: {
    conveyor_supplier: string;
    savings_rub: number;
    savings_pct: number;
    sto_defect_rate_pct: number;
    summary: string;
  } | null;
  installments_per_part_rub?: number | null;
  installments_label?: string | null;
  delivery_method: string;
  delivery_eta: string;
  delivery_hours: number;
  stock_status: string;
  stock_label: string;
  total_weight_kg: number;
  is_oversized_cargo: boolean;
  edo_available: boolean;
  unit_economics?: {
    wholesale_cost_rub: number;
    vat_5_rub: number;
    seller_delivery_subsidy_rub: number;
    acquiring_card_rub: number;
    acquiring_sbp_rub: number;
    usn_dr_tax_rub: number;
    net_profit_card_rub: number;
    net_profit_sbp_rub: number;
    net_margin_card_pct: number;
    net_margin_sbp_pct: number;
    min_profit_floor_rub: number;
    profit_guard_applied: boolean;
    profit_guard_note: string;
    is_profitable: boolean;
  };
  competitor_benchmark?: {
    market_avg_rub: number;
    market_min_rub: number;
    vs_market_pct: number;
    position_label: string;
    competitors: Array<{ name: string; price_rub: number; delivery_days: string; delta_pct: number }>;
  };
  delivery_options?: DeliveryOption[];
  items: CartItemLine[];
}

export interface DeliveryOption {
  id: string;
  carrier_name: string;
  mode_label: string;
  available: boolean;
  unavailable_reason?: string | null;
  carrier_base_rub: number;
  handling_fee_rub: number;
  client_price_rub: number;
  seller_subsidy_rub: number;
  eta_label: string;
  max_weight_kg: number;
  max_dims_note: string;
  api_source: string;
  badge: string;
  recommended: boolean;
}

export interface DecodedVehicle {
  vin?: string | null;
  frame?: string | null;
  plate?: string | null;
  normalized_plate?: string | null;
  region_name?: string | null;
  vehicle_type: VehicleType;
  brand: string;
  model: string;
  year: number;
  engine?: string | null;
  wheel_formula?: string | null;
  axle_system?: string | null;
  brake_system?: string | null;
  catalog_source?: string | null;
  confidence?: number;
}

export interface AutonomousReplacement {
  part_name: string;
  original_oem: string;
  original_brand: string;
  replacement_brand: string;
  replacement_article: string;
  supplier: string;
  new_delivery_hours: number;
  hours_saved: number;
  reason: string;
}

export interface AutonomousUpsell {
  key: string;
  name: string;
  brand: string;
  article: string;
  qty: number;
  price_rub: number;
  reason: string;
}

export interface CatalogVariantOffer {
  variant_id: string;
  tier: CartTier;
  tier_label: string;
  brand: string;
  article: string;
  oem_number: string;
  supplier: string;
  warehouse_city: string;
  unit_price_rub: number;
  line_total_rub: number;
  wholesale_price_rub: number;
  stock_qty: number;
  delivery_hours: number;
  in_stock_today: boolean;
  is_deficit: boolean;
  reliability_score: number;
  note?: string | null;
}

export interface CatalogOfferGroup {
  key: string;
  name: string;
  oem_number: string;
  qty: number;
  weight_kg: number;
  variants: CatalogVariantOffer[];
}

export interface Obd2Diagnostic {
  code: string;
  title: string;
  system: string;
  causes: Array<{ part: string; probability_pct: number }>;
  search_keywords?: string[];
}

export interface EngineeringSpecs {
  vehicle_key: string;
  engine_label: string;
  oil_capacity_l: number;
  oil_viscosity: string;
  oem_tire_sizes?: string;
  battery_spec?: string;
  canister_advice: string;
  needs_extra_liter: boolean;
  drain_plug_torque_nm: string;
  wheel_torque_nm: string;
  caliper_torque_nm: string;
  required_tools: string[];
}

export interface MileageAdvisor {
  vehicle_key: string;
  engine_label?: string;
  reference_mileage_km: number;
  checkpoints: Array<{
    title: string;
    interval: string;
    risk_level: string;
    why: string;
    quick_query: string;
  }>;
}

export interface FitmentClarification {
  confirmed: boolean;
  question: string;
  selected_option?: string | null;
  options: string[];
}

export interface AgentChatResponse {
  session_id: string;
  unified_user_id: string;
  channel: string;
  assistant_message: string;
  decoded_vehicle: DecodedVehicle;
  autonomous_replacements: AutonomousReplacement[];
  autonomous_upsells: AutonomousUpsell[];
  carts: CartBundle[];
  all_offers_catalog?: CatalogOfferGroup[];
  mcp_trace: MCPTraceStep[];
  human_in_the_loop_required: boolean;
  obd2_diagnostics?: Obd2Diagnostic[];
  engineering_specs?: EngineeringSpecs | null;
  fitment_clarification?: FitmentClarification | null;
  mileage_advisor?: MileageAdvisor | null;
  context_inherited?: boolean;
  previous_query?: string | null;
  llm_meta?: {
    provider: string;
    model: string;
    used_live_llm: boolean;
    intent: string;
    reasoning: string;
    planned_tools: string[];
  } | null;
  payment_analytics?: {
    payments_summary: {
      source?: string;
      period_days?: number;
      total_count: number;
      succeeded_count: number;
      pending_count: number;
      waiting_for_capture_count: number;
      canceled_count?: number;
      refunded_count?: number;
      total_succeeded_rub: number;
      pending_rub: number;
      hold_rub?: number;
      sbp_share_pct: number;
    };
    payments: Array<{
      payment_id: string;
      order_id: string;
      status: string;
      payment_method: string;
      amount_rub: number;
      description: string;
      created_at: string;
    }>;
    refunds_summary?: {
      source?: string;
      total_count: number;
      total_refunded_rub: number;
    };
    refunds?: Array<{
      refund_id: string;
      payment_id: string;
      status: string;
      amount_rub: number;
      reason: string;
      created_at: string;
    }>;
    checked_payment?: Record<string, unknown> | null;
    pending_invoices?: Array<{
      payment_id: string;
      order_id: string;
      vehicle_label?: string;
      amount_rub: number;
      payment_method: string;
      status: string;
      confirmation_url?: string | null;
      channel?: string;
      created_at: string;
    }>;
  } | null;
  hitl_action?: {
    type: string;
    title: string;
    description: string;
    payment_id?: string;
    order_id?: string;
    amount_rub?: number;
    reason?: string;
    tier?: string;
    vehicle_label?: string;
    items?: Array<Record<string, unknown>>;
    confirmation_url?: string | null;
    requires_confirmation: boolean;
  } | null;
}

export interface MaintenanceForecast {
  interval_km: number;
  last_service_km: number;
  next_service_km: number;
  remaining_km: number;
  wear_pct: number;
  urgency: "ok" | "soon" | "overdue";
  recommended_kit: string;
  estimated_kit_rub: number;
}

export interface GarageVehicle {
  id: string;
  unified_user_id: string;
  vehicle_type: VehicleType;
  brand: string;
  model: string;
  year: number;
  vin_or_frame: string;
  plate?: string | null;
  engine?: string | null;
  axle_system?: string | null;
  mileage_km: number;
  fleet_name?: string | null;
  history: Array<{ date: string; mileage_km: number; work: string; cost_rub: number }>;
  maintenance_forecast?: MaintenanceForecast;
}

export interface OrderCsiReview {
  order_id: string;
  rating: number;
  comment?: string | null;
  issue_type?: string | null;
  escalated?: number;
  bonus_awarded_rub?: number;
  created_at?: string;
}

export interface OrderRecord {
  id: string;
  unified_user_id: string;
  channel: string;
  profile_type: ProfileType;
  vehicle_type: VehicleType;
  vehicle_label: string;
  city: string;
  cart_tier: string;
  items: Array<{ name: string; article: string; qty: number; unit_price_rub: number }>;
  total_rub: number;
  delivery_method: string;
  delivery_eta: string;
  delivery_status: string;
  payment_id?: string | null;
  payment_method: string;
  payment_status: string;
  confirmation_url?: string | null;
  vin_fitment_guaranteed?: boolean;
  csi_review?: OrderCsiReview | null;
  edo_doc_number?: string | null;
  tracking_code?: string | null;
  created_at: string;
}

export interface LoyaltySummary {
  unified_user_id: string;
  balance_points: number;
  cashback_pct: number;
  max_redeem_pct: number;
  tier_label: string;
  referral_code?: string;
  referral_bonus_points?: number;
  referrals_count?: number;
  history: Array<{
    id: string;
    order_id?: string | null;
    delta_points: number;
    reason: string;
    created_at: string;
  }>;
}

export interface StoreCartItem {
  id: string;
  name: string;
  brand: string;
  article: string;
  oem_number: string;
  qty: number;
  unit_price_rub: number;
  supplier: string;
  delivery_hours: number;
  vehicle_label?: string;
}

export interface AntiCounterfeitResult {
  brand: string;
  article: string;
  verdict: "authentic" | "suspicious" | "counterfeit_risk";
  risk_score: number;
  confidence_pct: number;
  chestny_znak_status: string;
  checks: Array<{ title: string; status: string; detail: string }>;
  recommendation: string;
  neural_expert_comment?: string | null;
}

export interface StoPaymentLinkPublic {
  link_id: string;
  order_id: string;
  payment_id: string;
  sto_company_name: string;
  client_name: string;
  client_phone: string;
  vehicle_label: string;
  labor_cost_rub: number;
  client_total_rub: number;
  items: Array<{
    name: string;
    brand: string;
    article: string;
    qty: number;
    unit_price_rub: number;
    line_total_rub: number;
    dvi_status?: "critical" | "recommended";
    dvi_note?: string;
    selected?: boolean;
  }>;
  sbp_qr_data?: string | null;
  confirmation_url?: string | null;
  installments_per_part_rub: number;
  status: string;
}

export interface AutopaySubscription {
  id: string;
  unified_user_id: string;
  vehicle_label: string;
  vin_or_frame: string;
  title: string;
  interval_days: number;
  amount_rub: number;
  payment_method_id: string;
  items: Array<{ name: string; article: string; qty: number; unit_price_rub: number }>;
  status: string;
  next_charge_at: string;
  last_order_id?: string | null;
}
