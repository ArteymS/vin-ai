"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bike,
  Building2,
  Camera,
  Car,
  CheckCircle2,
  CreditCard,
  ExternalLink,
  FileText,
  Hash,
  Heart,
  Info,
  Link2,
  Loader2,
  Mic,
  MicOff,
  PackagePlus,
  Search,
  Send,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  Truck,
  User,
  Zap,
} from "lucide-react";
import { useStoreCart } from "@/lib/store-cart";
import type {
  AgentChatResponse,
  AttachmentType,
  CartBundle,
  DecodedVehicle,
  ProfileType,
  StoreCartItem,
  VehicleType,
} from "@/lib/types";
import { AllOffersExplorer } from "./AllOffersExplorer";
import { AntiCounterfeitWidget } from "./AntiCounterfeitWidget";
import { McpTracePanel } from "./McpTracePanel";
import { PartQuickViewModal } from "./PartQuickViewModal";
import { StoClientLinkModal } from "./StoClientLinkModal";
import { QUICK_ADD_HITS } from "./StoreCartDrawer";
import { YooKassaCheckoutModal } from "./YooKassaCheckoutModal";

interface AiProcurementWorkbenchProps {
  initialCity?: string;
  initialCityName?: string;
  initialVehicleType?: VehicleType;
  initialProfileType?: ProfileType;
  initialQuery?: string;
  initialVin?: string;
  autoRunDemo?: string;
}

const ATTACHMENT_OPTIONS: Array<{ value: AttachmentType; label: string; sampleOcr: string }> = [
  { value: "sts_photo", label: "Фото СТС", sampleOcr: "СТС 77 45 918234 | KIA RIO | VIN Z94K241BAKR148920" },
  { value: "pts_photo", label: "Фото ПТС", sampleOcr: "ПТС 66 44 902114 | SITRAK C7H | VIN LZZ5CLVB8PN109842 | MC13.48-50" },
  { value: "vin_plate", label: "Табличка VIN/Frame", sampleOcr: "Шильдик Frame ZVW30-1245890 / VIN WBACR61090LJ98231" },
  { value: "part_photo", label: "Фото детали", sampleOcr: "Фото изношенного тормозного диска и датчика износа" },
  { value: "sto_order_photo", label: "Заказ-наряд СТО", sampleOcr: "Заказ-наряд #4092 | BMW X5 G05 | VIN WBACR61090LJ98231 | Замена дисков и колодок" },
];

const CHIPS_BY_SEGMENT: Record<VehicleType, string[]> = {
  passenger: [
    "ТО-60000 Kia Rio IV + колодки",
    "BMW X5 G05 диски и колодки срочно",
    "Toyota Prius ZVW30-1245890 расходники",
  ],
  truck: [
    "SITRAK C7H осушитель WABCO + колодки SAF на 3 сцепки",
    "КАМАЗ-54901 К5 пневмосистема и ТО",
    "ГАЗель Next Cummins ISF 2.8 фильтры и колодки",
  ],
  lcv: [
    "ГАЗель Next Cummins ISF 2.8 фильтры и сепаратор",
    "ГАЗель Next передние колодки для доставки",
  ],
  moto: [
    "Honda CBR600RR передние колодки и цепь 525",
    "Подготовка к сезону BMW R1250GS фильтры",
  ],
};

export function AiProcurementWorkbench({
  initialCity = "moskva",
  initialCityName = "Москва",
  initialVehicleType = "passenger",
  initialProfileType = "b2c",
  initialQuery = "",
  initialVin = "",
  autoRunDemo,
}: AiProcurementWorkbenchProps) {
  const [vehicleType, setVehicleType] = useState<VehicleType>(initialVehicleType);
  const [profileType, setProfileType] = useState<ProfileType>(initialProfileType);
  const [city] = useState(initialCity);
  const [identifierMode, setIdentifierMode] = useState<"vin" | "plate">("vin");
  const [vinInput, setVinInput] = useState(initialVin);
  const [plateInput, setPlateInput] = useState("");
  const [platePreview, setPlatePreview] = useState<DecodedVehicle | null>(null);
  const [query, setQuery] = useState(initialQuery);
  const [attachmentType, setAttachmentType] = useState<AttachmentType>("text");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [ocrLoading, setOcrLoading] = useState(false);
  const [ocrResult, setOcrResult] = useState<{
    ocr_source: string;
    extracted_text: string;
    note: string;
  } | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [loading, setLoading] = useState(false);
  const [activeScenario, setActiveScenario] = useState<string | null>(null);
  const [result, setResult] = useState<AgentChatResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checkoutCart, setCheckoutCart] = useState<CartBundle | null>(null);
  const [stoLinkCart, setStoLinkCart] = useState<CartBundle | null>(null);
  const [recoveryResult, setRecoveryResult] = useState<{
    message: string;
    confirmation_url?: string | null;
  } | null>(null);
  const [recoveryBusy, setRecoveryBusy] = useState(false);
  const [quickViewItem, setQuickViewItem] = useState<StoreCartItem | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const {
    addItem,
    addBundle,
    toggleFavorite,
    isFavorite,
    openCart,
    garageVehicles,
    activeVehicle,
    setActiveVehicle,
  } = useStoreCart();

  useEffect(() => {
    if (autoRunDemo) {
      runDemoScenario(autoRunDemo);
    } else if (initialQuery || initialVin) {
      submitQuery(initialQuery || "Подберите комплект ТО и тормозные колодки", initialVin);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function runDemoScenario(scenarioId: string) {
    setLoading(true);
    setError(null);
    setRecoveryResult(null);
    setActiveScenario(scenarioId);
    try {
      const res = await fetch(
        `/api/v1/agent/demo/${scenarioId}?city=${encodeURIComponent(city)}`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: AgentChatResponse = await res.json();
      setResult(data);
      if (data.decoded_vehicle?.vehicle_type && !data.payment_analytics) {
        setVehicleType(data.decoded_vehicle.vehicle_type);
      }
      if (data.carts?.[0]?.profile_type) {
        setProfileType(data.carts[0].profile_type);
      }
      if (!data.payment_analytics) {
        setVinInput(data.decoded_vehicle?.vin || data.decoded_vehicle?.frame || "");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка запуска сценария");
    } finally {
      setLoading(false);
    }
  }

  async function handlePlateLookup(plateOverride?: string) {
    const targetPlate = (plateOverride ?? plateInput).trim();
    if (!targetPlate) return;
    setError(null);
    try {
      const res = await fetch(
        `/api/v1/agent/plate-lookup?plate=${encodeURIComponent(targetPlate)}&vehicle_type=${vehicleType}`
      );
      if (!res.ok) throw new Error("Не удалось распознать госномер");
      const data = await res.json();
      const v: DecodedVehicle = data.vehicle;
      setPlatePreview(v);
      if (v.vin || v.frame) setVinInput(v.vin || v.frame || "");
      if (v.vehicle_type) setVehicleType(v.vehicle_type);
      if (!query.trim()) {
        setQuery(`Плановое ТО и колодки для ${v.brand} ${v.model}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка поиска по госномеру");
    }
  }

  async function handleFileSelected(file: File | null) {
    setSelectedFile(file);
    setOcrResult(null);
    if (!file) return;
    setOcrLoading(true);
    setError(null);
    try {
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = () => reject(new Error("Ошибка чтения файла"));
        reader.readAsDataURL(file);
      });
      const res = await fetch("/api/v1/agent/ocr-image", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: file.name,
          mime_type: file.type || "image/jpeg",
          image_base64: dataUrl,
          attachment_type: attachmentType === "text" ? "sts_photo" : attachmentType,
        }),
      });
      if (res.ok) {
        const ocr = await res.json();
        setOcrResult({
          ocr_source: ocr.ocr_source,
          extracted_text: ocr.extracted_text,
          note: ocr.note,
        });
        if (ocr.detected_vin || ocr.detected_frame) {
          setIdentifierMode("vin");
          setVinInput(ocr.detected_vin || ocr.detected_frame || "");
        } else if (ocr.detected_plate) {
          setIdentifierMode("plate");
          setPlateInput(ocr.detected_plate);
        }
        if (!query.trim()) {
          setQuery(`Подобрать запчасти по документу: ${ocr.extracted_text.slice(0, 80)}`);
        }
      }
    } catch {
      if (!query.trim()) {
        setQuery(`Распознать ${file.name} и подобрать запчасти`);
      }
    } finally {
      setOcrLoading(false);
    }
  }

  async function submitQuery(customQuery?: string, customVin?: string) {
    const finalMessage = (customQuery ?? query).trim();
    if (!finalMessage && !selectedFile && !vinInput.trim() && !plateInput.trim()) return;

    setLoading(true);
    setError(null);
    setRecoveryResult(null);
    setActiveScenario(null);
    try {
      const attachmentMeta = ATTACHMENT_OPTIONS.find((a) => a.value === attachmentType);
      const res = await fetch("/api/v1/agent/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: finalMessage || "Подберите детали по документу",
          vehicle_type: vehicleType,
          profile_type: profileType,
          city,
          vin_or_frame: identifierMode === "vin" ? (customVin ?? vinInput).trim() || undefined : undefined,
          plate_number: identifierMode === "plate" ? plateInput.trim() || undefined : undefined,
          attachment_type: selectedFile ? (attachmentType === "text" ? "sts_photo" : attachmentType) : attachmentType,
          attachment_text: ocrResult?.extracted_text
            ? ocrResult.extracted_text
            : selectedFile
            ? `${selectedFile.name} · ${attachmentMeta?.sampleOcr || finalMessage}`
            : attachmentMeta?.sampleOcr,
          attachment_filename: selectedFile?.name,
          urgency: profileType === "b2b" ? "urgent" : "standard",
          quantity: vehicleType === "truck" && finalMessage.includes("3") ? 3 : 1,
          channel: "web",
        }),
      });
      if (!res.ok) throw new Error(`Ошибка AI-ядра (${res.status})`);
      const data: AgentChatResponse = await res.json();
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка запроса к MCP-оркестратору");
    } finally {
      setLoading(false);
    }
  }

  function handleVoiceInput() {
    if (typeof window === "undefined") return;
    interface SpeechRecEvent {
      results?: ArrayLike<ArrayLike<{ transcript?: string }>>;
    }
    interface SpeechRecInstance {
      lang: string;
      interimResults: boolean;
      onresult: ((event: SpeechRecEvent) => void) | null;
      onerror: (() => void) | null;
      onend: (() => void) | null;
      start: () => void;
    }
    type SpeechRecCtor = new () => SpeechRecInstance;
    const win = window as unknown as {
      SpeechRecognition?: SpeechRecCtor;
      webkitSpeechRecognition?: SpeechRecCtor;
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      const demoVoice =
        vehicleType === "truck"
          ? "Нужен осушитель воздуха и колодки на полуприцеп SAF срочно в рейс"
          : vehicleType === "moto"
          ? "Подбери передние колодки и цепь 525 на Honda CBR600RR"
          : "Нужны передние тормозные диски и колодки срочно к подъёмнику";
      setQuery(demoVoice);
      setAttachmentType("voice");
      return;
    }

    if (isRecording) {
      setIsRecording(false);
      return;
    }

    const recognition = new SpeechRec();
    recognition.lang = "ru-RU";
    recognition.interimResults = false;
    setIsRecording(true);
    setAttachmentType("voice");
    recognition.onresult = (event: SpeechRecEvent) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) setQuery(transcript);
      setIsRecording(false);
    };
    recognition.onerror = () => setIsRecording(false);
    recognition.onend = () => setIsRecording(false);
    recognition.start();
  }

  return (
    <div className="space-y-5">
      {/* Header & Switchers */}
      <section className="vin-card p-4 sm:p-6">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full border border-sky-400/30 bg-sky-500/10 px-3 py-1 text-xs font-medium text-sky-300">
              <Sparkles className="h-3.5 w-3.5" />
              <span>AI-снабженец · Город: {initialCityName}</span>
            </div>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-vin-text sm:text-3xl">
              Подбор и заказ автозапчастей за 10 секунд
            </h1>
            <p className="mt-1 text-sm text-vin-muted">
              Госномер РФ, VIN / Frame, фото СТС / заказ-наряда или голос → 4 готовые корзины → оплата через ЮKassa (СБП, холд, По частям, B2B-счёт).
            </p>
          </div>

          <div className="flex flex-col gap-2.5 sm:items-end">
            {/* Segment switcher */}
            <div className="inline-flex flex-wrap rounded-xl border border-subtle bg-[#0A1120] p-1">
              <button
                type="button"
                onClick={() => setVehicleType("passenger")}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  vehicleType === "passenger"
                    ? "bg-vin-accent text-slate-950"
                    : "text-vin-muted hover:text-vin-text"
                }`}
              >
                <Car className="h-3.5 w-3.5" />
                <span>Легковые</span>
              </button>
              <button
                type="button"
                onClick={() => setVehicleType("truck")}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  vehicleType === "truck" || vehicleType === "lcv"
                    ? "bg-vin-accent text-slate-950"
                    : "text-vin-muted hover:text-vin-text"
                }`}
              >
                <Truck className="h-3.5 w-3.5" />
                <span>Грузовые и коммерция</span>
              </button>
              <button
                type="button"
                onClick={() => setVehicleType("moto")}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  vehicleType === "moto"
                    ? "bg-vin-accent text-slate-950"
                    : "text-vin-muted hover:text-vin-text"
                }`}
              >
                <Bike className="h-3.5 w-3.5" />
                <span>Мото</span>
              </button>
            </div>

            {/* Profile switcher */}
            <div className="inline-flex rounded-xl border border-subtle bg-[#0A1120] p-1">
              <button
                type="button"
                onClick={() => setProfileType("b2c")}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  profileType === "b2c"
                    ? "bg-[#162442] text-vin-accent-bright ring-1 ring-sky-400/40"
                    : "text-vin-muted hover:text-vin-text"
                }`}
              >
                <User className="h-3.5 w-3.5" />
                <span>Частный водитель (B2C)</span>
              </button>
              <button
                type="button"
                onClick={() => setProfileType("b2b")}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  profileType === "b2b"
                    ? "bg-[#162442] text-vin-accent-bright ring-1 ring-sky-400/40"
                    : "text-vin-muted hover:text-vin-text"
                }`}
              >
                <Building2 className="h-3.5 w-3.5" />
                <span>Автосервис / СТО (B2B)</span>
              </button>
            </div>
          </div>
        </div>

        {/* Hackathon 1-Click Demo Scenarios Panel */}
        <div className="mt-5 border-t border-subtle pt-4">
          <div className="mb-2.5 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-300">
            <Zap className="h-3.5 w-3.5" />
            <span>Демо-сценарии хакатона (запуск в 1 клик)</span>
          </div>
          <div className="grid gap-2.5 md:grid-cols-2 xl:grid-cols-4">
            {[
              {
                id: "b2c_sts_kia_rio",
                title: "1. B2C Легковой по фото СТС",
                desc: "Kia Rio IV · ТО-60 000 + колодки + авто-расходники",
                badge: "Фото СТС · B2C",
              },
              {
                id: "b2b_sto_urgent_bmw",
                title: "2. B2B СТО · Автозамена дефицита",
                desc: "BMW X5 G05 · Отказ OEM 9 дней -> локальный Zimmermann за 1.6 ч",
                badge: "Заказ-наряд · SLA 3 ч",
              },
              {
                id: "truck_fleet_sitrak_saf",
                title: "3. Грузовой автопарк (SITRAK + SAF)",
                desc: "3 тягача MC13 + оси SAF · Замена WABCO -> Knorr + ТК + B2B-счёт",
                badge: "Truck · Крупногабарит",
              },
              {
                id: "yookassa_mcp_finops",
                title: "4. ИИ-Финаналитик ЮKassa MCP",
                desc: "Платежи, неоплаченные счета, доля СБП и история возвратов + HITL",
                badge: "ЮKassa MCP · FinOps",
              },
            ].map((sc) => (
              <button
                key={sc.id}
                type="button"
                onClick={() => runDemoScenario(sc.id)}
                disabled={loading}
                className={`group rounded-xl border p-3 text-left transition ${
                  activeScenario === sc.id
                    ? "border-sky-400 bg-sky-500/15"
                    : "border-subtle bg-[#0A1120]/80 hover:border-sky-400/45 hover:bg-[#162442]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-vin-text group-hover:text-vin-accent-bright">
                    {sc.title}
                  </span>
                  <span className="shrink-0 rounded-full bg-[#162442] px-2 py-0.5 text-[10px] font-medium text-sky-300">
                    {sc.badge}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-vin-muted">{sc.desc}</p>
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Multimodal Chat Input */}
      <section className="vin-card p-4 sm:p-5">
        {garageVehicles.length > 0 ? (
          <div className="mb-3 flex flex-wrap items-center gap-1.5 rounded-xl border border-subtle bg-[#0A1120]/75 px-3 py-2 text-xs">
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-sky-300">
              <Car className="h-3.5 w-3.5" /> Моё авто из Гаража:
            </span>
            {garageVehicles.map((gv) => {
              const selected = activeVehicle?.id === gv.id;
              return (
                <button
                  key={gv.id}
                  type="button"
                  onClick={() => {
                    setActiveVehicle(gv);
                    setVehicleType(gv.vehicle_type);
                    setIdentifierMode("vin");
                    setVinInput(gv.vin_or_frame);
                  }}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                    selected
                      ? "bg-sky-500/20 text-sky-200 ring-1 ring-sky-400/50"
                      : "bg-[#162442] text-vin-muted hover:text-vin-text"
                  }`}
                >
                  {gv.brand} {gv.model} {gv.plate ? `· ${gv.plate}` : ""}
                </button>
              );
            })}
          </div>
        ) : null}

        <div className="grid gap-3 md:grid-cols-12">
          <div className="md:col-span-5">
            <div className="mb-1 flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-vin-muted">
                Идентификатор авто
              </span>
              <div className="inline-flex rounded-lg border border-subtle bg-[#0A1120] p-0.5 text-[10px]">
                <button
                  type="button"
                  onClick={() => setIdentifierMode("vin")}
                  className={`rounded-md px-2 py-0.5 font-semibold ${
                    identifierMode === "vin" ? "bg-sky-500/25 text-sky-300" : "text-vin-muted"
                  }`}
                >
                  VIN / Frame
                </button>
                <button
                  type="button"
                  onClick={() => setIdentifierMode("plate")}
                  className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 font-semibold ${
                    identifierMode === "plate" ? "bg-sky-500/25 text-sky-300" : "text-vin-muted"
                  }`}
                >
                  <Hash className="h-2.5 w-2.5" /> Госномер РФ
                </button>
              </div>
            </div>

            {identifierMode === "vin" ? (
              <input
                value={vinInput}
                onChange={(e) => setVinInput(e.target.value.toUpperCase())}
                placeholder="Напр. Z94K241BAKR148920 или ZVW30-1245890"
                className="w-full rounded-xl border border-subtle bg-[#0A1120] px-3 py-2.5 font-mono text-xs text-vin-text placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
              />
            ) : (
              <div className="space-y-1.5">
                <div className="flex gap-1.5">
                  <input
                    value={plateInput}
                    onChange={(e) => setPlateInput(e.target.value.toUpperCase())}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") handlePlateLookup();
                    }}
                    placeholder="Напр. К412МР799 или А777ОР777"
                    className="flex-1 rounded-xl border border-subtle bg-[#0A1120] px-3 py-2.5 font-mono text-xs text-vin-text placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => handlePlateLookup()}
                    className="inline-flex items-center gap-1 rounded-xl border border-sky-400/40 bg-sky-500/15 px-3 text-xs font-semibold text-sky-300 hover:bg-vin-accent hover:text-slate-950"
                  >
                    <Search className="h-3.5 w-3.5" /> Найти
                  </button>
                </div>
                <div className="flex flex-wrap gap-1">
                  {["К412МР799", "А777ОР777", "Т904ОА196", "6004АВ77"].map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      onClick={() => {
                        setPlateInput(sample);
                        handlePlateLookup(sample);
                      }}
                      className="rounded bg-[#162442] px-2 py-0.5 font-mono text-[10px] text-sky-300 hover:bg-sky-500/20"
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {platePreview && identifierMode === "plate" ? (
              <div className="mt-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1.5 text-[11px] text-emerald-200">
                ✓ {platePreview.brand} {platePreview.model} ({platePreview.year}) · VIN:{" "}
                <code className="font-mono">{platePreview.vin || platePreview.frame}</code>
              </div>
            ) : null}
          </div>
          <div className="md:col-span-7">
            <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-vin-muted">
              Запрос (детали, симптомы, ТО, номер кузова или фото документа)
            </label>
            <div className="flex gap-2">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") submitQuery();
                }}
                placeholder="Опишите задачу или нажмите на чипс ниже..."
                className="flex-1 rounded-xl border border-subtle bg-[#0A1120] px-3.5 py-2.5 text-sm text-vin-text placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
              />
              <button
                type="button"
                onClick={handleVoiceInput}
                title="Голосовой ввод (ASR)"
                className={`flex items-center justify-center rounded-xl border px-3 transition ${
                  isRecording
                    ? "border-red-400 bg-red-500/20 text-red-300"
                    : "border-subtle bg-[#162442] text-vin-text hover:border-sky-400"
                }`}
              >
                {isRecording ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={() => submitQuery()}
                className="flex items-center gap-1.5 rounded-xl bg-vin-accent px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-vin-accent-bright disabled:opacity-60"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                <span className="hidden sm:inline">Подобрать</span>
              </button>
            </div>
          </div>
        </div>

        {/* Multimodal attachment & quick chips */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {ATTACHMENT_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => {
                  setAttachmentType(opt.value);
                  fileInputRef.current?.click();
                }}
                className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs transition ${
                  attachmentType === opt.value
                    ? "border-sky-400 bg-sky-500/15 text-sky-300"
                    : "border-subtle bg-[#0A1120] text-vin-muted hover:text-vin-text"
                }`}
              >
                {opt.value === "sto_order_photo" ? (
                  <FileText className="h-3.5 w-3.5" />
                ) : (
                  <Camera className="h-3.5 w-3.5" />
                )}
                <span>{opt.label}</span>
              </button>
            ))}
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*,.pdf"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0] || null;
                void handleFileSelected(file);
              }}
            />
            {ocrLoading ? (
              <span className="inline-flex items-center gap-1 rounded-lg bg-sky-500/15 px-2.5 py-1 text-xs text-sky-300">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                GigaChat Vision / OCR...
              </span>
            ) : selectedFile ? (
              <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/15 px-2.5 py-1 text-xs text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {selectedFile.name}{" "}
                {ocrResult?.ocr_source === "gigachat_vision"
                  ? "· GigaChat Vision"
                  : ocrResult?.ocr_source === "yandex_vision_ocr"
                  ? "· Yandex OCR"
                  : "· OCR ОК"}
              </span>
            ) : null}
          </div>

          <div className="flex flex-wrap gap-1.5">
            {CHIPS_BY_SEGMENT[vehicleType].map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => {
                  setQuery(chip);
                  submitQuery(chip);
                }}
                className="rounded-full border border-subtle bg-[#162442] px-3 py-1 text-xs text-vin-metallic transition hover:border-sky-400/50 hover:text-vin-accent-bright"
              >
                {chip}
              </button>
            ))}
          </div>
        </div>

        {error ? (
          <div className="mt-3 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
            {error}
          </div>
        ) : null}
      </section>

      {/* Classic E-Commerce Storefront: Quick Categories & Express Consumables */}
      <section className="vin-card p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShoppingBag className="h-4.5 w-4.5 text-vin-accent-bright" />
            <div>
              <h2 className="text-sm font-bold text-vin-text sm:text-base">
                Витрина интернет-магазина: категории ТО и экспресс-хиты
              </h2>
              <p className="text-[11px] text-vin-muted">
                Выбирайте категорию для подбора или добавляйте готовые товары в общую корзину · 100% VIN-гарантия + 5% Баллами Гаража
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={openCart}
            className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/35 bg-sky-500/10 px-3 py-1.5 text-xs font-semibold text-sky-200 hover:bg-sky-500/20"
          >
            <ShoppingCart className="h-3.5 w-3.5" />
            <span>Открыть корзину</span>
          </button>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { title: "Масла и ТО", q: "Комплект ТО: моторное масло 5W-30 и фильтры" },
            { title: "Тормоза", q: "Передние тормозные диски и колодки с датчиком износа" },
            { title: "Фильтры", q: "Масляный, воздушный и угольный фильтр салона" },
            { title: "Подвеска", q: "Стойки стабилизатора, рычаги и шаровые" },
            { title: "АКБ и свечи", q: "Свечи зажигания и аккумулятор AGM/EFB" },
            { title: "Щётки и сезон", q: "Зимние щётки стеклоочистителя и антифриз G12+" },
          ].map((cat) => (
            <button
              key={cat.title}
              type="button"
              onClick={() => {
                setQuery(cat.q);
                void submitQuery(cat.q);
              }}
              className="rounded-xl border border-subtle bg-[#0A1120]/80 px-3 py-2.5 text-left text-xs font-semibold text-vin-text transition hover:border-sky-400/60 hover:bg-[#162442]"
            >
              <div className="text-sky-300">{cat.title}</div>
              <div className="mt-0.5 truncate text-[10px] font-normal text-vin-muted">
                Подобрать в 1 клик →
              </div>
            </button>
          ))}
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {QUICK_ADD_HITS.map((hit) => {
            const favActive = isFavorite(hit.article);
            return (
              <div
                key={hit.id}
                className="flex flex-col justify-between rounded-xl border border-subtle bg-[#0A1120]/75 p-3 text-xs"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                      Сегодня {hit.delivery_hours} ч
                    </span>
                    <button
                      type="button"
                      onClick={() => toggleFavorite(hit)}
                      className={`rounded p-1 transition ${
                        favActive ? "text-rose-400" : "text-slate-500 hover:text-rose-300"
                      }`}
                      title="В избранное"
                    >
                      <Heart className={`h-3.5 w-3.5 ${favActive ? "fill-rose-400" : ""}`} />
                    </button>
                  </div>
                  <div className="mt-1.5 font-semibold text-vin-text">{hit.name}</div>
                  <div className="mt-0.5 font-mono text-[10px] text-vin-muted">
                    {hit.brand} · {hit.article}
                  </div>
                </div>
                <div className="mt-2.5 flex items-center justify-between border-t border-subtle/60 pt-2">
                  <span className="text-sm font-bold text-vin-text">
                    {hit.unit_price_rub.toLocaleString("ru-RU")} ₽
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setQuickViewItem(hit)}
                      className="inline-flex items-center gap-1 rounded-lg border border-subtle bg-[#162442] px-2 py-1 text-[10px] font-medium text-vin-muted hover:border-sky-400 hover:text-vin-text"
                      title="Характеристики и OEM"
                    >
                      <Info className="h-3 w-3" />
                      <span>Детали</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => addItem(hit, true)}
                      className="inline-flex items-center gap-1 rounded-lg bg-sky-500/15 px-2.5 py-1 text-[11px] font-semibold text-sky-200 ring-1 ring-sky-400/35 hover:bg-vin-accent hover:text-slate-950"
                    >
                      <ShoppingCart className="h-3 w-3" />
                      <span>+ В корзину</span>
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* AI Results: Vehicle Banner + Autonomous Insights + 3 Carts + MCP Trace */}
      {result ? (
        <div className="space-y-5">
          {/* Decoded Vehicle + Assistant Summary */}
          <section className="vin-card-elevated p-4 sm:p-5">
            <div className="flex flex-col justify-between gap-3 md:flex-row md:items-start">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-lg bg-sky-500/20 px-2.5 py-1 text-xs font-bold text-sky-300">
                    {result.decoded_vehicle.brand} {result.decoded_vehicle.model} ({result.decoded_vehicle.year})
                  </span>
                  <code className="rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1 font-mono text-xs text-vin-text">
                    {result.decoded_vehicle.vin || result.decoded_vehicle.frame}
                  </code>
                  {result.decoded_vehicle.engine ? (
                    <span className="text-xs text-vin-muted">{result.decoded_vehicle.engine}</span>
                  ) : null}
                  {result.decoded_vehicle.axle_system ? (
                    <span className="rounded bg-amber-500/15 px-2 py-0.5 text-xs text-amber-300">
                      {result.decoded_vehicle.axle_system}
                    </span>
                  ) : null}
                </div>
                <p className="whitespace-pre-line text-sm leading-relaxed text-vin-text">
                  {result.assistant_message.replace(/\*\*/g, "").replace(/`/g, "")}
                </p>
                {result.llm_meta ? (
                  <div className="mt-2 rounded-xl border border-sky-400/25 bg-[#0A1120]/80 px-3 py-2 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-sky-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-sky-300">
                        {result.llm_meta.used_live_llm
                          ? `LLM: ${result.llm_meta.provider} (${result.llm_meta.model})`
                          : `Оркестратор: ${result.llm_meta.provider}`}
                      </span>
                      <span className="text-[11px] text-emerald-300">
                        Intent: {result.llm_meta.intent}
                      </span>
                    </div>
                    {result.llm_meta.reasoning ? (
                      <p className="mt-1 text-[11px] text-vin-muted">{result.llm_meta.reasoning}</p>
                    ) : null}
                  </div>
                ) : null}
              </div>
              <div className="shrink-0 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
                <div className="flex items-center gap-1.5 font-semibold">
                  <ShieldCheck className="h-4 w-4" />
                  <span>Human-in-the-Loop</span>
                </div>
                <div className="mt-0.5 text-[11px] text-emerald-200/80">
                  Списание только после подтверждения
                </div>
              </div>
            </div>

            {/* Autonomous Replacements & Upsells highlights */}
            {(result.autonomous_replacements.length > 0 || result.autonomous_upsells.length > 0) ? (
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                {result.autonomous_replacements.map((rep, i) => (
                  <div
                    key={i}
                    className="flex items-start gap-2.5 rounded-xl border border-amber-400/35 bg-amber-500/10 p-3 text-xs"
                  >
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-vin-warning" />
                    <div>
                      <div className="font-semibold text-amber-200">
                        Автозамена дефицита: {rep.original_brand} ({rep.original_oem}) → {rep.replacement_brand} ({rep.replacement_article})
                      </div>
                      <div className="mt-0.5 text-amber-100/80">
                        {rep.reason}. Экономия времени: <b>{rep.hours_saved} ч</b> (склад {rep.supplier}).
                      </div>
                    </div>
                  </div>
                ))}
                {result.autonomous_upsells.length > 0 ? (
                  <div className="flex items-start gap-2.5 rounded-xl border border-sky-400/30 bg-sky-500/10 p-3 text-xs">
                    <PackagePlus className="mt-0.5 h-4 w-4 shrink-0 text-vin-accent-bright" />
                    <div>
                      <div className="font-semibold text-sky-200">
                        Авто-доукомплектование ({result.autonomous_upsells.length} поз.)
                      </div>
                      <div className="mt-0.5 text-sky-100/80">
                        {result.autonomous_upsells.map((u) => u.name).join("; ")}
                      </div>
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}
          </section>

          {/* FinOps Analytics & HITL Card when in payment_analytics / refund_request mode */}
          {result.payment_analytics ? (
            <section className="vin-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-vin-text">
                    Аналитика платежей и возвратов ЮKassa MCP
                  </h2>
                  <p className="text-xs text-vin-muted">
                    Источник: <code className="font-mono text-sky-300">{result.payment_analytics.payments_summary.source || "yookassa-mcp"}</code> · Период: {result.payment_analytics.payments_summary.period_days || 30} дн.
                  </p>
                </div>
                <span className="rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
                  Доля СБП: {result.payment_analytics.payments_summary.sbp_share_pct}%
                </span>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
                <div className="rounded-xl border border-subtle bg-[#0A1120] p-3.5">
                  <div className="text-vin-muted">Оплачено ({result.payment_analytics.payments_summary.succeeded_count})</div>
                  <div className="mt-1 text-xl font-bold text-emerald-300">
                    {result.payment_analytics.payments_summary.total_succeeded_rub.toLocaleString("ru-RU")} ₽
                  </div>
                </div>
                <div className="rounded-xl border border-subtle bg-[#0A1120] p-3.5">
                  <div className="text-vin-muted">Ожидают оплаты ({result.payment_analytics.payments_summary.pending_count})</div>
                  <div className="mt-1 text-xl font-bold text-amber-300">
                    {result.payment_analytics.payments_summary.pending_rub.toLocaleString("ru-RU")} ₽
                  </div>
                </div>
                <div className="rounded-xl border border-subtle bg-[#0A1120] p-3.5">
                  <div className="text-vin-muted">В 2-стадийном холде</div>
                  <div className="mt-1 text-xl font-bold text-sky-300">
                    {result.payment_analytics.payments_summary.waiting_for_capture_count} шт.
                  </div>
                </div>
                <div className="rounded-xl border border-subtle bg-[#0A1120] p-3.5">
                  <div className="text-vin-muted">Возвраты ({result.payment_analytics.refunds_summary?.total_count || 0})</div>
                  <div className="mt-1 text-xl font-bold text-red-300">
                    {(result.payment_analytics.refunds_summary?.total_refunded_rub || 0).toLocaleString("ru-RU")} ₽
                  </div>
                </div>
              </div>

              {result.payment_analytics.payments.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-subtle text-vin-muted">
                        <th className="py-2 pr-3">Заказ / Платёж</th>
                        <th className="py-2 pr-3">Метод</th>
                        <th className="py-2 pr-3">Статус</th>
                        <th className="py-2 pr-3">Сумма</th>
                        <th className="py-2">Описание</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-subtle">
                      {result.payment_analytics.payments.slice(0, 8).map((p) => (
                        <tr key={p.payment_id}>
                          <td className="py-2 pr-3 font-mono text-sky-300">
                            {p.order_id}
                            <div className="text-[10px] text-vin-muted">{p.payment_id}</div>
                          </td>
                          <td className="py-2 pr-3 uppercase text-vin-text">{p.payment_method}</td>
                          <td className="py-2 pr-3">
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                p.status === "succeeded"
                                  ? "bg-emerald-500/15 text-emerald-300"
                                  : p.status === "waiting_for_capture"
                                  ? "bg-sky-500/20 text-sky-300"
                                  : p.status === "refunded" || p.status === "canceled"
                                  ? "bg-red-500/15 text-red-300"
                                  : "bg-amber-500/15 text-amber-300"
                              }`}
                            >
                              {p.status}
                            </span>
                          </td>
                          <td className="py-2 pr-3 font-bold text-vin-text">
                            {p.amount_rub.toLocaleString("ru-RU")} ₽
                          </td>
                          <td className="py-2 text-vin-muted">{p.description}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}

              {result.payment_analytics.pending_invoices &&
              result.payment_analytics.pending_invoices.length > 0 ? (
                <div className="rounded-xl border border-sky-400/30 bg-[#0A1120] p-3.5 text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-sky-300">
                      Активные счета ЮKassa на сверке (Payment Recovery · get_invoice)
                    </span>
                    <span className="text-[11px] text-vin-muted">
                      Найдено: {result.payment_analytics.pending_invoices.length}
                    </span>
                  </div>
                  <div className="space-y-2">
                    {result.payment_analytics.pending_invoices.map((inv) => (
                      <div
                        key={inv.payment_id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-subtle bg-[#111C33] px-3 py-2"
                      >
                        <div>
                          <div className="font-semibold text-vin-text">
                            {inv.order_id} · {inv.amount_rub.toLocaleString("ru-RU")} ₽{" "}
                            <span className="ml-1 rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
                              {inv.status}
                            </span>
                          </div>
                          <div className="font-mono text-[10px] text-vin-muted">
                            {inv.payment_id}
                            {inv.vehicle_label ? ` · ${inv.vehicle_label}` : ""}
                          </div>
                        </div>
                        {inv.confirmation_url ? (
                          <a
                            href={inv.confirmation_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-lg bg-sky-500/20 px-2.5 py-1 text-[11px] font-semibold text-sky-200 hover:bg-sky-500/30"
                          >
                            <ExternalLink className="h-3 w-3" />
                            <span>Открыть счёт ЮKassa</span>
                          </a>
                        ) : null}
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}
            </section>
          ) : null}

          {result.hitl_action ? (
            <section className="rounded-2xl border border-amber-400/45 bg-amber-500/10 p-4 sm:p-5">
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div>
                  <div className="text-sm font-bold text-amber-200">{result.hitl_action.title}</div>
                  <p className="mt-1 text-xs text-amber-100/85">{result.hitl_action.description}</p>
                </div>
                {result.hitl_action.type === "refund" && result.hitl_action.payment_id ? (
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await fetch("/api/v1/payments/refund", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                          payment_id: result.hitl_action?.payment_id,
                          reason: result.hitl_action?.reason || "Возврат подтверждён оператором (HITL)",
                        }),
                      });
                      if (res.ok) {
                        setError(null);
                        await runDemoScenario("yookassa_mcp_finops");
                      }
                    }}
                    className="shrink-0 rounded-xl bg-amber-400 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-amber-300"
                  >
                    Подтвердить возврат (HITL)
                  </button>
                ) : result.hitl_action.type === "payment_recovery" && result.hitl_action.payment_id ? (
                  <button
                    type="button"
                    disabled={recoveryBusy}
                    onClick={async () => {
                      if (!result.hitl_action?.payment_id) return;
                      setRecoveryBusy(true);
                      try {
                        const res = await fetch(
                          `/api/v1/payments/${encodeURIComponent(
                            result.hitl_action.payment_id
                          )}/send-recovery`,
                          { method: "POST" }
                        );
                        if (res.ok) {
                          const data = await res.json();
                          setRecoveryResult({
                            message: data.message,
                            confirmation_url: data.confirmation_url,
                          });
                        }
                      } finally {
                        setRecoveryBusy(false);
                      }
                    }}
                    className="shrink-0 rounded-xl bg-vin-accent px-4 py-2 text-xs font-bold text-slate-950 hover:bg-vin-accent-bright disabled:opacity-60"
                  >
                    {recoveryBusy ? "Отправка..." : "Отправить напоминание со ссылкой ЮKassa (HITL)"}
                  </button>
                ) : result.hitl_action.type === "create_invoice" ? (
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await fetch("/api/v1/payments/invoice", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                          amount_rub: result.hitl_action?.amount_rub || 5000,
                          vehicle_label: result.hitl_action?.vehicle_label || "Автозапчасти VIN.AI",
                          city,
                          profile_type: profileType,
                          tier: result.hitl_action?.tier || "optimum",
                          items: result.hitl_action?.items || [],
                        }),
                      });
                      if (res.ok) {
                        await runDemoScenario("yookassa_mcp_finops");
                      }
                    }}
                    className="shrink-0 rounded-xl bg-vin-accent px-4 py-2 text-xs font-bold text-slate-950 hover:bg-vin-accent-bright"
                  >
                    Выставить счёт ЮKassa (HITL)
                  </button>
                ) : null}
              </div>
              {recoveryResult ? (
                <div className="mt-3 rounded-xl border border-emerald-500/40 bg-emerald-500/15 p-3 text-xs text-emerald-200">
                  <div className="font-semibold">Напоминание отправлено клиенту:</div>
                  <p className="mt-1">{recoveryResult.message}</p>
                </div>
              ) : null}
            </section>
          ) : null}

          {/* Time Savings & YooKassa Hold Deal Protection Banner */}
          {result.carts.length > 0 ? (
            <section className="flex flex-col justify-between gap-3 rounded-2xl border border-sky-400/35 bg-[#111C33] p-3.5 sm:flex-row sm:items-center sm:px-5">
              <div className="flex flex-wrap items-center gap-2.5 text-xs">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-500/20 px-2.5 py-1 font-bold text-sky-300">
                  <Zap className="h-3.5 w-3.5" />
                  Все оптовые поставщики по API (вручную ≈ 25 мин) → VIN.AI MCP:{" "}
                  {Math.max(12, result.mcp_trace.reduce((s, t) => s + (t.latency_ms || 0), 0))} мс
                </span>
                <span className="text-vin-muted">
                  Маржа защищена стоп-краном (НДС 5% + УСН Д−Р) · 0 убыточных сделок
                </span>
              </div>
              <button
                type="button"
                onClick={() => {
                  const target = result.carts.find((c) => c.recommended) || result.carts[0];
                  if (target) setCheckoutCart(target);
                }}
                className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl border border-emerald-400/40 bg-emerald-500/15 px-3 py-2 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-500/25"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                <span>Тест 2-стадийного холда ЮKassa</span>
              </button>
            </section>
          ) : null}

          {/* 4 Ready Carts */}
          {result.carts.length > 0 ? (
          <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {result.carts.map((cart) => (
              <div
                key={cart.tier}
                className={`flex flex-col justify-between rounded-2xl border p-4 sm:p-5 transition ${
                  cart.recommended
                    ? "border-sky-400/60 bg-[#162442] shadow-vin-glow"
                    : "border-subtle bg-[#111C33]"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span
                        className={`inline-block rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                          cart.recommended
                            ? "bg-sky-500/20 text-sky-300"
                            : cart.tier === "budget"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : cart.tier === "contract"
                            ? "bg-amber-500/15 text-amber-300"
                            : "bg-slate-700/70 text-vin-metallic"
                        }`}
                      >
                        {cart.badge}
                      </span>
                      <h3 className="mt-2 text-lg font-bold text-vin-text">{cart.title}</h3>
                      <p className="text-xs text-vin-muted">{cart.subtitle}</p>
                    </div>
                    <span
                      className={`shrink-0 rounded-lg px-2 py-1 text-[11px] font-semibold ${
                        cart.stock_status === "in_stock"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : cart.stock_status === "deficit"
                          ? "bg-amber-500/15 text-amber-300"
                          : "bg-sky-500/15 text-sky-300"
                      }`}
                    >
                      {cart.delivery_eta}
                    </span>
                  </div>

                  <div className="mt-3 border-t border-subtle pt-3 space-y-2">
                    {cart.items.map((line, idx) => (
                      <div key={idx} className="rounded-lg bg-[#0A1120]/70 p-2.5 text-xs">
                        <div className="flex items-start justify-between gap-2">
                          <div className="font-medium text-vin-text">
                            {line.name}
                            {line.is_upsell ? (
                              <span className="ml-1.5 rounded bg-sky-500/20 px-1.5 py-0.5 text-[10px] text-sky-300">
                                Авто-доп
                              </span>
                            ) : null}
                          </div>
                          <div className="shrink-0 font-semibold text-vin-text">
                            {line.line_total_rub.toLocaleString("ru-RU")} ₽
                          </div>
                        </div>
                        <div className="mt-1 flex flex-wrap items-center justify-between gap-1 text-[11px] text-vin-muted">
                          <span>
                            {line.brand} · <code className="font-mono">{line.article}</code> × {line.qty}
                          </span>
                          <div className="flex items-center gap-1.5">
                            <span>{line.supplier}</span>
                            <button
                              type="button"
                              onClick={() =>
                                setQuickViewItem({
                                  id: `${line.article}-${line.supplier}`,
                                  name: line.name,
                                  brand: line.brand,
                                  article: line.article,
                                  oem_number: line.oem_number,
                                  qty: line.qty,
                                  unit_price_rub: line.unit_price_rub,
                                  supplier: line.supplier,
                                  delivery_hours: line.delivery_hours,
                                })
                              }
                              className="rounded bg-[#162442] px-1.5 py-0.5 text-[10px] text-vin-muted hover:text-sky-300"
                              title="Характеристики и допуски"
                            >
                              Инфо
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                addItem(
                                  {
                                    id: `${line.article}-${line.supplier}`,
                                    name: line.name,
                                    brand: line.brand,
                                    article: line.article,
                                    oem_number: line.oem_number,
                                    qty: line.qty,
                                    unit_price_rub: line.unit_price_rub,
                                    supplier: line.supplier,
                                    delivery_hours: line.delivery_hours,
                                    vehicle_label: result?.decoded_vehicle
                                      ? `${result.decoded_vehicle.brand} ${result.decoded_vehicle.model}`
                                      : undefined,
                                  },
                                  false
                                )
                              }
                              className="rounded bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-sky-300 hover:bg-vin-accent hover:text-slate-950"
                              title="Добавить позицию в общую корзину магазина"
                            >
                              + В корзину
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                toggleFavorite({
                                  id: `${line.article}-${line.supplier}`,
                                  name: line.name,
                                  brand: line.brand,
                                  article: line.article,
                                  oem_number: line.oem_number,
                                  qty: 1,
                                  unit_price_rub: line.unit_price_rub,
                                  supplier: line.supplier,
                                  delivery_hours: line.delivery_hours,
                                })
                              }
                              className={`rounded p-0.5 ${
                                isFavorite(line.article)
                                  ? "text-rose-400"
                                  : "text-slate-500 hover:text-rose-300"
                              }`}
                              title="В избранное"
                            >
                              <Heart
                                className={`h-3 w-3 ${isFavorite(line.article) ? "fill-rose-400" : ""}`}
                              />
                            </button>
                          </div>
                        </div>
                        {line.autonomous_note ? (
                          <div className="mt-1 text-[10px] text-sky-300">
                            ✦ {line.autonomous_note}
                          </div>
                        ) : null}
                      </div>
                    ))}
                  </div>
                </div>

                <div className="mt-4 border-t border-subtle pt-3">
                  <div className="space-y-1 text-xs">
                    <div className="flex justify-between text-vin-muted">
                      <span>Режим цены:</span>
                      <span className="text-right">{cart.pricing_mode_label}</span>
                    </div>
                    <div className="flex justify-between text-vin-muted">
                      <span>В т.ч. НДС {cart.vat_rate_pct ?? 5}%:</span>
                      <span className="text-vin-text">
                        {(cart.vat_amount_rub ?? Math.round((cart.total_rub * 5) / 105)).toLocaleString("ru-RU")} ₽
                      </span>
                    </div>
                    <div className="flex justify-between text-vin-muted">
                      <span>Доставка ({cart.total_weight_kg} кг):</span>
                      <span className="text-right text-vin-text">{cart.delivery_method}</span>
                    </div>
                    <div className="flex justify-between text-vin-muted">
                      <span>Скидка за комплект:</span>
                      <span className="text-emerald-300">−{cart.bundle_discount_rub.toLocaleString("ru-RU")} ₽</span>
                    </div>
                    {cart.competitor_benchmark ? (
                      <div className="flex justify-between text-vin-muted">
                        <span>vs Exist / Autodoc / Emex:</span>
                        <span className="font-semibold text-sky-300">
                          {cart.competitor_benchmark.position_label} (ср. {cart.competitor_benchmark.market_avg_rub.toLocaleString("ru-RU")} ₽)
                        </span>
                      </div>
                    ) : null}
                    {cart.unit_economics ? (
                      <div className="flex justify-between text-vin-muted">
                        <span>Маржа заказа:</span>
                        <span className="text-emerald-300">
                          {cart.unit_economics.profit_guard_applied
                            ? `Стоп-кран защиты (+${cart.unit_economics.net_profit_card_rub} ₽)`
                            : `Прибыль защищена (+${cart.unit_economics.net_margin_sbp_pct}% СБП)`}
                        </span>
                      </div>
                    ) : null}
                  </div>

                  <div className="mt-3 flex items-end justify-between">
                    <div>
                      <div className="text-[11px] text-vin-muted">Итого к оплате</div>
                      <div className="text-2xl font-bold text-vin-text">
                        {cart.total_rub.toLocaleString("ru-RU")} ₽
                      </div>
                      {cart.installments_per_part_rub ? (
                        <div className="text-[11px] font-medium text-emerald-300">
                          По частям: 4 × {cart.installments_per_part_rub.toLocaleString("ru-RU")} ₽ (0%)
                        </div>
                      ) : null}
                    </div>
                    <span className="text-[11px] text-vin-muted text-right">Гарантия:<br />{cart.warranty}</span>
                  </div>

                  <button
                    type="button"
                    onClick={() => setCheckoutCart(cart)}
                    className={`mt-3 flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
                      cart.recommended
                        ? "bg-vin-accent text-slate-950 hover:bg-vin-accent-bright"
                        : "border border-sky-400/40 bg-sky-500/15 text-sky-200 hover:bg-sky-500/25"
                    }`}
                  >
                    <CreditCard className="h-4 w-4" />
                    <span>Оплатить через ЮKassa</span>
                  </button>

                  <button
                    type="button"
                    onClick={() =>
                      addBundle(
                        cart,
                        result?.decoded_vehicle
                          ? `${result.decoded_vehicle.brand} ${result.decoded_vehicle.model}`
                          : undefined,
                        true
                      )
                    }
                    className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-xl border border-subtle bg-[#0A1120] px-3 py-2 text-xs font-medium text-vin-text transition hover:border-sky-400/50"
                  >
                    <ShoppingCart className="h-3.5 w-3.5 text-sky-300" />
                    <span>Добавить комплект в корзину магазина</span>
                  </button>

                  {/* Strictly available ONLY when profileType === 'b2b' (Master STO) */}
                  {profileType === "b2b" ? (
                    <button
                      type="button"
                      onClick={() => setStoLinkCart(cart)}
                      className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-xl border border-amber-400/35 bg-amber-500/10 px-3 py-2 text-xs font-semibold text-amber-200 transition hover:bg-amber-500/20"
                    >
                      <Link2 className="h-3.5 w-3.5" />
                      <span>Ссылка на оплату клиенту СТО</span>
                    </button>
                  ) : null}
                </div>
              </div>
            ))}
          </section>
          ) : null}

          {/* Expandable Full Supplier Offers Catalog + Custom Cart Assembly */}
          <AllOffersExplorer
            groups={result.all_offers_catalog || []}
            profileType={profileType}
            referenceDeliveryOptions={result.carts?.[0]?.delivery_options}
            vatRatePct={result.carts?.[0]?.vat_rate_pct ?? 5}
            onSelectCustomCart={(customCart) => setCheckoutCart(customCart)}
            onSelectCustomStoLink={(customCart) => setStoLinkCart(customCart)}
          />

          {/* Optional Anti-Counterfeit Detector (collapsed by default) */}
          <AntiCounterfeitWidget />

          {/* MCP Trace */}
          <McpTracePanel trace={result.mcp_trace} />
        </div>
      ) : (
        <div className="space-y-4">
          <AntiCounterfeitWidget />
          <McpTracePanel trace={[]} />
        </div>
      )}

      {checkoutCart ? (
        <YooKassaCheckoutModal
          cart={checkoutCart}
          vehicle={result?.decoded_vehicle || null}
          vehicleType={vehicleType}
          profileType={profileType}
          city={city}
          onClose={() => setCheckoutCart(null)}
        />
      ) : null}

      {stoLinkCart && profileType === "b2b" ? (
        <StoClientLinkModal
          cart={stoLinkCart}
          vehicle={result?.decoded_vehicle || null}
          city={city}
          onClose={() => setStoLinkCart(null)}
        />
      ) : null}

      {quickViewItem ? (
        <PartQuickViewModal item={quickViewItem} onClose={() => setQuickViewItem(null)} />
      ) : null}
    </div>
  );
}
