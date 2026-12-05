"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Loader2,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import type { AntiCounterfeitResult } from "@/lib/types";

/**
 * Strictly optional (collapsed by default) AI Anti-Counterfeit & Честный ЗНАК checker.
 */
export function AntiCounterfeitWidget() {
  const [open, setOpen] = useState(false);
  const [brand, setBrand] = useState("MANN-FILTER");
  const [article, setArticle] = useState("W811/80");
  const [datamatrix, setDatamatrix] = useState("010460702100112221VINAI9981");
  const [priceRub, setPriceRub] = useState("690");
  const [photoNotes, setPhotoNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AntiCounterfeitResult | null>(null);

  async function runCheck(custom?: {
    brand: string;
    article: string;
    datamatrix: string;
    price: string;
    notes: string;
  }) {
    setLoading(true);
    try {
      const res = await fetch("/api/v1/agent/anti-counterfeit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          brand: custom?.brand ?? brand,
          article: custom?.article ?? article,
          datamatrix_or_serial: (custom?.datamatrix ?? datamatrix) || undefined,
          purchase_price_rub: Number(custom?.price ?? priceRub) || undefined,
          photo_notes: (custom?.notes ?? photoNotes) || undefined,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setResult(data.verification);
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="vin-card p-4">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between gap-2 text-left"
      >
        <div className="flex items-center gap-2">
          <ScanSearch className="h-4 w-4 text-vin-accent-bright" />
          <span className="text-xs font-bold uppercase tracking-wider text-vin-text">
            ИИ-детектор контрафакта и «Честный ЗНАК»
          </span>
          <span className="rounded-full border border-subtle bg-[#0A1120] px-2 py-0.5 text-[10px] text-vin-muted">
            По желанию · необязательно
          </span>
        </div>
        {open ? <ChevronUp className="h-4 w-4 text-vin-muted" /> : <ChevronDown className="h-4 w-4 text-vin-muted" />}
      </button>

      {open ? (
        <div className="mt-4 space-y-3 border-t border-subtle pt-4">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                setBrand("MANN-FILTER");
                setArticle("W811/80");
                setDatamatrix("010460702100112221VINAI9981");
                setPriceRub("690");
                setPhotoNotes("Чёткая UV-маркировка даты на корпусе");
                runCheck({
                  brand: "MANN-FILTER",
                  article: "W811/80",
                  datamatrix: "010460702100112221VINAI9981",
                  price: "690",
                  notes: "Чёткая UV-маркировка даты на корпусе",
                });
              }}
              className="rounded-lg border border-emerald-500/35 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300"
            >
              Тест: Оригинал MANN + Честный ЗНАК
            </button>
            <button
              type="button"
              onClick={() => {
                setBrand("Hyundai/Kia Mobis");
                setArticle("26300-35505");
                setDatamatrix("FAKE-000000-COPY");
                setPriceRub("210");
                setPhotoNotes("Смазанный шрифт, нет голограммы");
                runCheck({
                  brand: "Hyundai/Kia Mobis",
                  article: "26300-35505",
                  datamatrix: "FAKE-000000-COPY",
                  price: "210",
                  notes: "Смазанный шрифт, нет голограммы",
                });
              }}
              className="rounded-lg border border-red-500/35 bg-red-500/10 px-3 py-1.5 text-xs font-medium text-red-300"
            >
              Тест: Подозрительная подделка Mobis
            </button>
          </div>

          <div className="grid gap-2 sm:grid-cols-4">
            <input
              value={brand}
              onChange={(e) => setBrand(e.target.value)}
              placeholder="Бренд"
              className="rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-xs text-vin-text"
            />
            <input
              value={article}
              onChange={(e) => setArticle(e.target.value)}
              placeholder="Артикул"
              className="rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 font-mono text-xs text-vin-text"
            />
            <input
              value={datamatrix}
              onChange={(e) => setDatamatrix(e.target.value)}
              placeholder="Код Честный ЗНАК / DataMatrix"
              className="rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 font-mono text-xs text-vin-text"
            />
            <input
              value={priceRub}
              onChange={(e) => setPriceRub(e.target.value)}
              placeholder="Цена ₽"
              className="rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-xs text-vin-text"
            />
          </div>

          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              value={photoNotes}
              onChange={(e) => setPhotoNotes(e.target.value)}
              placeholder="Описание фото/упаковки (опционально: голограмма, UV-шрифт, следы)"
              className="flex-1 rounded-lg border border-subtle bg-[#0A1120] px-3 py-2 text-xs text-vin-text"
            />
            <button
              type="button"
              disabled={loading}
              onClick={() => runCheck()}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-sky-500/20 px-4 py-2 text-xs font-semibold text-sky-300 ring-1 ring-sky-400/40 hover:bg-vin-accent hover:text-slate-950"
            >
              {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ScanSearch className="h-3.5 w-3.5" />}
              <span>Проверить деталь</span>
            </button>
          </div>

          {result ? (
            <div
              className={`rounded-xl border p-3.5 text-xs ${
                result.verdict === "authentic"
                  ? "border-emerald-500/35 bg-emerald-500/10"
                  : result.verdict === "suspicious"
                  ? "border-amber-500/35 bg-amber-500/10"
                  : "border-red-500/40 bg-red-500/10"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-bold">
                  {result.verdict === "authentic" ? (
                    <ShieldCheck className="h-4 w-4 text-vin-success" />
                  ) : (
                    <ShieldAlert className="h-4 w-4 text-vin-error" />
                  )}
                  <span className="text-vin-text">
                    {result.brand} {result.article} · Риск контрафакта: {result.risk_score}/100 (уверенность {result.confidence_pct}%)
                  </span>
                </div>
              </div>
              <p className="mt-1.5 text-vin-text">{result.recommendation}</p>
              {result.neural_expert_comment ? (
                <div className="mt-2 rounded-lg border border-sky-400/30 bg-sky-500/10 p-2 text-[11px] text-sky-200">
                  <b>Комментарий нейросети VIN.AI:</b> {result.neural_expert_comment}
                </div>
              ) : null}
              <div className="mt-2 grid gap-1.5 sm:grid-cols-3">
                {result.checks.map((c, idx) => (
                  <div key={idx} className="rounded-lg bg-[#0A1120]/80 p-2">
                    <div className="flex items-center gap-1 font-semibold">
                      {c.status === "pass" ? (
                        <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                      ) : (
                        <AlertTriangle className="h-3 w-3 text-amber-400" />
                      )}
                      <span className="text-vin-text">{c.title}</span>
                    </div>
                    <div className="mt-0.5 text-[11px] text-vin-muted">{c.detail}</div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
