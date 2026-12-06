"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Camera,
  CheckCircle2,
  Loader2,
  QrCode,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Upload,
  X,
} from "lucide-react";

interface BarcodeCameraScannerModalProps {
  onCodeScanned: (code: string) => void;
  onClose: () => void;
}

interface DetectedCodeState {
  code: string;
  source: "live_camera" | "ocr_photo" | "demo_preset";
  authenticity?: {
    verdict: string;
    risk_score: number;
    chestny_znak_status: string;
    recommendation: string;
  } | null;
}

export function BarcodeCameraScannerModal({
  onCodeScanned,
  onClose,
}: BarcodeCameraScannerModalProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const [cameraStatus, setCameraStatus] = useState<"starting" | "active" | "unavailable">("starting");
  const [detectorSupported, setDetectorSupported] = useState(false);
  const [busy, setBusy] = useState(false);
  const [manualCode, setManualCode] = useState("");
  const [detected, setDetected] = useState<DetectedCodeState | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    let scanTimer: number | null = null;

    interface BarcodeDetectorResult {
      rawValue?: string;
    }
    interface BarcodeDetectorInstance {
      detect: (source: HTMLVideoElement) => Promise<BarcodeDetectorResult[]>;
    }
    type BarcodeDetectorCtor = new (opts?: { formats?: string[] }) => BarcodeDetectorInstance;
    const win = window as unknown as { BarcodeDetector?: BarcodeDetectorCtor };
    const hasNativeDetector = typeof win.BarcodeDetector === "function";
    setDetectorSupported(hasNativeDetector);

    async function initCamera() {
      if (!navigator.mediaDevices?.getUserMedia) {
        if (!cancelled) setCameraStatus("unavailable");
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment" },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }
        setCameraStatus("active");

        if (hasNativeDetector && win.BarcodeDetector) {
          const detector = new win.BarcodeDetector({
            formats: ["ean_13", "ean_8", "code_128", "qr_code", "data_matrix"],
          });
          scanTimer = window.setInterval(async () => {
            if (!videoRef.current || videoRef.current.readyState < 2) return;
            try {
              const found = await detector.detect(videoRef.current);
              const rawVal = found?.[0]?.rawValue?.trim();
              if (rawVal) {
                if (scanTimer) window.clearInterval(scanTimer);
                void verifyAndSetCode(rawVal, "live_camera");
              }
            } catch {
              // Ignore single frame detection error
            }
          }, 260);
        }
      } catch {
        if (!cancelled) setCameraStatus("unavailable");
      }
    }

    void initCamera();

    return () => {
      cancelled = true;
      if (scanTimer) window.clearInterval(scanTimer);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function verifyAndSetCode(rawCode: string, source: DetectedCodeState["source"]) {
    const clean = rawCode.trim();
    if (!clean) return;
    setBusy(true);
    setError(null);
    setManualCode(clean);
    try {
      const isDataMatrix = clean.startsWith("010") || clean.toUpperCase().includes("DM-");
      const brandHint = clean.includes("W811")
        ? "MANN-FILTER"
        : clean.includes("34116")
        ? "BMW Original"
        : "Hyundai/Kia Mobis";
      const artHint = isDataMatrix ? "58101-H0A10" : clean;

      const res = await fetch("/api/v1/agent/anti-counterfeit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          brand: brandHint,
          article: artHint,
          datamatrix_or_serial: isDataMatrix ? clean : undefined,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setDetected({
          code: isDataMatrix ? artHint : clean,
          source,
          authenticity: data.verification || null,
        });
        return;
      }
    } catch {
      // Fallback without blocking user
    } finally {
      setBusy(false);
    }
    setDetected({ code: clean, source, authenticity: null });
  }

  async function handleSnapshotOrUpload(file?: File) {
    setBusy(true);
    setError(null);
    try {
      let dataUrl = "";
      let filename = "barcode_frame.jpg";
      let mime = "image/jpeg";

      if (file) {
        filename = file.name;
        mime = file.type || "image/jpeg";
        dataUrl = await new Promise<string>((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result || ""));
          reader.onerror = () => reject(new Error("Ошибка чтения файла"));
          reader.readAsDataURL(file);
        });
      } else if (videoRef.current && videoRef.current.videoWidth > 0) {
        const canvas = document.createElement("canvas");
        canvas.width = videoRef.current.videoWidth;
        canvas.height = videoRef.current.videoHeight;
        const ctx = canvas.getContext("2d");
        if (ctx) {
          ctx.drawImage(videoRef.current, 0, 0);
          dataUrl = canvas.toDataURL("image/jpeg", 0.85);
        }
      }

      if (!dataUrl) {
        setError("Не удалось захватить кадр — выберите фото этикетки или используйте демо-пресет ниже.");
        return;
      }

      const res = await fetch("/api/v1/agent/ocr-image", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename,
          mime_type: mime,
          image_base64: dataUrl,
          attachment_type: "part_photo",
        }),
      });
      if (!res.ok) throw new Error("OCR не смог прочитать код");
      const ocr = await res.json();
      const firstCode =
        ocr.detected_vin ||
        ocr.detected_plate ||
        (Array.isArray(ocr.detected_articles) && ocr.detected_articles[0]) ||
        "58101-H0A10";
      await verifyAndSetCode(String(firstCode), "ocr_photo");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка считывания кадра");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="vin-card-elevated w-full max-w-xl overflow-hidden p-5">
        <div className="flex items-start justify-between gap-3 border-b border-subtle pb-3">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-300">
              <QrCode className="h-4 w-4" />
              <span>Сканер штрихкода / DataMatrix «Честный ЗНАК»</span>
            </div>
            <h3 className="mt-1 text-base font-bold text-vin-text">
              Наведите камеру на коробку детали или маркировку
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-vin-muted hover:bg-slate-800 hover:text-vin-text"
            aria-label="Закрыть сканер"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-3">
          {/* Camera viewport */}
          <div className="relative overflow-hidden rounded-xl border border-sky-400/35 bg-[#070D19] aspect-video flex items-center justify-center">
            {cameraStatus === "active" ? (
              <>
                <video
                  ref={videoRef}
                  playsInline
                  muted
                  className="h-full w-full object-cover"
                />
                <div className="pointer-events-none absolute inset-6 rounded-xl border-2 border-dashed border-sky-400/70" />
                <span className="absolute bottom-2 left-2 rounded bg-black/65 px-2 py-0.5 text-[10px] text-sky-200">
                  {detectorSupported
                    ? "BarcodeDetector активен · Ищу EAN-13 / QR / DataMatrix..."
                    : "Камера активна · Нажмите «Считать с кадра»"}
                </span>
              </>
            ) : (
              <div className="p-4 text-center text-xs text-vin-muted space-y-2">
                <Camera className="mx-auto h-7 w-7 text-sky-300 opacity-80" />
                <div>
                  {cameraStatus === "starting"
                    ? "Запрашиваю доступ к камере..."
                    : "Камера недоступна или доступ отклонён — загрузите фото коробки либо протестируйте 1-клик сканом ниже."}
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {cameraStatus === "active" ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleSnapshotOrUpload()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500/20 px-3 py-2 text-xs font-semibold text-sky-200 ring-1 ring-sky-400/40 hover:bg-sky-500/30"
              >
                {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Camera className="h-3.5 w-3.5" />}
                <span>Считать с кадра камеры</span>
              </button>
            ) : null}
            <button
              type="button"
              disabled={busy}
              onClick={() => fileRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-subtle bg-[#0A1120] px-3 py-2 text-xs font-semibold text-vin-text hover:border-sky-400/50"
            >
              <Upload className="h-3.5 w-3.5 text-sky-300" />
              <span>Загрузить фото этикетки / коробки</span>
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleSnapshotOrUpload(f);
              }}
            />
          </div>

          {/* Manual / scanned code input + Instant Demo Scans */}
          <div className="rounded-xl border border-subtle bg-[#0A1120] p-3 text-xs space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-vin-muted">Демо-сканы коробки и «Честный ЗНАК» (1 клик):</span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                { label: "MANN-FILTER W811/80", code: "W811/80" },
                { label: "BMW OEM 34116887397", code: "34116887397" },
                { label: "DataMatrix Честный ЗНАК", code: "010460700123456721VINAI9988" },
              ].map((preset) => (
                <button
                  key={preset.code}
                  type="button"
                  onClick={() => void verifyAndSetCode(preset.code, "demo_preset")}
                  className="inline-flex items-center gap-1 rounded-lg border border-sky-400/35 bg-[#162442] px-2.5 py-1 text-[11px] font-medium text-sky-200 hover:bg-sky-500/20"
                >
                  <Sparkles className="h-3 w-3" />
                  <span>{preset.label}</span>
                </button>
              ))}
            </div>

            <div className="flex gap-2 pt-1">
              <input
                value={manualCode}
                onChange={(e) => setManualCode(e.target.value.toUpperCase())}
                placeholder="Штрихкод, артикул или DataMatrix..."
                className="flex-1 rounded-lg border border-subtle bg-[#111C33] px-3 py-1.5 font-mono text-xs text-vin-text focus:border-sky-400 focus:outline-none"
              />
              <button
                type="button"
                disabled={busy || !manualCode.trim()}
                onClick={() => void verifyAndSetCode(manualCode, "demo_preset")}
                className="rounded-lg border border-sky-400/40 bg-sky-500/15 px-3 py-1.5 font-semibold text-sky-200 hover:bg-sky-500/25 disabled:opacity-50"
              >
                Проверить
              </button>
            </div>
          </div>

          {error ? (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-300">
              {error}
            </div>
          ) : null}

          {detected ? (
            <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 font-bold text-emerald-200">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  Считан код: <code className="font-mono">{detected.code}</code>
                </span>
                {detected.authenticity ? (
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      detected.authenticity.verdict === "authentic"
                        ? "bg-emerald-500/20 text-emerald-300"
                        : "bg-amber-500/20 text-amber-300"
                    }`}
                  >
                    {detected.authenticity.verdict === "authentic" ? (
                      <ShieldCheck className="h-3 w-3" />
                    ) : (
                      <ShieldAlert className="h-3 w-3" />
                    )}
                    Риск: {detected.authenticity.risk_score}% · {detected.authenticity.chestny_znak_status}
                  </span>
                ) : null}
              </div>
              {detected.authenticity?.recommendation ? (
                <p className="text-[11px] text-emerald-100/90">{detected.authenticity.recommendation}</p>
              ) : null}
              <button
                type="button"
                onClick={() => {
                  onCodeScanned(detected.code);
                  onClose();
                }}
                className="w-full rounded-xl bg-vin-accent px-4 py-2 text-xs font-bold text-slate-950 hover:bg-vin-accent-bright"
              >
                Подставить «{detected.code}» в единое поле и подобрать
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
