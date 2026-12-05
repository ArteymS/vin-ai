/**
 * VIN.AI Mobile REST API v1 Client (Android / iOS — React Native / Expo / TypeScript)
 * Connects directly to FastAPI `/api/v1/...` with JWT Bearer auth and `vinai://payment/callback`.
 */

export type VehicleType = "passenger" | "truck" | "lcv" | "moto";
export type ProfileType = "b2c" | "b2b";
export type PaymentMethod = "sbp" | "bank_card" | "b2b_invoice";

export interface MobileClientConfig {
  baseUrl: string;
  platform: "android" | "ios";
}

export class VinAiMobileClient {
  private baseUrl: string;
  private platform: "android" | "ios";
  private accessToken: string | null = null;

  constructor(config: MobileClientConfig) {
    this.baseUrl = config.baseUrl.replace(/\/$/, "");
    this.platform = config.platform;
  }

  setToken(token: string) {
    this.accessToken = token;
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(init.headers as Record<string, string> | undefined),
    };
    if (this.accessToken) {
      headers["Authorization"] = `Bearer ${this.accessToken}`;
    }
    const resp = await fetch(`${this.baseUrl}${path}`, { ...init, headers });
    if (!resp.ok) {
      const errText = await resp.text();
      throw new Error(`VIN.AI API ${resp.status}: ${errText}`);
    }
    return resp.json() as Promise<T>;
  }

  async authenticate(phone: string, profileType: ProfileType = "b2c") {
    const res = await this.request<{ access_token: string; unified_user_id: string }>("/auth/token", {
      method: "POST",
      body: JSON.stringify({
        phone,
        profile_type: profileType,
        channel: this.platform,
      }),
    });
    this.accessToken = res.access_token;
    return res;
  }

  async askAgent(params: {
    message: string;
    vehicleType: VehicleType;
    profileType: ProfileType;
    city?: string;
    vinOrFrame?: string;
    attachmentType?: "text" | "sts_photo" | "pts_photo" | "vin_plate" | "sto_order_photo" | "voice";
    attachmentText?: string;
  }) {
    return this.request("/agent/chat", {
      method: "POST",
      body: JSON.stringify({
        message: params.message,
        vehicle_type: params.vehicleType,
        profile_type: params.profileType,
        city: params.city || "moskva",
        vin_or_frame: params.vinOrFrame,
        attachment_type: params.attachmentType || "text",
        attachment_text: params.attachmentText,
        channel: this.platform,
      }),
    });
  }

  async createYooKassaPayment(params: {
    tier: "budget" | "optimum" | "original";
    paymentMethod: PaymentMethod;
    profileType: ProfileType;
    vehicleType: VehicleType;
    vehicleLabel: string;
    amountRub: number;
    items: Array<Record<string, unknown>>;
    city?: string;
  }) {
    return this.request("/payments/create", {
      method: "POST",
      body: JSON.stringify({
        tier: params.tier,
        payment_method: params.paymentMethod,
        profile_type: params.profileType,
        vehicle_type: params.vehicleType,
        vehicle_label: params.vehicleLabel,
        city: params.city || "moskva",
        amount_rub: params.amountRub,
        items: params.items,
        channel: this.platform,
        is_mobile: true,
        return_url: "vinai://payment/callback",
      }),
    });
  }

  async getPaymentStatus(paymentId: string) {
    return this.request(`/payments/${encodeURIComponent(paymentId)}/status`);
  }

  async listGarageVehicles() {
    return this.request("/garage/vehicles");
  }

  async listOrders() {
    return this.request("/orders");
  }
}
