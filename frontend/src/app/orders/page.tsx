"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Award,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileText,
  Headphones,
  Lock,
  Package,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Star,
  Truck,
  Unlock,
  XCircle,
} from "lucide-react";
import { AntiCounterfeitWidget } from "@/components/AntiCounterfeitWidget";
import type { OrderRecord } from "@/lib/types";

export default function OrdersPage() {
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<OrderRecord | null>(null);
  const [csiDrafts, setCsiDrafts] = useState<
    Record<string, { rating: number; comment: string; issueType: string; busy?: boolean }>
  >({});
  const [careNotices, setCareNotices] = useState<
    Record<string, { ticket_id: string; message: string; replacement_url: string; can_instant_refund?: boolean }>
  >({});
  const [refundOrder, setRefundOrder] = useState<OrderRecord | null>(null);
  const [refundChecked, setRefundChecked] = useState<Record<number, boolean>>({});
  const [refundReason, setRefundReason] = useState<string>("Не подошла позиция на подъёмнике (100% VIN-гарантия)");
  const [refundBusy, setRefundBusy] = useState(false);

  async function loadOrders() {
    setLoading(true);
    try {
      const res = await fetch("/api/v1/orders");
      if (res.ok) {
        setOrders(await res.json());
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOrders();
  }, []);

  async function handleReorder(orderId: string) {
    setActionMsg(null);
    const res = await fetch(`/api/v1/orders/${encodeURIComponent(orderId)}/reorder`, {
      method: "POST",
    });
    if (res.ok) {
      const data = await res.json();
      setActionMsg(`Повторный заказ ${data.order.id} создан через ЮKassa MCP (${data.payment.payment_id}).`);
      await loadOrders();
    }
  }

  async function handleConfirmWebhook(paymentId: string) {
    const res = await fetch(
      `/api/v1/payments/${encodeURIComponent(paymentId)}/simulate-webhook?event=payment.succeeded`,
      { method: "POST" }
    );
    if (res.ok) {
      setActionMsg(`Webhook payment.succeeded для ${paymentId} применён.`);
      await loadOrders();
    }
  }

  async function handleReserveAndCapture(paymentId: string, simulateOutOfStock: boolean) {
    const res = await fetch(
      `/api/v1/payments/${encodeURIComponent(
        paymentId
      )}/reserve-and-capture?simulate_out_of_stock=${simulateOutOfStock ? "true" : "false"}`,
      { method: "POST" }
    );
    if (res.ok) {
      const data = await res.json();
      setActionMsg(data.reservation?.reason || `Статус платежа ${paymentId}: ${data.new_status}`);
      await loadOrders();
    }
  }

  function openRefundModal(order: OrderRecord) {
    const init: Record<number, boolean> = {};
    order.items.forEach((_, idx) => {
      init[idx] = idx === 0;
    });
    setRefundChecked(init);
    setRefundReason("Не подошла позиция на подъёмнике (100% VIN-гарантия)");
    setRefundOrder(order);
  }

  async function submitRefundModal() {
    if (!refundOrder || !refundOrder.payment_id) return;
    const chosenItems = refundOrder.items.filter((_, idx) => refundChecked[idx]);
    if (chosenItems.length === 0) return;
    const partialSum = chosenItems.reduce(
      (s, it) => s + Math.max(1, it.qty) * it.unit_price_rub,
      0
    );
    const isAllSelected = chosenItems.length === refundOrder.items.length;
    const amountRub = isAllSelected ? refundOrder.total_rub : Math.min(refundOrder.total_rub, partialSum);

    setRefundBusy(true);
    try {
      const res = await fetch("/api/v1/payments/refund", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          payment_id: refundOrder.payment_id,
          amount_rub: amountRub,
          reason: refundReason,
          refund_items: chosenItems,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setActionMsg(
          data.is_partial
            ? `Частичный возврат ${Number(data.refunded_amount_rub).toLocaleString("ru-RU")} ₽ через ЮKassa MCP оформлен с чеком возврата 54-ФЗ.`
            : `Полный возврат средств по платежу ${refundOrder.payment_id} выполнен в ЮKassa MCP с чеком 54-ФЗ.`
        );
        setRefundOrder(null);
        await loadOrders();
      }
    } finally {
      setRefundBusy(false);
    }
  }

  async function handleCheckLiveStatus(paymentId: string) {
    setActionMsg(null);
    const res = await fetch(`/api/v1/payments/${encodeURIComponent(paymentId)}/status`);
    if (res.ok) {
      const data = await res.json();
      setActionMsg(`Статус платежа ${paymentId} в ЮKassa MCP: ${data.status}.`);
      await loadOrders();
    }
  }

  async function handleSubmitCsi(order: OrderRecord) {
    const draft = csiDrafts[order.id] || { rating: 5, comment: "", issueType: "none" };
    setCsiDrafts((prev) => ({ ...prev, [order.id]: { ...draft, busy: true } }));
    try {
      const res = await fetch(`/api/v1/orders/${encodeURIComponent(order.id)}/csi`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          rating: draft.rating,
          comment: draft.comment.trim() || undefined,
          issue_type: draft.issueType || "none",
        }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.care_resolution) {
          setCareNotices((prev) => ({ ...prev, [order.id]: data.care_resolution }));
          setActionMsg(`Служба заботы VIN.AI активирована (${data.care_resolution.ticket_id}) — 100% VIN-гарантия.`);
        } else {
          setActionMsg(`Спасибо за оценку ${draft.rating}★! Баланс Баллов Гаража: ${data.loyalty_balance} ₽.`);
        }
        await loadOrders();
      }
    } finally {
      setCsiDrafts((prev) => ({ ...prev, [order.id]: { ...draft, busy: false } }));
    }
  }

  const paymentBadge = (status: string, method: string) => {
    if (status === "waiting_for_capture") {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-sky-500/20 px-2.5 py-0.5 text-xs font-semibold text-sky-300">
          <Lock className="h-3.5 w-3.5" /> Холд 2-стадийный ({method.toUpperCase()})
        </span>
      );
    }
    if (status === "succeeded") {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
          <CheckCircle2 className="h-3.5 w-3.5" /> Оплачено ({method.toUpperCase()})
        </span>
      );
    }
    if (status === "refunded") {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-600/40 px-2.5 py-0.5 text-xs font-semibold text-slate-300">
          <RotateCcw className="h-3.5 w-3.5" /> Возврат выполнен
        </span>
      );
    }
    if (status === "partially_refunded") {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/20 px-2.5 py-0.5 text-xs font-semibold text-amber-200">
          <RotateCcw className="h-3.5 w-3.5" /> Частичный возврат ЮKassa
        </span>
      );
    }
    if (status === "canceled") {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-red-500/15 px-2.5 py-0.5 text-xs font-semibold text-red-300">
          <XCircle className="h-3.5 w-3.5" /> Отменён
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-300">
        <Clock className="h-3.5 w-3.5" /> Ожидает оплаты ({method})
      </span>
    );
  };

  return (
    <div className="space-y-5">
      <section className="vin-card flex flex-col justify-between gap-3 p-5 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-vin-text">Заказы и доставка</h1>
          <p className="mt-1 text-sm text-vin-muted">
            Статусы оплаты ЮKassa (СБП, карты, B2B-счета), трекинг до подъёмника СТО, ПВЗ СДЭК, ТК Деловые Линии и УПД/чеки 54-ФЗ.
          </p>
        </div>
        <button
          type="button"
          onClick={loadOrders}
          className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#162442] px-3.5 py-2 text-xs font-semibold text-vin-text hover:border-sky-400"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Обновить
        </button>
      </section>

      {actionMsg ? (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-200">
          {actionMsg}
        </div>
      ) : null}

      {loading ? (
        <div className="vin-card p-8 text-center text-sm text-vin-muted">Загрузка заказов...</div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <div key={order.id} className="vin-card p-5">
              <div className="flex flex-col justify-between gap-3 border-b border-subtle pb-3 sm:flex-row sm:items-center">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-bold text-vin-text">{order.id}</span>
                    <span className="rounded bg-[#162442] px-2 py-0.5 text-[11px] uppercase text-sky-300">
                      Канал: {order.channel}
                    </span>
                    <span className="rounded bg-[#0A1120] px-2 py-0.5 text-[11px] text-vin-muted">
                      {order.profile_type.toUpperCase()} · {order.cart_tier}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                      <ShieldCheck className="h-3 w-3" /> 100% VIN-гарантия · Честный ЗНАК
                    </span>
                    {paymentBadge(order.payment_status, order.payment_method)}
                  </div>
                  <div className="mt-1 text-sm font-semibold text-vin-metallic">
                    {order.vehicle_label}
                  </div>
                </div>
                <div className="text-left sm:text-right">
                  <div className="text-2xl font-bold text-vin-text">
                    {order.total_rub.toLocaleString("ru-RU")} ₽
                  </div>
                  {order.tracking_code ? (
                    <div className="font-mono text-[11px] text-vin-muted">
                      Трек: {order.tracking_code}
                    </div>
                  ) : null}
                </div>
              </div>

              {/* Delivery progress bar */}
              <div className="mt-3 rounded-xl bg-[#0A1120]/75 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="flex items-center gap-1.5 font-medium text-sky-300">
                    <Truck className="h-4 w-4" />
                    {order.delivery_method}
                  </span>
                  <span className="text-vin-muted">
                    ETA: <b className="text-vin-text">{order.delivery_eta}</b> · Статус: {order.delivery_status}
                  </span>
                </div>
                <div className="mt-2 grid grid-cols-4 gap-1.5">
                  {["Создан", "Оплачен ЮKassa", "Сборка / Отгрузка", "Выдан / В пути"].map((stage, idx) => {
                    const active =
                      idx === 0 ||
                      (idx === 1 && order.payment_status === "succeeded") ||
                      (idx === 2 && ["assembling", "in_transit", "tk_shipping", "ready_for_pickup", "delivered"].includes(order.delivery_status)) ||
                      (idx === 3 && ["in_transit", "tk_shipping", "ready_for_pickup", "delivered"].includes(order.delivery_status));
                    return (
                      <div key={stage} className="space-y-1">
                        <div className={`h-1.5 rounded-full ${active ? "bg-vin-accent" : "bg-slate-800"}`} />
                        <div className={`text-[10px] ${active ? "text-vin-text" : "text-slate-500"}`}>{stage}</div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Items */}
              <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {order.items.map((item, idx) => (
                  <div key={idx} className="flex items-center justify-between rounded-lg bg-[#162442]/60 px-3 py-2 text-xs">
                    <div className="min-w-0 pr-2">
                      <div className="truncate font-medium text-vin-text">{item.name}</div>
                      <div className="font-mono text-[11px] text-vin-muted">
                        {item.article} × {item.qty}
                      </div>
                    </div>
                    <div className="shrink-0 font-semibold text-vin-text">
                      {(item.unit_price_rub * item.qty).toLocaleString("ru-RU")} ₽
                    </div>
                  </div>
                ))}
              </div>

              {/* Actions */}
              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-subtle pt-3">
                <button
                  type="button"
                  onClick={() => handleReorder(order.id)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500/15 px-3 py-2 text-xs font-semibold text-sky-300 ring-1 ring-sky-400/35 hover:bg-vin-accent hover:text-slate-950"
                >
                  <Package className="h-3.5 w-3.5" /> Повторить заказ в 1 клик
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedDoc(order)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#162442] px-3 py-2 text-xs font-medium text-vin-text hover:border-sky-400"
                >
                  <FileText className="h-3.5 w-3.5" /> {order.edo_doc_number ? `УПД ${order.edo_doc_number}` : "Чек 54-ФЗ"}
                </button>
                <a
                  href={`/api/v1/orders/${encodeURIComponent(order.id)}/invoice-pdf`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/30 bg-sky-500/10 px-3 py-2 text-xs font-semibold text-sky-300 hover:bg-sky-500/20"
                >
                  <FileText className="h-3.5 w-3.5" /> Счёт PDF (НДС 5%)
                </a>
                <Link
                  href={`/track/${encodeURIComponent(order.id)}`}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#0A1120] px-3 py-2 text-xs font-semibold text-sky-200 hover:border-sky-400"
                >
                  <Truck className="h-3.5 w-3.5 text-sky-400" /> Трекинг и ПИН-код ↗
                </Link>
                {order.payment_status === "waiting_for_capture" && order.payment_id ? (
                  <>
                    <button
                      type="button"
                      onClick={() => handleReserveAndCapture(order.payment_id!, false)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-vin-success px-3 py-2 text-xs font-semibold text-slate-950"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Авто-резерв + Списать (Capture)
                    </button>
                    <button
                      type="button"
                      onClick={() => handleReserveAndCapture(order.payment_id!, true)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-red-500/35 bg-red-500/10 px-3 py-2 text-xs font-medium text-red-300"
                    >
                      <Unlock className="h-3.5 w-3.5" /> Разморозить холд
                    </button>
                  </>
                ) : null}
                {order.payment_status === "pending" && order.payment_id ? (
                  <>
                    {order.confirmation_url ? (
                      <a
                        href={order.confirmation_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 rounded-xl bg-vin-accent px-3 py-2 text-xs font-bold text-slate-950 hover:bg-vin-accent-bright"
                      >
                        <ExternalLink className="h-3.5 w-3.5" /> Оплатить в ЮKassa ↗
                      </a>
                    ) : null}
                    <button
                      type="button"
                      onClick={() => handleCheckLiveStatus(order.payment_id!)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/40 bg-sky-500/15 px-3 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-500/25"
                    >
                      <RefreshCw className="h-3.5 w-3.5" /> Проверить ЮKassa MCP
                    </button>
                    <button
                      type="button"
                      onClick={() => handleConfirmWebhook(order.payment_id!)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-vin-success px-3 py-2 text-xs font-semibold text-slate-950"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Подтвердить оплату (Webhook)
                    </button>
                  </>
                ) : null}
                {(order.payment_status === "succeeded" || order.payment_status === "partially_refunded") &&
                order.payment_id ? (
                  <button
                    type="button"
                    onClick={() => openRefundModal(order)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs font-medium text-red-300 hover:bg-red-500/20"
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Возврат (поштучно / ЮKassa MCP)
                  </button>
                ) : null}
              </div>

              {/* CSI Review & Customer Care (100% VIN Fitment Guarantee) */}
              <div className="mt-3 rounded-xl border border-subtle bg-[#0A1120]/70 p-3 text-xs">
                {order.csi_review && !careNotices[order.id] ? (
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-vin-text">Ваша оценка CSI:</span>
                      <span className="inline-flex items-center gap-0.5 text-amber-300">
                        {[1, 2, 3, 4, 5].map((s) => (
                          <Star
                            key={s}
                            className={`h-3.5 w-3.5 ${
                              s <= (order.csi_review?.rating || 0)
                                ? "fill-amber-300 text-amber-300"
                                : "text-slate-600"
                            }`}
                          />
                        ))}
                      </span>
                      {order.csi_review.comment ? (
                        <span className="text-vin-muted">«{order.csi_review.comment}»</span>
                      ) : null}
                    </div>
                    {(order.csi_review.bonus_awarded_rub || 0) > 0 ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-200">
                        <Award className="h-3 w-3" /> +{order.csi_review.bonus_awarded_rub} Баллов Гаража
                      </span>
                    ) : order.csi_review.escalated ? (
                      <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-sky-300">
                        Служба заботы подключена
                      </span>
                    ) : null}
                  </div>
                ) : (
                  (() => {
                    const draft = csiDrafts[order.id] || { rating: 5, comment: "", issueType: "none" };
                    return (
                      <div className="space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-vin-text">
                            Оцените заказ (CSI · +50 Баллов Гаража за отзыв) или сообщите, если нужна замена:
                          </span>
                          <div className="flex items-center gap-1">
                            {[1, 2, 3, 4, 5].map((star) => (
                              <button
                                key={star}
                                type="button"
                                onClick={() =>
                                  setCsiDrafts((prev) => ({
                                    ...prev,
                                    [order.id]: { ...draft, rating: star },
                                  }))
                                }
                                className="p-0.5"
                                aria-label={`Оценка ${star}`}
                              >
                                <Star
                                  className={`h-4 w-4 transition ${
                                    star <= draft.rating
                                      ? "fill-amber-300 text-amber-300"
                                      : "text-slate-600 hover:text-amber-200"
                                  }`}
                                />
                              </button>
                            ))}
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <select
                            value={draft.issueType}
                            onChange={(e) =>
                              setCsiDrafts((prev) => ({
                                ...prev,
                                [order.id]: { ...draft, issueType: e.target.value },
                              }))
                            }
                            className="rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-[11px] text-vin-text"
                          >
                            <option value="none">Всё подошло идеально</option>
                            <option value="wrong_fitment">Деталь не подошла на авто</option>
                            <option value="defect">Повреждение / брак упаковки</option>
                            <option value="late_delivery">Вопрос по сроку доставки</option>
                          </select>
                          <input
                            value={draft.comment}
                            onChange={(e) =>
                              setCsiDrafts((prev) => ({
                                ...prev,
                                [order.id]: { ...draft, comment: e.target.value },
                              }))
                            }
                            placeholder="Короткий отзыв или комментарий для мастера заботы..."
                            className="flex-1 min-w-[200px] rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-[11px] text-vin-text placeholder:text-slate-500"
                          />
                          <button
                            type="button"
                            disabled={Boolean(draft.busy)}
                            onClick={() => void handleSubmitCsi(order)}
                            className="rounded-lg bg-sky-500/20 px-3 py-1.5 text-[11px] font-semibold text-sky-200 ring-1 ring-sky-400/35 hover:bg-vin-accent hover:text-slate-950"
                          >
                            {draft.busy ? "Отправка..." : "Отправить оценку"}
                          </button>
                        </div>
                      </div>
                    );
                  })()
                )}

                {careNotices[order.id] ? (
                  <div className="mt-2.5 rounded-xl border border-amber-400/40 bg-amber-500/10 p-3 space-y-2">
                    <div className="flex items-center gap-1.5 font-bold text-amber-200">
                      <Headphones className="h-4 w-4" />
                      <span>Приоритетная служба заботы VIN.AI ({careNotices[order.id].ticket_id})</span>
                    </div>
                    <p className="text-[11px] text-amber-100/90">{careNotices[order.id].message}</p>
                    <div className="flex flex-wrap gap-2">
                      <Link
                        href={careNotices[order.id].replacement_url}
                        className="inline-flex items-center gap-1 rounded-lg bg-vin-accent px-3 py-1.5 text-[11px] font-bold text-slate-950"
                      >
                        Подобрать экспресс-замену за 1.6 ч →
                      </Link>
                      {careNotices[order.id].can_instant_refund && order.payment_id ? (
                        <button
                          type="button"
                          onClick={() => openRefundModal(order)}
                          className="inline-flex items-center gap-1 rounded-lg border border-red-400/40 bg-red-500/15 px-3 py-1.5 text-[11px] font-semibold text-red-200"
                        >
                          <RotateCcw className="h-3 w-3" /> Мгновенный возврат ЮKassa MCP
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          ))}
        </div>
      )}

      {selectedDoc ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
          <div className="w-full max-w-md rounded-2xl border border-subtle bg-[#111C33] p-5">
            <h3 className="text-base font-bold text-vin-text">
              {selectedDoc.edo_doc_number ? `Электронный УПД (${selectedDoc.edo_doc_number})` : "Фискальный чек 54-ФЗ (ЮKassa)"}
            </h3>
            <p className="mt-1 text-xs text-vin-muted">
              Заказ {selectedDoc.id} · Платёж {selectedDoc.payment_id} · {selectedDoc.total_rub.toLocaleString("ru-RU")} ₽
            </p>
            <div className="mt-3 max-h-60 overflow-auto rounded-xl bg-[#0A1120] p-3 font-mono text-[11px] text-slate-300">
              {JSON.stringify(
                {
                  ofd: "ОФД ЮKassa (54-ФЗ)",
                  order_id: selectedDoc.id,
                  payment_id: selectedDoc.payment_id,
                  edo_document: selectedDoc.edo_doc_number || "ФД №104829",
                  total_rub: selectedDoc.total_rub,
                  items: selectedDoc.items,
                },
                null,
                2
              )}
            </div>
            <button
              type="button"
              onClick={() => setSelectedDoc(null)}
              className="mt-4 w-full rounded-xl bg-vin-accent py-2 text-xs font-semibold text-slate-950"
            >
              Закрыть документ
            </button>
          </div>
        </div>
      ) : null}

      {refundOrder ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-subtle bg-[#111C33] p-5 space-y-4">
            <div>
              <h3 className="text-base font-bold text-vin-text">
                Возврат позиций заказа {refundOrder.id}
              </h3>
              <p className="mt-1 text-xs text-vin-muted">
                Отметьте конкретные детали для поштучного возврата или выберите все позиции (чек возврата 54-ФЗ в ЮKassa MCP).
              </p>
            </div>

            <div className="max-h-56 space-y-2 overflow-y-auto">
              {refundOrder.items.map((it, idx) => (
                <label
                  key={idx}
                  className="flex cursor-pointer items-center justify-between gap-2 rounded-xl border border-subtle bg-[#0A1120] p-2.5 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <input
                      type="checkbox"
                      checked={Boolean(refundChecked[idx])}
                      onChange={(e) =>
                        setRefundChecked((prev) => ({ ...prev, [idx]: e.target.checked }))
                      }
                      className="accent-red-400"
                    />
                    <div className="min-w-0">
                      <div className="truncate font-medium text-vin-text">{it.name}</div>
                      <div className="font-mono text-[10px] text-vin-muted">
                        {it.article} × {it.qty}
                      </div>
                    </div>
                  </div>
                  <span className="shrink-0 font-bold text-vin-text">
                    {(it.unit_price_rub * it.qty).toLocaleString("ru-RU")} ₽
                  </span>
                </label>
              ))}
            </div>

            <div>
              <label className="mb-1 block text-xs text-vin-muted">Причина возврата</label>
              <select
                value={refundReason}
                onChange={(e) => setRefundReason(e.target.value)}
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-xs text-vin-text"
              >
                <option value="Не подошла позиция на подъёмнике (100% VIN-гарантия)">
                  Не подошла позиция на подъёмнике (100% VIN-гарантия)
                </option>
                <option value="Осталась лишняя позиция после ТО">
                  Осталась лишняя позиция после ТО
                </option>
                <option value="Повреждение упаковки при транспортировке">
                  Повреждение упаковки при транспортировке
                </option>
              </select>
            </div>

            {(() => {
              const sel = refundOrder.items.filter((_, idx) => refundChecked[idx]);
              const sum =
                sel.length === refundOrder.items.length
                  ? refundOrder.total_rub
                  : Math.min(
                      refundOrder.total_rub,
                      sel.reduce((s, it) => s + Math.max(1, it.qty) * it.unit_price_rub, 0)
                    );
              return (
                <div className="flex items-center justify-between rounded-xl bg-[#162442] px-3 py-2 text-xs">
                  <span className="text-vin-muted">
                    {sel.length === refundOrder.items.length
                      ? "Полный возврат:"
                      : `Частичный возврат (${sel.length} поз.):`}
                  </span>
                  <span className="text-base font-bold text-red-300">
                    {sum.toLocaleString("ru-RU")} ₽
                  </span>
                </div>
              );
            })()}

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setRefundOrder(null)}
                className="flex-1 rounded-xl border border-subtle bg-[#162442] py-2 text-xs font-semibold text-vin-muted hover:text-vin-text"
              >
                Отмена
              </button>
              <button
                type="button"
                disabled={refundBusy || !refundOrder.items.some((_, i) => refundChecked[i])}
                onClick={() => void submitRefundModal()}
                className="flex-1 rounded-xl bg-red-500/85 py-2 text-xs font-bold text-white hover:bg-red-500 disabled:opacity-50"
              >
                {refundBusy ? "Оформление..." : "Вернуть через ЮKassa MCP"}
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {/* Optional Anti-Counterfeit checker upon order receipt */}
      <AntiCounterfeitWidget />
    </div>
  );
}
