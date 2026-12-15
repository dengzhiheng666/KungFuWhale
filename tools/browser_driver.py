# -*- coding: utf-8 -*-
"""Headless browser sessions for interactive visual tests.

Two interchangeable drivers expose the same small surface (goto / evaluate / mouse / keyboard /
screenshot / issue collection):

* ``PlaywrightDriver`` — used when the optional ``playwright`` package is installed.
* ``CdpDriver`` — a dependency-free Chrome DevTools Protocol client (stdlib WebSocket) that drives
  the locally installed Chrome/Edge, so the base install stays dependency-light.

Both drivers record page problems (console errors, uncaught exceptions, failed requests and HTTP
error responses, JavaScript dialogs) in ``issues``; callers drain them per test phase.
"""
import atexit
import base64
import importlib.util
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

VIEWPORT = (1440, 900)
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
_MAX_ISSUES = 200

# --- orphan browser cleanup -------------------------------------------------------------------
# A crashed/interrupted visual test can leave a headless Chrome and its temp profile behind. Every
# live CdpDriver is registered here so an atexit handler can kill the process tree (taskkill /T)
# and delete the profile even when close() was never reached.
_LIVE_DRIVERS = set()
_LIVE_LOCK = threading.Lock()


def _register_driver(driver):
    with _LIVE_LOCK:
        _LIVE_DRIVERS.add(driver)


def _unregister_driver(driver):
    with _LIVE_LOCK:
        _LIVE_DRIVERS.discard(driver)


def live_driver_count():
    with _LIVE_LOCK:
        return len(_LIVE_DRIVERS)


def _cleanup_live_drivers():
    """Best-effort shutdown of every driver that is still registered (used by atexit)."""
    with _LIVE_LOCK:
        drivers = list(_LIVE_DRIVERS)
        _LIVE_DRIVERS.clear()
    for driver in drivers:
        try:
            driver.close()
        except Exception:
            pass


atexit.register(_cleanup_live_drivers)


def _cleanup_stale_profiles(max_age_hours=24.0, temp_root=None):
    """Remove ``kfw-visual-*`` temp profile directories older than *max_age_hours*."""
    root = Path(temp_root or tempfile.gettempdir())
    cutoff = time.time() - max_age_hours * 3600
    removed = []
    try:
        candidates = list(root.glob("kfw-visual-*"))
    except OSError:
        return removed
    for path in candidates:
        try:
            if not path.is_dir() or path.stat().st_mtime >= cutoff:
                continue
            shutil.rmtree(path, ignore_errors=True)
            if not path.exists():
                removed.append(str(path))
        except OSError:
            continue
    return removed


# name -> (DOM key, DOM code, Windows virtual key code, inserted text, Playwright key name)
_KEYS = {
    "enter": ("Enter", "Enter", 13, "\r", "Enter"),
    "return": ("Enter", "Enter", 13, "\r", "Enter"),
    "escape": ("Escape", "Escape", 27, "", "Escape"),
    "esc": ("Escape", "Escape", 27, "", "Escape"),
    "tab": ("Tab", "Tab", 9, "", "Tab"),
    "backspace": ("Backspace", "Backspace", 8, "", "Backspace"),
    "delete": ("Delete", "Delete", 46, "", "Delete"),
    "space": (" ", "Space", 32, " ", "Space"),
    "arrowup": ("ArrowUp", "ArrowUp", 38, "", "ArrowUp"),
    "arrowdown": ("ArrowDown", "ArrowDown", 40, "", "ArrowDown"),
    "arrowleft": ("ArrowLeft", "ArrowLeft", 37, "", "ArrowLeft"),
    "arrowright": ("ArrowRight", "ArrowRight", 39, "", "ArrowRight"),
    "home": ("Home", "Home", 36, "", "Home"),
    "end": ("End", "End", 35, "", "End"),
    "pageup": ("PageUp", "PageUp", 33, "", "PageUp"),
    "pagedown": ("PageDown", "PageDown", 34, "", "PageDown"),
}


_MODIFIER_BITS = {"alt": 1, "control": 2, "ctrl": 2, "meta": 4, "cmd": 4, "command": 4, "shift": 8}
# CDP modifiers bitmask: Alt=1, Ctrl=2, Meta=4, Shift=8 (Playwright uses names).
_MODIFIER_NAMES = ((1, "Alt"), (2, "Control"), (4, "Meta"), (8, "Shift"))


def _key_spec(key):
    raw = str(key or "").strip()
    spec = _KEYS.get(raw.lower().replace(" ", "").replace("_", ""))
    if spec:
        return spec
    if len(raw) == 1:
        return (raw, "", ord(raw.upper()), raw, raw)
    raise ValueError("unsupported key: %r" % raw)


def _parse_key(key):
    """Parse a key or a ``Mod+Key`` combination.

    Returns ``(modifiers, modifier_names, base_spec)``: *modifiers* is the CDP bitmask
    (Alt=1, Ctrl=2, Meta=4, Shift=8) and *modifier_names* are the Playwright names in canonical
    order. Examples: ``Ctrl+Enter``, ``Shift+Tab``, ``Ctrl+Shift+K``, ``Meta+K``, ``Escape``.
    """
    raw = str(key or "").strip()
    if not raw:
        raise ValueError("empty key")
    if len(raw) == 1:  # a literal single character, including "+" itself
        return 0, [], _key_spec(raw)
    parts = [part.strip() for part in raw.split("+")]
    if len(parts) < 2 or any(not part for part in parts):
        return 0, [], _key_spec(raw)  # a plain named key such as "Page Down"
    base = parts[-1]
    modifiers = 0
    for part in parts[:-1]:
        bit = _MODIFIER_BITS.get(part.lower().replace(" ", "").replace("_", ""))
        if bit is None:
            raise ValueError("unsupported modifier %r in key %r" % (part, raw))
        modifiers |= bit
    spec = _key_spec(base)
    names = [name for bit, name in _MODIFIER_NAMES if modifiers & bit]
    return modifiers, names, spec


class _BaseDriver:
    name = "base"

    def __init__(self):
        self.issues = []

    def _issue(self, kind, text):
        text = " ".join(str(text or "").split())[:400]
        if kind == "network" and text.lower().endswith("/favicon.ico"):
            return  # requested implicitly by the browser; not an app problem
        if any(item["kind"] == kind and item["text"] == text for item in self.issues):
            return  # the same console/network problem can fire repeatedly
        if len(self.issues) < _MAX_ISSUES:
            self.issues.append({"kind": kind, "text": text})

    def drain_issues(self):
        out, self.issues = self.issues, []
        return out

    def wait_ready(self, timeout=15.0):
        """Poll until document.readyState is complete (survives navigations)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if self.evaluate("document.readyState") == "complete":
                    return True
            except Exception:
                pass
            self.wait(0.2)
        return False


# ------------------------------- Playwright -------------------------------

def playwright_available():
    try:
        return importlib.util.find_spec("playwright") is not None
    except Exception:
        return False


class PlaywrightDriver(_BaseDriver):
    name = "playwright"

    def __init__(self, browser="", viewport=VIEWPORT, timeout=30):
        super().__init__()
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = None
        try:
            opts = {"headless": True, "args": ["--hide-scrollbars", "--disable-gpu", "--no-sandbox"]}
            errors = []
            # Prefer Playwright's own (version-matched) Chromium, then the installed Chrome/Edge.
            for extra in ({}, {"executable_path": browser} if browser else None):
                if extra is None:
                    continue
                try:
                    self._browser = self._pw.chromium.launch(**dict(opts, **extra))
                    break
                except Exception as e:
                    errors.append(str(e).splitlines()[0] if str(e) else repr(e))
            if self._browser is None:
                raise RuntimeError("; ".join(errors) or "could not launch Chromium")
            ctx = self._browser.new_context(
                viewport={"width": viewport[0], "height": viewport[1]}, device_scale_factor=1)
            self.page = ctx.new_page()
            self.page.set_default_timeout(timeout * 1000)
            self.page.on("console", self._on_console)
            self.page.on("pageerror", lambda err: self._issue("exception", err))
            self.page.on("requestfailed", self._on_request_failed)
            self.page.on("response", self._on_response)
            self.page.on("dialog", self._on_dialog)
        except Exception:
            self.close()
            raise

    def _on_console(self, msg):
        try:
            if msg.type in ("error", "assert"):
                # Resource failures are reported (with their URL) by the response handlers.
                if not str(msg.text).startswith("Failed to load resource"):
                    self._issue("console", msg.text)
        except Exception:
            pass

    def _on_request_failed(self, request):
        try:
            failure = request.failure or ""
            if "ERR_ABORTED" in str(failure):
                return
            self._issue("network", "%s %s" % (failure, request.url))
        except Exception:
            pass

    def _on_response(self, response):
        try:
            if response.status >= 400:
                self._issue("network", "HTTP %d %s" % (response.status, response.url))
        except Exception:
            pass

    def _on_dialog(self, dialog):
        try:
            self._issue("dialog", "JS %s: %s" % (dialog.type, dialog.message))
            if dialog.type in ("alert", "beforeunload"):
                dialog.accept()
            else:
                dialog.dismiss()
        except Exception:
            pass

    def goto(self, url, timeout=30):
        # Commit on DOMContentLoaded: one hanging subresource must not fail the whole visit.
        self.page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
        try:
            self.page.wait_for_load_state("load", timeout=timeout * 1000)
        except Exception:
            pass  # best effort, matching the CDP wait_ready() path

    def evaluate(self, expression):
        # Wrap as a function so Playwright never mis-detects an expression containing "=>".
        return self.page.evaluate("() => (%s)" % expression)

    def mouse_move(self, x, y):
        self.page.mouse.move(x, y)

    def click(self, x, y):
        self.page.mouse.click(x, y)

    def insert_text(self, text):
        self.page.keyboard.insert_text(text)

    def press(self, key):
        _, names, spec = _parse_key(key)
        self.page.keyboard.press("+".join(names + [spec[4]]))

    def screenshot(self, path):
        self.page.screenshot(path=str(path))

    def wait(self, seconds):
        self.page.wait_for_timeout(max(0, int(seconds * 1000)))

    def close(self):
        for closer in (lambda: self._browser and self._browser.close(), self._pw.stop):
            try:
                closer()
            except Exception:
                pass


# ------------------------- Chrome DevTools Protocol -------------------------

class _WebSocket:
    """Minimal RFC 6455 client: enough for a local DevTools connection (text frames only)."""

    def __init__(self, url, timeout=30):
        parsed = urllib.parse.urlparse(url)
        host, port = parsed.hostname, parsed.port or 80
        path = parsed.path + ("?" + parsed.query if parsed.query else "")
        self.sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        # No Origin header: DevTools only enforces --remote-allow-origins for browser origins.
        request = ("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, port, key))
        self.sock.sendall(request.encode("ascii"))
        self._buf = bytearray()
        self._fragments = []
        while b"\r\n\r\n" not in self._buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("WebSocket handshake failed")
            self._buf.extend(chunk)
        end = self._buf.index(b"\r\n\r\n")
        status = bytes(self._buf[:end]).split(b"\r\n", 1)[0]
        del self._buf[:end + 4]
        if b" 101" not in status:
            raise ConnectionError("WebSocket upgrade refused: %s" % status.decode("latin-1"))

    def _send_frame(self, opcode, payload):
        n = len(payload)
        header = bytearray([0x80 | opcode])
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack("!H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack("!Q", n)
        mask = os.urandom(4)
        header += mask
        if n:
            stream = (mask * (n // 4 + 1))[:n]
            payload = (int.from_bytes(payload, "big") ^ int.from_bytes(stream, "big")).to_bytes(n, "big")
        self.sock.sendall(bytes(header) + payload)

    def send(self, text):
        self._send_frame(0x1, text.encode("utf-8"))

    def _fill(self, n):
        while len(self._buf) < n:
            chunk = self.sock.recv(max(65536, n - len(self._buf)))
            if not chunk:
                raise ConnectionError("WebSocket closed")
            self._buf.extend(chunk)

    def _recv_frame(self):
        # Bytes are only consumed once a whole frame is buffered, so a socket timeout never
        # leaves the stream half-read.
        self._fill(2)
        b1, b2 = self._buf[0], self._buf[1]
        n, pos = b2 & 0x7F, 2
        if n == 126:
            self._fill(4)
            n, pos = struct.unpack_from("!H", self._buf, 2)[0], 4
        elif n == 127:
            self._fill(10)
            n, pos = struct.unpack_from("!Q", self._buf, 2)[0], 10
        mask = None
        if b2 & 0x80:
            self._fill(pos + 4)
            mask = bytes(self._buf[pos:pos + 4])
            pos += 4
        self._fill(pos + n)
        data = bytes(self._buf[pos:pos + n])
        del self._buf[:pos + n]
        if mask and n:
            stream = (mask * (n // 4 + 1))[:n]
            data = (int.from_bytes(data, "big") ^ int.from_bytes(stream, "big")).to_bytes(n, "big")
        return bool(b1 & 0x80), b1 & 0x0F, data

    def recv(self):
        while True:
            fin, opcode, data = self._recv_frame()
            if opcode == 0x8:
                raise ConnectionError("WebSocket closed by browser")
            if opcode == 0x9:
                self._send_frame(0xA, data)
                continue
            if opcode == 0xA:
                continue
            self._fragments.append(data)
            if fin:
                message = b"".join(self._fragments)
                self._fragments = []
                return message.decode("utf-8", "replace")

    def close(self):
        try:
            self._send_frame(0x8, b"")
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass


def _remote_text(obj):
    if not isinstance(obj, dict):
        return str(obj)
    if "value" in obj:
        value = obj["value"]
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return obj.get("description") or obj.get("unserializableValue") or obj.get("type") or ""


class CdpDriver(_BaseDriver):
    name = "cdp"

    def __init__(self, browser, viewport=VIEWPORT, timeout=30):
        super().__init__()
        if not browser:
            raise RuntimeError("no Chrome/Edge installation found")
        self._proc = None
        self._ws = None
        self._id = 0
        self._requests = {}
        self._profile = tempfile.mkdtemp(prefix="kfw-visual-")
        errors = []
        for headless in ("--headless=new", "--headless"):
            try:
                self._launch(browser, headless, viewport, timeout)
                break
            except Exception as e:
                errors.append(str(e))
                self._shutdown_browser()
        else:
            self.close()
            raise RuntimeError("could not open a DevTools session: " + "; ".join(errors))
        try:
            for method in ("Page.enable", "Runtime.enable", "Log.enable", "Network.enable"):
                self.call(method)
            self.call("Emulation.setDeviceMetricsOverride", {
                "width": viewport[0], "height": viewport[1], "deviceScaleFactor": 1, "mobile": False})
        except Exception:
            self.close()
            raise
        _register_driver(self)

    def _launch(self, browser, headless, viewport, timeout):
        _cleanup_stale_profiles()  # profiles left behind by crashed runs older than 24 h
        port_file = Path(self._profile) / "DevToolsActivePort"
        try:
            port_file.unlink()
        except OSError:
            pass
        args = [
            browser, headless, "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--mute-audio",
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--disable-background-networking", "--disable-sync", "--force-device-scale-factor=1",
            "--window-size=%d,%d" % viewport, "--remote-debugging-port=0",
            "--user-data-dir=" + self._profile, "about:blank",
        ]
        self._proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
        deadline = time.time() + timeout
        port = None
        while time.time() < deadline and not port:
            if self._proc.poll() is not None:
                raise RuntimeError("browser exited with code %s" % self._proc.returncode)
            try:
                first = port_file.read_text(encoding="utf-8").split()
                port = int(first[0]) if first else None
            except (OSError, ValueError):
                pass
            if not port:
                time.sleep(0.1)
        if not port:
            raise RuntimeError("timed out waiting for the DevTools port")
        # Never route the local DevTools endpoint through a configured HTTP proxy.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        ws_url = ""
        while time.time() < deadline and not ws_url:
            try:
                with opener.open("http://127.0.0.1:%d/json/list" % port, timeout=5) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                for target in targets:
                    if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                        ws_url = target["webSocketDebuggerUrl"]
                        break
            except Exception:
                pass
            if not ws_url:
                time.sleep(0.2)
        if not ws_url:
            raise RuntimeError("no DevTools page target")
        self._ws = _WebSocket(ws_url, timeout=timeout)

    def _next_id(self):
        self._id += 1
        return self._id

    def call(self, method, params=None, timeout=30):
        mid = self._next_id()
        self._ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TimeoutError("DevTools call %s timed out" % method)
            self._ws.sock.settimeout(remaining)
            try:
                msg = json.loads(self._ws.recv())
            except socket.timeout:
                raise TimeoutError("DevTools call %s timed out" % method)
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError("%s: %s" % (method, (msg["error"] or {}).get("message")))
                return msg.get("result") or {}
            self._on_event(msg)

    def _pump(self, seconds):
        end = time.time() + seconds
        while True:
            remaining = end - time.time()
            if remaining <= 0:
                return
            self._ws.sock.settimeout(remaining)
            try:
                msg = json.loads(self._ws.recv())
            except socket.timeout:
                return
            self._on_event(msg)

    def _on_event(self, msg):
        method = msg.get("method")
        if not method:
            return
        p = msg.get("params") or {}
        if method == "Runtime.consoleAPICalled" and p.get("type") in ("error", "assert"):
            self._issue("console", " ".join(_remote_text(a) for a in p.get("args") or []))
        elif method == "Runtime.exceptionThrown":
            details = p.get("exceptionDetails") or {}
            exc = details.get("exception") or {}
            text = exc.get("description") or details.get("text") or "Uncaught exception"
            self._issue("exception", text.splitlines()[0] if text else text)
        elif method == "Log.entryAdded":
            entry = p.get("entry") or {}
            # Network failures are reported from the Network domain with their URL instead.
            if entry.get("level") == "error" and entry.get("source") != "network":
                self._issue("console", entry.get("text"))
        elif method == "Network.requestWillBeSent":
            if len(self._requests) > 5000:
                self._requests.clear()
            self._requests[p.get("requestId")] = (p.get("request") or {}).get("url", "")
        elif method == "Network.responseReceived":
            resp = p.get("response") or {}
            if int(resp.get("status") or 0) >= 400:
                self._issue("network", "HTTP %s %s" % (resp.get("status"), resp.get("url")))
        elif method == "Network.loadingFailed":
            if p.get("canceled") or p.get("errorText") == "net::ERR_ABORTED":
                return
            self._issue("network", "%s %s" % (p.get("errorText"),
                                               self._requests.get(p.get("requestId"), "")))
        elif method == "Page.javascriptDialogOpening":
            kind = p.get("type") or "alert"
            self._issue("dialog", "JS %s: %s" % (kind, p.get("message")))
            # Answer without waiting: the reply is ignored by call() (unknown id).
            self._ws.send(json.dumps({
                "id": self._next_id(), "method": "Page.handleJavaScriptDialog",
                "params": {"accept": kind in ("alert", "beforeunload")}}))

    def goto(self, url, timeout=30):
        result = self.call("Page.navigate", {"url": url}, timeout=timeout)
        if result.get("errorText"):
            raise RuntimeError("navigation failed: %s" % result["errorText"])
        if result.get("loaderId"):
            self.wait_ready(timeout)

    def evaluate(self, expression):
        result = self.call("Runtime.evaluate", {
            "expression": expression, "returnByValue": True, "awaitPromise": True,
            "userGesture": True})
        if result.get("exceptionDetails"):
            details = result["exceptionDetails"]
            text = (details.get("exception") or {}).get("description") or details.get("text")
            raise RuntimeError("script error: %s" % text)
        return (result.get("result") or {}).get("value")

    def _mouse(self, kind, x, y, **extra):
        params = {"type": kind, "x": float(x), "y": float(y)}
        params.update(extra)
        self.call("Input.dispatchMouseEvent", params)

    def mouse_move(self, x, y):
        self._mouse("mouseMoved", x, y)

    def click(self, x, y):
        self._mouse("mouseMoved", x, y)
        self._mouse("mousePressed", x, y, button="left", clickCount=1)
        self._mouse("mouseReleased", x, y, button="left", clickCount=1)

    def insert_text(self, text):
        self.call("Input.insertText", {"text": text})

    def press(self, key):
        modifiers, _, spec = _parse_key(key)
        dom_key, code, vk, text, _ = spec
        if modifiers & (1 | 2 | 4):
            text = ""  # Ctrl/Alt/Meta shortcuts do not insert text
        down = {"type": "keyDown" if text else "rawKeyDown", "key": dom_key, "code": code,
                "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "modifiers": modifiers}
        if text:
            down.update({"text": text, "unmodifiedText": text})
        self.call("Input.dispatchKeyEvent", down)
        self.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": dom_key, "code": code,
                                             "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk,
                                             "modifiers": modifiers})

    def screenshot(self, path):
        data = self.call("Page.captureScreenshot", {"format": "png"}, timeout=60).get("data") or ""
        Path(path).write_bytes(base64.b64decode(data))

    def wait(self, seconds):
        self._pump(max(0.0, seconds))

    def _shutdown_browser(self):
        if self._ws is not None:
            self._ws.close()
            self._ws = None
        proc, self._proc = self._proc, None
        if proc is None or proc.poll() is not None:
            return
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                               capture_output=True, timeout=15, creationflags=CREATE_NO_WINDOW)
            else:
                proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def close(self):
        _unregister_driver(self)
        self._shutdown_browser()
        for _ in range(10):  # the profile stays locked briefly after the browser exits
            shutil.rmtree(self._profile, ignore_errors=True)
            if not os.path.exists(self._profile):
                break
            time.sleep(0.3)


def open_driver(browser, viewport=VIEWPORT, log=None):
    """Return (driver, notes): Playwright when installed, else the built-in CDP client."""
    notes = []
    if playwright_available():
        try:
            return PlaywrightDriver(browser, viewport), notes
        except Exception as e:
            notes.append("Playwright unavailable (%s); using the built-in DevTools driver."
                         % (str(e).splitlines()[0] if str(e) else repr(e)))
            if log:
                log(notes[-1])
    try:
        return CdpDriver(browser, viewport), notes
    except Exception as e:
        notes.append("Interactive browser driver unavailable: %s" % e)
        return None, notes
