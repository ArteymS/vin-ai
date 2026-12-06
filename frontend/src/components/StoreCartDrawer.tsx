"use client";

import React, { useState } from "react";
import {
  Award,
  Car,
  CreditCard,
  Heart,
  Minus,
  Plus,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Trash2,
  X,
} from "lucide-react";
import { useStoreCart } from "@/lib/store-cart";
import type { CartBundle, StoreCartItem } from "@/lib/types";
import { YooKassaCheckoutModal } from "./YooKassaCheckoutModal";

export const QUICK_ADD_HITS: StoreCartItem[] = [
  {
    id: "OIL-5W30-4L-Ros",
    name: "Моторное масло Shell Helix Ultra 5W-30 (4 л)",
    brand: "Shell",
    article: "550046361",
    oem_number: "API SP / ACEA A3/B4",
    qty: 1,
    unit_price_rub: 3890,
    supplier: "Rossko ЦС Москва",
    delivery_hours: 2,
  },
  {
    id: "BOSCH-3397007297-Arm",
    name: "Щётки стеклоочистителя Bosch Aerotwin (к-т)",
    brand: "Bosch",
    article: "3397007297",
    oem_number: "600/450 мм",
    qty: 1,
    unit_price_rub: 2150,
    supplier: "Armtek Москва",
    delivery_hours: 2,
  },
  {
    id: "DOT4-ATE-1L-Berg",
    name: "Тормозная жидкость ATE SL.6 DOT 4 (1 л)",
    brand: "ATE",
    article: "03.9901-6402.2",
    oem_number: "DOT4 Class 6",
    qty: 1,
    unit_price_rub: 1290,
    supplier: "Berg Юг",
    delivery_hours: 1.5,
  },
  {
    id: "ANTIFREEZE-G12-Ros",
    name: "Антифриз Felix Carbox G12+ красный (5 кг)",
    brand: "Felix",
    article: "430206024",
    oem_number: "G12+ (-40°C)",
    qty: 1,
    unit_price_rub: 1450,
    supplier: "Rossko ЦС Москва",
    delivery_hours: 2,
  },
];

export function StoreCartDrawer() {
  const {
    items,
    favorites,
    activeVehicle,
    totalCount,
    totalRub,
    isOpen,
    closeCart,
    addItem,
    updateQty,
    removeItem,
    clearCart,
    toggleFavorite,
    isFavorite,
    promoCode,
    promoDiscountRub,
    promoLabel,
    applyPromoCode,
    clearPromoCode,
    buildCheckoutBundle,
  } = useStoreCart();

  const [tab, setTab] = useState<"cart" | "favorites">("cart");
  const [checkoutCart, setCheckoutCart] = useState<CartBundle | null>(null);
  const [promoInput, setPromoInput] = useState(promoCode || "");
  const [promoMsg, setPromoMsg] = useState<string | null>(null);

  if (!isOpen && !checkoutCart) return null;

  const FREE_SHIPPING_THRESHOLD = 5000;
  const finalPayableRub = Math.max(0, totalRub - promoDiscountRub);
  const missingForFreeShipping = Math.max(0, FREE_SHIPPING_THRESHOLD - finalPayableRub);
  const shippingPct = Math.min(100, Math.round((finalPayableRub / FREE_SHIPPING_THRESHOLD) * 100));
  const estimatedCashback = Math.max(10, Math.round(finalPayableRub * 0.05));

  const joinedNames = items.map((i) => i.name.toLowerCase()).join(" ");
  const missingCompanions: StoreCartItem[] = [];
  if (joinedNames.includes("масл") && !joinedNames.includes("фильтр")) {
    missingCompanions.push(
      {
        id: "COMP-W811-Ros",
        name: "Фильтр масляный MANN-FILTER W811/80",
        brand: "MANN-FILTER",
        article: "W811/80",
        oem_number: "26300-35505",
        qty: 1,
        unit_price_rub: 790,
        supplier: "Rossko ЦС Москва",
        delivery_hours: 1.6,
      },
      {
        id: "COMP-PLUG-RING",
        name: "Уплотнительное кольцо сливной пробки",
        brand: "Hyundai/Kia OEM",
        article: "21513-23001",
        oem_number: "21513-23001",
        qty: 1,
        unit_price_rub: 90,
        supplier: "Armtek Москва",
        delivery_hours: 1.6,
      }
    );
  }
  if (joinedNames.includes("диск") && !joinedNames.includes("колодк")) {
    missingCompanions.push({
      id: "COMP-PADS-SP1849",
      name: "Колодки тормозные передние Sangsin Hi-Q",
      brand: "Sangsin",
      article: "SP1849",
      oem_number: "58101-H0A00",
      qty: 1,
      unit_price_rub: 2390,
      supplier: "Armtek Москва",
      delivery_hours: 2.0,
    });
  }
  if (joinedNames.includes("колодк") && !joinedNames.includes("смазк")) {
    missingCompanions.push({
      id: "COMP-TRW-PFG110",
      name: "Смазка направляющих суппорта TRW PFG110",
      brand: "TRW",
      article: "PFG110",
      oem_number: "PFG110",
      qty: 1,
      unit_price_rub: 390,
      supplier: "Rossko ЦС Москва",
      delivery_hours: 1.6,
    });
  }

  return (
    <>
      {isOpen ? (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-sm">
          <div className="flex h-full w-full max-w-md flex-col border-l border-subtle bg-[#0E172B] shadow-2xl">
            <div className="flex items-center justify-between border-b border-subtle px-5 py-4">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-500/15 text-vin-accent-bright">
                  <ShoppingCart className="h-4.5 w-4.5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-vin-text">Корзина магазина VIN.AI</h2>
                  <p className="text-[11px] text-vin-muted">
                    Свободный набор деталей · Оплата в 1 счёт ЮKassa
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={closeCart}
                className="rounded-lg p-1.5 text-vin-muted hover:bg-[#162442] hover:text-vin-text"
                aria-label="Закрыть корзину"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Tabs */}
            <div className="grid grid-cols-2 gap-2 border-b border-subtle px-5 py-2.5">
              <button
                type="button"
                onClick={() => setTab("cart")}
                className={`flex items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-semibold transition ${
                  tab === "cart"
                    ? "bg-vin-accent text-slate-950"
                    : "bg-[#162442] text-vin-muted hover:text-vin-text"
                }`}
              >
                <ShoppingBag className="h-3.5 w-3.5" />
                <span>Корзина ({totalCount})</span>
              </button>
              <button
                type="button"
                onClick={() => setTab("favorites")}
                className={`flex items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-semibold transition ${
                  tab === "favorites"
                    ? "bg-vin-accent text-slate-950"
                    : "bg-[#162442] text-vin-muted hover:text-vin-text"
                }`}
              >
                <Heart className="h-3.5 w-3.5" />
                <span>Избранное ({favorites.length})</span>
              </button>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              {/* Free shipping threshold progress */}
              {items.length > 0 ? (
                <div className="rounded-xl border border-sky-400/30 bg-[#0A1120] p-3 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sky-200">
                      {missingForFreeShipping === 0
                        ? "Бесплатная экспресс-доставка активирована ✓"
                        : `До бесплатной доставки: ${missingForFreeShipping.toLocaleString("ru-RU")} ₽`}
                    </span>
                    <span className="font-mono text-[11px] text-emerald-300">{shippingPct}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full transition-all ${
                        missingForFreeShipping === 0 ? "bg-emerald-400" : "bg-sky-400"
                      }`}
                      style={{ width: `${shippingPct}%` }}
                    />
                  </div>
                </div>
              ) : null}

              {missingCompanions.length > 0 ? (
                <div className="rounded-xl border border-amber-400/35 bg-amber-500/10 p-3 text-xs space-y-2">
                  <div className="font-semibold text-amber-200">
                    ИИ-проверка комплектности узла: не забудьте при замене
                  </div>
                  {missingCompanions.map((comp) => (
                    <div
                      key={comp.id}
                      className="flex items-center justify-between gap-2 rounded-lg bg-[#0A1120]/85 px-2.5 py-2"
                    >
                      <div className="min-w-0">
                        <div className="truncate font-medium text-vin-text">{comp.name}</div>
                        <div className="text-[10px] text-vin-muted">
                          {comp.brand} · {comp.unit_price_rub.toLocaleString("ru-RU")} ₽ · {comp.delivery_hours} ч
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => addItem(comp)}
                        className="shrink-0 rounded-lg bg-amber-400 px-2.5 py-1 text-[11px] font-bold text-slate-950 hover:bg-amber-300"
                      >
                        + Доложить
                      </button>
                    </div>
                  ))}
                </div>
              ) : null}

              {activeVehicle ? (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
                  <Car className="h-4 w-4 shrink-0 text-vin-success" />
                  <div className="min-w-0">
                    <div className="truncate font-semibold">
                      Авто из Гаража: {activeVehicle.brand} {activeVehicle.model} ({activeVehicle.year})
                    </div>
                    <div className="truncate text-[10px] text-emerald-100/80">
                      VIN {activeVehicle.vin_or_frame} · Совместимость проверена ✓
                    </div>
                  </div>
                </div>
              ) : null}

              {tab === "cart" ? (
                items.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-subtle bg-[#0A1120]/70 p-6 text-center">
                    <ShoppingCart className="mx-auto h-8 w-8 text-slate-500" />
                    <div className="mt-2 text-sm font-semibold text-vin-text">Корзина пока пуста</div>
                    <p className="mt-1 text-xs text-vin-muted">
                      Добавляйте отдельные детали из ИИ-подбора, каталога поставщиков или быстрых хитов ниже.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {items.map((item) => (
                      <div
                        key={item.id}
                        className="rounded-xl border border-subtle bg-[#111C33] p-3 text-xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="font-semibold text-vin-text">{item.name}</div>
                            <div className="mt-0.5 font-mono text-[11px] text-vin-muted">
                              {item.brand} · {item.article}
                            </div>
                            <div className="mt-0.5 text-[10px] text-sky-300">
                              {item.supplier} · {item.delivery_hours} ч
                            </div>
                          </div>
                          <div className="text-right font-bold text-vin-text shrink-0">
                            {(item.unit_price_rub * item.qty).toLocaleString("ru-RU")} ₽
                          </div>
                        </div>

                        <div className="mt-2.5 flex items-center justify-between border-t border-subtle/60 pt-2">
                          <div className="inline-flex items-center gap-1 rounded-lg border border-subtle bg-[#0A1120] p-0.5">
                            <button
                              type="button"
                              onClick={() => updateQty(item.id, -1)}
                              className="rounded p-1 text-vin-muted hover:text-vin-text"
                              aria-label="Уменьшить количество"
                            >
                              <Minus className="h-3 w-3" />
                            </button>
                            <span className="min-w-[24px] text-center font-mono text-xs font-bold text-vin-text">
                              {item.qty}
                            </span>
                            <button
                              type="button"
                              onClick={() => updateQty(item.id, 1)}
                              className="rounded p-1 text-vin-muted hover:text-vin-text"
                              aria-label="Увеличить количество"
                            >
                              <Plus className="h-3 w-3" />
                            </button>
                          </div>

                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => toggleFavorite(item)}
                              title="В избранное"
                              className={`rounded-lg p-1.5 transition ${
                                isFavorite(item.article)
                                  ? "bg-rose-500/20 text-rose-300"
                                  : "bg-[#162442] text-vin-muted hover:text-rose-300"
                              }`}
                            >
                              <Heart className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => removeItem(item.id)}
                              title="Удалить"
                              className="rounded-lg bg-[#162442] p-1.5 text-vin-muted hover:text-red-300"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )
              ) : favorites.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-subtle bg-[#0A1120]/70 p-6 text-center text-xs text-vin-muted">
                  Нажимайте ♡ на любой детали в подборе или витрине, чтобы сохранить её для следующего ТО.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {favorites.map((fav) => (
                    <div
                      key={fav.article}
                      className="flex items-center justify-between gap-2 rounded-xl border border-subtle bg-[#111C33] p-3 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="truncate font-semibold text-vin-text">{fav.name}</div>
                        <div className="font-mono text-[11px] text-vin-muted">
                          {fav.brand} · {fav.article}
                        </div>
                        <div className="mt-0.5 font-bold text-emerald-300">
                          {fav.unit_price_rub.toLocaleString("ru-RU")} ₽
                        </div>
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => addItem(fav)}
                          className="rounded-lg bg-vin-accent px-2.5 py-1.5 text-[11px] font-bold text-slate-950"
                        >
                          + В корзину
                        </button>
                        <button
                          type="button"
                          onClick={() => toggleFavorite(fav)}
                          className="rounded-lg bg-[#162442] p-1.5 text-rose-300"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Quick add consumables */}
              <div className="rounded-xl border border-subtle bg-[#0A1120]/70 p-3.5">
                <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-sky-300">
                  Добавить к заказу в 1 клик (расходники ТО)
                </div>
                <div className="space-y-2">
                  {QUICK_ADD_HITS.map((hit) => (
                    <div
                      key={hit.id}
                      className="flex items-center justify-between gap-2 rounded-lg bg-[#111C33] px-2.5 py-2 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="truncate font-medium text-vin-text">{hit.name}</div>
                        <div className="text-[10px] text-vin-muted">
                          {hit.brand} · {hit.unit_price_rub.toLocaleString("ru-RU")} ₽ · {hit.delivery_hours} ч
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => addItem(hit)}
                        className="shrink-0 rounded-lg border border-sky-400/40 bg-sky-500/15 px-2.5 py-1 text-[11px] font-semibold text-sky-200 hover:bg-vin-accent hover:text-slate-950"
                      >
                        + Добавить
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {items.length > 0 ? (
              <div className="border-t border-subtle bg-[#111C33] p-5 space-y-3">
                {/* Promo code */}
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2">
                    <input
                      value={promoInput}
                      onChange={(e) => setPromoInput(e.target.value.toUpperCase())}
                      placeholder="Промокод: VINAI10 или GARAGE500"
                      className="flex-1 rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1.5 font-mono text-xs text-vin-text placeholder:text-slate-500"
                    />
                    {promoDiscountRub > 0 ? (
                      <button
                        type="button"
                        onClick={() => {
                          clearPromoCode();
                          setPromoInput("");
                          setPromoMsg("Промокод снят");
                        }}
                        className="rounded-lg border border-subtle bg-[#162442] px-2.5 py-1.5 text-[11px] text-red-300"
                      >
                        Сброс
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => {
                          const res = applyPromoCode(promoInput);
                          setPromoMsg(res.message);
                        }}
                        className="rounded-lg border border-sky-400/40 bg-sky-500/15 px-3 py-1.5 text-[11px] font-semibold text-sky-200 hover:bg-vin-accent hover:text-slate-950"
                      >
                        Применить
                      </button>
                    )}
                  </div>
                  {promoMsg ? (
                    <div
                      className={`text-[11px] ${
                        promoDiscountRub > 0 ? "text-emerald-300" : "text-amber-300"
                      }`}
                    >
                      {promoMsg}
                    </div>
                  ) : null}
                </div>

                <div className="flex items-center justify-between text-[11px] text-emerald-300">
                  <span className="inline-flex items-center gap-1">
                    <ShieldCheck className="h-3.5 w-3.5" /> 100% VIN-гарантия · возврат без споров
                  </span>
                  <span className="inline-flex items-center gap-1 font-semibold text-amber-300">
                    <Award className="h-3.5 w-3.5" /> +{estimatedCashback} баллов
                  </span>
                </div>

                <div className="flex items-end justify-between">
                  <div>
                    <div className="text-xs text-vin-muted">
                      Итого ({totalCount} товаров){promoDiscountRub > 0 ? ` · скидка −${promoDiscountRub} ₽` : ""}
                    </div>
                    <div className="text-2xl font-bold text-vin-text">
                      {finalPayableRub.toLocaleString("ru-RU")} ₽
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={clearCart}
                    className="text-xs text-vin-muted underline hover:text-red-300"
                  >
                    Очистить
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setCheckoutCart(buildCheckoutBundle());
                    closeCart();
                  }}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-vin-accent py-3 text-sm font-bold text-slate-950 transition hover:bg-vin-accent-bright"
                >
                  <CreditCard className="h-4 w-4" />
                  <span>Оформить и оплатить через ЮKassa</span>
                </button>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}

      {checkoutCart ? (
        <YooKassaCheckoutModal
          cart={checkoutCart}
          vehicle={
            activeVehicle
              ? {
                  vin: activeVehicle.vin_or_frame,
                  plate: activeVehicle.plate || undefined,
                  vehicle_type: activeVehicle.vehicle_type,
                  brand: activeVehicle.brand,
                  model: activeVehicle.model,
                  year: activeVehicle.year,
                  engine: activeVehicle.engine || undefined,
                }
              : null
          }
          vehicleType={activeVehicle?.vehicle_type || "passenger"}
          profileType="b2c"
          city="moskva"
          onPaymentCreated={clearCart}
          onClose={() => setCheckoutCart(null)}
        />
      ) : null}
    </>
  );
}
