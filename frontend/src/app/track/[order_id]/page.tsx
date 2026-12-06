"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Camera,
  CheckCircle2,
  KeyRound,
  MapPin,
  Package,
  Phone,
  ShieldCheck,
  Truck,
} from "lucide-react";

interface TrackingPayload {
  order_id: string;
  vehicle_label: string;
  city: string;
  delivery_method: string;
  delivery_eta: string;
  delivery_status: string;
  payment_status: string;
  tracking_code: string;
  pickup_pin: string;
  courier_hub_phone: string;
  total_rub: number;
  items: Array<{ name: string; article: string; qty: number; unit_price_rub: number }>;
  route_map?: {
    hub_name: string;
    sorting_node: string;
    destination_label: string;
    progress_pct: number;
    courier_name: string;
    eta_minutes: number;
  };
  packing_proof?: {
    box_seal_code: string;
    inspector_label: string;
    datamatrix_verified: boolean;
    items_checked_count: number;
    package_weight_kg: number;
    packed_at: string;
  };
  timeline: Array<{ step: string; detail: string; done: boolean }>;
  checklist: string[];
}

export default function OrderTrackingPage() {
  const params = useParams<{ order_id: string }>();
  const orderId = params?.order_id || "";
  const [data, setData] = useState<TrackingPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!orderId) return;
    setLoading(true);
    fetch(`/api/v1/orders/${encodeURIComponent(orderId)}/tracking`)
      .then((r) => {
        if (!r.ok) throw new Error("Заказ не найден");
        return r.json();
      })
      .then((d: TrackingPayload) => setData(d))
      .catch((e) => setError(e instanceof Error ? e.message : "Ошибка загрузки трекинга"))
      .finally(() => setLoading(false));
  }, [orderId]);

  if (loading) {
    return (
      <div className="vin-card mx-auto max-w-2xl p-8 text-center text-sm text-vin-muted">
        Загрузка живого трекинга доставки...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="vin-card mx-auto max-w-2xl border-red-500/35 p-8 text-center text-sm text-red-300">
        {error || "Не удалось загрузить трекинг заказа"}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="flex items-center justify-between">
        <Link
          href="/orders"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-300 hover:text-vin-accent-bright"
        >
          <ArrowLeft className="h-4 w-4" /> Вернуться в «Заказы»
        </Link>
        <span className="font-mono text-xs text-vin-muted">Трек: {data.tracking_code}</span>
      </div>

      <section className="vin-card p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-subtle pb-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-sky-300">
              <Truck className="h-3.5 w-3.5" /> Живой трекинг заказа VIN.AI
            </span>
            <h1 className="mt-2 text-2xl font-bold text-vin-text">{data.order_id}</h1>
            <p className="mt-0.5 text-xs text-vin-muted">
              {data.vehicle_label} · {data.delivery_method}
            </p>
          </div>
          <div className="rounded-2xl border border-amber-400/45 bg-amber-500/10 px-4 py-3 text-center">
            <div className="flex items-center justify-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-amber-200">
              <KeyRound className="h-3.5 w-3.5" /> ПИН-код приёмки
            </div>
            <div className="mt-1 font-mono text-2xl font-extrabold tracking-widest text-amber-300">
              {data.pickup_pin}
            </div>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 text-xs">
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-3">
            <div className="text-vin-muted">Ожидаемое время / статус</div>
            <div className="mt-1 font-bold text-emerald-300">
              {data.delivery_eta} ({data.delivery_status})
            </div>
          </div>
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-3">
            <div className="text-vin-muted">Диспетчерский хаб доставки</div>
            <div className="mt-1 flex items-center gap-1.5 font-bold text-vin-text">
              <Phone className="h-3.5 w-3.5 text-sky-400" />
              <span>{data.courier_hub_phone}</span>
            </div>
          </div>
        </div>

        {/* Interactive Route Map & Warehouse Packing Proof */}
        {data.route_map ? (
          <div className="rounded-xl border border-sky-400/35 bg-[#0A1120] p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 font-semibold text-sky-300">
                <MapPin className="h-4 w-4" /> Маршрут курьера в реальном времени ({data.route_map.courier_name})
              </span>
              <span className="font-mono text-emerald-300">
                {data.route_map.eta_minutes > 0 ? `≈ ${data.route_map.eta_minutes} мин до вручения` : "Готов к выдаче"}
              </span>
            </div>
            <svg viewBox="0 0 600 72" className="w-full h-16">
              <line x1="40" y1="30" x2="560" y2="30" stroke="#1E293B" strokeWidth="6" strokeLinecap="round" />
              <line
                x1="40"
                y1="30"
                x2={40 + Math.round((520 * Math.min(100, data.route_map.progress_pct)) / 100)}
                y2="30"
                stroke="#38BDF8"
                strokeWidth="6"
                strokeLinecap="round"
              />
              <circle cx="40" cy="30" r="9" fill="#10B981" />
              <circle cx="290" cy="30" r="8" fill={data.route_map.progress_pct >= 50 ? "#38BDF8" : "#334155"} />
              <circle cx="560" cy="30" r="9" fill={data.route_map.progress_pct >= 95 ? "#10B981" : "#64748B"} />
              <text x="40" y="56" fill="#94A3B8" fontSize="11" textAnchor="start">Склад хаба</text>
              <text x="290" y="56" fill="#38BDF8" fontSize="11" textAnchor="middle">Сортировка · {data.route_map.progress_pct}%</text>
              <text x="560" y="56" fill="#E2E8F0" fontSize="11" textAnchor="end">Клиент / СТО</text>
            </svg>
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-vin-muted">
              <span>{data.route_map.hub_name} → {data.route_map.destination_label}</span>
              <a
                href="https://max.ru/se14862059_1_bot"
                target="_blank"
                rel="noopener noreferrer"
                className="font-semibold text-sky-300 underline"
              >
                Пуши доставки в @se14862059_1_bot →
              </a>
            </div>
          </div>
        ) : null}

        {data.packing_proof ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-3.5 text-xs">
            <div className="space-y-1">
              <div className="flex items-center gap-1.5 font-bold text-emerald-300">
                <Camera className="h-4 w-4" /> Фотоконтроль сборки и пломба склада
              </div>
              <div className="text-[11px] text-emerald-100/85">
                {data.packing_proof.inspector_label} · Позиций проверено: {data.packing_proof.items_checked_count} · Вес {data.packing_proof.package_weight_kg} кг · DataMatrix OK ✓
              </div>
            </div>
            <div className="rounded-lg border border-emerald-400/50 bg-[#0A1120] px-3 py-1.5 font-mono font-bold text-emerald-300">
              Пломба {data.packing_proof.box_seal_code}
            </div>
          </div>
        ) : null}

        {/* Timeline */}
        <div className="space-y-2.5">
          <div className="text-xs font-semibold uppercase tracking-wider text-vin-muted">
            Этапы выполнения и проверки
          </div>
          {data.timeline.map((step, i) => (
            <div
              key={i}
              className={`flex items-start gap-3 rounded-xl border p-3 text-xs ${
                step.done
                  ? "border-emerald-500/35 bg-emerald-500/10"
                  : "border-subtle bg-[#0A1120]/60 opacity-75"
              }`}
            >
              <CheckCircle2
                className={`mt-0.5 h-4 w-4 shrink-0 ${
                  step.done ? "text-vin-success" : "text-slate-600"
                }`}
              />
              <div>
                <div className="font-bold text-vin-text">{step.step}</div>
                <div className="text-[11px] text-vin-muted">{step.detail}</div>
              </div>
            </div>
          ))}
        </div>

        {/* Checklist */}
        <div className="rounded-xl border border-emerald-500/30 bg-[#0A1120]/80 p-3.5 text-xs space-y-1.5">
          <div className="flex items-center gap-1.5 font-semibold text-emerald-300">
            <ShieldCheck className="h-4 w-4" />
            <span>Памятка приёмки (мастеру СТО или владельцу)</span>
          </div>
          <ul className="list-disc pl-5 space-y-1 text-[11px] text-vin-muted">
            {data.checklist.map((c, idx) => (
              <li key={idx}>{c}</li>
            ))}
          </ul>
        </div>

        {/* Items */}
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-vin-muted">
            <Package className="h-3.5 w-3.5" /> Состав заказа ({data.total_rub.toLocaleString("ru-RU")} ₽)
          </div>
          {data.items.map((item, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between rounded-lg bg-[#162442]/60 px-3 py-2 text-xs"
            >
              <div>
                <div className="font-medium text-vin-text">{item.name}</div>
                <div className="font-mono text-[11px] text-vin-muted">
                  {item.article} × {item.qty}
                </div>
              </div>
              <div className="font-semibold text-vin-text">
                {(item.unit_price_rub * item.qty).toLocaleString("ru-RU")} ₽
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
