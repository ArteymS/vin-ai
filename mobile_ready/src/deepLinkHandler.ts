import type { VinAiMobileClient } from "./apiClient";

export interface DeepLinkPaymentParams {
  orderId: string | null;
  paymentId: string | null;
}

/**
 * Parses `vinai://payment/callback?order_id=...&payment_id=...` after returning from YooKassa / SBP bank app.
 */
export function parsePaymentDeepLink(url: string): DeepLinkPaymentParams | null {
  try {
    if (!url.startsWith("vinai://payment/callback")) {
      return null;
    }
    const queryPart = url.split("?")[1] || "";
    const params = new URLSearchParams(queryPart);
    return {
      orderId: params.get("order_id"),
      paymentId: params.get("payment_id"),
    };
  } catch {
    return null;
  }
}

export async function handlePaymentCallbackUrl(
  url: string,
  client: VinAiMobileClient
): Promise<{ handled: boolean; orderId: string | null; paymentStatus?: unknown }> {
  const parsed = parsePaymentDeepLink(url);
  if (!parsed) {
    return { handled: false, orderId: null };
  }
  if (!parsed.paymentId) {
    return { handled: true, orderId: parsed.orderId };
  }
  const status = await client.getPaymentStatus(parsed.paymentId);
  return {
    handled: true,
    orderId: parsed.orderId,
    paymentStatus: status,
  };
}
