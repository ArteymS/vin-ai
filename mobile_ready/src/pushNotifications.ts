/**
 * Mobile Push Notifications interface (FCM for Android, APNs for iOS).
 */

export interface PushRegistrationPayload {
  platform: "android" | "ios";
  token: string;
  deviceModel?: string;
}

export async function registerPushToken(
  apiBaseUrl: string,
  jwtToken: string,
  payload: PushRegistrationPayload
): Promise<{ id: string; platform: string; status: string }> {
  const res = await fetch(`${apiBaseUrl.replace(/\/$/, "")}/auth/push/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${jwtToken}`,
    },
    body: JSON.stringify({
      platform: payload.platform,
      token: payload.token,
      device_model: payload.deviceModel,
    }),
  });
  if (!res.ok) {
    throw new Error(`Push registration failed: ${res.status}`);
  }
  return res.json();
}
