"use client";

import React, { useMemo } from "react";
import QRCode from "qrcode";

interface QrMatrixProps {
  seed: string;
  size?: number;
  label?: string;
}

/** Real ISO 18004 scannable SVG QR code generator for SBP & STO payment links. */
export function QrMatrix({ seed, size = 132, label }: QrMatrixProps) {
  const qr = useMemo(() => {
    try {
      const generated = QRCode.create(seed || "https://vin.ai", {
        errorCorrectionLevel: "M",
      });
      const count = generated.modules.size;
      const quiet = 2;
      const totalModules = count + quiet * 2;
      const cells: Array<{ x: number; y: number }> = [];
      for (let r = 0; r < count; r++) {
        for (let c = 0; c < count; c++) {
          if (generated.modules.get(r, c)) {
            cells.push({ x: c + quiet, y: r + quiet });
          }
        }
      }
      return { totalModules, cells };
    } catch {
      return { totalModules: 25, cells: [] };
    }
  }, [seed]);

  return (
    <div className="inline-flex flex-col items-center gap-2 rounded-xl bg-white p-3 shadow-md">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${qr.totalModules} ${qr.totalModules}`}
        shapeRendering="crispEdges"
        aria-label={label || "QR код"}
      >
        <rect width={qr.totalModules} height={qr.totalModules} fill="#FFFFFF" />
        {qr.cells.map((cell, idx) => (
          <rect
            key={idx}
            x={cell.x}
            y={cell.y}
            width={1}
            height={1}
            fill="#0A1120"
          />
        ))}
      </svg>
      {label ? <span className="text-[11px] font-semibold text-slate-700">{label}</span> : null}
    </div>
  );
}
