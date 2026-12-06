"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Building2,
  Camera,
  CheckCircle2,
  Clock,
  Code2,
  CreditCard,
  Database,
  FileSpreadsheet,
  Layers,
  Link2,
  Loader2,
  Settings2,
  Sparkles,
  Truck,
} from "lucide-react";
import type { AgentChatResponse, CartBundle } from "@/lib/types";
import { StoClientLinkModal } from "./StoClientLinkModal";
import { YooKassaCheckoutModal } from "./YooKassaCheckoutModal";

interface B2bDashboardData {
  company_name: string;
  inn: string;
  edo_provider: string;
  connected_wholesalers: Array<{
    name: string;
    status: string;
    avg_eta_hours: number;
    discount_pct: number;
  }>;
  lift_express_sla_hours: number;
  b2b_orders_count: number;
}

export function B2bCabinetClient({ cityName = "Москва", citySlug = "moskva" }: { cityName?: string; citySlug?: string }) {
  const [data, setData] = useState<B2bDashboardData | null>(null);
  const [scanResult, setScanResult] = useState<AgentChatResponse | null>(null);
  const [scanning, setScanning] = useState(false);
  const [workOrderText, setWorkOrderText] = useState(
    "Заказ-наряд СТО #4092 | BMW X5 G05 30d | VIN WBACR61090LJ98231 | Замена передних тормозных дисков и колодок срочно к подъёмнику №3"
  );
  const [stoLinks, setStoLinks] = useState<
    Array<{
      link_id: string;
      vehicle_label: string;
      client_name: string;
      client_total_rub: number;
      sto_profit_rub: number;
      status: string;
    }>
  >([]);
  const [mcpConfig, setMcpConfig] = useState<{
    streamable_http_endpoint?: string;
    bsl_1c_snippet?: string;
    mcp_servers_json?: Record<string, unknown>;
  } | null>(null);
  const [sync1cRes, setSync1cRes] = useState<Record<string, unknown> | null>(null);
  const [importRes, setImportRes] = useState<Record<string, unknown> | null>(null);
  const [busy1c, setBusy1c] = useState(false);
  const [checkoutCart, setCheckoutCart] = useState<CartBundle | null>(null);
  const [stoLinkCart, setStoLinkCart] = useState<CartBundle | null>(null);
  const [bulkLinesText, setBulkLinesText] = useState(
    "W811/80 ; 10\nCUK24013 ; 10\nSP1849 ; 5\n150.2952.20 ; 4"
  );
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkQuote, setBulkQuote] = useState<{
    matched_lines: number;
    total_units: number;
    estimated_retail_savings_rub: number;
    cart: CartBundle | null;
  } | null>(null);

  // Multi-tenant client onboarding state ("Настройка под другого клиента за 3 минуты")
  const [tenantCompany, setTenantCompany] = useState("ООО «ТехноБокс Сервис»");
  const [tenantInn, setTenantInn] = useState("7724398120");
  const [tenantCity, setTenantCity] = useState(citySlug);
  const [tenantMarkupB2b, setTenantMarkupB2b] = useState(8);
  const [tenantMcpUrl, setTenantMcpUrl] = useState("https://mcp.yookassa.ru");
  const [tenantMcpToken, setTenantMcpToken] = useState("");
  const [tenantStatusMsg, setTenantStatusMsg] = useState<string | null>(null);
  const [mcpTestResult, setMcpTestResult] = useState<{
    connected: boolean;
    url?: string;
    tools_count: number;
    latency_ms: number;
    error?: string | null;
    tools?: Array<{ name: string }>;
  } | null>(null);
  const [tenantBusy, setTenantBusy] = useState(false);
  const [supplierStatus, setSupplierStatus] = useState<{
    mode: string;
    suppliers: Record<string, { configured: boolean; protocol: string; env_vars: string[] }>;
  } | null>(null);
  const [supplierPing, setSupplierPing] = useState<{
    mode: string;
    cached_skus_count: number;
    yookassa_mcp_ready: boolean;
    suppliers: Record<
      string,
      { key: string; configured: boolean; reachable: boolean; mode: string; offers_count: number; latency_ms: number; protocol: string; env_vars: string[]; error?: string }
    >;
  } | null>(null);
  const [pingBusy, setPingBusy] = useState(false);

  useEffect(() => {
    fetch("/api/v1/b2b/dashboard")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setData(d))
      .catch(() => undefined);
    fetch("/api/v1/payments/sto-client-links")
      .then((r) => (r.ok ? r.json() : []))
      .then((l) => Array.isArray(l) && setStoLinks(l))
      .catch(() => undefined);
    fetch("/api/v1/integrations/mcp-config")
      .then((r) => (r.ok ? r.json() : null))
      .then((c) => c && setMcpConfig(c))
      .catch(() => undefined);
    fetch("/api/v1/integrations/suppliers-status")
      .then((r) => (r.ok ? r.json() : null))
      .then((s) => s && setSupplierStatus(s))
      .catch(() => undefined);
    fetch("/api/v1/integrations/tenant-config")
      .then((r) => (r.ok ? r.json() : null))
      .then((cfg) => {
        if (cfg?.tenant) {
          setTenantCompany(cfg.tenant.company_name || "ООО «ТехноБокс Сервис»");
          setTenantInn(cfg.tenant.inn || "7724398120");
          setTenantCity(cfg.tenant.city || citySlug);
          setTenantMarkupB2b(Number(cfg.tenant.b2b_markup_pct ?? 8));
          setTenantMcpUrl(cfg.connections?.yookassa_mcp_url || "https://mcp.yookassa.ru");
        }
      })
      .catch(() => undefined);
  }, [citySlug]);

  async function handleSaveTenant() {
    setTenantBusy(true);
    setTenantStatusMsg(null);
    try {
      const res = await fetch("/api/v1/integrations/tenant-config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          company_name: tenantCompany,
          inn: tenantInn,
          city: tenantCity,
          b2b_markup_pct: Number(tenantMarkupB2b) || 8,
          yookassa_mcp_url: tenantMcpUrl,
          yookassa_mcp_token: tenantMcpToken.trim() || undefined,
        }),
      });
      if (res.ok) {
        const out = await res.json();
        setTenantStatusMsg(
          `Профиль «${out.tenant.company_name}» сохранён и применён! (${
            out.yookassa_mcp_token_set ? "Токен ЮKassa MCP активен" : "Режим локального симулятора ЮKassa MCP"
          })`
        );
      }
    } finally {
      setTenantBusy(false);
    }
  }

  async function handlePingSuppliers() {
    setPingBusy(true);
    try {
      const res = await fetch("/api/v1/integrations/suppliers/ping", { method: "POST" });
      if (res.ok) {
        setSupplierPing(await res.json());
      }
    } finally {
      setPingBusy(false);
    }
  }

  async function handleTestMcpConnection() {
    setTenantBusy(true);
    setMcpTestResult(null);
    try {
      const res = await fetch("/api/v1/integrations/yookassa-mcp/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          yookassa_mcp_url: tenantMcpUrl,
          yookassa_mcp_token: tenantMcpToken.trim() || undefined,
        }),
      });
      if (res.ok) {
        setMcpTestResult(await res.json());
      }
    } finally {
      setTenantBusy(false);
    }
  }

  async function handleTest1cSync() {
    setBusy1c(true);
    try {
      const res = await fetch("/api/v1/integrations/1c/work-order", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          doc_number: "ЗН-1С-00418",
          sto_inn: "7724398120",
          plate_or_vin: "А777ОР777",
          vehicle_type: "passenger",
          city: citySlug,
          requested_parts: "передние тормозные диски и колодки",
        }),
      });
      if (res.ok) setSync1cRes(await res.json());
    } finally {
      setBusy1c(false);
    }
  }

  async function handleTestPricelistImport() {
    setBusy1c(true);
    try {
      const res = await fetch("/api/v1/integrations/pricelist/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          supplier: "Rossko",
          city: citySlug,
          rows: [
            { brand: "Hyundai/Kia Mobis", article: "26300-35505", part_name: "Фильтр масляный G4FG", price_rub: 840, stock_qty: 24, delivery_hours: 1.5 },
            { brand: "Zimmermann", article: "150.2952.20", part_name: "Диск тормозной передний BMW G05", price_rub: 17900, stock_qty: 8, delivery_hours: 1.6 },
          ],
        }),
      });
      if (res.ok) setImportRes(await res.json());
    } finally {
      setBusy1c(false);
    }
  }

  async function handleScanWorkOrder() {
    setScanning(true);
    try {
      const res = await fetch("/api/v1/b2b/work-order-upload", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          city: citySlug,
          attachment_text: workOrderText,
          attachment_filename: "zakaz_naryad_sto.jpg",
          message: workOrderText,
        }),
      });
      if (res.ok) {
        setScanResult(await res.json());
      }
    } finally {
      setScanning(false);
    }
  }

  async function handleBulkQuote() {
    if (!bulkLinesText.trim()) return;
    setBulkBusy(true);
    try {
      const res = await fetch("/api/v1/b2b/bulk-quote", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ lines_text: bulkLinesText, city: citySlug }),
      });
      if (res.ok) {
        setBulkQuote(await res.json());
      }
    } finally {
      setBulkBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <section className="vin-card p-5 sm:p-6">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-400/30 bg-sky-500/10 px-3 py-1 text-xs font-medium text-sky-300">
              <Building2 className="h-3.5 w-3.5" /> Кабинет СТО и автопарков · {cityName}
            </span>
            <h1 className="mt-2 text-2xl font-bold text-vin-text sm:text-3xl">
              «Одно окно» снабжения: все оптовые поставщики по API (B2B и B2B2C)
            </h1>
            <p className="mt-1 text-sm text-vin-muted">
              Автоматическая проценка Rossko, Berg, Шате-М, Армтек и ТракПартс, оптовая колонка цен, ЭДО и экспресс-доставка прямо к подъёмнику за {data?.lift_express_sla_hours || 2.5} ч.
            </p>
          </div>
          <Link
            href={`/?profile=b2b&demo=b2b_sto_urgent_bmw`}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-vin-accent px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-vin-accent-bright"
          >
            <Sparkles className="h-4 w-4" /> Открыть AI-Подбор B2B
          </Link>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-4">
            <div className="flex items-center gap-2 text-xs text-vin-muted">
              <Layers className="h-4 w-4 text-sky-400" /> Подключённые порталы
            </div>
            <div className="mt-1 text-xl font-bold text-vin-text">5 из 5 онлайн</div>
            <div className="mt-0.5 text-xs text-emerald-300">Единая корзина и ЭДО-счёт</div>
          </div>
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-4">
            <div className="flex items-center gap-2 text-xs text-vin-muted">
              <Clock className="h-4 w-4 text-amber-400" /> SLA доставки к подъёмнику
            </div>
            <div className="mt-1 text-xl font-bold text-vin-text">от 1.6 часа</div>
            <div className="mt-0.5 text-xs text-vin-muted">Автозамена дефицита при срыве</div>
          </div>
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-4">
            <div className="flex items-center gap-2 text-xs text-vin-muted">
              <FileSpreadsheet className="h-4 w-4 text-emerald-400" /> ЭДО и закрывающие
            </div>
            <div className="mt-1 text-base font-bold text-vin-text">
              {data?.company_name || "ООО «ТехноБокс Сервис»"}
            </div>
            <div className="mt-0.5 text-xs text-vin-muted">
              {data?.edo_provider || "Контур.Диадок / СБИС (УПД)"}
            </div>
          </div>
        </div>
      </section>

      {/* Connected wholesalers table + 1-click Live Connector Diagnostics */}
      <section className="vin-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-vin-text">
              Подключённые оптовые склады и диагностика боевых API
            </h2>
            <p className="text-xs text-vin-muted">
              Режим дистрибьюторов: <b className="text-sky-300">{(supplierPing || supplierStatus)?.mode || "catalog + api"}</b>
            </p>
          </div>
          <button
            type="button"
            disabled={pingBusy}
            onClick={() => void handlePingSuppliers()}
            className="inline-flex items-center gap-2 rounded-xl border border-sky-400/45 bg-sky-500/15 px-3.5 py-2 text-xs font-semibold text-sky-200 hover:bg-vin-accent hover:text-slate-950 disabled:opacity-60"
          >
            {pingBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
            <span>{pingBusy ? "Пинг складов..." : "Проверить пинг поставщиков в 1 клик"}</span>
          </button>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {(data?.connected_wholesalers || []).map((w) => (
            <div key={w.name} className="rounded-xl border border-subtle bg-[#0A1120] p-3.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-vin-text">{w.name}</span>
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300">
                  <CheckCircle2 className="h-3 w-3" /> {w.status}
                </span>
              </div>
              <div className="mt-2 text-xs text-vin-muted">
                Доставка: <b className="text-vin-text">{w.avg_eta_hours} ч</b>
              </div>
              <div className="text-xs text-sky-300">Опт-скидка: −{w.discount_pct}%</div>
            </div>
          ))}
        </div>

        {supplierPing ? (
          <div className="rounded-xl border border-emerald-500/35 bg-[#0A1120] p-4 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-emerald-300">
                Результаты live-диагностики (Rossko · Армтек · Берг)
              </span>
              <span className="font-mono text-[11px] text-vin-muted">
                Кэш БД прайсов: {supplierPing.cached_skus_count} SKU · ЮKassa MCP:{" "}
                {supplierPing.yookassa_mcp_ready ? "LIVE ✓" : "Sandbox"}
              </span>
            </div>
            <div className="grid gap-2.5 md:grid-cols-3">
              {Object.values(supplierPing.suppliers).map((s) => (
                <div key={s.key} className="rounded-lg border border-subtle bg-[#111C33] p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-bold uppercase text-vin-text">{s.key}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        s.configured && s.reachable
                          ? "bg-emerald-500/20 text-emerald-300"
                          : "bg-sky-500/15 text-sky-200"
                      }`}
                    >
                      {s.configured ? (s.reachable ? "LIVE API" : "Ошибка") : "Каталог + кэш БД"}
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] text-vin-muted">
                    {s.protocol} · {s.latency_ms} мс · {s.offers_count} откликов
                  </div>
                  {!s.configured && s.env_vars?.length ? (
                    <div className="mt-1 font-mono text-[10px] text-amber-300">
                      Для LIVE: {s.env_vars.join(", ")}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </section>

      {/* Work order scanner */}
      <section className="vin-card-elevated p-5">
        <div className="flex items-center gap-2">
          <Camera className="h-5 w-5 text-vin-accent-bright" />
          <h2 className="text-base font-bold text-vin-text">
            Быстрое чтение фото заказ-наряда СТО → оптовые корзины
          </h2>
        </div>
        <p className="mt-1 text-xs text-vin-muted">
          Загрузите или отредактируйте OCR-текст заказ-наряда: агент сам определит VIN, найдёт дефицит на ЦС и соберёт оптовую корзину с заменой.
        </p>

        <textarea
          rows={2}
          value={workOrderText}
          onChange={(e) => setWorkOrderText(e.target.value)}
          className="mt-3 w-full rounded-xl border border-subtle bg-[#0A1120] p-3 text-sm text-vin-text focus:border-sky-400 focus:outline-none"
        />

        <div className="mt-3 flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={scanning}
            onClick={handleScanWorkOrder}
            className="inline-flex items-center gap-2 rounded-xl bg-vin-accent px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-vin-accent-bright disabled:opacity-60"
          >
            {scanning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Truck className="h-4 w-4" />}
            <span>Распознать заказ-наряд через MCP</span>
          </button>
          <Link
            href="/?demo=truck_fleet_sitrak_saf"
            className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#0A1120] px-4 py-2.5 text-xs font-semibold text-vin-text hover:border-sky-400"
          >
            Сценарий для грузового автопарка (SITRAK + SAF)
          </Link>
        </div>

        {scanResult ? (
          <div className="mt-4 rounded-xl border border-sky-400/35 bg-[#0A1120] p-4">
            <div className="text-sm font-bold text-sky-300">
              {scanResult.decoded_vehicle.brand} {scanResult.decoded_vehicle.model} · Оптовый расчёт СТО готов
            </div>
            <p className="mt-1 text-xs text-vin-text">
              {scanResult.assistant_message.replace(/\*\*/g, "")}
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {scanResult.carts.map((c) => (
                <div key={c.tier} className="flex flex-col justify-between rounded-lg border border-subtle bg-[#111C33] p-3 text-xs">
                  <div>
                    <div className="font-bold text-vin-text">{c.title}</div>
                    <div className="mt-1 text-lg font-bold text-vin-accent-bright">
                      {c.total_rub.toLocaleString("ru-RU")} ₽
                    </div>
                    <div className="text-[11px] text-vin-muted">{c.delivery_method}</div>
                  </div>
                  <div className="mt-3 flex flex-col gap-1.5">
                    <button
                      type="button"
                      onClick={() => setCheckoutCart(c)}
                      className="inline-flex w-full items-center justify-center gap-1 rounded-lg bg-vin-accent px-2.5 py-1.5 text-[11px] font-bold text-slate-950 hover:bg-vin-accent-bright"
                    >
                      <CreditCard className="h-3.5 w-3.5" /> Оплатить через ЮKassa
                    </button>
                    <button
                      type="button"
                      onClick={() => setStoLinkCart(c)}
                      className="inline-flex w-full items-center justify-center gap-1 rounded-lg border border-amber-400/35 bg-amber-500/10 px-2.5 py-1.5 text-[11px] font-semibold text-amber-200 hover:bg-amber-500/20"
                    >
                      <Link2 className="h-3.5 w-3.5" /> Ссылка клиенту СТО
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </section>

      {/* Bulk SKU List Wholesale Quote */}
      <section className="vin-card p-5 space-y-4">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <div className="flex items-center gap-2 text-base font-bold text-vin-text">
              <FileSpreadsheet className="h-5 w-5 text-emerald-400" />
              <span>Быстрый оптовый заказ по списку артикулов (Excel / 1С / текст)</span>
            </div>
            <p className="mt-1 text-xs text-vin-muted">
              Вставьте строки вида <code className="font-mono text-sky-300">АРТИКУЛ ; КОЛИЧЕСТВО</code> — система расценит партию по всем складам API, защитит маржу с НДС 5% и выставит единый счёт ЮKassa.
            </p>
          </div>
          <button
            type="button"
            disabled={bulkBusy}
            onClick={() => void handleBulkQuote()}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-emerald-400 px-4 py-2.5 text-xs font-bold text-slate-950 hover:bg-emerald-300 disabled:opacity-60"
          >
            {bulkBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Layers className="h-4 w-4" />}
            <span>Расценить список по складам</span>
          </button>
        </div>

        <textarea
          rows={4}
          value={bulkLinesText}
          onChange={(e) => setBulkLinesText(e.target.value)}
          placeholder="W811/80 ; 10&#10;CUK24013 ; 10&#10;SP1849 ; 5"
          className="w-full rounded-xl border border-subtle bg-[#0A1120] p-3 font-mono text-xs text-vin-text focus:border-sky-400 focus:outline-none"
        />

        {bulkQuote?.cart ? (
          <div className="space-y-3 rounded-xl border border-emerald-500/35 bg-[#0A1120]/80 p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-emerald-300">
                Найдено позиций: {bulkQuote.matched_lines} ({bulkQuote.total_units} шт.) · Экономия к рознице: ~
                {bulkQuote.estimated_retail_savings_rub.toLocaleString("ru-RU")} ₽
              </span>
              <span className="text-base font-bold text-vin-text">
                Итого опт: {bulkQuote.cart.total_rub.toLocaleString("ru-RU")} ₽ (в т.ч. НДС 5%)
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-[11px]">
                <thead>
                  <tr className="border-b border-subtle text-vin-muted">
                    <th className="py-1.5 pr-3">Артикул / Бренд</th>
                    <th className="py-1.5 pr-3">Наименование</th>
                    <th className="py-1.5 pr-3">Склад / Срок</th>
                    <th className="py-1.5 pr-3">Кол-во</th>
                    <th className="py-1.5 text-right">Сумма (опт)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-subtle/60">
                  {bulkQuote.cart.items.map((it, i) => (
                    <tr key={i}>
                      <td className="py-1.5 pr-3 font-mono text-sky-300">
                        {it.article} <span className="text-vin-muted">({it.brand})</span>
                      </td>
                      <td className="py-1.5 pr-3 text-vin-text">{it.name}</td>
                      <td className="py-1.5 pr-3 text-vin-muted">
                        {it.supplier} · {it.delivery_hours} ч
                      </td>
                      <td className="py-1.5 pr-3 font-semibold text-vin-text">{it.qty} шт.</td>
                      <td className="py-1.5 text-right font-bold text-vin-text">
                        {it.line_total_rub.toLocaleString("ru-RU")} ₽
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap gap-2 pt-1">
              <button
                type="button"
                onClick={() => setCheckoutCart(bulkQuote.cart)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-vin-accent px-4 py-2 text-xs font-bold text-slate-950 hover:bg-vin-accent-bright"
              >
                <CreditCard className="h-3.5 w-3.5" /> Выставить счёт / Оплатить ЮKassa MCP
              </button>
              <button
                type="button"
                onClick={() => setStoLinkCart(bulkQuote.cart)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-amber-400/35 bg-amber-500/15 px-3.5 py-2 text-xs font-semibold text-amber-200 hover:bg-amber-500/25"
              >
                <Link2 className="h-3.5 w-3.5" /> Ссылка клиенту СТО
              </button>
            </div>
          </div>
        ) : null}
      </section>

      {/* B2B2C Client Links History */}
      {stoLinks.length > 0 ? (
        <section className="vin-card p-5">
          <div className="mb-3 flex items-center gap-2 text-base font-bold text-vin-text">
            <Link2 className="h-4 w-4 text-amber-300" />
            <span>Выставленные ссылки на оплату клиентам СТО (B2B2C)</span>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {stoLinks.map((lnk) => (
              <Link
                key={lnk.link_id}
                href={`/pay/${lnk.link_id}`}
                target="_blank"
                className="flex items-center justify-between rounded-xl border border-subtle bg-[#0A1120] p-3 text-xs hover:border-sky-400"
              >
                <div>
                  <div className="font-bold text-vin-text">{lnk.vehicle_label}</div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-vin-muted">
                    <span>{lnk.client_name} · {lnk.link_id}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        lnk.status === "succeeded"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {lnk.status === "succeeded" ? "Оплачено" : "Ожидает оплаты"}
                    </span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-bold text-vin-accent-bright">
                    {lnk.client_total_rub.toLocaleString("ru-RU")} ₽
                  </div>
                  <div className="text-[11px] text-emerald-300">
                    Прибыль СТО: +{lnk.sto_profit_rub.toLocaleString("ru-RU")} ₽
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {/* 1C & External MCP Connector */}
      <section className="vin-card p-5 space-y-4">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <div className="flex items-center gap-2 text-base font-bold text-vin-text">
              <Code2 className="h-5 w-5 text-vin-accent-bright" />
              <span>MCP-коннектор для 1С:Автосервис / Альфа-Авто и импорт прайс-листов</span>
            </div>
            <p className="mt-1 text-xs text-vin-muted">
              Подключение 1С или внешних AI-агентов по Streamable HTTP (<code className="font-mono text-sky-300">/api/v1/mcp/rpc</code>) и <code className="font-mono text-sky-300">stdio</code>, плюс пакетная загрузка прайсов оптовиков.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy1c}
              onClick={handleTest1cSync}
              className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500/20 px-3.5 py-2 text-xs font-semibold text-sky-300 ring-1 ring-sky-400/35 hover:bg-vin-accent hover:text-slate-950"
            >
              <Code2 className="h-3.5 w-3.5" /> Тест заказ-наряда из 1С
            </button>
            <button
              type="button"
              disabled={busy1c}
              onClick={handleTestPricelistImport}
              className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#162442] px-3.5 py-2 text-xs font-semibold text-vin-text hover:border-sky-400"
            >
              <Database className="h-3.5 w-3.5 text-emerald-400" /> Импорт прайса Rossko в БД
            </button>
          </div>
        </div>

        <div className="grid gap-3 lg:grid-cols-2">
          <div>
            <div className="mb-1 text-[11px] font-semibold uppercase text-vin-muted">
              Конфигурация MCP-клиента (stdio / Streamable HTTP)
            </div>
            <pre className="max-h-48 overflow-auto rounded-xl border border-subtle bg-[#0A1120] p-3 font-mono text-[10px] text-sky-200">
              {JSON.stringify(mcpConfig?.mcp_servers_json || {}, null, 2)}
            </pre>
          </div>
          <div>
            <div className="mb-1 text-[11px] font-semibold uppercase text-vin-muted">
              Пример запроса из 1С:Предприятие 8.3 (BSL)
            </div>
            <pre className="max-h-48 overflow-auto rounded-xl border border-subtle bg-[#0A1120] p-3 font-mono text-[10px] text-emerald-200">
              {mcpConfig?.bsl_1c_snippet || "Загрузка..."}
            </pre>
          </div>
        </div>

        {sync1cRes ? (
          <pre className="max-h-48 overflow-auto rounded-xl border border-sky-400/30 bg-[#0A1120] p-3 font-mono text-[10px] text-slate-200">
            {JSON.stringify(sync1cRes, null, 2)}
          </pre>
        ) : null}

        {importRes ? (
          <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs text-emerald-200">
            Импортировано и нормализовано в таблицу <code className="font-mono">supplier_pricelist_cache</code>: <b>{String(importRes.saved_to_db)}</b> позиций ({String(importRes.supplier)}).
          </div>
        ) : null}
      </section>

      {/* Multi-Tenant Client Onboarding (3-minute setup for another STO/store) */}
      <section className="vin-card-elevated p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 text-base font-bold text-vin-text">
              <Settings2 className="h-5 w-5 text-vin-accent-bright" />
              <span>Настройка под другого клиента за 3 минуты (Мультитенант + MCP ЮKassa)</span>
            </div>
            <p className="mt-1 text-xs text-vin-muted">
              Подключите любой автомагазин, СТО или автопарк: введите реквизиты, наценку и токен магазина <code className="font-mono text-sky-300">YOOKASSA_MCP_TOKEN</code> — агент сразу переключится на новый контур без перезапуска сервера.
            </p>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          <label className="block">
            <span className="text-vin-muted">Название компании / СТО</span>
            <input
              value={tenantCompany}
              onChange={(e) => setTenantCompany(e.target.value)}
              className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-vin-text"
            />
          </label>
          <label className="block">
            <span className="text-vin-muted">ИНН (для PDF-счёта и 54-ФЗ)</span>
            <input
              value={tenantInn}
              onChange={(e) => setTenantInn(e.target.value)}
              className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 font-mono text-vin-text"
            />
          </label>
          <label className="block">
            <span className="text-vin-muted">Базовая наценка B2B (%)</span>
            <input
              type="number"
              min={0}
              max={100}
              value={tenantMarkupB2b}
              onChange={(e) => setTenantMarkupB2b(Number(e.target.value) || 0)}
              className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-vin-text"
            />
          </label>
          <label className="block sm:col-span-2">
            <span className="text-vin-muted">URL MCP-сервера ЮKassa</span>
            <input
              value={tenantMcpUrl}
              onChange={(e) => setTenantMcpUrl(e.target.value)}
              placeholder="https://mcp.yookassa.ru"
              className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 font-mono text-vin-text"
            />
          </label>
          <label className="block">
            <span className="text-vin-muted">Токен магазина ЮKassa MCP (Bearer)</span>
            <input
              type="password"
              value={tenantMcpToken}
              onChange={(e) => setTenantMcpToken(e.target.value)}
              placeholder="Вставьте YOOKASSA_MCP_TOKEN..."
              className="mt-1 w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 font-mono text-vin-text"
            />
          </label>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={tenantBusy}
            onClick={() => void handleTestMcpConnection()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/40 bg-sky-500/15 px-3.5 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-500/25 disabled:opacity-60"
          >
            {tenantBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
            <span>Проверить подключение к mcp.yookassa.ru</span>
          </button>
          <button
            type="button"
            disabled={tenantBusy}
            onClick={() => void handleSaveTenant()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-vin-accent px-4 py-2 text-xs font-bold text-slate-950 hover:bg-vin-accent-bright disabled:opacity-60"
          >
            <span>Сохранить и применить профиль клиента</span>
          </button>
        </div>

        {tenantStatusMsg ? (
          <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs text-emerald-200">
            {tenantStatusMsg}
          </div>
        ) : null}

        {mcpTestResult ? (
          <div
            className={`rounded-xl border p-3 text-xs ${
              mcpTestResult.connected
                ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-200"
                : "border-amber-500/35 bg-amber-500/10 text-amber-200"
            }`}
          >
            {mcpTestResult.connected ? (
              <div>
                <b>Подключено к {mcpTestResult.url}</b> · Найдено инструментов: {mcpTestResult.tools_count} · {mcpTestResult.latency_ms} ms
                {mcpTestResult.tools && mcpTestResult.tools.length > 0 ? (
                  <div className="mt-1 font-mono text-[11px] text-sky-200">
                    Tools: {mcpTestResult.tools.map((t) => t.name).join(", ")}
                  </div>
                ) : null}
              </div>
            ) : (
              <div>{mcpTestResult.error || "Не удалось подключиться к удалённому MCP"}</div>
            )}
          </div>
        ) : null}
      </section>

      {checkoutCart ? (
        <YooKassaCheckoutModal
          cart={checkoutCart}
          vehicle={scanResult?.decoded_vehicle || null}
          vehicleType={scanResult?.decoded_vehicle?.vehicle_type || "passenger"}
          profileType="b2b"
          city={citySlug}
          onClose={() => setCheckoutCart(null)}
        />
      ) : null}

      {stoLinkCart ? (
        <StoClientLinkModal
          cart={stoLinkCart}
          vehicle={scanResult?.decoded_vehicle || null}
          city={citySlug}
          onClose={() => setStoLinkCart(null)}
        />
      ) : null}
    </div>
  );
}
