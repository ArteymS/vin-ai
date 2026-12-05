"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { ChevronDown, MapPin, Search } from "lucide-react";
import { CITIES, type CityMeta } from "@/lib/geoData";

export function CitySelector() {
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [storedSlug, setStoredSlug] = useState("moskva");
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("vinai_city_slug");
      if (saved && CITIES.some((c) => c.slug === saved)) {
        setStoredSlug(saved);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const firstSeg = (pathname.split("/").filter(Boolean)[0] || "").toLowerCase();
  const cityFromPath = CITIES.find((c) => c.slug === firstSeg);
  const activeCity: CityMeta =
    cityFromPath || CITIES.find((c) => c.slug === storedSlug) || CITIES[0];

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return CITIES.slice(0, 25);
    return CITIES.filter(
      (c) => c.name.toLowerCase().includes(q) || c.slug.includes(q)
    ).slice(0, 25);
  }, [query]);

  function handleSelect(city: CityMeta) {
    setStoredSlug(city.slug);
    try {
      window.localStorage.setItem("vinai_city_slug", city.slug);
    } catch {
      // ignore
    }
    setOpen(false);
    setQuery("");
    router.push(`/${city.slug}`);
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#111C33] px-2.5 py-1.5 text-xs font-medium text-vin-text transition hover:border-sky-400"
        title="Выбрать город доставки (100 городов РФ)"
      >
        <MapPin className="h-3.5 w-3.5 text-vin-accent-bright" />
        <span className="max-w-[110px] truncate">{activeCity.name}</span>
        <ChevronDown className="h-3.5 w-3.5 text-vin-muted" />
      </button>

      {open ? (
        <div className="absolute right-0 top-11 z-50 w-72 rounded-2xl border border-subtle bg-[#111C33] p-3 shadow-2xl">
          <div className="mb-2 flex items-center justify-between text-[11px] text-vin-muted">
            <span>Выберите город (100 хабов РФ)</span>
            <span className="text-sky-300">Wordstat Top</span>
          </div>
          <div className="relative mb-2">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-vin-muted" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Поиск города..."
              autoFocus
              className="w-full rounded-lg border border-subtle bg-[#0A1120] py-1.5 pl-8 pr-2.5 text-xs text-vin-text placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
            />
          </div>
          <div className="max-h-64 space-y-1 overflow-y-auto pr-1">
            {filtered.map((c) => (
              <button
                key={c.slug}
                type="button"
                onClick={() => handleSelect(c)}
                className={`flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                  c.slug === activeCity.slug
                    ? "bg-sky-500/20 text-sky-300"
                    : "text-vin-text hover:bg-[#162442]"
                }`}
              >
                <div className="min-w-0 pr-2">
                  <div className="truncate font-semibold">
                    #{c.rank} {c.name}
                  </div>
                  <div className="truncate text-[10px] text-vin-muted">{c.hubNote}</div>
                </div>
                <span
                  className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                    c.priorityTier === 1
                      ? "bg-emerald-500/15 text-emerald-300"
                      : c.priorityTier === 2
                      ? "bg-sky-500/15 text-sky-300"
                      : "bg-slate-700/60 text-slate-300"
                  }`}
                >
                  T{c.priorityTier}
                </span>
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
