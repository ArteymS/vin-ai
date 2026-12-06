"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Bike,
  BookOpen,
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
  MapPin,
  Mic,
  MicOff,
  PackagePlus,
  QrCode,
  Recycle,
  Send,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  Truck,
  User,
  Wrench,
  X,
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
import { BarcodeCameraScannerModal } from "./BarcodeCameraScannerModal";
import { McpTracePanel } from "./McpTracePanel";
import { PartQuickViewModal } from "./PartQuickViewModal";
import { StoClientLinkModal } from "./StoClientLinkModal";
import { QUICK_ADD_HITS } from "./StoreCartDrawer";
import { VisualAssemblyDiagram } from "./VisualAssemblyDiagram";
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
  { value: "part_photo", label: "Фото запчасти", sampleOcr: "Фото запчасти: передние тормозные колодки" },
  { value: "sts_photo", label: "Фото СТС", sampleOcr: "СТС 77 45 918234 | KIA RIO | VIN Z94K241BAKR148920" },
  { value: "pts_photo", label: "Фото ПТС", sampleOcr: "ПТС 66 44 902114 | SITRAK C7H | VIN LZZ5CLVB8PN109842 | MC13.48-50" },
  { value: "vin_plate", label: "Табличка VIN/Frame", sampleOcr: "Шильдик Frame ZVW30-1245890 / VIN WBACR61090LJ98231" },
  { value: "sto_order_photo", label: "Заказ-наряд СТО", sampleOcr: "Заказ-наряд #4092 | BMW X5 G05 | VIN WBACR61090LJ98231 | Замена дисков и колодок" },
];

const CHIPS_BY_SEGMENT: Record<VehicleType, string[]> = {
  passenger: [
    "К412МР799 ТО-60000 + передние колодки",
    "WBACR61090LJ98231 диски и колодки срочно для СТО",
    "К412МР799 ошибка P0302 троит",
    "К412МР799 зимние шины 195/55 R16 и аккумулятор 60 Ач",
    "ZVW30-1245890 расходники гибрид",
  ],
  truck: [
    "Т904ОА196 SITRAK C7H осушитель WABCO + колодки SAF на 3 сцепки в Екатеринбурге",
    "КАМАЗ-54901 К5 пневмосистема и ТО срочно для СТО",
    "ГАЗель Next Cummins ISF 2.8 фильтры и колодки",
  ],
  lcv: [
    "Р280ГН152 ГАЗель Next Cummins ISF 2.8 фильтры и сепаратор",
    "ГАЗель Next передние колодки срочно",
  ],
  moto: [
    "6004АВ77 Honda CBR600RR передние колодки и цепь 525",
    "WB10J9105MZ778810 подготовка к сезону BMW R1250GS фильтры",
  ],
};

const CYR_TO_LAT_VIN: Record<string, string> = {
  А: "A",
  В: "B",
  Е: "E",
  К: "K",
  М: "M",
  Н: "H",
  Р: "P",
  С: "C",
  Т: "T",
  У: "Y",
  Х: "X",
};

const LAT_TO_CYR_PLATE: Record<string, string> = {
  A: "А",
  B: "В",
  E: "Е",
  K: "К",
  M: "М",
  H: "Н",
  O: "О",
  P: "Р",
  C: "С",
  T: "Т",
  Y: "У",
  X: "Х",
};

const OMNIBOX_CITY_PATTERNS: Array<{ rx: RegExp; slug: string; label: string }> = [
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])(санкт-петербург[а-яё]*|петербург[а-яё]*|спб|питер[а-яё]*)(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "spb", label: "Санкт-Петербург" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])(екатеринбург[а-яё]*|екб)(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "ekaterinburg", label: "Екатеринбург" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])(новосибирск[а-яё]*|нск)(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "novosibirsk", label: "Новосибирск" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])казан[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "kazan", label: "Казань" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])краснодар[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "krasnodar", label: "Краснодар" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])нижн[а-яё]+\s+новгород[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "nizhny-novgorod", label: "Нижний Новгород" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])самар[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "samara", label: "Самара" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])владивосток[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "vladivostok", label: "Владивосток" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])челябинск[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "chelyabinsk", label: "Челябинск" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])ростов[а-яё-]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "rostov-na-donu", label: "Ростов-на-Дону" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])красноярск[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "krasnoyarsk", label: "Красноярск" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])уф[аеу](?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "ufa", label: "Уфа" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])воронеж[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "voronezh", label: "Воронеж" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])перм[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "perm", label: "Пермь" },
  { rx: /(?:^|[^A-Za-zА-Яа-яЁё0-9])тюмен[а-яё]*(?=$|[^A-Za-zА-Яа-яЁё0-9])/i, slug: "tyumen", label: "Тюмень" },
];

interface ParsedOmnibox {
  vin: string | null;
  frame: string | null;
  plate: string | null;
  obdCodes: string[];
  tireSize: string | null;
  batteryRequested: boolean;
  articles: string[];
  urgent: boolean;
  b2b: boolean;
  quantity: number | null;
  citySlug: string | null;
  cityLabel: string | null;
  detectedSegment: VehicleType | null;
}

function normalizePlateText(raw: string): string {
  return raw
    .toUpperCase()
    .replace(/[\s\-_]+/g, "")
    .replace(/RUS/g, "")
    .replace(/[ABEKMHOPCTYX]/g, (ch) => LAT_TO_CYR_PLATE[ch] || ch);
}

function parseOmniboxInput(raw: string): ParsedOmnibox {
  const text = (raw || "").trim();
  const upper = text.toUpperCase();

  let vin: string | null = null;
  const vinMatches = upper.matchAll(/(?:^|[^A-ZА-ЯЁ0-9])([A-HJ-NPR-ZАВЕКМНРСТУХ0-9]{17})(?=$|[^A-ZА-ЯЁ0-9])/g);
  for (const m of vinMatches) {
    const candidate = m[1].replace(/[АВЕКМНРСТУХ]/g, (ch) => CYR_TO_LAT_VIN[ch] || ch);
    if (/^[A-HJ-NPR-Z0-9]{17}$/.test(candidate) && /\d/.test(candidate)) {
      vin = candidate;
      break;
    }
  }

  let frame: string | null = null;
  const frameMatch = upper.match(/(?:^|[^A-ZА-ЯЁ0-9])([A-Z]{2,5}[0-9]{1,3}-[0-9]{5,8})(?=$|[^A-ZА-ЯЁ0-9])/);
  if (frameMatch) {
    frame = frameMatch[1];
  }

  let plate: string | null = null;
  const platePatterns = [
    /(?:^|[^A-ZА-ЯЁ0-9])([АВЕКМНОРСТУХABEKMHOPCTYX][\s\-]*\d{3}[\s\-]*[АВЕКМНОРСТУХABEKMHOPCTYX]{2}[\s\-]*\d{2,3})(?=$|[^A-ZА-ЯЁ0-9])/i,
    /(?:^|[^A-ZА-ЯЁ0-9])(\d{4}[\s\-]*[АВЕКМНОРСТУХABEKMHOPCTYX]{2}[\s\-]*\d{2,3})(?=$|[^A-ZА-ЯЁ0-9])/i,
    /(?:^|[^A-ZА-ЯЁ0-9])([АВЕКМНОРСТУХABEKMHOPCTYX]{2}[\s\-]*\d{4}[\s\-]*\d{2,3})(?=$|[^A-ZА-ЯЁ0-9])/i,
  ];
  for (const rx of platePatterns) {
    const pm = text.match(rx);
    if (pm) {
      const norm = normalizePlateText(pm[1]);
      if (
        /^[АВЕКМНОРСТУХ]\d{3}[АВЕКМНОРСТУХ]{2}\d{2,3}$/.test(norm) ||
        /^\d{4}[АВЕКМНОРСТУХ]{2}\d{2,3}$/.test(norm) ||
        /^[АВЕКМНОРСТУХ]{2}\d{4}\d{2,3}$/.test(norm)
      ) {
        plate = norm;
        break;
      }
    }
  }

  const obdCodes: string[] = [];
  for (const m of upper.matchAll(/(?:^|[^A-ZА-ЯЁ0-9])([PCBU]\d{4})(?=$|[^A-ZА-ЯЁ0-9])/g)) {
    if (!obdCodes.includes(m[1])) obdCodes.push(m[1]);
  }

  let tireSize: string | null = null;
  const tireMatch = upper.match(/\b(\d{3})\s*\/\s*(\d{2})\s*[RР]\s*(\d{2}(?:\.5)?)\b/);
  if (tireMatch) {
    tireSize = `${tireMatch[1]}/${tireMatch[2]} R${tireMatch[3]}`;
  }
  const batteryRequested =
    /(?:^|[^A-Za-zА-Яа-яЁё0-9])(акб|аккумулятор[а-яё]*|agm|efb|\d{2,3}\s*(?:ач|а·ч|ah))(?=$|[^A-Za-zА-Яа-яЁё0-9])/i.test(
      text
    );

  const articles: string[] = [];
  const rawTokens = upper.split(/[\s,;:|()\[\]]+/).filter(Boolean);
  for (const tok of rawTokens) {
    const cleaned = tok.replace(/^[«"'`]+|[»"'`.!,?]+$/g, "");
    if (cleaned.length < 5 || !/\d/.test(cleaned)) continue;
    if (obdCodes.includes(cleaned)) continue;
    if (vin && cleaned.replace(/[АВЕКМНРСТУХ]/g, (c) => CYR_TO_LAT_VIN[c] || c) === vin) continue;
    if (frame && cleaned === frame) continue;
    if (plate && normalizePlateText(cleaned) === plate) continue;
    if (/^\d{1,2}W-\d{2}$/i.test(cleaned)) continue;
    if (/^(?:ТО|TO)-?\d+$/i.test(cleaned)) continue;
    const isCode =
      (/[-/.]/.test(cleaned) && /[A-Z0-9]{2,}/.test(cleaned)) ||
      (/[A-Z]/.test(cleaned) && /\d/.test(cleaned) && /^[A-Z0-9\-/.]{5,24}$/.test(cleaned)) ||
      /^\d{7,13}$/.test(cleaned);
    if (isCode && !articles.includes(cleaned)) {
      articles.push(cleaned);
    }
  }

  const urgent = /(срочн|подъемник|подъёмник|экспресс|до\s*[23]\s*ч|в\s+рейс)/i.test(text);
  const b2b = /(для\s+сто|режим\s+сто|автосервис|заказ-наряд|с\s+ндс|безнал|оптом|инн\s*\d{10,12}|b2b)/i.test(
    text
  );

  let quantity: number | null = null;
  const qtyMatch =
    text.match(
      /(?:^|[^A-Za-zА-Яа-яЁё0-9])(\d{1,2})\s*(?:шт|штук|компл[а-яё]*|сцепк[а-яё]*|тягач[а-яё]*|машин[а-яё]*|автопарк[а-яё]*|оси|осей)(?=$|[^A-Za-zА-Яа-яЁё0-9])/i
    ) || text.match(/(?:^|\s)[xх]\s*(\d{1,2})(?=$|[^A-Za-zА-Яа-яЁё0-9])/i);
  if (qtyMatch) {
    const q = parseInt(qtyMatch[1], 10);
    if (q >= 2 && q <= 50) quantity = q;
  }

  let citySlug: string | null = null;
  let cityLabel: string | null = null;
  for (const c of OMNIBOX_CITY_PATTERNS) {
    if (c.rx.test(text)) {
      citySlug = c.slug;
      cityLabel = c.label;
      break;
    }
  }

  let detectedSegment: VehicleType | null = null;
  if (/(sitrak|howo|камаз|kamaz|тягач|полуприцеп|saf\b|shacman)/i.test(text)) {
    detectedSegment = "truck";
  } else if (/(газель|gazelle)/i.test(text)) {
    detectedSegment = "lcv";
  } else if (/(мото|cbr\d*|yamaha|r1250|kawasaki)/i.test(text)) {
    detectedSegment = "moto";
  }

  return {
    vin,
    frame,
    plate,
    obdCodes,
    tireSize,
    batteryRequested,
    articles,
    urgent,
    b2b,
    quantity,
    citySlug,
    cityLabel,
    detectedSegment,
  };
}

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
  const [platePreview, setPlatePreview] = useState<DecodedVehicle | null>(null);
  const [plateLookupLoading, setPlateLookupLoading] = useState(false);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [query, setQuery] = useState(() => [initialVin, initialQuery].filter(Boolean).join(" ").trim());
  const [isDraggingFile, setIsDraggingFile] = useState(false);
  const [attachmentType, setAttachmentType] = useState<AttachmentType>("text");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [filePreviewUrl, setFilePreviewUrl] = useState<string | null>(null);
  const [needsVehiclePrompt, setNeedsVehiclePrompt] = useState(false);
  const [allowPartPhotoWithoutVehicle, setAllowPartPhotoWithoutVehicle] = useState(false);
  const [ocrLoading, setOcrLoading] = useState(false);
  const [ocrResult, setOcrResult] = useState<{
    ocr_source: string;
    extracted_text: string;
    note: string;
    detected_part_name?: string | null;
    detected_articles?: string[];
    requires_vehicle_id?: boolean;
  } | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [loading, setLoading] = useState(false);
  const [activeScenario, setActiveScenario] = useState<string | null>(null);
  const [result, setResult] = useState<AgentChatResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checkoutCart, setCheckoutCart] = useState<CartBundle | null>(null);
  const [checkoutStoInstall, setCheckoutStoInstall] = useState<boolean>(false);
  const [scannerOpen, setScannerOpen] = useState<boolean>(false);
  const [stoLinkCart, setStoLinkCart] = useState<CartBundle | null>(null);
  const [recoveryResult, setRecoveryResult] = useState<{
    message: string;
    confirmation_url?: string | null;
  } | null>(null);
  const [recoveryBusy, setRecoveryBusy] = useState(false);
  const [quickViewItem, setQuickViewItem] = useState<StoreCartItem | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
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

  const parsed = useMemo(() => parseOmniboxInput(query), [query]);

  useEffect(() => {
    if (parsed.vin || parsed.frame || parsed.plate) {
      setNeedsVehiclePrompt(false);
    }
  }, [parsed.vin, parsed.frame, parsed.plate]);

  useEffect(() => {
    if (autoRunDemo) {
      void runDemoScenario(autoRunDemo);
    } else if (initialQuery || initialVin) {
      const combined = [initialVin, initialQuery].filter(Boolean).join(" ").trim();
      void submitQuery(combined);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const detectedPlate = parsed.plate;
    if (!detectedPlate || parsed.vin || parsed.frame) {
      setPlatePreview(null);
      setPlateLookupLoading(false);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      setPlateLookupLoading(true);
      try {
        const res = await fetch(
          `/api/v1/agent/plate-lookup?plate=${encodeURIComponent(detectedPlate)}&vehicle_type=${
            parsed.detectedSegment || vehicleType
          }`
        );
        if (!res.ok || cancelled) return;
        const data = await res.json();
        if (!cancelled && data.vehicle) {
          setPlatePreview(data.vehicle as DecodedVehicle);
        }
      } catch {
        // Silently ignore transient live plate preview errors
      } finally {
        if (!cancelled) setPlateLookupLoading(false);
      }
    }, 350);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [parsed.plate, parsed.vin, parsed.frame, parsed.detectedSegment, vehicleType]);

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
      setActiveSessionId(data.session_id || null);
      if (data.decoded_vehicle?.vehicle_type && !data.payment_analytics) {
        setVehicleType(data.decoded_vehicle.vehicle_type);
      }
      if (data.carts?.[0]?.profile_type) {
        setProfileType(data.carts[0].profile_type);
      }
      const demoLabels: Record<string, string> = {
        b2c_sts_kia_rio: "ТО-60000 и передние колодки (фото СТС)",
        b2b_sto_urgent_bmw: "передние диски и колодки срочно для СТО",
        truck_fleet_sitrak_saf: "осушители WABCO и колодки SAF на 3 сцепки в Екатеринбурге",
        yookassa_mcp_finops:
          "Проанализируй все платежи и возвраты в ЮKassa за месяц и найди неоплаченные заказы",
      };
      if (data.payment_analytics) {
        setQuery(demoLabels[scenarioId] || demoLabels.yookassa_mcp_finops);
      } else {
        const vehicleCode = data.decoded_vehicle?.vin || data.decoded_vehicle?.frame || "";
        const hint = demoLabels[scenarioId] || "";
        setQuery([vehicleCode, hint].filter(Boolean).join(" · "));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка запуска сценария");
    } finally {
      setLoading(false);
    }
  }

  async function handleFileSelected(file: File | null, forcedType?: AttachmentType) {
    setSelectedFile(file);
    setOcrResult(null);
    setNeedsVehiclePrompt(false);
    setAllowPartPhotoWithoutVehicle(false);
    if (!file) {
      setFilePreviewUrl(null);
      return;
    }
    const effectiveAttachment =
      forcedType || (attachmentType === "text" ? "sts_photo" : attachmentType);
    if (forcedType || attachmentType === "text") {
      setAttachmentType(effectiveAttachment);
    }
    setOcrLoading(true);
    setError(null);
    try {
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = () => reject(new Error("Ошибка чтения файла"));
        reader.readAsDataURL(file);
      });
      if (dataUrl.startsWith("data:image/")) {
        setFilePreviewUrl(dataUrl);
      } else {
        setFilePreviewUrl(null);
      }
      const res = await fetch("/api/v1/agent/ocr-image", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: file.name,
          mime_type: file.type || "image/jpeg",
          image_base64: dataUrl,
          attachment_type: effectiveAttachment,
        }),
      });
      if (res.ok) {
        const ocr = await res.json();
        setOcrResult({
          ocr_source: ocr.ocr_source,
          extracted_text: ocr.extracted_text,
          note: ocr.note,
          detected_part_name: ocr.detected_part_name || null,
          detected_articles: Array.isArray(ocr.detected_articles) ? ocr.detected_articles : [],
          requires_vehicle_id: Boolean(ocr.requires_vehicle_id),
        });
        const detectedId = ocr.detected_vin || ocr.detected_frame || ocr.detected_plate || "";
        const detectedPart = ocr.detected_part_name || "";
        const detectedArt =
          Array.isArray(ocr.detected_articles) && ocr.detected_articles.length > 0
            ? String(ocr.detected_articles[0])
            : "";

        if (effectiveAttachment === "part_photo") {
          const partHint = [detectedPart, detectedArt].filter(Boolean).join(" ");
          setQuery((prev) => {
            let next = prev.trim();
            if (detectedId && !next.toUpperCase().includes(String(detectedId).toUpperCase())) {
              next = next ? `${detectedId} · ${next}` : detectedId;
            }
            if (partHint && !next.toLowerCase().includes(partHint.toLowerCase())) {
              next = next ? `${next} · ${partHint}` : partHint;
            }
            return next || `Подобрать по фото детали (${file.name})`;
          });
          if (!detectedId) {
            window.setTimeout(() => textareaRef.current?.focus(), 60);
          }
        } else {
          setQuery((prev) => {
            const base = prev.trim();
            if (detectedId && !base.toUpperCase().includes(String(detectedId).toUpperCase())) {
              return base
                ? `${detectedId} · ${base}`
                : `${detectedId} · подобрать запчасти (${file.name})`;
            }
            return base || `Подобрать запчасти по документу: ${ocr.extracted_text.slice(0, 80)}`;
          });
        }
      }
    } catch {
      setQuery((prev) => prev.trim() || `Распознать ${file.name} и подобрать запчасти`);
    } finally {
      setOcrLoading(false);
    }
  }

  async function submitQuery(
    customQuery?: string,
    customVin?: string,
    bypassVehicleCheck = false
  ) {
    const finalMessage = (customQuery ?? query).trim();
    if (!finalMessage && !selectedFile && !(customVin ?? "").trim()) return;

    const liveParsed = parseOmniboxInput(finalMessage);
    const hasVehicleOrCode = Boolean(
      customVin ||
        liveParsed.vin ||
        liveParsed.frame ||
        liveParsed.plate ||
        liveParsed.articles.length > 0 ||
        (ocrResult?.detected_articles && ocrResult.detected_articles.length > 0)
    );
    if (
      selectedFile &&
      attachmentType === "part_photo" &&
      !bypassVehicleCheck &&
      !allowPartPhotoWithoutVehicle &&
      !hasVehicleOrCode
    ) {
      setNeedsVehiclePrompt(true);
      textareaRef.current?.focus();
      return;
    }

    setNeedsVehiclePrompt(false);
    const effectiveSegment = liveParsed.detectedSegment || vehicleType;
    const effectiveProfile: ProfileType = liveParsed.b2b ? "b2b" : profileType;
    const effectiveCity = liveParsed.citySlug || city;
    const effectiveUrgency =
      liveParsed.urgent || effectiveProfile === "b2b" ? "urgent" : "standard";
    const effectiveQty =
      liveParsed.quantity || (effectiveSegment === "truck" && finalMessage.includes("3") ? 3 : 1);

    if (liveParsed.detectedSegment && liveParsed.detectedSegment !== vehicleType) {
      setVehicleType(liveParsed.detectedSegment);
    }
    if (liveParsed.b2b && profileType !== "b2b") {
      setProfileType("b2b");
    }

    const resolvedVinOrFrame = (
      customVin ||
      liveParsed.vin ||
      liveParsed.frame ||
      (!liveParsed.plate ? "" : platePreview?.vin || platePreview?.frame || "")
    ).trim();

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
          vehicle_type: effectiveSegment,
          profile_type: effectiveProfile,
          city: effectiveCity,
          vin_or_frame: resolvedVinOrFrame || undefined,
          plate_number: !resolvedVinOrFrame && liveParsed.plate ? liveParsed.plate : undefined,
          attachment_type: selectedFile
            ? attachmentType === "text"
              ? "sts_photo"
              : attachmentType
            : attachmentType,
          attachment_text: ocrResult?.extracted_text
            ? ocrResult.extracted_text
            : selectedFile
            ? `${selectedFile.name} · ${attachmentMeta?.sampleOcr || finalMessage}`
            : attachmentMeta?.sampleOcr,
          attachment_filename: selectedFile?.name,
          urgency: effectiveUrgency,
          quantity: effectiveQty,
          channel: "web",
          session_id: activeSessionId || undefined,
        }),
      });
      if (!res.ok) throw new Error(`Ошибка AI-ядра (${res.status})`);
      const data: AgentChatResponse = await res.json();
      setResult(data);
      setActiveSessionId(data.session_id || null);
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
      const demoVoiceSuffix =
        vehicleType === "truck"
          ? "Т904ОА196 осушитель WABCO и колодки SAF на 3 сцепки срочно в рейс"
          : vehicleType === "moto"
          ? "6004АВ77 передние колодки и цепь 525 на Honda CBR600RR"
          : "А777ОР777 передние тормозные диски и колодки срочно для СТО";
      setQuery((prev) => {
        const clean = prev.trim();
        if (!clean) return demoVoiceSuffix;
        return clean.includes("срочно")
          ? clean
          : `${clean} · нужны передние диски и колодки срочно для СТО`;
      });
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
      const transcript = (event.results?.[0]?.[0]?.transcript || "").trim();
      if (transcript) {
        setQuery((prev) => (prev.trim() ? `${prev.trim()} ${transcript}` : transcript));
      }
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

      {/* Unified Smart Omnibox Input */}
      <section className="vin-card p-4 sm:p-5">
        {garageVehicles.length > 0 ? (
          <div className="mb-3 flex flex-wrap items-center gap-1.5 rounded-xl border border-subtle bg-[#0A1120]/75 px-3 py-2 text-xs">
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-sky-300">
              <Car className="h-3.5 w-3.5" /> Подставить авто из Гаража:
            </span>
            {garageVehicles.map((gv) => {
              const selected = activeVehicle?.id === gv.id;
              const gvCode = gv.plate || gv.vin_or_frame;
              return (
                <button
                  key={gv.id}
                  type="button"
                  onClick={() => {
                    setActiveVehicle(gv);
                    setVehicleType(gv.vehicle_type);
                    setQuery((prev) => {
                      const trimmed = prev.trim();
                      if (!trimmed) return `${gvCode} плановое ТО и колодки`;
                      if (trimmed.toUpperCase().includes(gvCode.toUpperCase())) return trimmed;
                      return `${gvCode} · ${trimmed}`;
                    });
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

        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
          <label
            htmlFor="vinai-unified-omnibox"
            className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-sky-300"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Единая строка подбора: VIN / Frame, Госномер РФ, артикул, фото документа, голос или текст
          </label>
          <span className="text-[11px] text-vin-muted">
            Можно перетащить фото СТС / ПТС или вставить из буфера (Ctrl+V) · Enter — подобрать
          </span>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDraggingFile(true);
          }}
          onDragLeave={() => setIsDraggingFile(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDraggingFile(false);
            const dropped = e.dataTransfer?.files?.[0] || null;
            if (dropped) void handleFileSelected(dropped);
          }}
          onPaste={(e) => {
            const items = Array.from(e.clipboardData?.items || []);
            const imgItem = items.find((item) => item.type.startsWith("image/"));
            const pastedFile = imgItem?.getAsFile();
            if (pastedFile) {
              e.preventDefault();
              void handleFileSelected(pastedFile);
            }
          }}
          className={`rounded-2xl border bg-[#0A1120] p-3 transition ${
            isDraggingFile
              ? "border-sky-400 ring-2 ring-sky-400/30"
              : "border-sky-400/35 focus-within:border-sky-400"
          }`}
        >
          <div className="flex flex-col gap-2.5 sm:flex-row sm:items-end">
            <div className="relative flex-1">
              <textarea
                ref={textareaRef}
                id="vinai-unified-omnibox"
                rows={2}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void submitQuery();
                  }
                }}
                placeholder="Введите, продиктуйте или приложите фото: например «К412МР799 передние колодки 58101-H0A10 срочно для СТО» или фото запчасти + VIN Z94K241BAKR148920..."
                className="w-full resize-none bg-transparent pr-7 text-sm leading-relaxed text-vin-text placeholder:text-slate-500 focus:outline-none"
              />
              {query ? (
                <button
                  type="button"
                  onClick={() => {
                    setQuery("");
                    setPlatePreview(null);
                  }}
                  title="Очистить поле"
                  className="absolute right-0 top-0 rounded-lg p-1 text-slate-500 transition hover:bg-slate-800 hover:text-vin-text"
                >
                  <X className="h-4 w-4" />
                </button>
              ) : null}
            </div>

            <div className="flex flex-wrap shrink-0 items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setAttachmentType("part_photo");
                  fileInputRef.current?.click();
                }}
                title="Загрузить фото запчасти (вместе с VIN или Госномером в этом же поле)"
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2.5 text-xs font-semibold transition ${
                  attachmentType === "part_photo" && selectedFile
                    ? "border-sky-400 bg-sky-500/20 text-sky-200"
                    : "border-subtle bg-[#162442] text-vin-text hover:border-sky-400"
                }`}
              >
                <Camera className="h-4 w-4" />
                <span>По фото детали</span>
              </button>
              <button
                type="button"
                onClick={() => setScannerOpen(true)}
                title="Живой сканер штрихкода / QR / Честный ЗНАК камерой"
                className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#162442] px-3 py-2.5 text-xs font-semibold text-vin-text transition hover:border-sky-400"
              >
                <QrCode className="h-4 w-4 text-sky-300" />
                <span>Сканер</span>
              </button>
              <button
                type="button"
                onClick={handleVoiceInput}
                title="Голосовой ввод (добавит речь в текущее поле)"
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2.5 text-xs font-semibold transition ${
                  isRecording
                    ? "border-red-400 bg-red-500/20 text-red-300"
                    : "border-subtle bg-[#162442] text-vin-text hover:border-sky-400"
                }`}
              >
                {isRecording ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                <span>{isRecording ? "Слушаю..." : "Голосом"}</span>
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={() => void submitQuery()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-vin-accent px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-vin-accent-bright disabled:opacity-60"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                <span>Подобрать</span>
              </button>
            </div>
          </div>

          {/* Part-Photo + VIN / Plate Pairing Card inside Unified Omnibox */}
          {selectedFile && attachmentType === "part_photo" ? (
            <div className="mt-2.5 rounded-xl border border-sky-400/35 bg-[#111B33] p-3 text-xs">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="flex items-start gap-3">
                  {filePreviewUrl ? (
                    <img
                      src={filePreviewUrl}
                      alt={selectedFile.name}
                      className="h-14 w-14 shrink-0 rounded-lg border border-subtle object-cover"
                    />
                  ) : (
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-subtle bg-[#0A1120] text-sky-300">
                      <Camera className="h-5 w-5" />
                    </div>
                  )}
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-vin-text">
                        Фото запчасти: {ocrResult?.detected_part_name || "Распознаём деталь..."}
                      </span>
                      {ocrResult?.detected_articles && ocrResult.detected_articles.length > 0 ? (
                        <span className="rounded bg-sky-500/15 px-1.5 py-0.5 font-mono text-[10px] text-sky-200">
                          Артикул: {ocrResult.detected_articles.join(", ")}
                        </span>
                      ) : null}
                    </div>
                    <p className="text-[11px] text-vin-muted">
                      {ocrResult?.extracted_text || `Анализ изображения ${selectedFile.name}...`}
                    </p>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleFileSelected(selectedFile, "sts_photo")}
                    className="rounded-lg border border-subtle bg-[#0A1120] px-2.5 py-1 text-[11px] text-vin-muted hover:border-sky-400/50 hover:text-vin-text"
                  >
                    Это фото СТС
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFile(null);
                      setFilePreviewUrl(null);
                      setOcrResult(null);
                      setNeedsVehiclePrompt(false);
                      setAttachmentType("text");
                    }}
                    className="rounded-lg border border-subtle bg-[#0A1120] p-1 text-slate-400 hover:text-white"
                    title="Удалить фото"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              {parsed.vin || parsed.frame || parsed.plate ? (
                <div className="mt-2.5 flex items-center gap-1.5 rounded-lg border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-1.5 text-[11px] text-emerald-200">
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                  <span>
                    Фото запчасти + Авто (<strong className="font-mono">{parsed.plate || parsed.vin || parsed.frame}</strong>) — связка готова для 100% точного OEM-подбора
                  </span>
                </div>
              ) : (
                <div
                  className={`mt-2.5 rounded-lg border p-2.5 text-[11px] ${
                    needsVehiclePrompt
                      ? "border-amber-400 bg-amber-500/15 text-amber-100"
                      : "border-amber-400/35 bg-amber-500/10 text-amber-200"
                  }`}
                >
                  <div className="flex items-start gap-1.5 font-medium">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
                    <span>
                      Для 100% точного определения детали по фото допишите прямо в это поле{" "}
                      <strong>Госномер РФ</strong> или <strong>VIN автомобиля</strong> (или выберите авто ниже):
                    </span>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    {garageVehicles.slice(0, 2).map((gv) => {
                      const code = gv.plate || gv.vin_or_frame;
                      return (
                        <button
                          key={gv.id}
                          type="button"
                          onClick={() => {
                            setQuery((prev) =>
                              prev.trim() ? `${code} · ${prev.trim()}` : `${code} · по фото детали`
                            );
                            setNeedsVehiclePrompt(false);
                          }}
                          className="rounded-md border border-sky-400/40 bg-[#0A1120] px-2 py-1 font-mono text-[11px] text-sky-200 hover:bg-sky-500/20"
                        >
                          + {code} ({gv.brand} {gv.model})
                        </button>
                      );
                    })}
                    {[
                      { code: "К412МР799", label: "Kia Rio IV" },
                      { code: "А777ОР777", label: "BMW X5 G05" },
                    ].map((preset) => (
                      <button
                        key={preset.code}
                        type="button"
                        onClick={() => {
                          setQuery((prev) =>
                            prev.trim()
                              ? `${preset.code} · ${prev.trim()}`
                              : `${preset.code} · по фото детали`
                          );
                          setNeedsVehiclePrompt(false);
                        }}
                        className="rounded-md border border-amber-400/40 bg-[#0A1120] px-2 py-1 font-mono text-[11px] text-amber-200 hover:bg-amber-500/20"
                      >
                        + {preset.code} ({preset.label})
                      </button>
                    ))}
                    {needsVehiclePrompt ? (
                      <button
                        type="button"
                        onClick={() => {
                          setAllowPartPhotoWithoutVehicle(true);
                          setNeedsVehiclePrompt(false);
                          void submitQuery(undefined, undefined, true);
                        }}
                        className="ml-auto rounded-md border border-subtle bg-[#0A1120] px-2.5 py-1 text-[11px] text-vin-muted hover:text-vin-text"
                      >
                        Всё равно подобрать ориентировочно без VIN
                      </button>
                    ) : null}
                  </div>
                </div>
              )}
            </div>
          ) : null}

          {activeSessionId && result?.decoded_vehicle?.brand && !result.payment_analytics ? (
            <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-400/30 bg-sky-500/10 px-3 py-1.5 text-[11px] text-sky-200">
              <span className="inline-flex items-center gap-1.5">
                <Link2 className="h-3.5 w-3.5 text-sky-400" />
                <span>
                  Память диалога активна: <b>{result.decoded_vehicle.brand} {result.decoded_vehicle.model}</b> — дописывайте уточнения без повторного ввода VIN
                </span>
              </span>
              <button
                type="button"
                onClick={() => {
                  setActiveSessionId(null);
                  setResult(null);
                  setQuery("");
                }}
                className="rounded-md border border-sky-400/35 bg-[#0A1120] px-2 py-0.5 text-[10px] font-semibold text-sky-300 hover:bg-sky-500/20"
              >
                Сбросить диалог
              </button>
            </div>
          ) : null}

          {/* Live Auto-Detected Entity & Parameter Chips */}
          {parsed.vin ||
          parsed.frame ||
          parsed.plate ||
          parsed.obdCodes.length > 0 ||
          parsed.tireSize ||
          parsed.batteryRequested ||
          parsed.articles.length > 0 ||
          parsed.urgent ||
          parsed.b2b ||
          parsed.quantity ||
          parsed.cityLabel ||
          parsed.detectedSegment ||
          plateLookupLoading ||
          selectedFile ||
          ocrLoading ? (
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-subtle/60 pt-2.5 text-[11px]">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-vin-muted">
                Распознано автоматически:
              </span>
              {parsed.obdCodes.map((code) => (
                <span
                  key={code}
                  className="inline-flex items-center gap-1 rounded-md border border-rose-400/40 bg-rose-500/15 px-2 py-0.5 font-mono font-semibold text-rose-200"
                >
                  <Wrench className="h-3 w-3" /> OBD-II: {code}
                </span>
              ))}
              {parsed.tireSize ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-sky-400/40 bg-sky-500/15 px-2 py-0.5 font-mono font-semibold text-sky-200">
                  Шины: {parsed.tireSize}
                </span>
              ) : null}
              {parsed.batteryRequested ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/40 bg-emerald-500/15 px-2 py-0.5 font-semibold text-emerald-200">
                  Подбор АКБ
                </span>
              ) : null}
              {parsed.vin ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/10 px-2 py-0.5 font-mono text-emerald-300">
                  VIN: {parsed.vin}
                </span>
              ) : null}
              {parsed.frame ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/10 px-2 py-0.5 font-mono text-emerald-300">
                  Frame: {parsed.frame}
                </span>
              ) : null}
              {parsed.plate ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/10 px-2 py-0.5 text-emerald-200">
                  <Hash className="h-3 w-3" />
                  <span className="font-mono font-semibold">{parsed.plate}</span>
                  {plateLookupLoading ? (
                    <span className="text-sky-300">· Автокод...</span>
                  ) : platePreview ? (
                    <span>
                      · {platePreview.brand} {platePreview.model} ({platePreview.year})
                    </span>
                  ) : null}
                </span>
              ) : null}
              {parsed.articles.map((art) => (
                <span
                  key={art}
                  className="inline-flex items-center gap-1 rounded-md border border-sky-400/35 bg-sky-500/10 px-2 py-0.5 font-mono text-sky-200"
                >
                  Артикул: {art}
                </span>
              ))}
              {parsed.b2b ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-violet-400/35 bg-violet-500/15 px-2 py-0.5 font-semibold text-violet-200">
                  <Building2 className="h-3 w-3" /> СТО / B2B
                </span>
              ) : null}
              {parsed.urgent ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-amber-400/35 bg-amber-500/15 px-2 py-0.5 font-semibold text-amber-200">
                  <Zap className="h-3 w-3" /> Срочно SLA
                </span>
              ) : null}
              {parsed.quantity ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-cyan-400/35 bg-cyan-500/10 px-2 py-0.5 font-semibold text-cyan-200">
                  Кол-во: {parsed.quantity}
                </span>
              ) : null}
              {parsed.cityLabel ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-sky-400/35 bg-sky-500/10 px-2 py-0.5 text-sky-200">
                  <MapPin className="h-3 w-3" /> {parsed.cityLabel}
                </span>
              ) : null}
              {parsed.detectedSegment ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-subtle bg-[#162442] px-2 py-0.5 text-vin-metallic">
                  <Truck className="h-3 w-3" />{" "}
                  {parsed.detectedSegment === "truck"
                    ? "Грузовые"
                    : parsed.detectedSegment === "lcv"
                    ? "Комтранс"
                    : "Мото"}
                </span>
              ) : null}
              {ocrLoading ? (
                <span className="inline-flex items-center gap-1 rounded-md bg-sky-500/15 px-2 py-0.5 text-sky-300">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  GigaChat Vision / OCR...
                </span>
              ) : selectedFile ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/15 px-2 py-0.5 text-emerald-200">
                  <CheckCircle2 className="h-3 w-3" />
                  {selectedFile.name}
                  {ocrResult?.ocr_source === "gigachat_vision"
                    ? " · GigaChat Vision"
                    : ocrResult?.ocr_source === "yandex_vision_ocr"
                    ? " · Yandex OCR"
                    : " · OCR OK"}
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFile(null);
                      setFilePreviewUrl(null);
                      setOcrResult(null);
                      setNeedsVehiclePrompt(false);
                      setAttachmentType("text");
                    }}
                    className="ml-0.5 rounded hover:text-white"
                    title="Удалить вложение"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ) : null}
            </div>
          ) : null}
        </div>

        {/* Inline Attachment Types + Mixed Query Examples */}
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
          </div>

          <div className="flex flex-wrap gap-1.5">
            {CHIPS_BY_SEGMENT[vehicleType].map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => {
                  setQuery(chip);
                  void submitQuery(chip);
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
            { title: "Шины и сезон", q: "Комплект зимних шин и щётки стеклоочистителя" },
          ].map((cat) => (
            <button
              key={cat.title}
              type="button"
              onClick={() => {
                const existingId = parsed.vin || parsed.frame || parsed.plate;
                const nextQ = existingId ? `${existingId} · ${cat.q}` : cat.q;
                setQuery(nextQ);
                void submitQuery(nextQ);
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
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                    <span className="font-semibold text-vin-text">{hit.name}</span>
                  </div>
                  {(result?.decoded_vehicle?.brand || activeVehicle) ? (
                    <div className="mt-1 inline-flex items-center gap-1 rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
                      <CheckCircle2 className="h-3 w-3 shrink-0" />
                      <span>
                        100% Подойдёт ·{" "}
                        {result?.decoded_vehicle?.brand
                          ? `${result.decoded_vehicle.brand} ${result.decoded_vehicle.model}`
                          : `${activeVehicle?.brand} ${activeVehicle?.model}`}
                      </span>
                    </div>
                  ) : null}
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

      {/* Interactive Exploded Visual Assembly Diagram (PartsTech / EPC Style) */}
      <VisualAssemblyDiagram
        vehicleType={vehicleType}
        vehicleLabel={
          result?.decoded_vehicle?.brand
            ? `${result.decoded_vehicle.brand} ${result.decoded_vehicle.model}`
            : activeVehicle
            ? `${activeVehicle.brand} ${activeVehicle.model}`
            : null
        }
        carts={result?.carts || []}
        onSelectHotspotQuery={(partQuery) => {
          const existingId =
            parsed.vin ||
            parsed.frame ||
            parsed.plate ||
            activeVehicle?.plate ||
            activeVehicle?.vin_or_frame ||
            "";
          const nextQ = existingId ? `${existingId} · ${partQuery}` : partQuery;
          setQuery(nextQ);
          void submitQuery(nextQ);
        }}
        onAddMatchedItem={(line) =>
          addItem(
            {
              id: `${line.article}-${line.supplier}`,
              name: line.name,
              brand: line.brand,
              article: line.article,
              oem_number: line.oem_number,
              qty: 1,
              unit_price_rub: line.unit_price_rub,
              supplier: line.supplier,
              delivery_hours: line.delivery_hours,
              vehicle_label: result?.decoded_vehicle
                ? `${result.decoded_vehicle.brand} ${result.decoded_vehicle.model}`
                : undefined,
            },
            true
          )
        }
      />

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
                {!result.payment_analytics ? (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-sky-300">
                      Уточнить диалог без ввода VIN:
                    </span>
                    {[
                      "+ Добавь антифриз и щётки",
                      "Замени колодки на керамику без пыли",
                      "Пересчитай на 2 машины",
                    ].map((followUp) => (
                      <button
                        key={followUp}
                        type="button"
                        disabled={loading}
                        onClick={() => {
                          setQuery(followUp);
                          void submitQuery(followUp);
                        }}
                        className="rounded-full border border-sky-400/35 bg-sky-500/10 px-2.5 py-1 text-[11px] font-medium text-sky-200 transition hover:bg-vin-accent hover:text-slate-950"
                      >
                        {followUp}
                      </button>
                    ))}
                  </div>
                ) : null}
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

            {/* Feature 1: OBD-II Fault Code Fix Finder */}
            {result.obd2_diagnostics && result.obd2_diagnostics.length > 0 ? (
              <div className="mt-4 rounded-xl border border-rose-400/35 bg-rose-500/10 p-3.5 text-xs space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-bold text-rose-200">
                    <Wrench className="h-4 w-4 text-rose-300" />
                    <span>OBD-II Fix Finder · Диагностика по кодам ошибок</span>
                  </div>
                  <span className="rounded-full bg-rose-500/20 px-2 py-0.5 text-[10px] font-semibold text-rose-200">
                    Привязано к {result.decoded_vehicle.brand} {result.decoded_vehicle.model}
                  </span>
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  {result.obd2_diagnostics.map((diag) => (
                    <div
                      key={diag.code}
                      className="rounded-lg border border-subtle bg-[#0A1120]/80 p-3 space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded bg-rose-500/20 px-2 py-0.5 font-mono font-bold text-rose-200">
                          {diag.code}
                        </span>
                        <span className="text-[10px] text-vin-muted">{diag.system}</span>
                      </div>
                      <div className="font-semibold text-vin-text">{diag.title}</div>
                      <div className="space-y-1.5">
                        {diag.causes.map((c, idx) => (
                          <div key={idx} className="space-y-0.5 text-[11px]">
                            <div className="flex justify-between text-vin-metallic">
                              <span>{c.part}</span>
                              <span className="font-semibold text-sky-300">{c.probability_pct}%</span>
                            </div>
                            <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#162442]">
                              <div
                                className="h-full rounded-full bg-sky-400"
                                style={{ width: `${Math.min(100, c.probability_pct)}%` }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {/* Feature 3: Guaranteed Fit Modification Disambiguation */}
            {result.fitment_clarification ? (
              <div
                className={`mt-4 rounded-xl border p-3.5 text-xs ${
                  result.fitment_clarification.confirmed
                    ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                    : "border-sky-400/40 bg-sky-500/10 text-sky-100"
                }`}
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex items-center gap-2 font-semibold">
                    <ShieldCheck
                      className={`h-4 w-4 shrink-0 ${
                        result.fitment_clarification.confirmed ? "text-emerald-400" : "text-sky-300"
                      }`}
                    />
                    <span>
                      {result.fitment_clarification.confirmed
                        ? `✓ 100% Guaranteed Fit подтверждено: ${result.fitment_clarification.selected_option}`
                        : `Уточнение модификации для 100% Подойдёт: ${result.fitment_clarification.question}`}
                    </span>
                  </div>
                  {!result.fitment_clarification.confirmed ? (
                    <div className="flex flex-wrap gap-1.5">
                      {result.fitment_clarification.options.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          onClick={() => {
                            const updated = query.trim()
                              ? `${query.trim()} · ${opt}`
                              : `${
                                  result.decoded_vehicle.vin || result.decoded_vehicle.frame || ""
                                } · ${opt}`;
                            setQuery(updated);
                            void submitQuery(updated);
                          }}
                          className="rounded-lg border border-sky-400/50 bg-[#0A1120] px-2.5 py-1 text-[11px] font-semibold text-sky-200 hover:bg-vin-accent hover:text-slate-950"
                        >
                          {opt}
                        </button>
                      ))}
                    </div>
                  ) : null}
                </div>
              </div>
            ) : null}

            {/* Feature 6: DIY & STO Engineering Cheat Sheet */}
            {result.engineering_specs ? (
              <div className="mt-4 rounded-xl border border-subtle bg-[#0A1120]/80 p-3.5 text-xs space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-bold text-vin-text">
                    <BookOpen className="h-4 w-4 text-sky-300" />
                    <span>
                      Инженерная шпаргалка к заказу ({result.engineering_specs.engine_label})
                    </span>
                  </div>
                  {result.engineering_specs.needs_extra_liter ? (
                    <button
                      type="button"
                      onClick={() =>
                        addItem(
                          {
                            id: `TOPUP-1L-${result.engineering_specs?.vehicle_key || "oil"}`,
                            name: `Масло моторное 1 л на долив (${result.engineering_specs?.oil_viscosity})`,
                            brand: "VIN.AI Долив",
                            article: "OIL-TOPUP-1L",
                            oem_number: "OIL-1L-EX",
                            qty: 1,
                            unit_price_rub: 890,
                            supplier: "Rossko (Локальный хаб)",
                            delivery_hours: 1.5,
                            vehicle_label: `${result.decoded_vehicle.brand} ${result.decoded_vehicle.model}`,
                          },
                          true
                        )
                      }
                      className="inline-flex items-center gap-1 rounded-lg bg-amber-400/20 px-2.5 py-1 text-[11px] font-semibold text-amber-200 ring-1 ring-amber-400/40 hover:bg-amber-400/30"
                    >
                      <ShoppingCart className="h-3 w-3" />
                      <span>+ Доложить 1 л масла на долив (890 ₽)</span>
                    </button>
                  ) : null}
                </div>
                <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4 text-[11px]">
                  <div className="rounded-lg border border-subtle bg-[#111C33] p-2.5">
                    <div className="text-vin-muted">Объём масла и допуск</div>
                    <div className="mt-0.5 font-bold text-vin-text">
                      {result.engineering_specs.oil_capacity_l} л · {result.engineering_specs.oil_viscosity}
                    </div>
                    <div className="mt-0.5 text-[10px] text-emerald-300">
                      {result.engineering_specs.canister_advice}
                    </div>
                  </div>
                  <div className="rounded-lg border border-subtle bg-[#111C33] p-2.5">
                    <div className="text-vin-muted">Момент сливной пробки</div>
                    <div className="mt-0.5 font-semibold text-vin-text">
                      {result.engineering_specs.drain_plug_torque_nm}
                    </div>
                  </div>
                  <div className="rounded-lg border border-subtle bg-[#111C33] p-2.5">
                    <div className="text-vin-muted">Моменты: колёса / суппорт</div>
                    <div className="mt-0.5 font-semibold text-vin-text">
                      Колёса: {result.engineering_specs.wheel_torque_nm}
                    </div>
                    <div className="mt-0.5 text-[10px] text-vin-muted">
                      {result.engineering_specs.caliper_torque_nm}
                    </div>
                  </div>
                  <div className="rounded-lg border border-subtle bg-[#111C33] p-2.5">
                    <div className="text-vin-muted">Шины OEM и АКБ</div>
                    <div className="mt-0.5 font-semibold text-vin-text">
                      {result.engineering_specs.oem_tire_sizes || "195/55 R16"}
                    </div>
                    <div className="mt-0.5 text-[10px] text-sky-300">
                      АКБ: {result.engineering_specs.battery_spec || "60 А·ч L2"}
                    </div>
                  </div>
                  <div className="rounded-lg border border-subtle bg-[#111C33] p-2.5 sm:col-span-2 lg:col-span-4">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-vin-muted mr-1">Необходимый инструмент:</span>
                      {result.engineering_specs.required_tools.map((tool) => (
                        <span
                          key={tool}
                          className="rounded bg-[#0A1120] px-1.5 py-0.5 text-[10px] text-sky-200"
                        >
                          {tool}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            ) : null}

            {/* Feature 5: Engine TSB & Mileage Reglament Advisor */}
            {result.mileage_advisor && result.mileage_advisor.checkpoints.length > 0 ? (
              <div className="mt-4 rounded-xl border border-amber-400/30 bg-[#0A1120]/80 p-3.5 text-xs space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-bold text-amber-200">
                    <AlertTriangle className="h-4 w-4 text-amber-300" />
                    <span>
                      Карта регламента и «болячек» узла ({result.mileage_advisor.engine_label || result.decoded_vehicle.engine})
                    </span>
                  </div>
                  <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-semibold text-amber-200">
                    Ориентир пробега: {result.mileage_advisor.reference_mileage_km.toLocaleString("ru-RU")} км
                  </span>
                </div>
                <div className="grid gap-2.5 md:grid-cols-3 text-[11px]">
                  {result.mileage_advisor.checkpoints.map((cp, idx) => (
                    <div
                      key={idx}
                      className="flex flex-col justify-between rounded-lg border border-subtle bg-[#111C33] p-2.5 space-y-2"
                    >
                      <div>
                        <div className="flex items-center justify-between gap-1">
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                              cp.risk_level === "high"
                                ? "bg-rose-500/20 text-rose-200"
                                : "bg-amber-500/20 text-amber-200"
                            }`}
                          >
                            {cp.interval}
                          </span>
                        </div>
                        <div className="mt-1.5 font-semibold text-vin-text">{cp.title}</div>
                        <p className="mt-0.5 text-[10px] text-vin-muted">{cp.why}</p>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          const vehCode =
                            result.decoded_vehicle.plate ||
                            result.decoded_vehicle.vin ||
                            result.decoded_vehicle.frame ||
                            "";
                          const nextQ = vehCode ? `${vehCode} · ${cp.quick_query}` : cp.quick_query;
                          setQuery(nextQ);
                          void submitQuery(nextQ);
                        }}
                        className="rounded-md border border-sky-400/35 bg-sky-500/10 px-2 py-1 text-[10px] font-semibold text-sky-200 hover:bg-sky-500/20"
                      >
                        + Подобрать профилактику
                      </button>
                    </div>
                  ))}
                </div>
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
                  if (target) {
                    setCheckoutStoInstall(false);
                    setCheckoutCart(target);
                  }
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
                      <div className="mt-1 inline-flex items-center gap-1 rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                        <ShieldCheck className="h-3 w-3" />
                        <span>✓ 100% Подойдёт · бесплатный обмен на подъёмнике</span>
                      </div>
                      {cart.oes_advisor ? (
                        <div className="mt-2 rounded-lg border border-sky-400/35 bg-sky-500/10 p-2 text-[10px] text-sky-100">
                          <span className="font-bold text-sky-300">ИИ OEM vs OES: </span>
                          {cart.oes_advisor.summary}
                        </div>
                      ) : null}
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
                    <div className="flex justify-between text-vin-muted">
                      <span className="inline-flex items-center gap-1">
                        <Wrench className="h-3 w-3 text-sky-300" /> Установка в СТО:
                      </span>
                      <span className="text-vin-text">
                        ~{cart.labor_hours ?? 1.0} н/ч (≈ {(cart.labor_estimate_rub ?? 2400).toLocaleString("ru-RU")} ₽)
                      </span>
                    </div>
                    {(cart.core_rebate_rub || 0) > 0 ? (
                      <div className="flex justify-between text-vin-muted">
                        <span className="inline-flex items-center gap-1 text-emerald-300">
                          <Recycle className="h-3 w-3" /> Core Trade-In старого узла:
                        </span>
                        <span className="font-semibold text-emerald-300">
                          возврат −{(cart.core_rebate_rub || 0).toLocaleString("ru-RU")} ₽
                        </span>
                      </div>
                    ) : null}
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
                    onClick={() => {
                      setCheckoutStoInstall(false);
                      setCheckoutCart(cart);
                    }}
                    className={`mt-3 flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
                      cart.recommended
                        ? "bg-vin-accent text-slate-950 hover:bg-vin-accent-bright"
                        : "border border-sky-400/40 bg-sky-500/15 text-sky-200 hover:bg-sky-500/25"
                    }`}
                  >
                    <CreditCard className="h-4 w-4" />
                    <span>Оплатить через ЮKassa</span>
                  </button>

                  {profileType === "b2c" ? (
                    <button
                      type="button"
                      onClick={() => {
                        setCheckoutStoInstall(true);
                        setCheckoutCart(cart);
                      }}
                      className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-3 py-2 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-500/20"
                    >
                      <Wrench className="h-3.5 w-3.5" />
                      <span>
                        Деталь + установка в СТО (+{(cart.labor_estimate_rub ?? 2400).toLocaleString("ru-RU")} ₽)
                      </span>
                    </button>
                  ) : null}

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
            onSelectCustomCart={(customCart) => {
              setCheckoutStoInstall(false);
              setCheckoutCart(customCart);
            }}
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

      {scannerOpen ? (
        <BarcodeCameraScannerModal
          onCodeScanned={(scannedCode) => {
            const existingId =
              parsed.vin ||
              parsed.frame ||
              parsed.plate ||
              activeVehicle?.plate ||
              activeVehicle?.vin_or_frame ||
              "";
            const nextQ = existingId ? `${existingId} · ${scannedCode}` : scannedCode;
            setQuery(nextQ);
            void submitQuery(nextQ);
          }}
          onClose={() => setScannerOpen(false)}
        />
      ) : null}

      {checkoutCart ? (
        <YooKassaCheckoutModal
          cart={checkoutCart}
          vehicle={result?.decoded_vehicle || null}
          vehicleType={vehicleType}
          profileType={profileType}
          city={city}
          initialBookStoInstall={checkoutStoInstall}
          onClose={() => {
            setCheckoutStoInstall(false);
            setCheckoutCart(null);
          }}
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
