"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Award,
  CalendarClock,
  CheckCircle2,
  CreditCard,
  ExternalLink,
  FileSpreadsheet,
  FileText,
  Loader2,
  Lock,
  MapPin,
  QrCode,
  RefreshCw,
  Repeat,
  Recycle,
  ShieldCheck,
  Truck,
  Unlock,
  Wrench,
  X,
} from "lucide-react";
import type {
  CartBundle,
  DecodedVehicle,
  DeliveryOption,
  LoyaltySummary,
  PaymentMethodType,
  ProfileType,
  VehicleType,
} from "@/lib/types";
import { QrMatrix } from "./QrMatrix";

interface YooKassaCheckoutModalProps {
  cart: CartBundle;
  vehicle: DecodedVehicle | null;
  vehicleType: VehicleType;
  profileType: ProfileType;
  city: string;
  initialBookStoInstall?: boolean;
  onPaymentCreated?: () => void;
  onClose: () => void;
}

interface InstallmentsScheduleRow {
  part: number;
  when: string;
  amount_rub: number;
  status: string;
}

interface PaymentResultState {
  orderId: string;
  paymentId: string;
  status: string;
  paymentMethod: PaymentMethodType;
  twoStage: boolean;
  sbpQrData?: string | null;
  confirmationUrl?: string | null;
  b2bInvoiceNumber?: string | null;
  savedPaymentMethodId?: string | null;
  installmentsPlan?: {
    provider: string;
    parts_count: number;
    per_part_rub: number;
    overpayment_rub: number;
    schedule: InstallmentsScheduleRow[];
  } | null;
  reservationNote?: string | null;
  mode?: string;
  transport?: string;
  receiptItemsCount: number;
}

export function YooKassaCheckoutModal({
  cart,
  vehicle,
  vehicleType,
  profileType,
  city,
  initialBookStoInstall = false,
  onPaymentCreated,
  onClose,
}: YooKassaCheckoutModalProps) {
  const [method, setMethod] = useState<PaymentMethodType>(
    profileType === "b2b" ? "b2b_invoice" : "sbp"
  );
  const [twoStage, setTwoStage] = useState<boolean>(false);
  const [saveForAutopay, setSaveForAutopay] = useState<boolean>(false);
  const [autopayDays, setAutopayDays] = useState<number>(90);
  const [contact, setContact] = useState(
    profileType === "b2b" ? "snab@tehnobox.ru" : "+79991234567"
  );
  const [inn, setInn] = useState("7724398120");
  const [loading, setLoading] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [paymentState, setPaymentState] = useState<PaymentResultState | null>(null);
  const [deliveryAddress, setDeliveryAddress] = useState("");
  const [postalCode, setPostalCode] = useState("");
  const [deliveryOptions, setDeliveryOptions] = useState<DeliveryOption[]>(
    cart.delivery_options || []
  );
  const [selectedCarrierId, setSelectedCarrierId] = useState<string>(
    () =>
      cart.delivery_options?.find((o) => o.available && o.recommended)?.id ||
      cart.delivery_options?.find((o) => o.available)?.id ||
      "pickup"
  );
  const [deliveryLoading, setDeliveryLoading] = useState(false);
  const [loyaltyBalance, setLoyaltyBalance] = useState<number>(0);
  const [useBonusPoints, setUseBonusPoints] = useState<boolean>(false);
  const [bookStoInstall, setBookStoInstall] = useState<boolean>(Boolean(initialBookStoInstall));
  const [partnerSto, setPartnerSto] = useState<string>("СТО «ТехноБокс-Юг» · 1.8 км");
  const [stoSlot, setStoSlot] = useState<string>("Сегодня 18:30");
  const [coreTradeInSelected, setCoreTradeInSelected] = useState<boolean>(false);
  const [coreClaimBusy, setCoreClaimBusy] = useState<boolean>(false);
  const [coreClaimResult, setCoreClaimResult] = useState<{
    return_pass_code: string;
    rebate_amount_rub: number;
    handover_instructions: string;
  } | null>(null);

  const vehicleLabel = vehicle
    ? `${vehicle.brand} ${vehicle.model} (${vehicle.year})`
    : "Автомобиль из подбора VIN.AI";

  const partsTotalRub = Math.max(100, cart.total_rub - (cart.delivery_cost_rub || 0));
  const selectedCarrier =
    deliveryOptions.find((o) => o.id === selectedCarrierId && o.available) ||
    deliveryOptions.find((o) => o.available) ||
    null;
  const activeDeliveryCostRub = selectedCarrier
    ? selectedCarrier.client_price_rub
    : cart.delivery_cost_rub || 0;
  const laborCostUnit = cart.labor_estimate_rub || 2400;
  const stoInstallCostRub = profileType === "b2c" && bookStoInstall ? laborCostUnit : 0;
  const baseTotalRub = partsTotalRub + activeDeliveryCostRub + stoInstallCostRub;
  const maxRedeemRub = Math.min(loyaltyBalance, Math.floor(baseTotalRub * 0.15));
  const appliedBonusRub = useBonusPoints ? maxRedeemRub : 0;
  const activeTotalRub = Math.max(100, baseTotalRub - appliedBonusRub);
  const expectedCashbackPoints = Math.max(10, Math.round(activeTotalRub * 0.05));
  const activeVatRub = Math.round((activeTotalRub * (cart.vat_rate_pct ?? 5)) / 105);
  const activeDeliveryMethod = selectedCarrier
    ? `${selectedCarrier.carrier_name} · ${selectedCarrier.mode_label}`
    : cart.delivery_method;
  const activeDeliveryEta = selectedCarrier ? selectedCarrier.eta_label : cart.delivery_eta;

  const isTwoStageApplicable = method === "sbp" || method === "bank_card";
  const perPartRub = Math.round(activeTotalRub / 4);

  async function refreshDeliveryQuotes() {
    setDeliveryLoading(true);
    try {
      const res = await fetch("/api/v1/delivery/quote", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          city,
          address: deliveryAddress,
          postal_code: postalCode.trim() || undefined,
          weight_kg: Math.max(0.5, cart.total_weight_kg || 3.5),
          length_cm: cart.is_oversized_cargo ? 110 : 40,
          width_cm: cart.is_oversized_cargo ? 60 : 30,
          height_cm: cart.is_oversized_cargo ? 45 : 20,
          cart_total_rub: partsTotalRub,
          profile_type: profileType,
          vehicle_type: vehicleType,
          is_oversized: cart.is_oversized_cargo,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        const opts: DeliveryOption[] = data.options || [];
        setDeliveryOptions(opts);
        if (!opts.some((o) => o.id === selectedCarrierId && o.available)) {
          const fallback = opts.find((o) => o.available && o.recommended) || opts.find((o) => o.available);
          if (fallback) setSelectedCarrierId(fallback.id);
        }
      }
    } finally {
      setDeliveryLoading(false);
    }
  }

  useEffect(() => {
    if (!cart.delivery_options || cart.delivery_options.length === 0) {
      void refreshDeliveryQuotes();
    }
    fetch("/api/v1/garage/loyalty")
      .then((r) => (r.ok ? r.json() : null))
      .then((d: LoyaltySummary | null) => {
        if (d && typeof d.balance_points === "number") {
          setLoyaltyBalance(d.balance_points);
        }
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleCreatePayment() {
    setLoading(true);
    setError(null);
    try {
      const finalItems = stoInstallCostRub > 0
        ? [
            ...cart.items,
            {
              name: `Установка в ${partnerSto} (${stoSlot})`,
              brand: "VIN.AI Сервис",
              article: "STO-INSTALL-1Y",
              oem_number: "STO-BOOKING",
              qty: 1,
              unit_price_rub: stoInstallCostRub,
              line_total_rub: stoInstallCostRub,
              supplier: partnerSto,
              stock_qty: 99,
              delivery_hours: 1,
              is_deficit: false,
              is_upsell: true,
            },
          ]
        : cart.items;
      const res = await fetch("/api/v1/payments/create", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tier: cart.tier,
          payment_method: method,
          profile_type: profileType,
          vehicle_type: vehicleType,
          vehicle_label: vehicleLabel,
          city,
          delivery_method: stoInstallCostRub > 0 ? `${partnerSto} · запись ${stoSlot}` : activeDeliveryMethod,
          delivery_eta: stoInstallCostRub > 0 ? stoSlot : activeDeliveryEta,
          amount_rub: activeTotalRub,
          items: finalItems,
          customer_contact: contact,
          inn: method === "b2b_invoice" ? inn : undefined,
          channel: "web",
          two_stage: isTwoStageApplicable && twoStage,
          save_payment_method: saveForAutopay,
          autopay_interval_days: saveForAutopay ? autopayDays : undefined,
          bonus_points_used: appliedBonusRub,
          core_tradein_selected: coreTradeInSelected && (cart.core_rebate_rub || 0) > 0,
          core_rebate_rub: coreTradeInSelected ? cart.core_rebate_rub || 0 : 0,
        }),
      });
      if (!res.ok) {
        throw new Error(`Ошибка создания платежа (${res.status})`);
      }
      const data = await res.json();
      onPaymentCreated?.();
      setPaymentState({
        orderId: data.order.id,
        paymentId: data.payment.payment_id,
        status: data.payment.status,
        paymentMethod: method,
        twoStage: Boolean(data.payment.two_stage),
        sbpQrData: data.payment.sbp_qr_data,
        confirmationUrl: data.payment.confirmation_url,
        b2bInvoiceNumber: data.payment.b2b_invoice_number,
        savedPaymentMethodId: data.payment.saved_payment_method_id,
        installmentsPlan: data.payment.installments_plan,
        mode: data.payment.mode,
        transport: data.mcp_call?.transport,
        receiptItemsCount: data.payment.receipt_54fz?.items?.length || cart.items.length,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Сбой подключения к ЮKassa MCP");
    } finally {
      setLoading(false);
    }
  }

  async function handleReserveAndCapture(simulateOutOfStock: boolean) {
    if (!paymentState) return;
    setActionBusy(true);
    setError(null);
    try {
      const res = await fetch(
        `/api/v1/payments/${encodeURIComponent(
          paymentState.paymentId
        )}/reserve-and-capture?simulate_out_of_stock=${simulateOutOfStock ? "true" : "false"}`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error("Не удалось выполнить резерв/списание");
      const data = await res.json();
      setPaymentState({
        ...paymentState,
        status: data.new_status,
        reservationNote: data.reservation?.reason,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка двухстадийного списания");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleCheckLiveMcpStatus() {
    if (!paymentState) return;
    setActionBusy(true);
    setError(null);
    try {
      const res = await fetch(
        `/api/v1/payments/${encodeURIComponent(paymentState.paymentId)}/status`
      );
      if (!res.ok) throw new Error(`Ошибка проверки статуса (${res.status})`);
      const data = await res.json();
      setPaymentState({
        ...paymentState,
        status: data.status || paymentState.status,
        confirmationUrl: data.confirmation_url || paymentState.confirmationUrl,
        mode: data.mode || paymentState.mode,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка опроса ЮKassa MCP");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleSimulateWebhook() {
    if (!paymentState) return;
    setActionBusy(true);
    setError(null);
    try {
      const res = await fetch(
        `/api/v1/payments/${encodeURIComponent(paymentState.paymentId)}/simulate-webhook?event=payment.succeeded`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error("Не удалось подтвердить webhook");
      setPaymentState({ ...paymentState, status: "succeeded" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка webhook");
    } finally {
      setActionBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="relative max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-subtle bg-[#111C33] p-5 shadow-2xl sm:p-6">
        <button
          type="button"
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-vin-muted hover:bg-[#162442] hover:text-vin-text"
          aria-label="Закрыть"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-4 flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-500/15 text-vin-accent-bright">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-vin-text">Оплата через ЮKassa MCP</h3>
            <p className="text-xs text-vin-muted">
              Human-in-the-Loop · Корзина «{cart.title}» · {vehicleLabel}
            </p>
          </div>
        </div>

        {!paymentState ? (
          <div className="space-y-4">
            <div className="rounded-xl border border-subtle bg-[#162442] p-3.5">
              <div className="flex items-center justify-between text-sm">
                <span className="text-vin-muted">К оплате ({cart.items.length} поз. + доставка):</span>
                <span className="text-xl font-bold text-vin-text">
                  {activeTotalRub.toLocaleString("ru-RU")} ₽
                </span>
              </div>
              <p className="mt-1 text-xs text-vin-muted">
                Доставка ({activeDeliveryCostRub === 0 ? "Бесплатно" : `${activeDeliveryCostRub} ₽`}): {activeDeliveryMethod} · {activeDeliveryEta}
              </p>
              <p className="mt-0.5 text-[11px] text-sky-300">
                В т.ч. НДС {cart.vat_rate_pct ?? 5}%:{" "}
                {activeVatRub.toLocaleString("ru-RU")} ₽ · Чек 54-ФЗ (УСН Д−Р, vat_code=7)
              </p>
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-subtle/60 pt-2 text-[11px]">
                <span className="text-emerald-300">
                  ✓ 100% VIN-гарантия совместимости · Возврат в 1 клик через ЮKassa MCP
                </span>
                <span className="font-semibold text-amber-300">
                  +{expectedCashbackPoints} Баллов Гаража после оплаты
                </span>
              </div>
            </div>

            {profileType === "b2c" ? (
              <div className="rounded-xl border border-sky-400/30 bg-[#0A1120]/70 p-3 text-xs space-y-2">
                <label className="flex cursor-pointer items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={bookStoInstall}
                      onChange={(e) => setBookStoInstall(e.target.checked)}
                      className="accent-sky-400"
                    />
                    <div>
                      <div className="flex items-center gap-1.5 font-semibold text-vin-text">
                        <Wrench className="h-3.5 w-3.5 text-sky-400" />
                        <span>Деталь + установка в партнёрском СТО (под ключ)</span>
                      </div>
                      <div className="text-[10px] text-vin-muted">
                        Норматив ~{cart.labor_hours || 1.0} н/ч · доставим деталь в бокс к вашему приезду (гарантия 1 год)
                      </div>
                    </div>
                  </div>
                  <span className="shrink-0 font-bold text-sky-300">
                    +{laborCostUnit.toLocaleString("ru-RU")} ₽
                  </span>
                </label>

                {bookStoInstall ? (
                  <div className="grid gap-2 pt-1 sm:grid-cols-2">
                    <select
                      value={partnerSto}
                      onChange={(e) => setPartnerSto(e.target.value)}
                      className="rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-[11px] text-vin-text"
                    >
                      <option value="СТО «ТехноБокс-Юг» · 1.8 км">СТО «ТехноБокс-Юг» · 1.8 км</option>
                      <option value="Бокс «АвтоМастер Про» · 3.1 км">Бокс «АвтоМастер Про» · 3.1 км</option>
                      <option value="Фирменный пост VIN.AI Сервис">Фирменный пост VIN.AI Сервис</option>
                    </select>
                    <select
                      value={stoSlot}
                      onChange={(e) => setStoSlot(e.target.value)}
                      className="rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-[11px] text-vin-text"
                    >
                      <option value="Сегодня 18:30">Сегодня 18:30</option>
                      <option value="Завтра 10:00">Завтра 10:00</option>
                      <option value="Завтра 14:30">Завтра 14:30</option>
                    </select>
                  </div>
                ) : null}
              </div>
            ) : null}

            {(cart.core_rebate_rub || 0) > 0 ? (
              <label className="flex cursor-pointer items-center justify-between gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs">
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={coreTradeInSelected}
                    onChange={(e) => setCoreTradeInSelected(e.target.checked)}
                    className="accent-emerald-400"
                  />
                  <div>
                    <div className="flex items-center gap-1.5 font-semibold text-emerald-200">
                      <Recycle className="h-3.5 w-3.5 text-emerald-400" />
                      <span>Core Trade-In · Сдам старый узел / диски</span>
                    </div>
                    <div className="text-[10px] text-emerald-100/80">
                      {cart.core_eligible_label || "После приёмки старого агрегата возврат залога придёт через ЮKassa MCP"}
                    </div>
                  </div>
                </div>
                <span className="shrink-0 font-bold text-emerald-300">
                  −{(cart.core_rebate_rub || 0).toLocaleString("ru-RU")} ₽
                </span>
              </label>
            ) : null}

            {loyaltyBalance > 0 && maxRedeemRub > 0 ? (
              <label className="flex cursor-pointer items-center justify-between gap-2 rounded-xl border border-amber-400/35 bg-amber-500/10 p-3 text-xs">
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={useBonusPoints}
                    onChange={(e) => setUseBonusPoints(e.target.checked)}
                    className="accent-amber-400"
                  />
                  <div>
                    <div className="flex items-center gap-1 font-semibold text-amber-200">
                      <Award className="h-3.5 w-3.5" />
                      <span>Списать Баллы Гаража (доступно {loyaltyBalance.toLocaleString("ru-RU")} ₽)</span>
                    </div>
                    <div className="text-[10px] text-amber-100/80">
                      Скидка до 15% на этот заказ: −{maxRedeemRub.toLocaleString("ru-RU")} ₽
                    </div>
                  </div>
                </div>
                <span className="shrink-0 font-bold text-amber-300">
                  −{maxRedeemRub.toLocaleString("ru-RU")} ₽
                </span>
              </label>
            ) : null}

            {/* Multi-Carrier Delivery Selector */}
            <div className="space-y-2 rounded-xl border border-subtle bg-[#0A1120]/70 p-3">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-xs font-semibold text-vin-text">
                  <Truck className="h-3.5 w-3.5 text-vin-accent-bright" />
                  Выбор службы доставки ({cart.total_weight_kg} кг)
                </span>
                <span className="text-[10px] text-sky-300">Тариф API + 50 ₽ сервис</span>
              </div>

              <div className="flex flex-wrap gap-1.5">
                <div className="relative flex-1 min-w-[170px]">
                  <MapPin className="pointer-events-none absolute left-2 top-2 h-3.5 w-3.5 text-vin-muted" />
                  <input
                    value={deliveryAddress}
                    onChange={(e) => setDeliveryAddress(e.target.value)}
                    placeholder="Улица, дом или СТО..."
                    className="w-full rounded-lg border border-subtle bg-[#111C33] py-1.5 pl-7 pr-2 text-xs text-vin-text placeholder:text-slate-500"
                  />
                </div>
                <input
                  value={postalCode}
                  onChange={(e) => setPostalCode(e.target.value)}
                  placeholder="Индекс (Почта)"
                  maxLength={6}
                  className="w-28 rounded-lg border border-subtle bg-[#111C33] px-2 py-1.5 text-xs text-vin-text placeholder:text-slate-500"
                />
                <button
                  type="button"
                  disabled={deliveryLoading}
                  onClick={() => void refreshDeliveryQuotes()}
                  className="rounded-lg border border-sky-400/40 bg-sky-500/15 px-2.5 py-1.5 text-[11px] font-semibold text-sky-300 hover:bg-sky-500/25 disabled:opacity-60"
                >
                  {deliveryLoading ? "..." : "Пересчитать"}
                </button>
              </div>

              <div className="grid max-h-44 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-2">
                {deliveryOptions.map((opt) => {
                  const selected = selectedCarrier?.id === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      disabled={!opt.available}
                      onClick={() => setSelectedCarrierId(opt.id)}
                      className={`rounded-lg border p-2 text-left text-[11px] transition ${
                        !opt.available
                          ? "cursor-not-allowed border-subtle/50 bg-[#0A1120]/40 opacity-50"
                          : selected
                          ? "border-sky-400 bg-sky-500/15 text-vin-text"
                          : "border-subtle bg-[#111C33] text-vin-muted hover:border-sky-400/50 hover:text-vin-text"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1 font-semibold text-vin-text">
                        <span className="truncate">{opt.carrier_name}</span>
                        <span className="shrink-0 text-emerald-300">
                          {opt.available
                            ? opt.client_price_rub === 0
                              ? "0 ₽"
                              : `${opt.client_price_rub} ₽`
                            : "—"}
                        </span>
                      </div>
                      <div className="mt-0.5 truncate text-[10px] text-vin-muted">
                        {opt.available ? `${opt.eta_label} · ${opt.badge}` : opt.unavailable_reason}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-vin-muted">
                Способ оплаты ЮKassa
              </label>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <button
                  type="button"
                  onClick={() => setMethod("sbp")}
                  className={`flex flex-col items-center gap-1 rounded-xl border p-2.5 text-xs font-medium transition ${
                    method === "sbp"
                      ? "border-sky-400 bg-sky-500/15 text-vin-text"
                      : "border-subtle bg-[#0A1120] text-vin-muted hover:text-vin-text"
                  }`}
                >
                  <QrCode className="h-4 w-4 text-vin-accent-bright" />
                  <span>СБП QR</span>
                </button>
                <button
                  type="button"
                  onClick={() => setMethod("bank_card")}
                  className={`flex flex-col items-center gap-1 rounded-xl border p-2.5 text-xs font-medium transition ${
                    method === "bank_card"
                      ? "border-sky-400 bg-sky-500/15 text-vin-text"
                      : "border-subtle bg-[#0A1120] text-vin-muted hover:text-vin-text"
                  }`}
                >
                  <CreditCard className="h-4 w-4 text-vin-accent-bright" />
                  <span>Карта РФ</span>
                </button>
                <button
                  type="button"
                  onClick={() => setMethod("installments")}
                  className={`flex flex-col items-center gap-1 rounded-xl border p-2.5 text-xs font-medium transition ${
                    method === "installments"
                      ? "border-sky-400 bg-sky-500/15 text-vin-text"
                      : "border-subtle bg-[#0A1120] text-vin-muted hover:text-vin-text"
                  }`}
                >
                  <CalendarClock className="h-4 w-4 text-emerald-400" />
                  <span>По частям</span>
                </button>
                <button
                  type="button"
                  onClick={() => setMethod("b2b_invoice")}
                  className={`flex flex-col items-center gap-1 rounded-xl border p-2.5 text-xs font-medium transition ${
                    method === "b2b_invoice"
                      ? "border-sky-400 bg-sky-500/15 text-vin-text"
                      : "border-subtle bg-[#0A1120] text-vin-muted hover:text-vin-text"
                  }`}
                >
                  <FileSpreadsheet className="h-4 w-4 text-vin-accent-bright" />
                  <span>B2B-счёт ЭДО</span>
                </button>
              </div>
            </div>

            {method === "installments" ? (
              <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs">
                <div className="font-bold text-emerald-300">
                  ЮKassa · По частям: 4 × {perPartRub.toLocaleString("ru-RU")} ₽ (0% переплаты)
                </div>
                <div className="mt-1.5 grid grid-cols-4 gap-1.5 text-[11px] text-emerald-100/90">
                  <div className="rounded bg-[#0A1120]/70 p-1.5">Сегодня<br /><b>{perPartRub.toLocaleString("ru-RU")} ₽</b></div>
                  <div className="rounded bg-[#0A1120]/70 p-1.5">+2 нед.<br /><b>{perPartRub.toLocaleString("ru-RU")} ₽</b></div>
                  <div className="rounded bg-[#0A1120]/70 p-1.5">+4 нед.<br /><b>{perPartRub.toLocaleString("ru-RU")} ₽</b></div>
                  <div className="rounded bg-[#0A1120]/70 p-1.5">+6 нед.<br /><b>{perPartRub.toLocaleString("ru-RU")} ₽</b></div>
                </div>
              </div>
            ) : null}

            {/* Two-stage hold & Autopay options */}
            <div className="space-y-2 rounded-xl border border-subtle bg-[#0A1120]/70 p-3 text-xs">
              {isTwoStageApplicable ? (
                <label className="flex cursor-pointer items-start gap-2.5">
                  <input
                    type="checkbox"
                    checked={twoStage}
                    onChange={(e) => setTwoStage(e.target.checked)}
                    className="mt-0.5 accent-sky-400"
                  />
                  <div>
                    <div className="font-semibold text-vin-text">
                      Двухстадийная оплата (холд до резерва склада · <code className="font-mono text-sky-300">capture: false</code>)
                    </div>
                    <div className="text-[11px] text-vin-muted">
                      Деньги замораживаются, пока склад не подтвердит наличие. При отказе склада — мгновенная разморозка без возврата 3 дня.
                    </div>
                  </div>
                </label>
              ) : null}

              <label className="flex cursor-pointer items-start gap-2.5 pt-1">
                <input
                  type="checkbox"
                  checked={saveForAutopay}
                  onChange={(e) => setSaveForAutopay(e.target.checked)}
                  className="mt-0.5 accent-sky-400"
                />
                <div className="flex-1">
                  <div className="flex items-center gap-1.5 font-semibold text-vin-text">
                    <Repeat className="h-3.5 w-3.5 text-sky-400" />
                    <span>Подключить автоподписку ЮKassa на регулярное ТО</span>
                  </div>
                  {saveForAutopay ? (
                    <div className="mt-1.5 flex items-center gap-2 text-[11px] text-vin-muted">
                      <span>Повторять каждые:</span>
                      <select
                        value={autopayDays}
                        onChange={(e) => setAutopayDays(Number(e.target.value))}
                        className="rounded border border-subtle bg-[#111C33] px-2 py-0.5 text-vin-text"
                      >
                        <option value={30}>30 дней (такси/доставка)</option>
                        <option value={60}>60 дней</option>
                        <option value={90}>90 дней (ТО)</option>
                      </select>
                    </div>
                  ) : null}
                </div>
              </label>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-vin-muted">
                  Телефон или Email для чека 54-ФЗ
                </label>
                <input
                  value={contact}
                  onChange={(e) => setContact(e.target.value)}
                  className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text focus:border-sky-400 focus:outline-none"
                />
              </div>
              {method === "b2b_invoice" ? (
                <div>
                  <label className="mb-1 block text-xs text-vin-muted">ИНН организации / СТО</label>
                  <input
                    value={inn}
                    onChange={(e) => setInn(e.target.value)}
                    className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text focus:border-sky-400 focus:outline-none"
                  />
                </div>
              ) : null}
            </div>

            {error ? (
              <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-300">
                {error}
              </div>
            ) : null}

            <button
              type="button"
              disabled={loading}
              onClick={handleCreatePayment}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-vin-accent px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-vin-accent-bright disabled:opacity-60"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              <span>
                {isTwoStageApplicable && twoStage
                  ? `Захолдировать ${activeTotalRub.toLocaleString("ru-RU")} ₽ (2-стадийно)`
                  : `Создать платёж с Idempotence-Key (${activeTotalRub.toLocaleString("ru-RU")} ₽)`}
              </span>
            </button>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="rounded-xl border border-subtle bg-[#162442] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs font-medium text-vin-muted">
                    Заказ {paymentState.orderId} · {paymentState.paymentId}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold ${
                      paymentState.mode === "yookassa-official-mcp" || paymentState.transport === "streamable-http"
                        ? "border border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                        : "border border-sky-400/30 bg-sky-500/15 text-sky-300"
                    }`}
                  >
                    {paymentState.transport || (paymentState.mode === "yookassa-official-mcp" ? "streamable-http" : "local-mcp")} · {paymentState.mode || "yookassa-mcp"}
                  </span>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    paymentState.status === "succeeded"
                      ? "bg-emerald-500/15 text-emerald-300"
                      : paymentState.status === "waiting_for_capture"
                      ? "bg-sky-500/20 text-sky-300"
                      : paymentState.status === "canceled"
                      ? "bg-red-500/15 text-red-300"
                      : "bg-amber-500/15 text-amber-300"
                  }`}
                >
                  {paymentState.status === "succeeded"
                    ? "Оплачено (Webhook / Capture OK)"
                    : paymentState.status === "waiting_for_capture"
                    ? "Холд (waiting_for_capture)"
                    : paymentState.status === "canceled"
                    ? "Холд отменён (средства разморожены)"
                    : "Ожидает оплаты"}
                </span>
              </div>

              {paymentState.status === "waiting_for_capture" ? (
                <div className="mt-3 rounded-lg border border-sky-400/30 bg-[#0A1120] p-3 text-xs">
                  <div className="flex items-center gap-1.5 font-semibold text-sky-300">
                    <Lock className="h-3.5 w-3.5" />
                    <span>Средства захолдированы на счёте клиента</span>
                  </div>
                  <p className="mt-1 text-vin-muted">
                    MCP-агент готов отправить бронь на склад поставщика и вызвать <code className="font-mono text-sky-300">capture</code> (или отменить холд при отсутствии товара).
                  </p>
                </div>
              ) : null}

              {paymentState.reservationNote ? (
                <div className="mt-2 rounded-lg bg-[#0A1120] p-2.5 text-xs text-vin-text">
                  {paymentState.reservationNote}
                </div>
              ) : null}

              {(paymentState.status === "pending" || paymentState.status === "waiting_for_capture") && paymentState.sbpQrData ? (
                <div className="mt-4 flex flex-col items-center gap-2">
                  <QrMatrix seed={paymentState.sbpQrData} label="СБП · Наведите камеру банка" />
                  <p className="text-center text-[11px] text-vin-muted">
                    Чек 54-ФЗ ({paymentState.receiptItemsCount} поз.) · {paymentState.mode || "yookassa-mcp"}
                  </p>
                </div>
              ) : null}

              {paymentState.confirmationUrl &&
              (paymentState.mode === "yookassa-live-v3" ||
                paymentState.mode === "yookassa-official-mcp" ||
                paymentState.confirmationUrl.startsWith("https://")) ? (
                <a
                  href={paymentState.confirmationUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-vin-accent px-4 py-2.5 text-xs font-bold text-slate-950 transition hover:bg-vin-accent-bright"
                >
                  <ExternalLink className="h-4 w-4" />
                  <span>Перейти к оплате на странице ЮKassa ↗</span>
                </a>
              ) : null}

              {paymentState.installmentsPlan ? (
                <div className="mt-3 rounded-lg border border-emerald-500/30 bg-[#0A1120] p-3 text-xs">
                  <div className="font-semibold text-emerald-300">
                    {paymentState.installmentsPlan.provider}
                  </div>
                  <div className="mt-1 space-y-1 text-[11px] text-vin-muted">
                    {paymentState.installmentsPlan.schedule.map((s) => (
                      <div key={s.part} className="flex justify-between">
                        <span>{s.when}</span>
                        <b className="text-vin-text">{s.amount_rub.toLocaleString("ru-RU")} ₽</b>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-sky-400/25 bg-[#0A1120] p-3 text-xs">
                <div className="font-semibold text-sky-300">
                  {paymentState.b2bInvoiceNumber
                    ? `Счёт ${paymentState.b2bInvoiceNumber} сформирован (ИНН ${inn})`
                    : `Платёжный документ по заказу ${paymentState.orderId}`}
                </div>
                <a
                  href={`/api/v1/orders/${encodeURIComponent(paymentState.orderId)}/invoice-pdf`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg bg-sky-500/20 px-2.5 py-1 text-[11px] font-semibold text-sky-200 hover:bg-sky-500/30"
                >
                  <FileText className="h-3.5 w-3.5" />
                  <span>Скачать счёт PDF (НДС 5%)</span>
                </a>
              </div>

              {paymentState.savedPaymentMethodId ? (
                <div className="mt-2 text-[11px] text-emerald-300">
                  ✦ Способ оплаты сохранён (<code className="font-mono">{paymentState.savedPaymentMethodId}</code>) — автоподписка активна в разделе «Гараж».
                </div>
              ) : null}

              {(cart.core_rebate_rub || 0) > 0 ? (
                <div className="mt-3 rounded-lg border border-emerald-500/35 bg-[#0A1120] p-3 text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-semibold text-emerald-200">
                      <Recycle className="h-3.5 w-3.5 text-emerald-400" />
                      <span>
                        Core Trade-In: возврат залога {(cart.core_rebate_rub || 0).toLocaleString("ru-RU")} ₽ за старый узел
                      </span>
                    </div>
                    {!coreClaimResult ? (
                      <button
                        type="button"
                        disabled={coreClaimBusy}
                        onClick={async () => {
                          setCoreClaimBusy(true);
                          try {
                            const r = await fetch(
                              `/api/v1/payments/${encodeURIComponent(
                                paymentState.paymentId
                              )}/core-tradein-claim?rebate_rub=${cart.core_rebate_rub || 1200}`,
                              { method: "POST" }
                            );
                            if (r.ok) {
                              const d = await r.json();
                              setCoreClaimResult({
                                return_pass_code: d.return_pass_code,
                                rebate_amount_rub: d.rebate_amount_rub,
                                handover_instructions: d.handover_instructions,
                              });
                            }
                          } finally {
                            setCoreClaimBusy(false);
                          }
                        }}
                        className="rounded-lg bg-emerald-500/20 px-2.5 py-1 text-[11px] font-semibold text-emerald-200 ring-1 ring-emerald-500/40 hover:bg-emerald-500/30 disabled:opacity-60"
                      >
                        {coreClaimBusy ? "Выпуск..." : "Выпустить талон возврата узла"}
                      </button>
                    ) : null}
                  </div>
                  {coreClaimResult ? (
                    <div className="rounded-md bg-emerald-500/15 p-2 text-[11px] text-emerald-200">
                      Талон: <strong className="font-mono">{coreClaimResult.return_pass_code}</strong> · к возврату{" "}
                      <b>{coreClaimResult.rebate_amount_rub.toLocaleString("ru-RU")} ₽</b> — {coreClaimResult.handover_instructions}
                    </div>
                  ) : null}
                </div>
              ) : null}

              {paymentState.status === "succeeded" ? (
                <div className="mt-3 flex items-center gap-2 rounded-lg border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs text-emerald-200">
                  <CheckCircle2 className="h-5 w-5 shrink-0 text-vin-success" />
                  <div>Оплата подтверждена! Заказ передан на отгрузку, чек 54-ФЗ и аналитика обновлены.</div>
                </div>
              ) : null}
            </div>

            {error ? (
              <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-300">
                {error}
              </div>
            ) : null}

            <div className="flex flex-col gap-2">
              {paymentState.status === "waiting_for_capture" ? (
                <div className="grid gap-2 sm:grid-cols-2">
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => handleReserveAndCapture(false)}
                    className="flex items-center justify-center gap-1.5 rounded-xl bg-vin-success px-3 py-2.5 text-xs font-semibold text-slate-950"
                  >
                    {actionBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                    <span>Авто-резерв + Списать (Capture)</span>
                  </button>
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => handleReserveAndCapture(true)}
                    className="flex items-center justify-center gap-1.5 rounded-xl border border-red-500/40 bg-red-500/15 px-3 py-2.5 text-xs font-semibold text-red-200"
                  >
                    <Unlock className="h-4 w-4" />
                    <span>Отказ склада → Разморозить</span>
                  </button>
                </div>
              ) : null}

              {paymentState.status === "pending" ? (
                <div className="flex flex-col gap-2">
                  {paymentState.mode === "yookassa-official-mcp" ? (
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={handleCheckLiveMcpStatus}
                      className="flex items-center justify-center gap-2 rounded-xl border border-sky-400/45 bg-sky-500/15 px-4 py-2.5 text-sm font-semibold text-sky-200 transition hover:bg-sky-500/25 disabled:opacity-60"
                    >
                      {actionBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                      <span>Проверить статус в ЮKassa MCP</span>
                    </button>
                  ) : null}
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={handleSimulateWebhook}
                    className="flex items-center justify-center gap-2 rounded-xl bg-vin-success px-4 py-2.5 text-sm font-semibold text-slate-950"
                  >
                    {actionBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                    <span>Подтвердить оплату (Webhook ЮKassa)</span>
                  </button>
                </div>
              ) : null}

              <Link
                href="/orders"
                className="flex items-center justify-center rounded-xl border border-subtle bg-[#162442] px-4 py-2.5 text-sm font-semibold text-vin-text hover:border-sky-400/50"
              >
                Перейти в «Заказы и доставка»
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
