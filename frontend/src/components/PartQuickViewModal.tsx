"use client";

import React, { useEffect, useState } from "react";
import {
  Award,
  CheckCircle2,
  Heart,
  Loader2,
  ShieldCheck,
  ShoppingCart,
  Star,
  X,
} from "lucide-react";
import { useStoreCart } from "@/lib/store-cart";
import type { StoreCartItem } from "@/lib/types";

interface PartSpecsPayload {
  article: string;
  brand: string;
  name: string;
  origin_country: string;
  chestny_znak: string;
  warranty: string;
  sto_rating: number;
  reviews_count: number;
  oem_crosses: string[];
  specs: Array<{ label: string; value: string }>;
}

interface PartQuickViewModalProps {
  item: StoreCartItem;
  onClose: () => void;
}

export function PartQuickViewModal({ item, onClose }: PartQuickViewModalProps) {
  const { addItem, toggleFavorite, isFavorite } = useStoreCart();
  const [specs, setSpecs] = useState<PartSpecsPayload | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetch(
      `/api/v1/agent/part-specs?article=${encodeURIComponent(item.article)}&brand=${encodeURIComponent(
        item.brand
      )}&name=${encodeURIComponent(item.name)}`
    )
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setSpecs(d))
      .finally(() => setLoading(false));
  }, [item.article, item.brand, item.name]);

  const fav = isFavorite(item.article);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-subtle bg-[#111C33] p-5 shadow-2xl sm:p-6">
        <button
          type="button"
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-vin-muted hover:bg-[#162442] hover:text-vin-text"
          aria-label="Закрыть карточку детали"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="pr-8">
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 font-bold text-sky-300">
              {item.brand}
            </span>
            <code className="rounded bg-[#0A1120] px-2 py-0.5 font-mono text-vin-muted">
              {item.article}
            </code>
            {specs ? (
              <span className="inline-flex items-center gap-1 text-amber-300 font-semibold">
                <Star className="h-3.5 w-3.5 fill-amber-300" /> {specs.sto_rating} СТО ({specs.reviews_count})
              </span>
            ) : null}
          </div>
          <h3 className="mt-2 text-lg font-bold text-vin-text">{item.name}</h3>
          <p className="mt-0.5 text-xs text-vin-muted">
            Склад: {item.supplier} · Доставка {item.delivery_hours} ч
          </p>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-subtle bg-[#0A1120] p-3.5">
          <div>
            <div className="text-[11px] text-vin-muted">Цена за шт. (в т.ч. НДС 5%)</div>
            <div className="text-2xl font-bold text-vin-text">
              {item.unit_price_rub.toLocaleString("ru-RU")} ₽
            </div>
          </div>
          <div className="text-right text-[11px] text-emerald-300 space-y-0.5">
            <div className="flex items-center justify-end gap-1 font-semibold">
              <ShieldCheck className="h-3.5 w-3.5" /> 100% VIN-гарантия
            </div>
            <div className="flex items-center justify-end gap-1 text-amber-300">
              <Award className="h-3.5 w-3.5" /> +{Math.max(10, Math.round(item.unit_price_rub * 0.05))} Баллов Гаража
            </div>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-8 text-xs text-vin-muted">
            <Loader2 className="h-4 w-4 animate-spin" /> Загрузка характеристик и OEM-кроссов...
          </div>
        ) : specs ? (
          <div className="mt-4 space-y-3 text-xs">
            <div className="grid gap-2 sm:grid-cols-2">
              {specs.specs.map((row) => (
                <div key={row.label} className="rounded-lg bg-[#0A1120]/75 p-2.5">
                  <div className="text-[10px] text-vin-muted">{row.label}</div>
                  <div className="mt-0.5 font-semibold text-vin-text">{row.value}</div>
                </div>
              ))}
            </div>

            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-[11px] text-emerald-200 space-y-1">
              <div className="flex items-center gap-1.5 font-semibold">
                <CheckCircle2 className="h-3.5 w-3.5 text-vin-success" />
                <span>{specs.origin_country} · {specs.chestny_znak}</span>
              </div>
              <div className="text-emerald-100/80">Гарантия: {specs.warranty}</div>
            </div>

            <div>
              <div className="mb-1 text-[11px] font-semibold uppercase text-vin-muted">
                OEM-номера и кроссы
              </div>
              <div className="flex flex-wrap gap-1.5">
                {specs.oem_crosses.map((code) => (
                  <code
                    key={code}
                    className="rounded border border-subtle bg-[#0A1120] px-2 py-0.5 font-mono text-[11px] text-sky-300"
                  >
                    {code}
                  </code>
                ))}
              </div>
            </div>
          </div>
        ) : null}

        <div className="mt-5 flex gap-2">
          <button
            type="button"
            onClick={() => {
              addItem(item, true);
              onClose();
            }}
            className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-vin-accent py-2.5 text-xs font-bold text-slate-950 hover:bg-vin-accent-bright"
          >
            <ShoppingCart className="h-4 w-4" />
            <span>Добавить в корзину магазина</span>
          </button>
          <button
            type="button"
            onClick={() => toggleFavorite(item)}
            className={`inline-flex items-center justify-center gap-1.5 rounded-xl border px-3.5 py-2.5 text-xs font-semibold ${
              fav
                ? "border-rose-400/40 bg-rose-500/15 text-rose-300"
                : "border-subtle bg-[#162442] text-vin-text hover:border-rose-400/40"
            }`}
          >
            <Heart className={`h-4 w-4 ${fav ? "fill-rose-400 text-rose-400" : ""}`} />
            <span>{fav ? "В избранном" : "В избранное"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
