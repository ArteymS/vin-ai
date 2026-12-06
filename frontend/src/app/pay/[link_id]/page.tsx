"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  CreditCard,
  ExternalLink,
  FileText,
  Loader2,
  Lock,
  RefreshCw,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import type { StoPaymentLinkPublic } from "@/lib/types";
import { QrMatrix } from "@/components/QrMatrix";

export default function StoPublicPayPage() {
  const params = useParams<{ link_id: string }>();
  const linkId = params?.link_id || "";

  const [data, setData] = useState<StoPaymentLinkPublic | null>(null);
  const [selectedIndices, setSelectedIndices] = useState<number[]>([]);
  const [recalcBusy, setRecalcBusy] = useState(false);
  const [recalcNotice, setRecalcNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function syncSelectedFromLink(linkData: StoPaymentLinkPublic) {
    const idxs: number[] = [];
    (linkData.items || []).forEach((it, idx) => {
      if (it.selected !== false || it.dvi_status !== "recommended") {
        idxs.push(idx);
      }
    });
    setSelectedIndices(idxs);
  }

  async function loadLink() {
    if (!linkId) return;
    setLoading(true);
    try {
      const res = await fetch(`/api/v1/payments/sto-client-link/${encodeURIComponent(linkId)}`);
      if (!res.ok) throw new Error("Ссылка на оплату не найдена или истекла");
      const json: StoPaymentLinkPublic = await res.json();
      setData(json);
      syncSelectedFromLink(json);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка загрузки счёта");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadLink();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [linkId]);

  async function handleCheckLiveStatus() {
    if (!data) return;
    setPaying(true);
    try {
      const res = await fetch(`/api/v1/payments/${encodeURIComponent(data.payment_id)}/status`);
      if (res.ok) {
        const st = await res.json();
        if (st.status) {
          setData({ ...data, status: st.status });
        }
      }
    } finally {
      setPaying(false);
    }
  }

  async function handleRecalculateDvi() {
    if (!data) return;
    setRecalcBusy(true);
    setRecalcNotice(null);
    setError(null);
    try {
      const res = await fetch(
        `/api/v1/payments/sto-client-link/${encodeURIComponent(data.link_id)}/recalculate`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ selected_indices: selectedIndices }),
        }
      );
      if (!res.ok) {
        const txt = await res.text();
        throw new Error(txt || "Не удалось обновить смету");
      }
      const updated: StoPaymentLinkPublic = await res.json();
      setData(updated);
      syncSelectedFromLink(updated);
      setRecalcNotice(
        `Смета согласована и пересчитана через ЮKassa MCP: ${updated.client_total_rub.toLocaleString(
          "ru-RU"
        )} ₽ (новый QR/чек 54-ФЗ готов).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка пересчёта сметы");
    } finally {
      setRecalcBusy(false);
    }
  }

  async function handlePayNow() {
    if (!data) return;
    setPaying(true);
    try {
      const res = await fetch(
        `/api/v1/payments/${encodeURIComponent(data.payment_id)}/simulate-webhook?event=payment.succeeded`,
        { method: "POST" }
      );
      if (res.ok) {
        setData({ ...data, status: "succeeded" });
      }
    } finally {
      setPaying(false);
    }
  }

  if (loading) {
    return <div className="vin-card mx-auto max-w-xl p-8 text-center text-sm text-vin-muted">Загрузка счёта на оплату...</div>;
  }

  if (error || !data) {
    return (
      <div className="vin-card mx-auto max-w-xl border-red-500/35 p-8 text-center text-sm text-red-300">
        {error || "Ссылка не найдена"}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-xl space-y-5">
      <section className="vin-card p-5 sm:p-6">
        <div className="flex items-center justify-between gap-3 border-b border-subtle pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-500/15 text-vin-accent-bright">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <div className="text-xs text-vin-muted">Заказ-наряд от сервиса</div>
              <h1 className="text-lg font-bold text-vin-text">{data.sto_company_name}</h1>
            </div>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold ${
              data.status === "succeeded"
                ? "bg-emerald-500/15 text-emerald-300"
                : "bg-amber-500/15 text-amber-300"
            }`}
          >
            {data.status === "succeeded" ? "Оплачено" : "Ожидает оплаты"}
          </span>
        </div>

        <div className="mt-4 rounded-xl bg-[#0A1120] p-3.5 text-xs">
          <div className="text-vin-muted">Автомобиль и заказчик:</div>
          <div className="mt-1 text-sm font-bold text-vin-text">{data.vehicle_label}</div>
          <div className="mt-0.5 text-vin-muted">
            {data.client_name} · {data.client_phone}
          </div>
        </div>

        <div className="mt-4 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-vin-muted">
              Цифровой акт осмотра с подъёмника (DVI)
            </div>
            <a
              href={`/api/v1/payments/sto-client-link/${encodeURIComponent(data.link_id)}/estimate-pdf`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-lg border border-sky-400/35 bg-sky-500/15 px-2.5 py-1 text-[11px] font-semibold text-sky-200 hover:bg-sky-500/25"
            >
              <FileText className="h-3.5 w-3.5" />
              <span>Скачать акт осмотра PDF</span>
            </a>
          </div>

          {data.items.map((item, idx) => {
            const isRec = item.dvi_status === "recommended";
            const isChecked = isRec ? selectedIndices.includes(idx) : true;
            const canToggle = isRec && data.status !== "succeeded";
            return (
              <div
                key={idx}
                className={`rounded-xl border px-3 py-2.5 text-xs transition ${
                  isRec
                    ? isChecked
                      ? "border-amber-400/45 bg-amber-500/10"
                      : "border-subtle bg-[#0A1120]/60 opacity-75"
                    : "border-rose-500/35 bg-[#162442]/80"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <label className={`flex items-start gap-2.5 ${canToggle ? "cursor-pointer" : ""}`}>
                    <input
                      type="checkbox"
                      checked={isChecked}
                      disabled={!canToggle}
                      onChange={() => {
                        if (!canToggle) return;
                        setSelectedIndices((prev) =>
                          prev.includes(idx) ? prev.filter((i) => i !== idx) : [...prev, idx]
                        );
                      }}
                      className="mt-0.5 accent-amber-400"
                    />
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isRec ? (
                          <span className="inline-flex items-center gap-1 rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-bold text-amber-200">
                            <AlertTriangle className="h-3 w-3" /> Рекомендация СТО
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-bold text-rose-200">
                            <Lock className="h-3 w-3" /> Критично · обязательно
                          </span>
                        )}
                        <span className="font-semibold text-vin-text">{item.name}</span>
                      </div>
                      <div className="mt-0.5 font-mono text-[11px] text-vin-muted">
                        {item.brand} {item.article} × {item.qty}
                      </div>
                      {item.dvi_note ? (
                        <div className="mt-0.5 text-[10px] text-vin-muted">{item.dvi_note}</div>
                      ) : null}
                    </div>
                  </label>
                  <div className="shrink-0 font-bold text-vin-text">
                    {item.line_total_rub.toLocaleString("ru-RU")} ₽
                  </div>
                </div>
              </div>
            );
          })}

          {(() => {
            const savedSet = new Set(
              data.items
                .map((it, i) => (it.selected !== false || it.dvi_status !== "recommended" ? i : -1))
                .filter((i) => i >= 0)
            );
            const curSet = new Set(selectedIndices);
            const isDirty =
              savedSet.size !== curSet.size || [...savedSet].some((i) => !curSet.has(i));
            const draftPartsSum = data.items.reduce((sum, it, i) => {
              const inc = it.dvi_status !== "recommended" ? true : curSet.has(i);
              return sum + (inc ? it.line_total_rub : 0);
            }, 0);
            const draftTotalRub = draftPartsSum + (data.labor_cost_rub || 0);
            return isDirty && data.status !== "succeeded" ? (
              <div className="flex flex-col gap-2 rounded-xl border border-amber-400/50 bg-amber-500/15 p-3 text-xs sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="font-bold text-amber-200">
                    Вы изменили набор рекомендаций: к оплате {draftTotalRub.toLocaleString("ru-RU")} ₽
                  </div>
                  <div className="text-[10px] text-amber-100/80">
                    Нажмите, чтобы перевыпустить QR СБП и чек 54-ФЗ на точную сумму в ЮKassa MCP
                  </div>
                </div>
                <button
                  type="button"
                  disabled={recalcBusy}
                  onClick={() => void handleRecalculateDvi()}
                  className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-amber-400 px-3 py-2 text-xs font-bold text-slate-950 hover:bg-amber-300 disabled:opacity-60"
                >
                  {recalcBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                  <span>Применить и обновить счёт ({draftTotalRub.toLocaleString("ru-RU")} ₽)</span>
                </button>
              </div>
            ) : null;
          })()}

          {recalcNotice ? (
            <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-2.5 text-[11px] text-emerald-200">
              {recalcNotice}
            </div>
          ) : null}

          {data.labor_cost_rub > 0 ? (
            <div className="flex items-center justify-between rounded-lg bg-[#162442]/70 px-3 py-2 text-xs">
              <div className="flex items-center gap-1.5 font-medium text-sky-300">
                <Wrench className="h-3.5 w-3.5" />
                <span>Работы по замене и диагностике СТО</span>
              </div>
              <div className="font-semibold text-vin-text">
                {data.labor_cost_rub.toLocaleString("ru-RU")} ₽
              </div>
            </div>
          ) : null}
        </div>

        <div className="mt-4 flex items-end justify-between border-t border-subtle pt-4">
          <div>
            <div className="text-xs text-vin-muted">Итого к оплате (СБП / Карта / По частям)</div>
            <div className="text-3xl font-bold text-vin-text">
              {data.client_total_rub.toLocaleString("ru-RU")} ₽
            </div>
            <div className="mt-0.5 text-xs text-sky-300">
              или По частям: 4 × {data.installments_per_part_rub.toLocaleString("ru-RU")} ₽ (0%)
            </div>
          </div>
          <div className="flex items-center gap-1 text-xs text-emerald-300">
            <ShieldCheck className="h-4 w-4" />
            <span>ЮKassa 54-ФЗ</span>
          </div>
        </div>

        {data.status !== "succeeded" ? (
          <div className="mt-5 space-y-3">
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
              <div className="flex items-center gap-1.5 font-semibold">
                <ShieldCheck className="h-4 w-4 text-vin-success" />
                <span>100% гарантия совместимости по VIN · Безопасная оплата ЮKassa 54-ФЗ</span>
              </div>
              <div className="mt-0.5 text-[11px] text-emerald-100/80">
                Сразу после оплаты чек 54-ФЗ придёт на телефон/email, а СТО получит детали со склада в работу.
              </div>
            </div>

            {data.sbp_qr_data ? (
              <div className="flex justify-center">
                <QrMatrix seed={data.sbp_qr_data} size={136} label="Оплата по СБП" />
              </div>
            ) : null}

            {(() => {
              const liveCheckoutUrl =
                data.confirmation_url ||
                (data.sbp_qr_data && data.sbp_qr_data.startsWith("https://")
                  ? data.sbp_qr_data
                  : null);
              return liveCheckoutUrl ? (
                <>
                  <a
                    href={liveCheckoutUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-vin-success py-3 text-sm font-bold text-slate-950 transition hover:brightness-110"
                  >
                    <ExternalLink className="h-4 w-4" />
                    <span>Перейти к оплате {data.client_total_rub.toLocaleString("ru-RU")} ₽ в ЮKassa ↗</span>
                  </a>
                  <div className="grid gap-2 sm:grid-cols-2">
                    <button
                      type="button"
                      disabled={paying}
                      onClick={handleCheckLiveStatus}
                      className="flex items-center justify-center gap-1.5 rounded-xl border border-sky-400/40 bg-sky-500/15 py-2.5 text-xs font-semibold text-sky-200 hover:bg-sky-500/25 disabled:opacity-60"
                    >
                      {paying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                      <span>Проверить оплату в ЮKassa MCP</span>
                    </button>
                    <button
                      type="button"
                      disabled={paying}
                      onClick={handlePayNow}
                      className="flex items-center justify-center gap-1.5 rounded-xl border border-subtle bg-[#162442] py-2.5 text-xs font-medium text-vin-muted hover:text-vin-text disabled:opacity-60"
                    >
                      <CreditCard className="h-3.5 w-3.5" />
                      <span>Демо-подтверждение (стенд)</span>
                    </button>
                  </div>
                </>
              ) : (
                <button
                  type="button"
                  disabled={paying}
                  onClick={handlePayNow}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-vin-success py-3 text-sm font-semibold text-slate-950 transition hover:brightness-110 disabled:opacity-60"
                >
                  {paying ? <Loader2 className="h-4 w-4 animate-spin" /> : <CreditCard className="h-4 w-4" />}
                  <span>Оплатить {data.client_total_rub.toLocaleString("ru-RU")} ₽ через ЮKassa СБП</span>
                </button>
              );
            })()}
          </div>
        ) : (
          <div className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-xs text-emerald-200">
            <CheckCircle2 className="h-5 w-5 shrink-0 text-vin-success" />
            <div>
              Оплата успешно проведена через ЮKassa! Запчасти автоматически отправлены со склада к вашему подъёмнику в {data.sto_company_name}.
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
