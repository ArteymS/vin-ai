"use client";

import React, { useMemo, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronUp,
  CreditCard,
  Filter,
  Layers,
  Link2,
  Search,
  ShieldCheck,
  ShoppingCart,
  Warehouse,
} from "lucide-react";
import { useStoreCart } from "@/lib/store-cart";
import type {
  CartBundle,
  CartTier,
  CatalogOfferGroup,
  CatalogVariantOffer,
  DeliveryOption,
  ProfileType,
} from "@/lib/types";

interface AllOffersExplorerProps {
  groups: CatalogOfferGroup[];
  profileType: ProfileType;
  referenceDeliveryOptions?: DeliveryOption[];
  vatRatePct?: number;
  onSelectCustomCart: (cart: CartBundle) => void;
  onSelectCustomStoLink?: (cart: CartBundle) => void;
}

type TierFilter = "all" | "in_stock" | CartTier;
type SortMode = "recommended" | "price_asc" | "speed_asc";

const TIER_BADGE_STYLES: Record<CartTier, string> = {
  contract: "bg-amber-500/15 text-amber-300",
  budget: "bg-emerald-500/15 text-emerald-300",
  optimum: "bg-sky-500/20 text-sky-300",
  original: "bg-slate-700/80 text-vin-metallic",
};

export function AllOffersExplorer({
  groups,
  profileType,
  referenceDeliveryOptions,
  vatRatePct = 5,
  onSelectCustomCart,
  onSelectCustomStoLink,
}: AllOffersExplorerProps) {
  const [expanded, setExpanded] = useState(false);
  const [tierFilter, setTierFilter] = useState<TierFilter>("all");
  const [sortMode, setSortMode] = useState<SortMode>("recommended");
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedByGroup, setSelectedByGroup] = useState<Record<string, string>>({});
  const { addBundle } = useStoreCart();

  const totalVariantsCount = useMemo(
    () => groups.reduce((acc, g) => acc + g.variants.length, 0),
    [groups]
  );

  const uniqueSuppliersCount = useMemo(() => {
    const sup = new Set<string>();
    for (const g of groups) {
      for (const v of g.variants) {
        sup.add(v.supplier);
      }
    }
    return sup.size;
  }, [groups]);

  function getActiveVariant(group: CatalogOfferGroup): CatalogVariantOffer | undefined {
    const pickedId = selectedByGroup[group.key];
    if (pickedId) {
      const match = group.variants.find((v) => v.variant_id === pickedId);
      if (match) return match;
    }
    return group.variants.find((v) => !v.is_deficit) || group.variants[0];
  }

  const customSummary = useMemo(() => {
    const selectedPairs: Array<{ group: CatalogOfferGroup; variant: CatalogVariantOffer }> = [];
    for (const g of groups) {
      const v = getActiveVariant(g);
      if (v) selectedPairs.push({ group: g, variant: v });
    }
    const subtotal = selectedPairs.reduce((sum, p) => sum + p.variant.line_total_rub, 0);
    const minProfitFloor = profileType === "b2b" ? 400 : 500;
    const wholesaleTotal = selectedPairs.reduce(
      (sum, p) => sum + p.variant.wholesale_price_rub * p.group.qty,
      0
    );
    // Ensure custom assembly respects Zero-Loss floor
    const guardedTotal = Math.max(subtotal, wholesaleTotal + minProfitFloor + 120);
    const vatAmount = Math.round((guardedTotal * vatRatePct) / (100 + vatRatePct));
    const maxEtaHours = selectedPairs.reduce(
      (maxH, p) => Math.max(maxH, p.variant.delivery_hours),
      1.5
    );
    const totalWeight = selectedPairs.reduce(
      (w, p) => w + (p.group.weight_kg || 1) * p.group.qty,
      0
    );
    return {
      selectedPairs,
      subtotal,
      guardedTotal,
      vatAmount,
      perPart: Math.round(guardedTotal / 4),
      maxEtaHours,
      totalWeight: Math.round(totalWeight * 100) / 100,
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groups, selectedByGroup, profileType, vatRatePct]);

  function buildCustomBundle(): CartBundle {
    return {
      tier: "optimum",
      title: "Своя сборка (Каталог поставщиков)",
      subtitle: `${customSummary.selectedPairs.length} поз. вручную от ${uniqueSuppliersCount} складов`,
      badge: "Ручной выбор",
      recommended: true,
      warranty: "От 12 до 24 мес. по брендам",
      profile_type: profileType,
      pricing_mode_label:
        profileType === "b2b"
          ? `Оптовая колонка СТО (в т.ч. НДС ${vatRatePct}% по УПД ЭДО)`
          : `Розничная цена (в т.ч. НДС ${vatRatePct}%)`,
      subtotal_rub: customSummary.guardedTotal,
      bundle_discount_rub: 0,
      delivery_cost_rub: 0,
      total_rub: customSummary.guardedTotal,
      vat_rate_pct: vatRatePct,
      vat_amount_rub: customSummary.vatAmount,
      labor_hours: 1.0,
      labor_estimate_rub: 2400,
      core_rebate_rub: 0,
      installments_per_part_rub: customSummary.perPart,
      installments_label: `По частям: 4 × ${customSummary.perPart.toLocaleString("ru-RU")} ₽ (0%)`,
      delivery_method: "Самовывоз или выбор из 9 служб при оплате",
      delivery_eta: `${customSummary.maxEtaHours} ч`,
      delivery_hours: customSummary.maxEtaHours,
      stock_status: "in_stock",
      stock_label: "Сборка по выбранным складам",
      total_weight_kg: Math.max(0.5, customSummary.totalWeight),
      is_oversized_cargo: customSummary.totalWeight > 20,
      edo_available: profileType === "b2b",
      delivery_options: referenceDeliveryOptions,
      items: customSummary.selectedPairs.map(({ group, variant }) => ({
        name: group.name,
        brand: variant.brand,
        article: variant.article,
        oem_number: variant.oem_number,
        qty: group.qty,
        unit_price_rub: variant.unit_price_rub,
        line_total_rub: variant.line_total_rub,
        supplier: variant.supplier,
        stock_qty: variant.stock_qty,
        delivery_hours: variant.delivery_hours,
        is_deficit: variant.is_deficit,
        autonomous_note: variant.note || null,
        is_upsell: false,
      })),
    };
  }

  function filterAndSort(variants: CatalogVariantOffer[]): CatalogVariantOffer[] {
    const q = searchTerm.trim().toLowerCase();
    const filtered = variants.filter((v) => {
      if (tierFilter === "in_stock" && !v.in_stock_today) return false;
      if (
        tierFilter !== "all" &&
        tierFilter !== "in_stock" &&
        v.tier !== tierFilter
      ) {
        return false;
      }
      if (q) {
        const hay = `${v.brand} ${v.article} ${v.supplier} ${v.oem_number}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const copy = [...filtered];
    if (sortMode === "price_asc") {
      copy.sort((a, b) => a.unit_price_rub - b.unit_price_rub);
    } else if (sortMode === "speed_asc") {
      copy.sort((a, b) => a.delivery_hours - b.delivery_hours);
    }
    return copy;
  }

  if (!groups || groups.length === 0) return null;

  return (
    <section className="vin-card overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex w-full flex-wrap items-center justify-between gap-3 p-4 text-left transition hover:bg-[#162442]/60 sm:px-5"
      >
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-sky-500/15 text-vin-accent-bright">
            <Layers className="h-4.5 w-4.5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-bold text-vin-text sm:text-base">
                Все предложения поставщиков и ручная сборка корзины
              </span>
              <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-sky-300">
                {totalVariantsCount} вариантов · {uniqueSuppliersCount} складов
              </span>
            </div>
            <p className="mt-0.5 text-xs text-vin-muted">
              Сверху 4 быстрые ИИ-корзины за 10 секунд — здесь можно развернуть все бренды, сроки и склады по каждой детали и собрать свой комплект.
            </p>
          </div>
        </div>
        <div className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/35 bg-sky-500/10 px-3 py-1.5 text-xs font-semibold text-sky-300">
          <span>{expanded ? "Свернуть каталог" : "Развернуть все варианты"}</span>
          {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </div>
      </button>

      {expanded ? (
        <div className="space-y-4 border-t border-subtle p-4 sm:p-5">
          {/* Filters, search & sort bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-subtle bg-[#0A1120]/80 p-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <Filter className="mr-1 h-3.5 w-3.5 text-vin-muted" />
              {(
                [
                  ["all", "Все"],
                  ["in_stock", "Сегодня ≤ 6 ч"],
                  ["optimum", "Оптимум OES"],
                  ["original", "Оригинал"],
                  ["budget", "Бюджет"],
                  ["contract", "Контракт"],
                ] as Array<[TierFilter, string]>
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setTierFilter(id)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                    tierFilter === id
                      ? "bg-vin-accent text-slate-950 font-semibold"
                      : "bg-[#162442] text-vin-muted hover:text-vin-text"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-vin-muted" />
                <input
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Бренд, артикул, склад..."
                  className="w-48 rounded-lg border border-subtle bg-[#111C33] py-1.5 pl-8 pr-2.5 text-xs text-vin-text placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
                />
              </div>
              <select
                value={sortMode}
                onChange={(e) => setSortMode(e.target.value as SortMode)}
                className="rounded-lg border border-subtle bg-[#111C33] px-2.5 py-1.5 text-xs text-vin-text focus:border-sky-400 focus:outline-none"
              >
                <option value="recommended">Сначала рекомендуемые ИИ</option>
                <option value="price_asc">Сначала дешевле ↑</option>
                <option value="speed_asc">Сначала быстрее ↑</option>
              </select>
            </div>
          </div>

          {/* Groups by SKU */}
          <div className="space-y-4">
            {groups.map((group) => {
              const active = getActiveVariant(group);
              const visibleVariants = filterAndSort(group.variants);
              return (
                <div
                  key={group.key}
                  className="rounded-xl border border-subtle bg-[#0A1120]/60 p-3.5"
                >
                  <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="text-sm font-bold text-vin-text">{group.name}</span>
                      <span className="ml-2 rounded bg-[#162442] px-2 py-0.5 font-mono text-[11px] text-sky-300">
                        OEM {group.oem_number} · ×{group.qty} шт.
                      </span>
                    </div>
                    {active ? (
                      <span className="text-xs text-emerald-300">
                        Выбрано: <b>{active.brand}</b> ({active.line_total_rub.toLocaleString("ru-RU")} ₽)
                      </span>
                    ) : null}
                  </div>

                  {visibleVariants.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-subtle p-3 text-xs text-vin-muted">
                      По выбранным фильтрам вариантов нет — сбросьте фильтр или поиск.
                    </div>
                  ) : (
                    <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
                      {visibleVariants.map((v) => {
                        const isPicked = active?.variant_id === v.variant_id;
                        return (
                          <button
                            key={v.variant_id}
                            type="button"
                            onClick={() =>
                              setSelectedByGroup((prev) => ({
                                ...prev,
                                [group.key]: v.variant_id,
                              }))
                            }
                            className={`flex flex-col justify-between rounded-xl border p-3 text-left transition ${
                              isPicked
                                ? "border-sky-400 bg-sky-500/15 shadow-vin-glow"
                                : "border-subtle bg-[#111C33] hover:border-sky-400/45"
                            }`}
                          >
                            <div>
                              <div className="flex items-start justify-between gap-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                                    TIER_BADGE_STYLES[v.tier]
                                  }`}
                                >
                                  {v.tier_label}
                                </span>
                                <span
                                  className={`text-[11px] font-semibold ${
                                    v.is_deficit
                                      ? "text-red-300"
                                      : v.in_stock_today
                                      ? "text-emerald-300"
                                      : "text-sky-300"
                                  }`}
                                >
                                  {v.delivery_hours} ч · {v.stock_qty} шт.
                                </span>
                              </div>
                              <div className="mt-1.5 flex items-baseline justify-between gap-2">
                                <div className="text-xs font-bold text-vin-text">
                                  {v.brand}{" "}
                                  <code className="font-mono font-normal text-vin-muted">
                                    {v.article}
                                  </code>
                                </div>
                                <div className="shrink-0 text-sm font-bold text-vin-text">
                                  {v.line_total_rub.toLocaleString("ru-RU")} ₽
                                </div>
                              </div>
                              <div className="mt-1 flex items-center gap-1 text-[11px] text-vin-muted">
                                <Warehouse className="h-3 w-3 shrink-0 text-sky-400" />
                                <span className="truncate">
                                  {v.supplier} ({v.warehouse_city})
                                </span>
                              </div>
                              {v.note ? (
                                <div className="mt-1 text-[10px] text-sky-300">✦ {v.note}</div>
                              ) : null}
                            </div>
                            <div className="mt-2 flex items-center justify-between border-t border-subtle/60 pt-1.5 text-[10px] text-vin-muted">
                              <span>Надёжность: {Math.round(v.reliability_score * 100)}%</span>
                              <span
                                className={`inline-flex items-center gap-1 font-semibold ${
                                  isPicked ? "text-emerald-300" : "text-sky-300"
                                }`}
                              >
                                {isPicked ? (
                                  <>
                                    <Check className="h-3 w-3" /> В вашей сборке
                                  </>
                                ) : (
                                  "Выбрать"
                                )}
                              </span>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Sticky summary footer for custom kit checkout */}
          <div className="flex flex-col justify-between gap-3 rounded-xl border border-sky-400/40 bg-[#162442] p-4 sm:flex-row sm:items-center">
            <div className="space-y-0.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
                <ShieldCheck className="h-4 w-4" />
                <span>
                  Своя сборка ({customSummary.selectedPairs.length} поз.) · Защита от минуса + НДС {vatRatePct}% ({customSummary.vatAmount.toLocaleString("ru-RU")} ₽)
                </span>
              </div>
              <div className="flex flex-wrap items-baseline gap-3">
                <span className="text-xl font-bold text-vin-text">
                  {customSummary.guardedTotal.toLocaleString("ru-RU")} ₽
                </span>
                <span className="text-xs text-emerald-300">
                  По частям: 4 × {customSummary.perPart.toLocaleString("ru-RU")} ₽ (0%)
                </span>
                <span className="text-xs text-vin-muted">
                  Макс. срок со склада: {customSummary.maxEtaHours} ч
                </span>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => onSelectCustomCart(buildCustomBundle())}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-vin-accent px-4 py-2.5 text-xs font-bold text-slate-950 transition hover:bg-vin-accent-bright sm:text-sm"
              >
                <CreditCard className="h-4 w-4" />
                <span>Оплатить свою сборку через ЮKassa</span>
              </button>
              <button
                type="button"
                onClick={() => addBundle(buildCustomBundle())}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-sky-400/40 bg-sky-500/15 px-3 py-2.5 text-xs font-semibold text-sky-200 transition hover:bg-sky-500/25"
              >
                <ShoppingCart className="h-3.5 w-3.5" />
                <span>В корзину</span>
              </button>
              {profileType === "b2b" && onSelectCustomStoLink ? (
                <button
                  type="button"
                  onClick={() => onSelectCustomStoLink(buildCustomBundle())}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-amber-400/40 bg-amber-500/15 px-3 py-2.5 text-xs font-semibold text-amber-200 transition hover:bg-amber-500/25"
                >
                  <Link2 className="h-3.5 w-3.5" />
                  <span>Ссылка клиенту СТО</span>
                </button>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
