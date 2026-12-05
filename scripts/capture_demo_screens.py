#!/usr/bin/env python3
"""Capture crisp 1920x1080 live screenshots of running VIN.AI app via Chrome CDP.

Uses only Python standard library (socket, hashlib, base64, struct, urllib.request).
Assumes backend (127.0.0.1:8000) and frontend (127.0.0.1:3000) are running.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[1]
SCREENS_DIR = ROOT / "docs" / "pitch" / "screens"
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


class SimpleCDPClient:
    """Minimal RFC6455 WebSocket client over localhost for Chrome DevTools Protocol."""

    def __init__(self, ws_url: str) -> None:
        assert ws_url.startswith("ws://")
        rest = ws_url[5:]
        host_port, path = rest.split("/", 1)
        path = "/" + path
        if ":" in host_port:
            host, port_s = host_port.split(":", 1)
            port = int(port_s)
        else:
            host, port = host_port, 80

        self.sock = socket.create_connection((host, port), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            "GET %s HTTP/1.1\r\n"
            "Host: %s:%d\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        ) % (path, host, port, key)
        self.sock.sendall(req.encode("ascii"))

        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake closed unexpectedly")
            buf += chunk
        header_end = buf.index(b"\r\n\r\n") + 4
        headers = buf[:header_end].decode("latin1")
        if " 101 " not in headers:
            raise RuntimeError("WebSocket upgrade failed: %s" % headers)
        self._extra = buf[header_end:]
        self._msg_id = 0

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass

    def _recv_exact(self, n: int) -> bytes:
        out = bytearray()
        if self._extra:
            take = min(n, len(self._extra))
            out.extend(self._extra[:take])
            self._extra = self._extra[take:]
        while len(out) < n:
            chunk = self.sock.recv(min(65536, n - len(out)))
            if not chunk:
                raise RuntimeError("Socket EOF while reading %d bytes" % n)
            out.extend(chunk)
        return bytes(out)

    def _send_text(self, text: str) -> None:
        data = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(data)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def _recv_message(self) -> str:
        chunks = []
        while True:
            b1, b2 = struct.unpack("!BB", self._recv_exact(2))
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length)
            if masked:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise RuntimeError("WebSocket closed by Chrome")
            if opcode == 0x9:
                # Pong
                continue
            chunks.append(payload)
            if fin:
                break
        return b"".join(chunks).decode("utf-8")

    def call(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self._msg_id += 1
        target_id = self._msg_id
        self._send_text(json.dumps({"id": target_id, "method": method, "params": params or {}}))
        while True:
            raw = self._recv_message()
            msg = json.loads(raw)
            if msg.get("id") == target_id:
                if "error" in msg:
                    raise RuntimeError("CDP error on %s: %s" % (method, msg["error"]))
                return msg.get("result") or {}


def wait_for_http(url: str, timeout_s: float = 20.0) -> None:
    deadline = time.time() + timeout_s
    last_err = ""
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.35)
    raise RuntimeError("Timed out waiting for %s (%s)" % (url, last_err))


def eval_js(cdp: SimpleCDPClient, expr: str) -> Any:
    res = cdp.call(
        "Runtime.evaluate",
        {"expression": expr, "awaitPromise": True, "returnByValue": True},
    )
    exc = res.get("exceptionDetails")
    if exc:
        raise RuntimeError("JS exception: %s" % exc)
    return (res.get("result") or {}).get("value")


def click_by_text(cdp: SimpleCDPClient, text_substr: str, scroll: bool = True) -> bool:
    js = """
    (() => {
      const target = %s.toLowerCase();
      const nodes = Array.from(document.querySelectorAll('button, a'));
      const el = nodes.find(n => ((n.textContent || n.innerText || '').toLowerCase()).includes(target));
      if (!el) return false;
      if (%s) el.scrollIntoView({ behavior: 'instant', block: 'center' });
      el.click();
      return true;
    })()
    """ % (json.dumps(text_substr), "true" if scroll else "false")
    return bool(eval_js(cdp, js))


def wait_for_text(cdp: SimpleCDPClient, text_substr: str, timeout_s: float = 12.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        found = eval_js(
            cdp,
            "document.body && ((document.body.textContent || document.body.innerText || '').toLowerCase()).includes(%s.toLowerCase())"
            % json.dumps(text_substr),
        )
        if found:
            return
        time.sleep(0.25)
    raise RuntimeError("Timed out waiting for text: %s" % text_substr)


def screenshot(cdp: SimpleCDPClient, filename: str) -> None:
    time.sleep(0.45)
    res = cdp.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
    out = SCREENS_DIR / filename
    out.write_bytes(base64.b64decode(res["data"]))
    print("[SCREEN] Saved %s (%d KB)" % (out.name, out.stat().st_size // 1024))


def navigate(cdp: SimpleCDPClient, url: str) -> None:
    cdp.call("Page.navigate", {"url": url})
    time.sleep(1.1)
    deadline = time.time() + 15.0
    while time.time() < deadline:
        ready = eval_js(cdp, "document.readyState === 'complete'")
        if ready:
            break
        time.sleep(0.2)
    time.sleep(0.6)


def main() -> int:
    if not Path(CHROME_BIN).exists():
        raise RuntimeError("Chrome binary not found at %s" % CHROME_BIN)

    wait_for_http("http://127.0.0.1:8000/api/v1/health")
    wait_for_http("http://127.0.0.1:3000/")

    SCREENS_DIR.mkdir(parents=True, exist_ok=True)
    user_data_dir = Path(tempfile.mkdtemp(prefix="vinai_cdp_"))
    chrome_proc = subprocess.Popen(
        [
            CHROME_BIN,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--remote-debugging-port=9222",
            "--user-data-dir=%s" % user_data_dir,
            "--window-size=1920,1080",
            "--hide-scrollbars",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cdp: Optional[SimpleCDPClient] = None
    try:
        wait_for_http("http://127.0.0.1:9222/json/list", timeout_s=15.0)
        with urllib.request.urlopen("http://127.0.0.1:9222/json/list", timeout=5) as resp:
            targets = json.loads(resp.read().decode("utf-8"))
        page_target = next((t for t in targets if t.get("type") == "page"), targets[0])
        cdp = SimpleCDPClient(page_target["webSocketDebuggerUrl"])
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False},
        )

        # 1. Home + Demo 1 (B2C Kia Rio 4 carts)
        navigate(cdp, "http://127.0.0.1:3000/")
        assert click_by_text(cdp, "1. B2C Легковой по фото СТС")
        wait_for_text(cdp, "Контракт / Сток")
        eval_js(cdp, "window.scrollTo(0, 340)")
        screenshot(cdp, "01_home_b2c_4carts.png")

        # 2. Expand All Offers Catalog
        assert click_by_text(cdp, "Развернуть все варианты")
        wait_for_text(cdp, "Своя сборка")
        eval_js(cdp, "document.querySelector('input[placeholder*=\"Бренд\"]')?.scrollIntoView({block: 'start'}); window.scrollBy(0, -40);")
        screenshot(cdp, "02_all_offers_expanded.png")

        # 3. Demo 2 (B2B STO Deficit BMW X5)
        eval_js(cdp, "window.scrollTo(0, 0)")
        assert click_by_text(cdp, "2. B2B СТО · Автозамена дефицита")
        wait_for_text(cdp, "Zimmermann Coat Z")
        eval_js(cdp, "window.scrollTo(0, 330)")
        screenshot(cdp, "03_b2b_sto_deficit.png")

        # 4. YooKassa Checkout Modal with 7 carriers
        assert click_by_text(cdp, "Тест 2-стадийного холда ЮKassa")
        wait_for_text(cdp, "Выбор службы доставки")
        screenshot(cdp, "04_yookassa_checkout_7carriers.png")

        # 5. Switch to SBP + Create 2-stage hold -> show waiting_for_capture + Capture/Cancel buttons
        click_by_text(cdp, "СБП QR", scroll=False)
        time.sleep(0.25)
        click_by_text(cdp, "Захолдировать", scroll=False)
        wait_for_text(cdp, "Средства захолдированы на счёте клиента")
        screenshot(cdp, "05_yookassa_hold_actions.png")
        eval_js(cdp, "document.querySelector('button[aria-label=\"Закрыть\"]')?.click()")
        time.sleep(0.3)

        # 6. Expand MCP Trace + MCP Live Inspector
        click_by_text(cdp, "Проверить MCP-шлюз (JSON-RPC)")
        wait_for_text(cdp, "MCP Live Inspector")
        click_by_text(cdp, "tools/list (20 tools)")
        wait_for_text(cdp, "monitor_competitor_prices")
        eval_js(
            cdp,
            "Array.from(document.querySelectorAll('h2')).find(h => (h.innerText || '').includes('MCP Trace'))?.scrollIntoView({block: 'start'});",
        )
        screenshot(cdp, "06_mcp_trace_and_inspector.png")

        # 7. Demo 3 (Truck fleet SITRAK + SAF)
        eval_js(cdp, "window.scrollTo(0, 0)")
        assert click_by_text(cdp, "3. Грузовой автопарк (SITRAK + SAF)")
        wait_for_text(cdp, "Knorr-Bremse Gold")
        eval_js(cdp, "window.scrollTo(0, 340)")
        screenshot(cdp, "07_truck_sitrak.png")

        # 8. Channels + Live Inspector
        navigate(cdp, "http://127.0.0.1:3000/channels")
        wait_for_text(cdp, "MAX Мессенджер")
        click_by_text(cdp, "call: calculate_delivery_options")
        wait_for_text(cdp, "ozon_delivery")
        eval_js(cdp, "window.scrollTo(0, 520)")
        screenshot(cdp, "08_channels_inspector.png")

        # 9. Analytics Wordstat + Zero-Loss + Competitors
        navigate(cdp, "http://127.0.0.1:3000/analytics")
        wait_for_text(cdp, "Аналитика платформы и точки роста")
        eval_js(cdp, "window.scrollTo(0, 620)")
        screenshot(cdp, "09_analytics_wordstat.png")

        print("Successfully captured all 9 live screenshots in %s" % SCREENS_DIR)
        return 0
    finally:
        if cdp is not None:
            cdp.close()
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=5)
        except Exception:
            chrome_proc.kill()
        shutil.rmtree(user_data_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
