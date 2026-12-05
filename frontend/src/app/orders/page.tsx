"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Clock,
  FileText,
  Lock,
  Package,
  RefreshCw,
  RotateCcw,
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

  async function handleRefund(paymentId: string) {
    const res = await fetch("/api/v1/payments/refund", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        payment_id: paymentId,
        reason: "Возврат позиции через интерфейс заказов VIN.AI",
      }),
    });
    if (res.ok) {
      setActionMsg(`Оформлен возврат средств в ЮKassa MCP по платежу ${paymentId} с чеком возврата 54-ФЗ.`);
      await loadOrders();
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
                  <button
                    type="button"
                    onClick={() => handleConfirmWebhook(order.payment_id!)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-vin-success px-3 py-2 text-xs font-semibold text-slate-950"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Подтвердить оплату (Webhook)
                  </button>
                ) : null}
                {order.payment_status === "succeeded" && order.payment_id ? (
                  <button
                    type="button"
                    onClick={() => handleRefund(order.payment_id!)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs font-medium text-red-300 hover:bg-red-500/20"
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Возврат (ЮKassa MCP)
                  </button>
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

      {/* Optional Anti-Counterfeit checker upon order receipt */}
      <AntiCounterfeitWidget />
    </div>
  );
}
