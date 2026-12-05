"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BarChart3,
  Calculator,
  Globe2,
  MapPin,
  Package,
  ShieldCheck,
  TrendingUp,
  Warehouse,
} from "lucide-react";

interface WordstatCityRow {
  rank: number;
  slug: string;
  name: string;
  yandex_region_id: number;
  total_demand: number;
  truck_count: number;
  contract_count: number;
  b2b_count: number;
  avg_affinity_index: number;
  priority_tier: string;
}

interface CompetitorItemRow {
  article: string;
  brand: string;
  part_name: string;
  unit_economics_sbp_rub: number;
  unit_economics_card_rub: number;
  benchmark: {
    our_price_rub: number;
    market_avg_rub: number;
    market_min_rub: number;
    vs_market_pct: number;
    position_label: string;
    min_profitable_total_rub: number;
    competitors: Array<{ name: string; price_rub: number; delivery_days: string; delta_pct: number }>;
  };
}

interface WordstatPartRow {
  rank: number;
  slug: string;
  title: string;
  system_group: string;
  segment: string;
  monthly_impressions: number;
  wave: string;
  return_risk: string;
  chestny_znak: string;
}

interface AnalyticsData {
  summary: {
    total_gmv_rub: number;
    live_session_gmv_rub: number;
    orders_count: number;
    avg_check_rub: number;
    b2b_share_pct: number;
    b2c_share_pct: number;
    b2b_margin_pct: number;
    b2c_margin_pct: number;
    vat_rate_pct?: number;
    total_cities_covered?: number;
    total_part_types_measured?: number;
    autonomous_replacements_saved_orders: number;
    yookassa_sbp_share_pct: number;
  };
  by_vehicle_type: Array<{ segment: string; label: string; orders: number; gmv_rub: number; margin_pct: number }>;
  by_city: Array<{ city: string; label: string; orders: number; gmv_rub: number; mini_warehouse_status: string }>;
  cart_tier_distribution: Array<{ tier: string; label: string; share_pct: number }>;
  wordstat_city_priority?: WordstatCityRow[];
  wordstat_part_types?: WordstatPartRow[];
  zero_stock_queries: Array<{
    id: string;
    city: string;
    vehicle_type: string;
    oem_number: string;
    part_name: string;
    requests_count: number;
    avg_check_rub: number;
    recommended_action: string;
  }>;
  stm_recommendations: Array<{
    sku_group: string;
    monthly_demand_units: number;
    projected_gross_margin_pct: number;
    target_cities: string[];
  }>;
}

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [competitors, setCompetitors] = useState<CompetitorItemRow[]>([]);
  const [calcWholesale, setCalcWholesale] = useState(4000);
  const [calcMarkupPct, setCalcMarkupPct] = useState(14);
  const [calcDeliverySubsidy, setCalcDeliverySubsidy] = useState(290);
  const [calcMethod, setCalcMethod] = useState<"sbp" | "card">("sbp");
  const [roiOrdersPerDay, setRoiOrdersPerDay] = useState(15);
  const [roiAvgCheck, setRoiAvgCheck] = useState(8500);
  const [roiLifts, setRoiLifts] = useState(4);

  useEffect(() => {
    fetch("/api/v1/analytics/overview")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setData(d))
      .catch(() => undefined);
    fetch("/api/v1/analytics/competitors")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && Array.isArray(d.items) && setCompetitors(d.items))
      .catch(() => undefined);
  }, []);

  if (!data) {
    return <div className="vin-card p-8 text-center text-sm text-vin-muted">Загрузка аналитики...</div>;
  }

  // Live Zero-Loss Unit Economics Calculator (УСН Д−Р + НДС 5% + ЮKassa)
  const safeWholesale = Math.min(5000000, Math.max(100, calcWholesale));
  const rawPrice = Math.round(safeWholesale * (1 + calcMarkupPct / 100) * 1.05);
  const minFloorRub = Math.max(500, Math.round(rawPrice * 0.07));
  let safePrice = rawPrice;
  const evalProfit = (price: number) => {
    const vat5 = Math.round((price * 5) / 105);
    const acq = Math.round(price * (calcMethod === "sbp" ? 0.007 : 0.028));
    const revExVat = price - vat5;
    const taxable = Math.max(0, revExVat - safeWholesale - calcDeliverySubsidy - acq);
    const usn = Math.max(Math.round(revExVat * 0.01), Math.round(taxable * 0.15));
    const profit = price - vat5 - safeWholesale - calcDeliverySubsidy - acq - usn;
    return { vat5, acq, usn, profit };
  };
  let econ = evalProfit(safePrice);
  const guardTriggered = econ.profit < minFloorRub;
  let guardIter = 0;
  while (econ.profit < Math.max(500, Math.round(safePrice * 0.07)) && guardIter < 2000) {
    safePrice += 50;
    econ = evalProfit(safePrice);
    guardIter += 1;
  }

  const optimumTier = data.cart_tier_distribution.find((t) => t.tier === "optimum");
  const otherTiers = data.cart_tier_distribution.filter((t) => t.tier !== "optimum");

  // Interactive "Before -> After" ROI calculator for hackathon judges
  const safeRoiOrders = Math.min(500, Math.max(1, roiOrdersPerDay));
  const safeRoiCheck = Math.min(500000, Math.max(500, roiAvgCheck));
  const safeRoiLifts = Math.min(50, Math.max(1, roiLifts));
  const monthlyOrdersCount = safeRoiOrders * 26;
  const hoursSavedPerMonth = Math.round((monthlyOrdersCount * 25) / 60);
  const payrollSavingsRub = hoursSavedPerMonth * 600;
  const savedDeficitOrders = Math.max(1, Math.round(monthlyOrdersCount * 0.1));
  const savedDeficitMarginRub = Math.round(savedDeficitOrders * safeRoiCheck * 0.14);
  const recoveredPaymentsMarginRub = Math.round(
    monthlyOrdersCount * 0.08 * safeRoiCheck * 0.35 * 0.14
  );
  const totalMonthlyRoiRub =
    payrollSavingsRub + savedDeficitMarginRub + recoveredPaymentsMarginRub;
  const paybackDays = Math.max(
    1,
    Math.round((29000 / Math.max(1, totalMonthlyRoiRub)) * 30)
  );

  return (
    <div className="space-y-5">
      <section className="vin-card p-5 sm:p-6">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-300">
          <BarChart3 className="h-4 w-4" /> Unit-экономика, спрос и масштабирование
        </div>
        <h1 className="mt-1 text-2xl font-bold text-vin-text sm:text-3xl">
          Аналитика платформы и точки роста (мини-склады + СТМ VIN.AI ProLine)
        </h1>
        <p className="mt-1 text-sm text-vin-muted">
          Метрики обновляются в реальном времени при каждом подтверждённом webhook ЮKassa.
        </p>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-4">
            <div className="text-xs text-vin-muted">Оборот (GMV)</div>
            <div className="mt-1 text-2xl font-bold text-vin-text">
              {data.summary.total_gmv_rub.toLocaleString("ru-RU")} ₽
            </div>
            <div className="mt-0.5 text-xs text-emerald-300">
              Средний чек: {data.summary.avg_check_rub.toLocaleString("ru-RU")} ₽
            </div>
          </div>
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-4">
            <div className="text-xs text-vin-muted">Доля B2B vs B2C</div>
            <div className="mt-1 text-2xl font-bold text-vin-text">
              {data.summary.b2b_share_pct}% / {data.summary.b2c_share_pct}%
            </div>
            <div className="mt-0.5 text-xs text-sky-300">
              Чистая маржа (после НДС 5%): B2B {data.summary.b2b_margin_pct}% · B2C {data.summary.b2c_margin_pct}%
            </div>
          </div>
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-4">
            <div className="text-xs text-vin-muted">Выбор корзин «Оптимум»</div>
            <div className="mt-1 text-2xl font-bold text-vin-accent-bright">
              {optimumTier ? `${optimumTier.share_pct}%` : "46%"}
            </div>
            <div className="mt-0.5 text-xs text-vin-muted">
              {otherTiers.map((t) => `${t.label.split(" ")[0]} ${t.share_pct}%`).join(" · ")}
            </div>
          </div>
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-4">
            <div className="text-xs text-vin-muted">Спасённые заказы (Автозамена)</div>
            <div className="mt-1 text-2xl font-bold text-emerald-300">
              {data.summary.autonomous_replacements_saved_orders}
            </div>
            <div className="mt-0.5 text-xs text-vin-muted">
              Доля СБП ЮKassa: {data.summary.yookassa_sbp_share_pct}%
            </div>
          </div>
        </div>
      </section>

      {/* Before -> After ROI Payback Calculator */}
      <section className="vin-card-elevated p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-300">
              <Calculator className="h-4 w-4" /> Калькулятор окупаемости «Было → Стало» (VIN.AI + ЮKassa MCP)
            </div>
            <h2 className="mt-1 text-lg font-bold text-vin-text">
              Экономический эффект для СТО / автомагазина при внедрении агента
            </h2>
          </div>
          <span className="rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-1 text-xs font-bold text-emerald-300">
            Окупаемость: ~{paybackDays} дн. (при тарифе 29 000 ₽/мес)
          </span>
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-12">
          <div className="grid gap-3 sm:grid-cols-3 lg:col-span-5 lg:grid-cols-1">
            <label className="block rounded-xl border border-subtle bg-[#0A1120] p-3 text-xs">
              <span className="text-vin-muted">Заказов запчастей в день</span>
              <input
                type="number"
                min={1}
                max={500}
                value={roiOrdersPerDay}
                onChange={(e) =>
                  setRoiOrdersPerDay(Math.min(500, Math.max(1, Number(e.target.value) || 1)))
                }
                className="mt-1 w-full rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-sm font-bold text-vin-text"
              />
            </label>
            <label className="block rounded-xl border border-subtle bg-[#0A1120] p-3 text-xs">
              <span className="text-vin-muted">Средний чек корзины (₽)</span>
              <input
                type="number"
                min={500}
                max={500000}
                value={roiAvgCheck}
                onChange={(e) =>
                  setRoiAvgCheck(Math.min(500000, Math.max(500, Number(e.target.value) || 500)))
                }
                className="mt-1 w-full rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-sm font-bold text-vin-text"
              />
            </label>
            <label className="block rounded-xl border border-subtle bg-[#0A1120] p-3 text-xs">
              <span className="text-vin-muted">Подъёмников СТО / рабочих мест</span>
              <input
                type="number"
                min={1}
                max={50}
                value={roiLifts}
                onChange={(e) =>
                  setRoiLifts(Math.min(50, Math.max(1, Number(e.target.value) || 1)))
                }
                className="mt-1 w-full rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-sm font-bold text-vin-text"
              />
            </label>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:col-span-7">
            <div className="rounded-xl border border-subtle bg-[#0A1120] p-3.5 text-xs">
              <div className="text-vin-muted">Время проценки всех оптовиков по API (Было → Стало)</div>
              <div className="mt-1 text-lg font-bold text-sky-300">25 мин → &lt; 1 сек</div>
              <div className="mt-1 text-[11px] text-vin-muted">
                Экономия {hoursSavedPerMonth} ч/мес (~{Math.round(hoursSavedPerMonth / safeRoiLifts)} ч на пост) × 600 ₽/ч ={" "}
                <b className="text-emerald-300">+{payrollSavingsRub.toLocaleString("ru-RU")} ₽/мес</b>
              </div>
            </div>
            <div className="rounded-xl border border-subtle bg-[#0A1120] p-3.5 text-xs">
              <div className="text-vin-muted">Автозамена дефицита + 2-стадийный холд</div>
              <div className="mt-1 text-lg font-bold text-vin-text">+{savedDeficitOrders} спасённых зак./мес</div>
              <div className="mt-1 text-[11px] text-vin-muted">
                10% заказов не срываются при отказе ЦС (маржа 14%) ={" "}
                <b className="text-emerald-300">+{savedDeficitMarginRub.toLocaleString("ru-RU")} ₽/мес</b>
              </div>
            </div>
            <div className="rounded-xl border border-subtle bg-[#0A1120] p-3.5 text-xs">
              <div className="text-vin-muted">Payment Recovery + «По частям 0%»</div>
              <div className="mt-1 text-lg font-bold text-vin-text">Дожим 35% брошенных</div>
              <div className="mt-1 text-[11px] text-vin-muted">
                Сверка <code className="font-mono text-sky-300">get_invoice</code> и автоссылка ЮKassa ={" "}
                <b className="text-emerald-300">+{recoveredPaymentsMarginRub.toLocaleString("ru-RU")} ₽/мес</b>
              </div>
            </div>
            <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3.5 text-xs">
              <div className="text-emerald-200">Совокупный чистый эффект бизнеса</div>
              <div className="mt-1 text-2xl font-extrabold text-emerald-300">
                +{totalMonthlyRoiRub.toLocaleString("ru-RU")} ₽/мес
              </div>
              <div className="mt-1 text-[11px] text-emerald-100/80">
                0% убыточных сделок (НДС 5% + УСН Д−Р учтены автоматически)
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Segments & Cities */}
      <section className="grid gap-4 lg:grid-cols-2">
        <div className="vin-card p-5">
          <div className="mb-3 flex items-center gap-2 text-base font-bold text-vin-text">
            <TrendingUp className="h-4 w-4 text-vin-accent-bright" /> Спрос по типам транспорта
          </div>
          <div className="space-y-3">
            {data.by_vehicle_type.map((seg) => (
              <div key={seg.segment} className="rounded-xl bg-[#0A1120] p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-vin-text">{seg.label}</span>
                  <span className="text-vin-muted">
                    {seg.orders} зак. · <b className="text-vin-text">{seg.gmv_rub.toLocaleString("ru-RU")} ₽</b> · маржа {seg.margin_pct}%
                  </span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-[#162442]">
                  <div
                    className="h-full rounded-full bg-vin-accent"
                    style={{ width: `${Math.min(100, Math.round((seg.gmv_rub / 1000000) * 100))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="vin-card p-5">
          <div className="mb-3 flex items-center gap-2 text-base font-bold text-vin-text">
            <MapPin className="h-4 w-4 text-vin-accent-bright" /> География и открытие мини-складов
          </div>
          <div className="space-y-2.5">
            {data.by_city.map((c) => (
              <div key={c.city} className="flex items-center justify-between rounded-xl bg-[#0A1120] px-3.5 py-2.5 text-xs">
                <div>
                  <div className="font-semibold text-vin-text">{c.label}</div>
                  <div className="text-[11px] text-sky-300">{c.mini_warehouse_status}</div>
                </div>
                <div className="text-right">
                  <div className="font-bold text-vin-text">{c.gmv_rub.toLocaleString("ru-RU")} ₽</div>
                  <div className="text-[11px] text-vin-muted">{c.orders} заказов</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Wordstat 50-City Rollout Priority */}
      {data.wordstat_city_priority && data.wordstat_city_priority.length > 0 ? (
        <section className="vin-card p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-base font-bold text-vin-text">
              <Globe2 className="h-4 w-4 text-vin-accent-bright" />
              Приоритет городов РФ по данным Яндекс.Вордстат ({data.summary.total_cities_covered ?? 100} городов в матрице)
            </div>
            <span className="rounded-full bg-sky-500/15 px-3 py-1 text-xs text-sky-300">
              Сортировка по живому спросу /regions (General + VIN + Truck + B2B + Контракт + Мото)
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-subtle text-vin-muted">
                  <th className="py-2 pr-3">#</th>
                  <th className="py-2 pr-3">Город (SEO хаб)</th>
                  <th className="py-2 pr-3">Приоритет</th>
                  <th className="py-2 pr-3">Суммарный индекс</th>
                  <th className="py-2 pr-3">Truck</th>
                  <th className="py-2 pr-3">Контракт</th>
                  <th className="py-2 pr-3">B2B Опт</th>
                  <th className="py-2">Affinity %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-subtle">
                {data.wordstat_city_priority.map((c) => (
                  <tr key={c.slug}>
                    <td className="py-2 pr-3 font-mono text-vin-muted">{c.rank}</td>
                    <td className="py-2 pr-3 font-semibold">
                      <Link href={`/${c.slug}`} className="text-sky-300 hover:underline">
                        {c.name}
                      </Link>
                    </td>
                    <td className="py-2 pr-3">
                      <span
                        className={`rounded px-2 py-0.5 text-[11px] font-semibold ${
                          c.priority_tier === "Tier 1"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : "bg-sky-500/15 text-sky-300"
                        }`}
                      >
                        {c.priority_tier}
                      </span>
                    </td>
                    <td className="py-2 pr-3 font-bold text-vin-text">{c.total_demand.toLocaleString("ru-RU")}</td>
                    <td className="py-2 pr-3 text-amber-300">{c.truck_count.toLocaleString("ru-RU")}</td>
                    <td className="py-2 pr-3 text-purple-300">{c.contract_count.toLocaleString("ru-RU")}</td>
                    <td className="py-2 pr-3 text-emerald-300">{c.b2b_count.toLocaleString("ru-RU")}</td>
                    <td className="py-2 text-vin-muted">{c.avg_affinity_index}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {/* Wordstat Part Types Ranking */}
      {data.wordstat_part_types && data.wordstat_part_types.length > 0 ? (
        <section className="vin-card p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-base font-bold text-vin-text">
              <Package className="h-4 w-4 text-emerald-400" />
              Спрос по видам запчастей (Яндекс.Вордстат — измерено {data.summary.total_part_types_measured ?? 111} категорий)
            </div>
            <span className="rounded-full bg-emerald-500/15 px-3 py-1 text-xs text-emerald-300">
              Суммарный спрос 111 категорий: 2.21 млн показов/мес
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-subtle text-vin-muted">
                  <th className="py-2 pr-3">#</th>
                  <th className="py-2 pr-3">Вид запчасти</th>
                  <th className="py-2 pr-3">Система</th>
                  <th className="py-2 pr-3">Показов/мес</th>
                  <th className="py-2 pr-3">Волна запуска</th>
                  <th className="py-2 pr-3">Риск возврата</th>
                  <th className="py-2">Честный ЗНАК</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-subtle">
                {data.wordstat_part_types.map((p) => (
                  <tr key={p.slug}>
                    <td className="py-2 pr-3 font-mono text-vin-muted">{p.rank}</td>
                    <td className="py-2 pr-3 font-semibold text-vin-text">{p.title}</td>
                    <td className="py-2 pr-3 text-vin-muted">{p.system_group}</td>
                    <td className="py-2 pr-3 font-bold text-sky-300">{p.monthly_impressions.toLocaleString("ru-RU")}</td>
                    <td className="py-2 pr-3">
                      <span
                        className={`rounded px-2 py-0.5 text-[11px] font-semibold ${
                          p.wave === "Wave 1"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : p.wave === "Wave 2"
                            ? "bg-sky-500/15 text-sky-300"
                            : "bg-amber-500/15 text-amber-300"
                        }`}
                      >
                        {p.wave}
                      </span>
                    </td>
                    <td className="py-2 pr-3 text-vin-muted">{p.return_risk}</td>
                    <td className="py-2 text-vin-muted">{p.chestny_znak === "yes" ? "Обязателен" : "Нет"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {/* Interactive Zero-Loss Unit Economics Calculator + Competitor Monitor */}
      <section className="grid gap-4 lg:grid-cols-3">
        <div className="vin-card-elevated p-5">
          <div className="mb-3 flex items-center gap-2 text-base font-bold text-vin-text">
            <Calculator className="h-4 w-4 text-vin-accent-bright" /> Юнит-экономика (УСН Д−Р + НДС 5%)
          </div>
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2">
              <label className="block">
                <span className="text-vin-muted">Закуп опт (₽)</span>
                <input
                  type="number"
                  value={calcWholesale}
                  min={100}
                  max={5000000}
                  onChange={(e) => setCalcWholesale(Math.min(5000000, Math.max(100, Number(e.target.value) || 100)))}
                  className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1.5 text-vin-text"
                />
              </label>
              <label className="block">
                <span className="text-vin-muted">Наценка до НДС (%)</span>
                <input
                  type="number"
                  value={calcMarkupPct}
                  onChange={(e) => setCalcMarkupPct(Math.max(0, Number(e.target.value) || 0))}
                  className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1.5 text-vin-text"
                />
              </label>
              <label className="block">
                <span className="text-vin-muted">Доставка за наш счёт (₽)</span>
                <input
                  type="number"
                  value={calcDeliverySubsidy}
                  onChange={(e) => setCalcDeliverySubsidy(Math.max(0, Number(e.target.value) || 0))}
                  className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1.5 text-vin-text"
                />
              </label>
              <label className="block">
                <span className="text-vin-muted">Оплата ЮKassa</span>
                <select
                  value={calcMethod}
                  onChange={(e) => setCalcMethod(e.target.value === "card" ? "card" : "sbp")}
                  className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1.5 text-vin-text"
                >
                  <option value="sbp">СБП (0.7%)</option>
                  <option value="card">Карта РФ (2.8%)</option>
                </select>
              </label>
            </div>

            <div className="space-y-1.5 rounded-xl border border-subtle bg-[#0A1120] p-3">
              <div className="flex justify-between text-vin-muted">
                <span>Цена продажи (со стоп-краном):</span>
                <b className="text-vin-text">{safePrice.toLocaleString("ru-RU")} ₽</b>
              </div>
              <div className="flex justify-between text-vin-muted">
                <span>НДС 5% (5/105):</span>
                <span>−{econ.vat5.toLocaleString("ru-RU")} ₽</span>
              </div>
              <div className="flex justify-between text-vin-muted">
                <span>Эквайринг ЮKassa + УСН Д−Р 15%:</span>
                <span>−{(econ.acq + econ.usn).toLocaleString("ru-RU")} ₽</span>
              </div>
              <div className="flex justify-between border-t border-subtle pt-1.5">
                <span className="font-semibold text-vin-text">Чистая прибыль на руки:</span>
                <b className="text-emerald-300">+{econ.profit.toLocaleString("ru-RU")} ₽</b>
              </div>
            </div>

            <div
              className={`flex items-start gap-2 rounded-xl border p-2.5 text-[11px] ${
                guardTriggered
                  ? "border-amber-500/40 bg-amber-500/10 text-amber-200"
                  : "border-emerald-500/35 bg-emerald-500/10 text-emerald-200"
              }`}
            >
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
              <span>
                {guardTriggered
                  ? `Сработал стоп-кран убытков: базовая цена ${rawPrice.toLocaleString("ru-RU")} ₽ уводила бы ниже минимума прибыли, поэтому автоподнята до ${safePrice.toLocaleString("ru-RU")} ₽.`
                  : "Анти-убыток OK: заказ гарантированно прибыльный даже с учётом НДС 5%, УСН и доставки."}
              </span>
            </div>
          </div>
        </div>

        <div className="vin-card p-5 lg:col-span-2">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-base font-bold text-vin-text">
              <TrendingUp className="h-4 w-4 text-sky-400" /> Мониторинг цен конкурентов (Exist / Autodoc / Emex / Ozon)
            </div>
            <span className="rounded-full bg-sky-500/15 px-3 py-1 text-[11px] text-sky-300">
              Репрайсинг не опускается ниже стоп-крана прибыли
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-subtle text-vin-muted">
                  <th className="py-2 pr-3">Артикул / Позиция</th>
                  <th className="py-2 pr-3">VIN.AI (с НДС 5%)</th>
                  <th className="py-2 pr-3">Средняя рынок</th>
                  <th className="py-2 pr-3">Площадки</th>
                  <th className="py-2">Чистая прибыль СБП</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-subtle">
                {competitors.map((item) => (
                  <tr key={item.article}>
                    <td className="py-2.5 pr-3">
                      <code className="font-mono text-sky-300">{item.article}</code>
                      <div className="font-medium text-vin-text">{item.part_name}</div>
                    </td>
                    <td className="py-2.5 pr-3 font-bold text-emerald-300">
                      {item.benchmark.our_price_rub.toLocaleString("ru-RU")} ₽
                      <div className="text-[10px] font-normal text-vin-muted">{item.benchmark.position_label}</div>
                    </td>
                    <td className="py-2.5 pr-3 text-vin-text">
                      {item.benchmark.market_avg_rub.toLocaleString("ru-RU")} ₽
                    </td>
                    <td className="py-2.5 pr-3 text-[11px] text-vin-muted">
                      {item.benchmark.competitors
                        .slice(0, 3)
                        .map((c) => `${c.name}: ${c.price_rub}₽`)
                        .join(" · ")}
                    </td>
                    <td className="py-2.5 font-semibold text-emerald-300">
                      +{item.unit_economics_sbp_rub.toLocaleString("ru-RU")} ₽
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Zero stock -> Mini-warehouses & STM VIN.AI ProLine */}
      <section className="grid gap-4 lg:grid-cols-3">
        <div className="vin-card p-5 lg:col-span-2">
          <div className="mb-3 flex items-center gap-2 text-base font-bold text-vin-text">
            <AlertCircle className="h-4 w-4 text-vin-warning" /> Запросы с дефицитом / без наличия (сигналы для мини-складов)
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-subtle text-vin-muted">
                  <th className="py-2 pr-3">Город / Сегмент</th>
                  <th className="py-2 pr-3">Артикул / Деталь</th>
                  <th className="py-2 pr-3">Запросов</th>
                  <th className="py-2">Рекомендация ИИ</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-subtle">
                {data.zero_stock_queries.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2.5 pr-3">
                      <span className="font-semibold text-vin-text">{row.city}</span>
                      <div className="text-[11px] uppercase text-vin-muted">{row.vehicle_type}</div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <code className="font-mono text-sky-300">{row.oem_number}</code>
                      <div className="text-vin-text">{row.part_name}</div>
                    </td>
                    <td className="py-2.5 pr-3 font-bold text-amber-300">{row.requests_count}</td>
                    <td className="py-2.5 text-emerald-300">{row.recommended_action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="vin-card-elevated p-5">
          <div className="mb-3 flex items-center gap-2 text-base font-bold text-vin-text">
            <Warehouse className="h-4 w-4 text-emerald-400" /> Запуск линейки СТМ VIN.AI ProLine
          </div>
          <div className="space-y-3">
            {data.stm_recommendations.map((stm, i) => (
              <div key={i} className="rounded-xl border border-subtle bg-[#0A1120] p-3.5 text-xs">
                <div className="flex items-center gap-1.5 font-bold text-vin-text">
                  <Package className="h-3.5 w-3.5 text-sky-400" />
                  <span>{stm.sku_group}</span>
                </div>
                <div className="mt-2 flex justify-between text-vin-muted">
                  <span>Спрос/мес: <b className="text-vin-text">{stm.monthly_demand_units} шт.</b></span>
                  <span className="font-semibold text-emerald-300">Маржа {stm.projected_gross_margin_pct}%</span>
                </div>
                <div className="mt-1 text-[11px] text-sky-300">
                  Приоритет: {stm.target_cities.join(", ")}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
