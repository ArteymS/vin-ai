"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Building2,
  Check,
  Copy,
  ExternalLink,
  FileText,
  Link2,
  Loader2,
  MessageCircle,
  Send,
  X,
} from "lucide-react";
import type { CartBundle, DecodedVehicle } from "@/lib/types";
import { QrMatrix } from "./QrMatrix";

interface StoClientLinkModalProps {
  cart: CartBundle;
  vehicle: DecodedVehicle | null;
  city: string;
  onClose: () => void;
}

export function StoClientLinkModal({ cart, vehicle, city, onClose }: StoClientLinkModalProps) {
  const [markupPercent, setMarkupPercent] = useState(25);
  const [laborCost, setLaborCost] = useState(3500);
  const [clientName, setClientName] = useState("Иван Петров");
  const [clientPhone, setClientPhone] = useState("+79995554433");
  const [stoName, setStoName] = useState("СТО «ТехноБокс Сервис»");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [created, setCreated] = useState<{
    linkId: string;
    publicPath: string;
    publicUrl: string;
    sbpQrData?: string | null;
    clientTotalRub: number;
    stoProfitRub: number;
  } | null>(null);

  const vehicleLabel = vehicle
    ? `${vehicle.brand} ${vehicle.model} (${vehicle.year})`
    : "Автомобиль клиента";

  const itemsWholesaleSum = cart.items.reduce(
    (sum, item) => sum + item.unit_price_rub * Math.max(1, item.qty || 1),
    0
  );
  const previewClientParts = cart.items.reduce((sum, item) => {
    const qty = Math.max(1, item.qty || 1);
    const clientUnit = Math.round((item.unit_price_rub * (1 + markupPercent / 100)) / 10) * 10;
    return sum + clientUnit * qty;
  }, 0);
  const effectiveWholesale = itemsWholesaleSum > 0 ? itemsWholesaleSum : cart.total_rub;
  const effectiveParts =
    previewClientParts > 0
      ? previewClientParts
      : Math.round((cart.total_rub * (1 + markupPercent / 100)) / 10) * 10;
  const previewClientTotal = effectiveParts + (Number(laborCost) || 0);
  const previewProfit = Math.max(0, previewClientTotal - effectiveWholesale);

  async function handleGenerateLink() {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/v1/payments/sto-client-link", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile_type: "b2b",
          tier: cart.tier,
          vehicle_label: vehicleLabel,
          city,
          wholesale_amount_rub: effectiveWholesale,
          markup_percent: markupPercent,
          labor_cost_rub: Number(laborCost) || 0,
          client_name: clientName,
          client_phone: clientPhone,
          sto_company_name: stoName,
          items: cart.items,
        }),
      });
      if (!res.ok) {
        const txt = await res.text();
        throw new Error(txt || `Ошибка ${res.status}`);
      }
      const data = await res.json();
      setCreated({
        linkId: data.link.link_id,
        publicPath: data.public_path,
        publicUrl: data.public_url,
        sbpQrData: data.link.sbp_qr_data,
        clientTotalRub: data.link.client_total_rub,
        stoProfitRub: data.link.sto_profit_rub,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать ссылку для клиента");
    } finally {
      setLoading(false);
    }
  }

  function handleCopy(text: string) {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      navigator.clipboard.writeText(text).catch(() => undefined);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="relative w-full max-w-lg rounded-2xl border border-subtle bg-[#111C33] p-5 shadow-2xl sm:p-6">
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
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-vin-text">
              Ссылка на оплату клиенту от мастера СТО
            </h3>
            <p className="text-xs text-vin-muted">
              Доступно только для мастера СТО (B2B) · Клиент не видит вашу оптовую закупку
            </p>
          </div>
        </div>

        {!created ? (
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-2 rounded-xl border border-subtle bg-[#162442] p-3 text-xs">
              <div>
                <div className="text-vin-muted">Опт СТО</div>
                <div className="mt-0.5 text-sm font-bold text-vin-text">
                  {effectiveWholesale.toLocaleString("ru-RU")} ₽
                </div>
              </div>
              <div>
                <div className="text-vin-muted">Клиенту к оплате</div>
                <div className="mt-0.5 text-sm font-bold text-vin-accent-bright">
                  {previewClientTotal.toLocaleString("ru-RU")} ₽
                </div>
              </div>
              <div>
                <div className="text-vin-muted">Доход СТО (детали+работы)</div>
                <div className="mt-0.5 text-sm font-bold text-emerald-300">
                  +{previewProfit.toLocaleString("ru-RU")} ₽
                </div>
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs text-vin-muted">
                Наценка сервиса на запчасти: <b className="text-vin-text">{markupPercent}%</b>
              </label>
              <div className="flex flex-wrap gap-2">
                {[15, 20, 25, 35].map((pct) => (
                  <button
                    key={pct}
                    type="button"
                    onClick={() => setMarkupPercent(pct)}
                    className={`rounded-lg border px-3 py-1 text-xs font-semibold ${
                      markupPercent === pct
                        ? "border-sky-400 bg-sky-500/20 text-sky-300"
                        : "border-subtle bg-[#0A1120] text-vin-muted"
                    }`}
                  >
                    +{pct}%
                  </button>
                ))}
                <input
                  type="number"
                  min={0}
                  max={200}
                  value={markupPercent}
                  onChange={(e) => setMarkupPercent(Number(e.target.value) || 0)}
                  className="w-20 rounded-lg border border-subtle bg-[#0A1120] px-2 py-1 text-xs text-vin-text"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-vin-muted">Работы СТО (₽)</label>
                <input
                  type="number"
                  min={0}
                  value={laborCost}
                  onChange={(e) => setLaborCost(Number(e.target.value) || 0)}
                  className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-vin-muted">Название вашего СТО</label>
                <input
                  value={stoName}
                  onChange={(e) => setStoName(e.target.value)}
                  className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-vin-muted">Имя клиента</label>
                <input
                  value={clientName}
                  onChange={(e) => setClientName(e.target.value)}
                  className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-vin-muted">Телефон клиента</label>
                <input
                  value={clientPhone}
                  onChange={(e) => setClientPhone(e.target.value)}
                  className="w-full rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-sm text-vin-text"
                />
              </div>
            </div>

            {error ? (
              <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-300">
                {error}
              </div>
            ) : null}

            <button
              type="button"
              disabled={loading}
              onClick={handleGenerateLink}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-vin-accent px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-vin-accent-bright disabled:opacity-60"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Link2 className="h-4 w-4" />}
              <span>Сформировать СБП-ссылку для клиента ({previewClientTotal.toLocaleString("ru-RU")} ₽)</span>
            </button>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="rounded-xl border border-emerald-500/35 bg-[#162442] p-4 text-center">
              <div className="text-xs font-semibold text-emerald-300">
                Ссылка сформирована · Клиент платит {created.clientTotalRub.toLocaleString("ru-RU")} ₽ (маржа СТО +{created.stoProfitRub.toLocaleString("ru-RU")} ₽)
              </div>
              {created.publicUrl ? (
                <div className="mt-3 flex justify-center">
                  <QrMatrix
                    seed={
                      typeof window !== "undefined"
                        ? `${window.location.origin}${created.publicPath}`
                        : created.publicUrl
                    }
                    size={132}
                    label="Отсканируйте камерой для оплаты"
                  />
                </div>
              ) : null}
              <div className="mt-3 flex items-center gap-2 rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-xs">
                <code className="flex-1 truncate font-mono text-sky-300">{created.publicPath}</code>
                <button
                  type="button"
                  onClick={() =>
                    handleCopy(
                      typeof window !== "undefined"
                        ? `${window.location.origin}${created.publicPath}`
                        : created.publicUrl
                    )
                  }
                  className="inline-flex items-center gap-1 rounded bg-[#162442] px-2 py-1 text-[11px] text-vin-text"
                >
                  {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                  <span>{copied ? "Скопировано" : "Копировать"}</span>
                </button>
              </div>
            </div>

            {(() => {
              const fullShareUrl =
                typeof window !== "undefined"
                  ? `${window.location.origin}${created.publicPath}`
                  : created.publicUrl;
              const shareText = `Здравствуйте, ${clientName}! По ${vehicleLabel} готовы акт осмотра (DVI) и смета от ${stoName}. Сумма: ${created.clientTotalRub.toLocaleString(
                "ru-RU"
              )} ₽ (доступна оплата СБП и По частям 0%). Согласовать и оплатить:`;
              return (
                <div className="space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-vin-muted">
                    Отправить клиенту в 1 клик или скачать смету
                  </div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <button
                      type="button"
                      onClick={() => {
                        handleCopy(`${shareText} ${fullShareUrl}`);
                        if (typeof navigator !== "undefined" && navigator.share) {
                          void navigator.share({ title: `Смета ${stoName}`, text: shareText, url: fullShareUrl }).catch(() => {});
                        } else if (typeof window !== "undefined") {
                          window.open("https://max.ru/se14862059_1_bot", "_blank", "noopener,noreferrer");
                        }
                      }}
                      className="inline-flex items-center justify-center gap-1 rounded-xl border border-violet-400/40 bg-violet-500/15 px-2.5 py-2 text-xs font-semibold text-violet-200 hover:bg-violet-500/25"
                    >
                      <MessageCircle className="h-3.5 w-3.5" />
                      <span>MAX</span>
                    </button>
                    <a
                      href={`https://t.me/share/url?url=${encodeURIComponent(
                        fullShareUrl
                      )}&text=${encodeURIComponent(shareText)}`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center justify-center gap-1 rounded-xl border border-sky-400/40 bg-sky-500/15 px-2.5 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-500/25"
                    >
                      <Send className="h-3.5 w-3.5" />
                      <span>Telegram</span>
                    </a>
                    <a
                      href={`https://wa.me/?text=${encodeURIComponent(`${shareText} ${fullShareUrl}`)}`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center justify-center gap-1 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-2 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/25"
                    >
                      <MessageCircle className="h-3.5 w-3.5" />
                      <span>WhatsApp</span>
                    </a>
                    <a
                      href={`/api/v1/payments/sto-client-link/${encodeURIComponent(
                        created.linkId
                      )}/estimate-pdf`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center justify-center gap-1 rounded-xl border border-subtle bg-[#0A1120] px-2.5 py-2 text-xs font-semibold text-vin-text hover:border-sky-400/50"
                    >
                      <FileText className="h-3.5 w-3.5 text-sky-300" />
                      <span>Смета PDF</span>
                    </a>
                  </div>
                </div>
              );
            })()}

            <Link
              href={created.publicPath}
              target="_blank"
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-vin-success px-4 py-2.5 text-sm font-semibold text-slate-950"
            >
              <ExternalLink className="h-4 w-4" />
              <span>Открыть страницу оплаты и DVI глазами клиента</span>
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
