"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bike,
  Car,
  CheckCircle2,
  Gauge,
  History,
  Pause,
  Play,
  Plus,
  Repeat,
  Sparkles,
  Truck,
  Wrench,
} from "lucide-react";
import type { AutopaySubscription, GarageVehicle, VehicleType } from "@/lib/types";

export default function GaragePage() {
  const [vehicles, setVehicles] = useState<GarageVehicle[]>([]);
  const [subscriptions, setSubscriptions] = useState<AutopaySubscription[]>([]);
  const [subMsg, setSubMsg] = useState<string | null>(null);
  const [filter, setFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);

  const [vType, setVType] = useState<VehicleType>("passenger");
  const [brand, setBrand] = useState("");
  const [model, setModel] = useState("");
  const [year, setYear] = useState("2022");
  const [vin, setVin] = useState("");
  const [plate, setPlate] = useState("");
  const [engine, setEngine] = useState("");
  const [axleSystem, setAxleSystem] = useState("");
  const [mileage, setMileage] = useState("45000");
  const [fleetName, setFleetName] = useState("Мой гараж");
  const [saving, setSaving] = useState(false);

  async function loadVehicles(seg: string) {
    setLoading(true);
    try {
      const qs = seg === "all" ? "" : `?vehicle_type=${seg}`;
      const res = await fetch(`/api/v1/garage/vehicles${qs}`);
      if (res.ok) {
        setVehicles(await res.json());
      }
    } finally {
      setLoading(false);
    }
  }

  async function loadSubscriptions() {
    const res = await fetch("/api/v1/payments/subscriptions");
    if (res.ok) {
      setSubscriptions(await res.json());
    }
  }

  useEffect(() => {
    loadVehicles(filter);
    loadSubscriptions();
  }, [filter]);

  async function handleCreateSubscription(v: GarageVehicle) {
    setSubMsg(null);
    const res = await fetch("/api/v1/payments/subscriptions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        vehicle_label: `${v.brand} ${v.model} (${v.year})`,
        vin_or_frame: v.vin_or_frame,
        title: `Авто-ТО · ${v.brand} ${v.model}`,
        interval_days: v.vehicle_type === "truck" || v.vehicle_type === "lcv" ? 30 : 90,
        amount_rub: v.vehicle_type === "truck" ? 14800 : 4950,
      }),
    });
    if (res.ok) {
      setSubMsg(`Подключена автоподписка ЮKassa для ${v.brand} ${v.model}.`);
      await loadSubscriptions();
    }
  }

  async function handleChargeSubscription(subId: string) {
    setSubMsg(null);
    const res = await fetch(`/api/v1/payments/subscriptions/${encodeURIComponent(subId)}/charge-now`, {
      method: "POST",
    });
    if (res.ok) {
      const data = await res.json();
      setSubMsg(`Выполнено рекуррентное списание ЮKassa: заказ ${data.order.id} оплачен и передан в отгрузку.`);
      await loadSubscriptions();
    }
  }

  async function handleToggleSubscription(subId: string) {
    const res = await fetch(`/api/v1/payments/subscriptions/${encodeURIComponent(subId)}/toggle`, {
      method: "POST",
    });
    if (res.ok) await loadSubscriptions();
  }

  async function handleAddVehicle(e: React.FormEvent) {
    e.preventDefault();
    if (!brand.trim() || !model.trim() || !vin.trim()) return;
    setSaving(true);
    try {
      const res = await fetch("/api/v1/garage/vehicles", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vehicle_type: vType,
          brand: brand.trim(),
          model: model.trim(),
          year: Number(year) || 2022,
          vin_or_frame: vin.trim().toUpperCase(),
          plate: plate.trim() || undefined,
          engine: engine.trim() || undefined,
          axle_system: axleSystem.trim() || undefined,
          mileage_km: Number(mileage) || 0,
          fleet_name: fleetName.trim() || "Мой гараж",
        }),
      });
      if (res.ok) {
        setBrand("");
        setModel("");
        setVin("");
        setPlate("");
        setEngine("");
        setAxleSystem("");
        setShowForm(false);
        await loadVehicles(filter);
      }
    } finally {
      setSaving(false);
    }
  }

  const segmentIcon = (t: VehicleType) => {
    if (t === "truck" || t === "lcv") return <Truck className="h-4 w-4 text-vin-accent-bright" />;
    if (t === "moto") return <Bike className="h-4 w-4 text-vin-accent-bright" />;
    return <Car className="h-4 w-4 text-vin-accent-bright" />;
  };

  return (
    <div className="space-y-5">
      <section className="vin-card flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-vin-text">Мой гараж и автопарк</h1>
          <p className="mt-1 text-sm text-vin-muted">
            Единый профиль техники (веб + MAX + Telegram + VK + мобильное приложение): VIN/Frame, оси, пробег и быстрый подбор ТО в 1 клик.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm(!showForm)}
          className="inline-flex items-center gap-2 rounded-xl bg-vin-accent px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-vin-accent-bright"
        >
          <Plus className="h-4 w-4" />
          <span>Добавить транспорт</span>
        </button>
      </section>

      {showForm ? (
        <form onSubmit={handleAddVehicle} className="vin-card-elevated space-y-4 p-5">
          <h2 className="text-base font-bold text-vin-text">Новая единица техники</h2>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Тип транспорта</label>
              <select
                value={vType}
                onChange={(e) => setVType(e.target.value as VehicleType)}
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
              >
                <option value="passenger">Легковой</option>
                <option value="truck">Грузовой / тягач</option>
                <option value="lcv">Коммерческий (LCV)</option>
                <option value="moto">Мототехника</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Марка *</label>
              <input
                required
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                placeholder="Напр. Geely / SITRAK / Yamaha"
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Модель *</label>
              <input
                required
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="Напр. Monjaro / C7H / MT-07"
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">VIN или Frame *</label>
              <input
                required
                value={vin}
                onChange={(e) => setVin(e.target.value)}
                placeholder="17 знаков или ZVW30-1245890"
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 font-mono text-sm text-vin-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Год выпуска</label>
              <input
                type="number"
                value={year}
                onChange={(e) => setYear(e.target.value)}
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Госномер</label>
              <input
                value={plate}
                onChange={(e) => setPlate(e.target.value)}
                placeholder="А777ОР777"
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Двигатель</label>
              <input
                value={engine}
                onChange={(e) => setEngine(e.target.value)}
                placeholder="MC13.48-50 / 2.0T"
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Оси / шасси (для грузовых)</label>
              <input
                value={axleSystem}
                onChange={(e) => setAxleSystem(e.target.value)}
                placeholder="SAF BI9 / 6x4"
                className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-vin-muted">Пробег (км) / Парк</label>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  value={mileage}
                  onChange={(e) => setMileage(e.target.value)}
                  className="w-full rounded-lg border border-subtle bg-[#0A1120] px-2 py-2 text-sm text-vin-text"
                />
                <input
                  value={fleetName}
                  onChange={(e) => setFleetName(e.target.value)}
                  placeholder="Парк"
                  className="w-full rounded-lg border border-subtle bg-[#0A1120] px-2 py-2 text-sm text-vin-text"
                />
              </div>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-xl border border-subtle px-4 py-2 text-xs text-vin-muted"
            >
              Отмена
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-vin-accent px-5 py-2 text-xs font-semibold text-slate-950"
            >
              {saving ? "Сохранение..." : "Сохранить в гараж"}
            </button>
          </div>
        </form>
      ) : null}

      {/* Filter pills */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: "all", label: "Весь транспорт" },
          { id: "passenger", label: "Легковые" },
          { id: "truck", label: "Грузовые / тягачи" },
          { id: "lcv", label: "LCV (коммерция)" },
          { id: "moto", label: "Мототехника" },
        ].map((f) => (
          <button
            key={f.id}
            type="button"
            onClick={() => setFilter(f.id)}
            className={`rounded-xl border px-3.5 py-1.5 text-xs font-semibold transition ${
              filter === f.id
                ? "border-sky-400 bg-sky-500/15 text-vin-accent-bright"
                : "border-subtle bg-[#111C33] text-vin-muted hover:text-vin-text"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="vin-card p-8 text-center text-sm text-vin-muted">Загрузка гаража...</div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {vehicles.map((v) => (
            <div key={v.id} className="vin-card flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-500/15">
                      {segmentIcon(v.vehicle_type)}
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-vin-text">
                        {v.brand} {v.model} ({v.year})
                      </h3>
                      <div className="flex flex-wrap items-center gap-2 text-xs text-vin-muted">
                        <code className="font-mono text-sky-300">{v.vin_or_frame}</code>
                        {v.plate ? <span>· {v.plate}</span> : null}
                      </div>
                    </div>
                  </div>
                  {v.fleet_name ? (
                    <span className="rounded-full border border-subtle bg-[#162442] px-2.5 py-0.5 text-[11px] text-vin-metallic">
                      {v.fleet_name}
                    </span>
                  ) : null}
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl bg-[#0A1120]/70 p-3 text-xs">
                  <div className="flex items-center gap-1.5 text-vin-muted">
                    <Wrench className="h-3.5 w-3.5 text-sky-400" />
                    <span className="truncate">{v.engine || "Двигатель уточнён по VIN"}</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-vin-muted">
                    <Gauge className="h-3.5 w-3.5 text-emerald-400" />
                    <span>{v.mileage_km.toLocaleString("ru-RU")} км</span>
                  </div>
                  {v.axle_system ? (
                    <div className="col-span-2 text-[11px] text-amber-300">
                      Оси/шасси: {v.axle_system}
                    </div>
                  ) : null}
                </div>

                {v.history.length > 0 ? (
                  <div className="mt-3 space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-vin-muted">
                      <History className="h-3.5 w-3.5" /> История замен
                    </div>
                    {v.history.map((h, i) => (
                      <div key={i} className="flex items-center justify-between rounded-lg bg-[#162442]/60 px-2.5 py-1.5 text-xs">
                        <span className="text-vin-text">
                          <CheckCircle2 className="mr-1.5 inline h-3 w-3 text-vin-success" />
                          {h.work}
                        </span>
                        <span className="shrink-0 text-vin-muted">
                          {h.date} · {h.cost_rub.toLocaleString("ru-RU")} ₽
                        </span>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>

              <div className="mt-4 pt-3 border-t border-subtle flex flex-col gap-2 sm:flex-row">
                <Link
                  href={`/?vin=${encodeURIComponent(v.vin_or_frame)}&segment=${v.vehicle_type}&profile=${
                    v.vehicle_type === "truck" ? "b2b" : "b2c"
                  }&q=${encodeURIComponent(`Плановое ТО и расходники для ${v.brand} ${v.model}`)}`}
                  className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-sky-500/15 px-4 py-2.5 text-xs font-semibold text-sky-300 ring-1 ring-sky-400/35 transition hover:bg-vin-accent hover:text-slate-950"
                >
                  <Sparkles className="h-4 w-4" />
                  <span>Быстрый подбор ТО в 1 клик</span>
                </Link>
                <button
                  type="button"
                  onClick={() => handleCreateSubscription(v)}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-subtle bg-[#162442] px-3 py-2.5 text-xs font-semibold text-vin-text hover:border-sky-400"
                >
                  <Repeat className="h-3.5 w-3.5 text-emerald-400" />
                  <span>Автоподписка ТО</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* YooKassa Autopay Subscriptions Section */}
      <section className="vin-card-elevated p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Repeat className="h-5 w-5 text-emerald-400" />
            <div>
              <h2 className="text-base font-bold text-vin-text">
                Автоподписки ЮKassa на регулярное ТО (<code className="font-mono text-sky-300">save_payment_method</code>)
              </h2>
              <p className="text-xs text-vin-muted">
                Для таксопарков, доставки и личных авто: автопополнение расходников по расписанию без повторного ввода карты.
              </p>
            </div>
          </div>
        </div>

        {subMsg ? (
          <div className="mb-3 rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs text-emerald-200">
            {subMsg}
          </div>
        ) : null}

        <div className="grid gap-3 md:grid-cols-2">
          {subscriptions.map((sub) => (
            <div key={sub.id} className="rounded-xl border border-subtle bg-[#0A1120] p-4 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-bold text-vin-text">{sub.title}</div>
                  <div className="mt-0.5 text-vin-muted">
                    {sub.vehicle_label} · <code className="font-mono text-sky-300">{sub.vin_or_frame}</code>
                  </div>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    sub.status === "active"
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-amber-500/15 text-amber-300"
                  }`}
                >
                  {sub.status === "active" ? "Активна" : "Пауза"}
                </span>
              </div>
              <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-vin-muted">
                <span>
                  Сумма: <b className="text-vin-text">{sub.amount_rub.toLocaleString("ru-RU")} ₽</b> · каждые {sub.interval_days} дн.
                </span>
                <span className="font-mono text-[10px]">{sub.payment_method_id}</span>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => handleChargeSubscription(sub.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-vin-success px-3 py-1.5 text-xs font-semibold text-slate-950"
                >
                  <Play className="h-3 w-3" /> Списать по автоподписке сейчас
                </button>
                <button
                  type="button"
                  onClick={() => handleToggleSubscription(sub.id)}
                  className="inline-flex items-center gap-1 rounded-lg border border-subtle bg-[#162442] px-3 py-1.5 text-xs text-vin-text"
                >
                  <Pause className="h-3 w-3" /> {sub.status === "active" ? "Пауза" : "Возобновить"}
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
