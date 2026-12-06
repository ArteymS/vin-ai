"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Award,
  Bike,
  Car,
  CheckCircle2,
  FileText,
  Gauge,
  History,
  Pause,
  Play,
  Plus,
  Repeat,
  Search,
  Share2,
  Sparkles,
  Truck,
  Wrench,
} from "lucide-react";
import type {
  AutopaySubscription,
  GarageVehicle,
  LoyaltySummary,
  VehicleType,
} from "@/lib/types";

export default function GaragePage() {
  const [vehicles, setVehicles] = useState<GarageVehicle[]>([]);
  const [subscriptions, setSubscriptions] = useState<AutopaySubscription[]>([]);
  const [loyalty, setLoyalty] = useState<LoyaltySummary | null>(null);
  const [subMsg, setSubMsg] = useState<string | null>(null);
  const [filter, setFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);

  const [autoQuery, setAutoQuery] = useState("");
  const [decodingAuto, setDecodingAuto] = useState(false);
  const [decodeMsg, setDecodeMsg] = useState<string | null>(null);

  const [mileageEdits, setMileageEdits] = useState<Record<string, string>>({});
  const [mileageBusy, setMileageBusy] = useState<Record<string, boolean>>({});
  const [friendContact, setFriendContact] = useState("");
  const [referralBusy, setReferralBusy] = useState(false);
  const [referralCopied, setReferralCopied] = useState(false);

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

  async function loadLoyalty() {
    const res = await fetch("/api/v1/garage/loyalty");
    if (res.ok) {
      setLoyalty(await res.json());
    }
  }

  useEffect(() => {
    loadVehicles(filter);
    loadSubscriptions();
    loadLoyalty();
  }, [filter]);

  async function handleAutoDecode(overrideQuery?: string) {
    const q = (overrideQuery ?? autoQuery).trim();
    if (!q) return;
    setDecodingAuto(true);
    setDecodeMsg(null);
    try {
      const res = await fetch("/api/v1/garage/decode-auto", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ vin_or_plate: q }),
      });
      if (res.ok) {
        const data = await res.json();
        const v = data.vehicle;
        if (v.vehicle_type) setVType(v.vehicle_type);
        if (v.brand) setBrand(v.brand);
        if (v.model) setModel(v.model);
        if (v.year) setYear(String(v.year));
        if (v.vin_or_frame) setVin(v.vin_or_frame);
        if (v.plate) setPlate(v.plate);
        if (v.engine) setEngine(v.engine);
        if (v.axle_system) setAxleSystem(v.axle_system);
        setDecodeMsg(`Распознано: ${v.brand} ${v.model} (${v.year}) · ${v.vin_or_frame}`);
      }
    } finally {
      setDecodingAuto(false);
    }
  }

  async function handleClaimReferral() {
    if (!friendContact.trim()) return;
    setReferralBusy(true);
    setSubMsg(null);
    try {
      const res = await fetch("/api/v1/garage/referral/claim", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ friend_contact: friendContact.trim() }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.loyalty) setLoyalty(data.loyalty);
        setSubMsg(
          data.already_claimed
            ? `Приглашение для ${friendContact.trim()} уже засчитано ранее.`
            : `Начислено +${data.awarded_points} Баллов Гаража за приглашение друга ${friendContact.trim()}!`
        );
        setFriendContact("");
      }
    } finally {
      setReferralBusy(false);
    }
  }

  async function handleUpdateMileage(v: GarageVehicle) {
    const rawVal = mileageEdits[v.id] ?? String(v.mileage_km);
    const nextMileage = Number(rawVal);
    if (!Number.isFinite(nextMileage) || nextMileage < 0) return;
    setMileageBusy((prev) => ({ ...prev, [v.id]: true }));
    try {
      const res = await fetch(`/api/v1/garage/vehicles/${encodeURIComponent(v.id)}/mileage`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mileage_km: Math.round(nextMileage) }),
      });
      if (res.ok) {
        const updated: GarageVehicle = await res.json();
        setVehicles((prev) => prev.map((item) => (item.id === v.id ? updated : item)));
        setSubMsg(`Пробег ${v.brand} ${v.model} обновлён до ${updated.mileage_km.toLocaleString("ru-RU")} км — прогноз ТО пересчитан.`);
      }
    } finally {
      setMileageBusy((prev) => ({ ...prev, [v.id]: false }));
    }
  }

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
            Единый профиль техники (веб + MAX + Telegram + VK + мобильное приложение): VIN/Frame, оси, пробег, прогноз ТО и быстрый подбор в 1 клик.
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

      {/* Loyalty Cashback Card (LTV) */}
      {loyalty ? (
        <section className="vin-card-elevated p-5">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div className="flex items-start gap-3">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-amber-400/40 bg-amber-500/15 text-amber-300">
                <Award className="h-6 w-6" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-base font-bold text-vin-text">Бонусный счёт · Баллы Гаража</h2>
                  <span className="rounded-full bg-amber-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-amber-200">
                    {loyalty.tier_label}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-vin-muted">
                  Единый баланс для Сайта, MAX, Telegram и ВК: начисляем {loyalty.cashback_pct}% кэшбэк с каждой оплаты в ЮKassa + 50 баллов за отзыв CSI. Можно списать до {loyalty.max_redeem_pct}% заказа.
                </p>
              </div>
            </div>
            <div className="shrink-0 rounded-xl border border-amber-400/35 bg-[#0A1120] px-4 py-2.5 text-right">
              <div className="text-[11px] text-vin-muted">Доступно к списанию</div>
              <div className="text-2xl font-bold text-amber-300">
                {loyalty.balance_points.toLocaleString("ru-RU")} ₽
              </div>
            </div>
          </div>

          {loyalty.history.length > 0 ? (
            <div className="mt-3 grid gap-2 border-t border-subtle/60 pt-3 sm:grid-cols-2 lg:grid-cols-4">
              {loyalty.history.slice(0, 4).map((h) => (
                <div key={h.id} className="rounded-lg bg-[#0A1120]/75 px-3 py-2 text-[11px]">
                  <div className="flex items-center justify-between font-semibold">
                    <span className={h.delta_points >= 0 ? "text-emerald-300" : "text-amber-300"}>
                      {h.delta_points >= 0 ? `+${h.delta_points}` : h.delta_points} Б
                    </span>
                    <span className="text-[10px] text-vin-muted">{h.created_at.slice(0, 10)}</span>
                  </div>
                  <div className="mt-0.5 truncate text-vin-muted" title={h.reason}>
                    {h.reason}
                  </div>
                </div>
              ))}
            </div>
          ) : null}

          {/* Referral Auto-Club Program (+500 points) */}
          <div className="mt-3 rounded-xl border border-sky-400/25 bg-[#0A1120]/80 p-3.5 text-xs">
            <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-center">
              <div>
                <div className="flex items-center gap-1.5 font-bold text-sky-300">
                  <Share2 className="h-4 w-4" />
                  <span>Пригласи друга из автоклуба — по +500 Баллов Гаража обоим</span>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-vin-muted">
                  <span>
                    Ваш код:{" "}
                    <code className="rounded bg-[#162442] px-2 py-0.5 font-mono font-bold text-amber-300">
                      {loyalty.referral_code || "VIN-CLUB-777"}
                    </code>
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard?.writeText(
                        `https://vin-ai.ru/?ref=${loyalty.referral_code || "VIN-CLUB-777"}`
                      );
                      setReferralCopied(true);
                      setTimeout(() => setReferralCopied(false), 2000);
                    }}
                    className="rounded bg-[#162442] px-2 py-0.5 text-[10px] font-semibold text-sky-200 hover:bg-sky-500/20"
                  >
                    {referralCopied ? "Ссылка скопирована ✓" : "Скопировать ссылку-приглашение"}
                  </button>
                  <span>Приглашено друзей: {loyalty.referrals_count || 0}</span>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <input
                  value={friendContact}
                  onChange={(e) => setFriendContact(e.target.value)}
                  placeholder="Телефон или @ник друга..."
                  className="w-48 rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-[11px] text-vin-text"
                />
                <button
                  type="button"
                  disabled={referralBusy || !friendContact.trim()}
                  onClick={() => void handleClaimReferral()}
                  className="shrink-0 rounded-lg bg-amber-400 px-3 py-1.5 text-[11px] font-bold text-slate-950 hover:bg-amber-300 disabled:opacity-50"
                >
                  {referralBusy ? "..." : "Начислить +500 Б"}
                </button>
              </div>
            </div>
          </div>
        </section>
      ) : null}

      {showForm ? (
        <form onSubmit={handleAddVehicle} className="vin-card-elevated space-y-4 p-5">
          <h2 className="text-base font-bold text-vin-text">Новая единица техники</h2>

          {/* 1-click Auto-Fill by VIN or RF Plate */}
          <div className="rounded-xl border border-sky-400/30 bg-[#0A1120]/80 p-3.5 space-y-2">
            <div className="text-xs font-semibold text-sky-300">
              Быстрое автозаполнение за 2 секунды (достаточно ввести VIN или госномер РФ)
            </div>
            <div className="flex flex-wrap gap-2">
              <input
                value={autoQuery}
                onChange={(e) => setAutoQuery(e.target.value.toUpperCase())}
                placeholder="Напр. К412МР799 или WBACR61090LJ98231"
                className="flex-1 min-w-[200px] rounded-lg border border-subtle bg-[#111C33] px-3 py-2 font-mono text-xs text-vin-text"
              />
              <button
                type="button"
                disabled={decodingAuto}
                onClick={() => handleAutoDecode()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500/20 px-3.5 py-2 text-xs font-semibold text-sky-200 ring-1 ring-sky-400/40 hover:bg-vin-accent hover:text-slate-950 disabled:opacity-60"
              >
                <Search className="h-3.5 w-3.5" />
                <span>{decodingAuto ? "Поиск..." : "Распознать авто"}</span>
              </button>
            </div>
            <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
              <span className="text-vin-muted">Примеры:</span>
              {["К412МР799", "А777ОР777", "Т904ОА196"].map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => {
                    setAutoQuery(sample);
                    void handleAutoDecode(sample);
                  }}
                  className="rounded bg-[#162442] px-2 py-0.5 font-mono text-sky-300 hover:bg-sky-500/20"
                >
                  {sample}
                </button>
              ))}
              {decodeMsg ? <span className="ml-2 text-emerald-300">✓ {decodeMsg}</span> : null}
            </div>
          </div>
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

                {/* Smart Maintenance Forecast + Quick Mileage Update */}
                {v.maintenance_forecast ? (
                  <div className="mt-3 rounded-xl border border-subtle bg-[#0A1120]/80 p-3 text-xs space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-vin-text">
                        Прогноз следующего ТО ({v.maintenance_forecast.next_service_km.toLocaleString("ru-RU")} км)
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          v.maintenance_forecast.urgency === "overdue"
                            ? "bg-red-500/20 text-red-300"
                            : v.maintenance_forecast.urgency === "soon"
                            ? "bg-amber-500/20 text-amber-300"
                            : "bg-emerald-500/15 text-emerald-300"
                        }`}
                      >
                        {v.maintenance_forecast.urgency === "overdue"
                          ? "Пора на ТО!"
                          : v.maintenance_forecast.urgency === "soon"
                          ? `Скоро ТО · ${v.maintenance_forecast.remaining_km.toLocaleString("ru-RU")} км`
                          : `Осталось ${v.maintenance_forecast.remaining_km.toLocaleString("ru-RU")} км`}
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className={`h-full rounded-full ${
                          v.maintenance_forecast.urgency === "overdue"
                            ? "bg-red-400"
                            : v.maintenance_forecast.urgency === "soon"
                            ? "bg-amber-400"
                            : "bg-emerald-400"
                        }`}
                        style={{ width: `${v.maintenance_forecast.wear_pct}%` }}
                      />
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-vin-muted">
                      <span>{v.maintenance_forecast.recommended_kit}</span>
                      <span className="font-semibold text-sky-300">
                        от {v.maintenance_forecast.estimated_kit_rub.toLocaleString("ru-RU")} ₽
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 pt-1">
                      <input
                        type="number"
                        value={mileageEdits[v.id] ?? String(v.mileage_km)}
                        onChange={(e) =>
                          setMileageEdits((prev) => ({ ...prev, [v.id]: e.target.value }))
                        }
                        className="w-28 rounded-lg border border-subtle bg-[#111C33] px-2 py-1 text-[11px] text-vin-text"
                      />
                      <button
                        type="button"
                        disabled={Boolean(mileageBusy[v.id])}
                        onClick={() => void handleUpdateMileage(v)}
                        className="rounded-lg border border-sky-400/35 bg-sky-500/15 px-2.5 py-1 text-[11px] font-semibold text-sky-200 hover:bg-vin-accent hover:text-slate-950"
                      >
                        {mileageBusy[v.id] ? "..." : "Обновить пробег"}
                      </button>
                    </div>
                  </div>
                ) : null}

                {v.history.length > 0 ? (
                  <div className="mt-3 space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-vin-muted">
                      <History className="h-3.5 w-3.5" /> Электронная сервисная книжка VIN.AI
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

              <div className="mt-4 pt-3 border-t border-subtle flex flex-wrap gap-2">
                <Link
                  href={`/?vin=${encodeURIComponent(v.vin_or_frame)}&segment=${v.vehicle_type}&profile=${
                    v.vehicle_type === "truck" ? "b2b" : "b2c"
                  }&q=${encodeURIComponent(`Плановое ТО и расходники для ${v.brand} ${v.model}`)}`}
                  className="flex flex-1 min-w-[170px] items-center justify-center gap-2 rounded-xl bg-sky-500/15 px-3 py-2.5 text-xs font-semibold text-sky-300 ring-1 ring-sky-400/35 transition hover:bg-vin-accent hover:text-slate-950"
                >
                  <Sparkles className="h-4 w-4" />
                  <span>Быстрый подбор ТО</span>
                </Link>
                <a
                  href={`/api/v1/garage/vehicles/${encodeURIComponent(v.id)}/vinpass-pdf`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3 py-2.5 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/20"
                >
                  <FileText className="h-3.5 w-3.5" />
                  <span>Паспорт VinPass (PDF)</span>
                </a>
                <button
                  type="button"
                  onClick={() => handleCreateSubscription(v)}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-subtle bg-[#162442] px-3 py-2.5 text-xs font-semibold text-vin-text hover:border-sky-400"
                >
                  <Repeat className="h-3.5 w-3.5 text-emerald-400" />
                  <span>Автоподписка</span>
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
