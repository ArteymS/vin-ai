"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { CartBundle, GarageVehicle, StoreCartItem } from "./types";

const CART_STORAGE_KEY = "vinai_store_cart_v1";
const FAV_STORAGE_KEY = "vinai_store_favs_v1";
const ACTIVE_VEH_STORAGE_KEY = "vinai_active_vehicle_v1";

interface StoreCartContextValue {
  items: StoreCartItem[];
  favorites: StoreCartItem[];
  garageVehicles: GarageVehicle[];
  activeVehicle: GarageVehicle | null;
  setActiveVehicle: (v: GarageVehicle | null) => void;
  totalCount: number;
  totalRub: number;
  isOpen: boolean;
  openCart: () => void;
  closeCart: () => void;
  addItem: (item: StoreCartItem, openDrawer?: boolean) => void;
  addBundle: (cart: CartBundle, vehicleLabel?: string, openDrawer?: boolean) => void;
  updateQty: (id: string, delta: number) => void;
  removeItem: (id: string) => void;
  clearCart: () => void;
  toggleFavorite: (item: StoreCartItem) => void;
  isFavorite: (article: string) => boolean;
  promoCode: string;
  promoDiscountRub: number;
  promoLabel: string | null;
  applyPromoCode: (code: string) => { ok: boolean; message: string };
  clearPromoCode: () => void;
  buildCheckoutBundle: () => CartBundle;
}

const StoreCartContext = createContext<StoreCartContextValue | null>(null);

export function StoreCartProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<StoreCartItem[]>([]);
  const [favorites, setFavorites] = useState<StoreCartItem[]>([]);
  const [garageVehicles, setGarageVehicles] = useState<GarageVehicle[]>([]);
  const [activeVehicle, setActiveVehicleState] = useState<GarageVehicle | null>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const [promoCode, setPromoCode] = useState("");
  const [promoLabel, setPromoLabel] = useState<string | null>(null);
  const [promoMode, setPromoMode] = useState<"none" | "pct10" | "pct7" | "fixed500">("none");

  useEffect(() => {
    let savedVehId: string | null = null;
    try {
      const rawCart = window.localStorage.getItem(CART_STORAGE_KEY);
      if (rawCart) setItems(JSON.parse(rawCart));
      const rawFavs = window.localStorage.getItem(FAV_STORAGE_KEY);
      if (rawFavs) setFavorites(JSON.parse(rawFavs));
      savedVehId = window.localStorage.getItem(ACTIVE_VEH_STORAGE_KEY);
    } catch {
      // Ignore corrupted localStorage payloads
    } finally {
      setHydrated(true);
    }

    fetch("/api/v1/garage/vehicles")
      .then((r) => (r.ok ? r.json() : []))
      .then((list: GarageVehicle[]) => {
        if (Array.isArray(list) && list.length > 0) {
          setGarageVehicles(list);
          const matched = savedVehId ? list.find((v) => v.id === savedVehId) : null;
          setActiveVehicleState(matched || list[0]);
        }
      })
      .catch(() => {});
  }, []);

  const setActiveVehicle = useCallback((v: GarageVehicle | null) => {
    setActiveVehicleState(v);
    try {
      if (v) {
        window.localStorage.setItem(ACTIVE_VEH_STORAGE_KEY, v.id);
      } else {
        window.localStorage.removeItem(ACTIVE_VEH_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      window.localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(items));
    } catch {
      // Ignore quota errors
    }
  }, [items, hydrated]);

  useEffect(() => {
    if (!hydrated) return;
    try {
      window.localStorage.setItem(FAV_STORAGE_KEY, JSON.stringify(favorites));
    } catch {
      // Ignore quota errors
    }
  }, [favorites, hydrated]);

  const openCart = useCallback(() => setIsOpen(true), []);
  const closeCart = useCallback(() => setIsOpen(false), []);

  const addItem = useCallback((item: StoreCartItem, openDrawer = false) => {
    setItems((prev) => {
      const idx = prev.findIndex((p) => p.article === item.article && p.supplier === item.supplier);
      if (idx >= 0) {
        const next = [...prev];
        next[idx] = { ...next[idx], qty: next[idx].qty + Math.max(1, item.qty) };
        return next;
      }
      return [...prev, { ...item, qty: Math.max(1, item.qty) }];
    });
    if (openDrawer) setIsOpen(true);
  }, []);

  const addBundle = useCallback((cart: CartBundle, vehicleLabel?: string, openDrawer = true) => {
    setItems((prev) => {
      const next = [...prev];
      for (const line of cart.items) {
        const idx = next.findIndex((p) => p.article === line.article && p.supplier === line.supplier);
        if (idx >= 0) {
          next[idx] = { ...next[idx], qty: next[idx].qty + Math.max(1, line.qty) };
        } else {
          next.push({
            id: `${line.article}-${line.supplier}`,
            name: line.name,
            brand: line.brand,
            article: line.article,
            oem_number: line.oem_number,
            qty: Math.max(1, line.qty),
            unit_price_rub: line.unit_price_rub,
            supplier: line.supplier,
            delivery_hours: line.delivery_hours,
            vehicle_label: vehicleLabel,
          });
        }
      }
      return next;
    });
    if (openDrawer) setIsOpen(true);
  }, []);

  const updateQty = useCallback((id: string, delta: number) => {
    setItems((prev) =>
      prev
        .map((item) => (item.id === id ? { ...item, qty: item.qty + delta } : item))
        .filter((item) => item.qty > 0)
    );
  }, []);

  const removeItem = useCallback((id: string) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const clearCart = useCallback(() => {
    setItems([]);
  }, []);

  const toggleFavorite = useCallback((item: StoreCartItem) => {
    setFavorites((prev) => {
      if (prev.some((f) => f.article === item.article)) {
        return prev.filter((f) => f.article !== item.article);
      }
      return [...prev, { ...item, qty: 1 }];
    });
  }, []);

  const isFavorite = useCallback(
    (article: string) => favorites.some((f) => f.article === article),
    [favorites]
  );

  const totalCount = useMemo(() => items.reduce((s, i) => s + i.qty, 0), [items]);
  const totalRub = useMemo(
    () => items.reduce((s, i) => s + i.unit_price_rub * i.qty, 0),
    [items]
  );

  const promoDiscountRub = useMemo(() => {
    if (totalRub <= 0) return 0;
    if (promoMode === "pct10") return Math.round(totalRub * 0.1);
    if (promoMode === "pct7") return Math.round(totalRub * 0.07);
    if (promoMode === "fixed500" && totalRub >= 2500) return 500;
    return 0;
  }, [totalRub, promoMode]);

  const applyPromoCode = useCallback(
    (rawCode: string): { ok: boolean; message: string } => {
      const code = rawCode.trim().toUpperCase();
      if (!code) return { ok: false, message: "Введите промокод (VINAI10, CLUB7 или GARAGE500)" };
      if (code === "VINAI10" || code === "START10") {
        setPromoCode(code);
        setPromoMode("pct10");
        setPromoLabel("Промокод −10%");
        return { ok: true, message: "Применена скидка 10% по промокоду " + code };
      }
      if (code === "CLUB7") {
        setPromoCode(code);
        setPromoMode("pct7");
        setPromoLabel("Клубная скидка −7%");
        return { ok: true, message: "Применена клубная скидка 7%" };
      }
      if (code === "STO500" || code === "GARAGE500") {
        if (totalRub < 2500) {
          return { ok: false, message: "Промокод " + code + " действует от 2 500 ₽" };
        }
        setPromoCode(code);
        setPromoMode("fixed500");
        setPromoLabel("Промокод −500 ₽");
        return { ok: true, message: "Скидка 500 ₽ применена!" };
      }
      return { ok: false, message: "Неизвестный промокод. Попробуйте VINAI10, CLUB7 или GARAGE500." };
    },
    [totalRub]
  );

  const clearPromoCode = useCallback(() => {
    setPromoCode("");
    setPromoLabel(null);
    setPromoMode("none");
  }, []);

  const buildCheckoutBundle = useCallback((): CartBundle => {
    const subtotal = Math.max(100, totalRub);
    const finalTotal = Math.max(100, subtotal - promoDiscountRub);
    const vat = Math.round((finalTotal * 5) / 105);
    const perPart = Math.round(finalTotal / 4);
    const maxHours = items.reduce((m, i) => Math.max(m, i.delivery_hours), 2);
    return {
      tier: "optimum",
      title: `Корзина интернет-магазина (${totalCount} шт.)`,
      subtitle: activeVehicle
        ? `Для ${activeVehicle.brand} ${activeVehicle.model} (${activeVehicle.plate || activeVehicle.vin_or_frame})`
        : "Свободная сборка из каталога и подбора VIN.AI",
      badge: "Интернет-магазин",
      recommended: true,
      warranty: "100% VIN-гарантия совместимости · 12–24 мес.",
      profile_type: "b2c",
      pricing_mode_label: promoLabel
        ? `Розничная цена (${promoLabel} · в т.ч. НДС 5%)`
        : "Розничная цена (в т.ч. НДС 5%)",
      subtotal_rub: subtotal,
      bundle_discount_rub: promoDiscountRub,
      delivery_cost_rub: finalTotal >= 5000 ? 0 : 290,
      total_rub: finalTotal,
      vat_rate_pct: 5,
      vat_amount_rub: vat,
      labor_hours: 1.0,
      labor_estimate_rub: 2400,
      core_rebate_rub: 0,
      installments_per_part_rub: perPart,
      installments_label: `По частям: 4 × ${perPart.toLocaleString("ru-RU")} ₽ (0%)`,
      delivery_method: "Самовывоз или выбор из 9 служб при оплате",
      delivery_eta: `${maxHours} ч`,
      delivery_hours: maxHours,
      stock_status: "in_stock",
      stock_label: "В наличии на складах РФ",
      total_weight_kg: Math.max(1, Math.round(totalCount * 1.5 * 10) / 10),
      is_oversized_cargo: totalCount >= 6,
      edo_available: true,
      items: items.map((i) => ({
        name: i.name,
        brand: i.brand,
        article: i.article,
        oem_number: i.oem_number,
        qty: i.qty,
        unit_price_rub: i.unit_price_rub,
        line_total_rub: i.unit_price_rub * i.qty,
        supplier: i.supplier,
        stock_qty: 12,
        delivery_hours: i.delivery_hours,
        is_deficit: false,
        autonomous_note: i.vehicle_label ? `Для ${i.vehicle_label}` : "Проверено каталогом VIN.AI",
        is_upsell: false,
      })),
    };
  }, [items, totalCount, totalRub, activeVehicle, promoDiscountRub, promoLabel]);

  const value = useMemo(
    () => ({
      items,
      favorites,
      garageVehicles,
      activeVehicle,
      setActiveVehicle,
      totalCount,
      totalRub,
      isOpen,
      openCart,
      closeCart,
      addItem,
      addBundle,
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
    }),
    [
      items,
      favorites,
      garageVehicles,
      activeVehicle,
      setActiveVehicle,
      totalCount,
      totalRub,
      isOpen,
      openCart,
      closeCart,
      addItem,
      addBundle,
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
    ]
  );

  return <StoreCartContext.Provider value={value}>{children}</StoreCartContext.Provider>;
}

export function useStoreCart() {
  const ctx = useContext(StoreCartContext);
  if (!ctx) {
    throw new Error("useStoreCart must be used within StoreCartProvider");
  }
  return ctx;
}
