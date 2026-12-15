# -*- coding: utf-8 -*-
"""Native Computer Use Agent (CUA) tools.

The agent observes a real application window, performs one mouse/keyboard action, and receives
a fresh screenshot in the tool result.  This module owns the platform layer, the per-application
consent gate, the coordinate mapping between the delivered image and screen pixels, and the
screenshot files shown in the conversation.

Design constraints:
- The file/edit tools stay inside the selected working folder.  CUA is the explicit escape hatch
  for desktop applications requested by the user, and every app must be approved by the user
  before its screen is captured or its controls are driven.
- Windows uses only ctypes + PowerShell/.NET (no extra pip package).  macOS and Linux use
  built-in window/focus helpers and optional pyautogui for synthetic input.
- One screenshot is attached to every action result, so the model always acts from a fresh,
  clearly scoped coordinate system.
"""
import base64
import ctypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import config
from common import sse as _sse
from tools.interactive_tools import _request_approval

IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if IS_WINDOWS else 0

ACTIONS = (
    "list_windows", "screenshot", "focus", "click", "move", "drag", "scroll",
    "type", "key", "wait",
)
INPUT_ACTIONS = ("click", "move", "drag", "scroll", "type", "key")
MOUSE_BUTTONS = ("left", "right", "middle")
SCROLL_DIRECTIONS = ("up", "down", "left", "right")
MAX_WINDOWS_LISTED = 40

# App hosts that proxy many different packaged apps: consent per window title instead of per host
# executable, so approving one Store app can never implicitly authorize another.
_HOST_APP_NAMES = {"applicationframehost.exe"}


class ComputerError(RuntimeError):
    """A handled CUA failure whose message is safe and useful to give back to the model."""


class CuaResult(str):
    """A tool-result string carrying image metadata for the next model request.

    The agent loop turns ``images`` into native ``image_url`` parts on the tool message (DeepSeek
    accepts images in user, system and tool messages), while ``str(result)`` stays the text shown
    in the step list and persisted with the session.
    """

    def __new__(cls, text, images=None):
        obj = super().__new__(cls, text)
        obj.images = list(images or [])
        return obj


@dataclass
class DesktopWindow:
    id: int
    title: str
    app: str
    pid: int
    x: int
    y: int
    width: int
    height: int
    focused: bool = False


def _clean(text, limit=160):
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    return value[:limit]


def _app_key(window):
    app = _clean(window.app, 200).lower()
    if not app or app in _HOST_APP_NAMES:
        return "title:" + _clean(window.title, 300).lower()
    return app


def _display_app(window):
    app = _clean(window.app, 80)
    if not app or app.lower() in _HOST_APP_NAMES:
        return _clean(window.title, 80) or "Unknown app"
    return app


def _window_id_text(window_id):
    try:
        return "0x%X" % int(window_id)
    except (TypeError, ValueError):
        return str(window_id)


def _run(cmd, timeout=15, input_text=None):
    return subprocess.run(
        cmd, input=input_text, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, creationflags=CREATE_NO_WINDOW,
    )


# ------------------------- Image capture helpers -------------------------

def _pillow_capture(x, y, width, height, out_path, max_side):
    """Capture a rectangle with Pillow when it is installed; returns (width, height)."""
    from PIL import Image, ImageGrab
    img = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True)
    long_side = max(img.size)
    if max_side and long_side > max_side:
        scale = float(max_side) / float(long_side)
        img = img.resize((max(1, int(round(img.width * scale))),
                          max(1, int(round(img.height * scale)))), Image.LANCZOS)
    img.convert("RGB").save(str(out_path), "PNG")
    return img.width, img.height


def _image_size(path):
    """Return (width, height) from a PNG or JPEG header (standard library only)."""
    with open(path, "rb") as fh:
        head = fh.read(24)
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
        if not head.startswith(b"\xff\xd8"):
            raise ValueError("unsupported screenshot format")
        fh.seek(2)
        while True:
            byte = fh.read(1)
            if not byte:
                break
            if byte != b"\xff":
                continue
            marker = fh.read(1)
            while marker == b"\xff":
                marker = fh.read(1)
            if not marker:
                break
            code = marker[0]
            if code in (0xD8, 0xD9, 0x01) or 0xD0 <= code <= 0xD7:
                continue
            size_bytes = fh.read(2)
            if len(size_bytes) < 2:
                break
            size = int.from_bytes(size_bytes, "big")
            if code in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                data = fh.read(5)
                if len(data) == 5:
                    return int.from_bytes(data[3:5], "big"), int.from_bytes(data[1:3], "big")
                break
            fh.seek(max(0, size - 2), 1)
    raise ValueError("could not determine screenshot dimensions")


# ------------------------- Keyboard combo parsing (shared) -------------------------

_MOD_ALIASES = {
    "ctrl": "ctrl", "control": "ctrl",
    "alt": "alt", "option": "alt",
    "shift": "shift",
    "win": "win", "meta": "win", "cmd": "win", "command": "win", "super": "win", "windows": "win",
}
_MOD_ORDER = ("ctrl", "alt", "shift", "win")
_KEY_ALIASES = {
    "return": "enter", "escape": "esc", "del": "delete", "ins": "insert",
    "pgup": "pageup", "pgdn": "pagedown",
    "arrowup": "up", "arrowdown": "down", "arrowleft": "left", "arrowright": "right",
    "spacebar": "space", "prtsc": "printscreen",
}


def _parse_combo(combo):
    """Parse 'ctrl+shift+s' into (ordered modifiers, key token).  Key tokens are lowercase."""
    raw = str(combo or "").strip()
    if not raw:
        raise ComputerError("A key or key combination is required (for example 'enter' or 'ctrl+s').")
    raw = re.sub(r"\s+", "", raw)
    parts = [p for p in raw.split("+") if p]
    if not parts:
        raise ComputerError("Invalid key combination: %r" % combo)
    mods = []
    key = None
    for idx, part in enumerate(parts):
        low = part.lower()
        if low in _MOD_ALIASES:
            mod = _MOD_ALIASES[low]
            if mod not in mods:
                mods.append(mod)
            continue
        if idx != len(parts) - 1:
            raise ComputerError("Unknown modifier %r in key combination %r." % (part, combo))
        key = _KEY_ALIASES.get(low, low)
    if key is None:
        raise ComputerError("Key combination %r needs a non-modifier key at the end." % combo)
    return [m for m in _MOD_ORDER if m in mods], key


def _key_token_char(token):
    return {
        "plus": "+", "minus": "-", "comma": ",", "period": ".", "dot": ".",
        "slash": "/", "backslash": "\\", "semicolon": ";", "equal": "=",
        "space": " ", "tab": "\t", "enter": "\n",
    }.get(token)


# ------------------------- Windows backend -------------------------

if IS_WINDOWS:
    from ctypes import wintypes

    class _MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG), ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


_WIN_VK_NAMES = {
    "enter": 0x0D, "tab": 0x09, "esc": 0x1B, "space": 0x20, "backspace": 0x08,
    "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "capslock": 0x14, "printscreen": 0x2C, "pause": 0x13, "menu": 0x5D,
    "volumeup": 0xAF, "volumedown": 0xAE, "mute": 0xAD,
}
for _n in range(1, 25):
    _WIN_VK_NAMES["f%d" % _n] = 0x6F + _n
_WIN_MOD_VKS = {"ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B}
_WIN_EXTENDED_VKS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E,
                     0x5B, 0x5C, 0x5D, 0x90, 0x91, 0xA3, 0xA5}
_MOUSE_FLAGS = {
    "left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040),
}


class WindowsBackend:
    name = "windows"

    def __init__(self):
        self._ready = False
        self.user32 = None
        self.kernel32 = None
        self.dwmapi = None

    def _init(self):
        if self._ready:
            return
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        try:
            self.dwmapi = ctypes.WinDLL("dwmapi")
        except OSError:
            self.dwmapi = None

        u = self.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetForegroundWindow.argtypes = []
        u.GetWindowThreadProcessId.restype = wintypes.DWORD
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetWindowTextLengthW.restype = ctypes.c_int
        u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        u.GetWindowTextW.restype = ctypes.c_int
        u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.IsWindow.restype = wintypes.BOOL
        u.IsWindow.argtypes = [wintypes.HWND]
        u.IsWindowVisible.restype = wintypes.BOOL
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.IsIconic.restype = wintypes.BOOL
        u.IsIconic.argtypes = [wintypes.HWND]
        u.ShowWindow.restype = wintypes.BOOL
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u.BringWindowToTop.restype = wintypes.BOOL
        u.BringWindowToTop.argtypes = [wintypes.HWND]
        u.SetForegroundWindow.restype = wintypes.BOOL
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.GetWindowRect.restype = wintypes.BOOL
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.GetWindowLongW.restype = wintypes.LONG
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.AttachThreadInput.restype = wintypes.BOOL
        u.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
        u.SetCursorPos.restype = wintypes.BOOL
        u.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        u.SendInput.restype = wintypes.UINT
        u.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
        u.VkKeyScanW.restype = ctypes.c_short
        u.VkKeyScanW.argtypes = [wintypes.WORD]
        u.EnumWindows.restype = wintypes.BOOL
        u.EnumWindows.argtypes = [ctypes.c_void_p, wintypes.LPARAM]
        try:
            u.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
            u.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        except AttributeError:
            pass

        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        self.kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        self.kernel32.CloseHandle.restype = wintypes.BOOL
        self.kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        self.kernel32.GetCurrentThreadId.argtypes = []

        if self.dwmapi is not None:
            self.dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long
            self.dwmapi.DwmGetWindowAttribute.argtypes = [
                wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

        # Per-monitor DPI awareness keeps GetWindowRect, CopyFromScreen and SetCursorPos in the
        # same physical-pixel coordinate space on scaled displays.  Older systems ignore/fail it.
        try:
            u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            pass
        self._ready = True

    @staticmethod
    def _as_int(hwnd):
        if hwnd is None:
            return 0
        if isinstance(hwnd, int):
            return hwnd
        return int(getattr(hwnd, "value", hwnd) or 0)

    def _process_name(self, pid):
        if not pid:
            return "pid-0"
        handle = self.kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return "pid-%d" % pid
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if self.kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                return Path(buf.value).name or ("pid-%d" % pid)
        finally:
            self.kernel32.CloseHandle(handle)
        return "pid-%d" % pid

    def _window_info(self, hwnd, for_list=False):
        self._init()
        hwnd = self._as_int(hwnd)
        if not hwnd or not self.user32.IsWindow(hwnd):
            return None
        if for_list:
            if not self.user32.IsWindowVisible(hwnd) or self.user32.IsIconic(hwnd):
                return None
            exstyle = self.user32.GetWindowLongW(hwnd, -20)
            if exstyle & 0x00000080:  # WS_EX_TOOLWINDOW
                return None
        length = self.user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return None
        buf = ctypes.create_unicode_buffer(length + 1)
        self.user32.GetWindowTextW(hwnd, buf, length + 1)
        title = _clean(buf.value)
        if not title or title == "Program Manager":
            return None
        if self.dwmapi is not None:
            cloaked = wintypes.DWORD(0)
            try:
                if self.dwmapi.DwmGetWindowAttribute(
                        hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0 and cloaked.value:
                    return None
            except Exception:
                pass
        rect = wintypes.RECT()
        got = False
        if self.dwmapi is not None:
            try:
                got = (self.dwmapi.DwmGetWindowAttribute(
                    hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) == 0)
            except Exception:
                got = False
        if (not got or rect.right - rect.left < 40 or rect.bottom - rect.top < 40):
            if not self.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return None
        x, y = int(rect.left), int(rect.top)
        w, h = int(rect.right - rect.left), int(rect.bottom - rect.top)
        if w < 40 or h < 40:
            return None
        pid = wintypes.DWORD(0)
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return DesktopWindow(
            id=hwnd, title=title, app=self._process_name(pid.value), pid=int(pid.value),
            x=x, y=y, width=w, height=h,
            focused=(hwnd == self._as_int(self.user32.GetForegroundWindow())),
        )

    def list_windows(self):
        self._init()
        found = []
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def visit(hwnd, _lparam):
            try:
                info = self._window_info(hwnd, for_list=True)
                if info is not None:
                    found.append(info)
            except Exception:
                pass
            return True

        callback = callback_type(visit)
        self.user32.EnumWindows(ctypes.cast(callback, ctypes.c_void_p), 0)
        found.sort(key=lambda w: (not w.focused, w.app.lower(), w.title.lower()))
        return found

    def active_window(self):
        self._init()
        hwnd = self.user32.GetForegroundWindow()
        if not hwnd:
            return None
        info = self._window_info(hwnd, for_list=True)
        if info is not None:
            info.focused = True
        return info

    def focus(self, window):
        self._init()
        hwnd = self._as_int(window.id)
        if not self.user32.IsWindow(hwnd):
            raise ComputerError("The window no longer exists.")
        if self.user32.IsIconic(hwnd):
            self.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        if self._as_int(self.user32.GetForegroundWindow()) == hwnd:
            return
        foreground = self._as_int(self.user32.GetForegroundWindow())
        fg_tid = 0
        if foreground:
            fg_proc = wintypes.DWORD(0)
            fg_tid = int(self.user32.GetWindowThreadProcessId(foreground, ctypes.byref(fg_proc)))
        current_tid = int(self.kernel32.GetCurrentThreadId())
        attached = False
        if fg_tid and fg_tid != current_tid:
            try:
                attached = bool(self.user32.AttachThreadInput(current_tid, fg_tid, True))
            except Exception:
                attached = False
        try:
            self.user32.ShowWindow(hwnd, 5)  # SW_SHOW
            self.user32.BringWindowToTop(hwnd)
            self.user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                try:
                    self.user32.AttachThreadInput(current_tid, fg_tid, False)
                except Exception:
                    pass
        time.sleep(0.08)
        if self._as_int(self.user32.GetForegroundWindow()) != hwnd:
            # Windows can refuse SetForegroundWindow for a background process.  A synthetic Alt
            # key-down is the documented workaround; release it immediately afterwards.
            try:
                self.user32.keybd_event(0x12, 0, 0, 0)
                self.user32.SetForegroundWindow(hwnd)
                self.user32.keybd_event(0x12, 0, 0x0002, 0)
            except Exception:
                pass
            time.sleep(0.08)

    def _send_inputs(self, inputs):
        if not inputs:
            return
        array = (_INPUT * len(inputs))(*inputs)
        sent = self.user32.SendInput(len(inputs), array, ctypes.sizeof(_INPUT))
        if sent != len(inputs):
            raise ComputerError(
                "Windows accepted only %d of %d synthetic input events (the foreground app may "
                "be elevated or protected)." % (int(sent), len(inputs)))

    @staticmethod
    def _mouse_input(flags, data=0):
        item = _INPUT()
        item.type = 0  # INPUT_MOUSE
        item.u.mi = _MOUSEINPUT(0, 0, int(data) & 0xFFFFFFFF, flags, 0, 0)
        return item

    @staticmethod
    def _key_input(vk=0, scan=0, flags=0):
        item = _INPUT()
        item.type = 1  # INPUT_KEYBOARD
        item.u.ki = _KEYBDINPUT(int(vk), int(scan), flags, 0, 0)
        return item

    def move(self, x, y):
        self._init()
        if not self.user32.SetCursorPos(int(x), int(y)):
            raise ComputerError("Could not move the mouse pointer to (%d, %d)." % (x, y))

    def click(self, x, y, button="left", clicks=1):
        self._init()
        self.move(x, y)
        time.sleep(0.03)
        down, up = _MOUSE_FLAGS[button]
        for attempt in range(int(clicks)):
            self._send_inputs([self._mouse_input(down), self._mouse_input(up)])
            if attempt + 1 < clicks:
                time.sleep(0.09)

    def drag(self, x1, y1, x2, y2, button="left"):
        self._init()
        down, up = _MOUSE_FLAGS[button]
        self.move(x1, y1)
        time.sleep(0.05)
        self._send_inputs([self._mouse_input(down)])
        try:
            distance = max(abs(x2 - x1), abs(y2 - y1))
            steps = max(4, min(24, int(distance / 20) + 2))
            for i in range(1, steps + 1):
                t = i / float(steps)
                self.user32.SetCursorPos(int(round(x1 + (x2 - x1) * t)),
                                         int(round(y1 + (y2 - y1) * t)))
                time.sleep(0.012)
        finally:
            self._send_inputs([self._mouse_input(up)])

    def scroll(self, x, y, direction, amount):
        self._init()
        self.move(x, y)
        time.sleep(0.03)
        wheel = 120 * int(amount)
        if direction == "up":
            self._send_inputs([self._mouse_input(0x0800, wheel)])
        elif direction == "down":
            self._send_inputs([self._mouse_input(0x0800, -wheel)])
        elif direction == "right":
            self._send_inputs([self._mouse_input(0x01000, wheel)])
        else:
            self._send_inputs([self._mouse_input(0x01000, -wheel)])

    def type_text(self, text):
        self._init()
        batch = []
        for ch in text:
            if ch == "\r":
                continue
            if ch == "\n":
                batch.extend([self._key_input(vk=0x0D), self._key_input(vk=0x0D, flags=0x0002)])
            elif ch == "\t":
                batch.extend([self._key_input(vk=0x09), self._key_input(vk=0x09, flags=0x0002)])
            else:
                data = ch.encode("utf-16-le")
                for i in range(0, len(data), 2):
                    unit = int.from_bytes(data[i:i + 2], "little")
                    batch.append(self._key_input(scan=unit, flags=0x0004))
                    batch.append(self._key_input(scan=unit, flags=0x0004 | 0x0002))
            if len(batch) >= 64:
                self._send_inputs(batch)
                batch = []
                time.sleep(0.004)
        if batch:
            self._send_inputs(batch)

    def _key_vk(self, token):
        if token in _WIN_VK_NAMES:
            return _WIN_VK_NAMES[token], False
        ch = _key_token_char(token)
        if ch is None and len(token) == 1:
            ch = token
        if ch is None:
            raise ComputerError("Unknown key %r. Use names such as enter, tab, esc, up/down/left/"
                                "right, f1..f24 or single characters." % token)
        scan = self.user32.VkKeyScanW(ord(ch[0]))
        if scan == -1:
            raise ComputerError("The key %r is not available in the current keyboard layout." % token)
        vk = int(scan) & 0xFF
        needs_shift = bool((int(scan) >> 8) & 1)
        return vk, needs_shift

    def press_key(self, combo):
        self._init()
        mods, token = _parse_combo(combo)
        vk, needs_shift = self._key_vk(token)
        if needs_shift and "shift" not in mods:
            mods.append("shift")
            mods = [m for m in _MOD_ORDER if m in mods]

        def flags(v):
            return 0x0001 if v in _WIN_EXTENDED_VKS else 0

        events = []
        for mod in mods:
            mvk = _WIN_MOD_VKS[mod]
            events.append(self._key_input(vk=mvk, flags=flags(mvk)))
        events.append(self._key_input(vk=vk, flags=flags(vk)))
        events.append(self._key_input(vk=vk, flags=0x0002 | flags(vk)))
        for mod in reversed(mods):
            mvk = _WIN_MOD_VKS[mod]
            events.append(self._key_input(vk=mvk, flags=0x0002 | flags(mvk)))
        self._send_inputs(events)

    def capture(self, window, out_path, max_side):
        self._init()
        try:
            return _pillow_capture(window.x, window.y, window.width, window.height,
                                   out_path, max_side)
        except Exception:
            pass
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if not ps:
            raise ComputerError("Screenshot failed: neither Pillow nor PowerShell is available.")
        script = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class KfwDpi {
    [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr value);
}
'@
try { [KfwDpi]::SetProcessDpiAwarenessContext([IntPtr](-4)) | Out-Null } catch {}
$srcX = __X__
$srcY = __Y__
$srcW = __W__
$srcH = __H__
$maxSide = __MAX__
$outPath = '__OUT__'
$bmp = New-Object System.Drawing.Bitmap -ArgumentList ([int]$srcW), ([int]$srcH)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen([int]$srcX, [int]$srcY, 0, 0, $bmp.Size)
$long = [Math]::Max([int]$srcW, [int]$srcH)
$scale = [Math]::Min(1.0, ([double]$maxSide / [double]$long))
if ($scale -lt 1.0) {
    $tw = [Math]::Max(1, [int][Math]::Round($srcW * $scale))
    $th = [Math]::Max(1, [int][Math]::Round($srcH * $scale))
    $dst = New-Object System.Drawing.Bitmap -ArgumentList $tw, $th
    $dg = [System.Drawing.Graphics]::FromImage($dst)
    $dg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $dg.DrawImage($bmp, 0, 0, $tw, $th)
    $dg.Dispose()
    $dst.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $dst.Dispose()
} else {
    $bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
}
$g.Dispose()
$bmp.Dispose()
"""
        script = (script.replace("__X__", str(int(window.x))).replace("__Y__", str(int(window.y)))
                  .replace("__W__", str(int(window.width))).replace("__H__", str(int(window.height)))
                  .replace("__MAX__", str(int(max_side or 0)))
                  .replace("__OUT__", str(out_path).replace("'", "''")))
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        try:
            proc = subprocess.run(
                [ps, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=40, creationflags=CREATE_NO_WINDOW,
            )
        except Exception as e:
            raise ComputerError("Screenshot failed: %s" % e)
        if not Path(out_path).is_file() or Path(out_path).stat().st_size == 0:
            detail = (proc.stderr or proc.stdout or "").strip()[-500:]
            raise ComputerError("Screenshot failed: %s" % (detail or "PowerShell produced no image"))
        try:
            return _image_size(out_path)
        except Exception as e:
            raise ComputerError("Screenshot failed: %s" % e)


# ------------------------- macOS backend -------------------------

_MAC_KEY_NAMES = {
    "enter": "enter", "tab": "tab", "esc": "esc", "space": "space", "backspace": "backspace",
    "delete": "delete", "insert": "insert", "home": "home", "end": "end",
    "pageup": "pageup", "pagedown": "pagedown", "up": "up", "down": "down", "left": "left",
    "right": "right", "capslock": "capslock", "printscreen": "printscreen",
}
for _n in range(1, 25):
    _MAC_KEY_NAMES["f%d" % _n] = "f%d" % _n


class MacBackend:
    name = "macos"

    @staticmethod
    def _osascript(script):
        try:
            proc = _run(["osascript", "-e", script], timeout=20)
        except FileNotFoundError:
            raise ComputerError("macOS CUA needs osascript, which was not found.")
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()[-600:]
            raise ComputerError("macOS automation failed: %s" % (detail or "osascript error"))
        return (proc.stdout or "").strip()

    def list_windows(self):
        script = r'''
tell application "System Events"
  set rows to ""
  repeat with p in (every process whose background only is false)
    try
      set pname to name of p
      set ppid to unix id of p
      set front to frontmost of p
      repeat with w in windows of p
        try
          set wt to name of w
          set pos to position of w
          set sz to size of w
          set wid to id of w
          set mainFlag to "0"
          try
            if (value of attribute "AXMain" of w) is true then set mainFlag to "1"
          end try
          set rows to rows & ppid & "|" & pname & "|" & wid & "|" & wt & "|" & (item 1 of pos) & "|" & (item 2 of pos) & "|" & (item 1 of sz) & "|" & (item 2 of sz) & "|" & (front as integer) & "|" & mainFlag & linefeed
        end try
      end repeat
    end try
  end repeat
  return rows
end tell
'''
        out = self._osascript(script)
        found = []
        front_pids = set()
        for line in out.splitlines():
            parts = line.split("|")
            if len(parts) < 10:
                continue
            try:
                pid = int(parts[0])
                wid = abs(int(parts[2]))
                x, y = int(parts[4]), int(parts[5])
                width, height = int(parts[6]), int(parts[7])
                front = parts[8] == "1"
                main_flag = parts[9] == "1"
            except ValueError:
                continue
            if width < 40 or height < 40:
                continue
            # AppleScript window ids are only unique per process; fold the pid into the id.
            combined = (pid << 20) | (wid & 0xFFFFF)
            if front:
                front_pids.add(pid)
            found.append(DesktopWindow(
                id=combined, title=_clean(parts[3]), app=_clean(parts[1]),
                pid=pid, x=x, y=y, width=width, height=height,
                focused=bool(front and main_flag),
            ))
        # Some apps do not expose AXMain; still identify their frontmost window so coordinate
        # actions can be verified as going to the foreground app.
        focused_pids = {w.pid for w in found if w.focused}
        for pid in front_pids:
            if pid in focused_pids:
                continue
            for window in found:
                if window.pid == pid:
                    window.focused = True
                    break
        found.sort(key=lambda w: (not w.focused, w.app.lower(), w.title.lower()))
        return found

    def active_window(self):
        windows = self.list_windows()
        focused = [w for w in windows if w.focused]
        if focused:
            return focused[0]
        return None

    def focus(self, window):
        script = (
            'tell application "System Events"\n'
            '  set p to first process whose unix id is %d\n'
            '  set frontmost of p to true\n'
            'end tell\n' % int(window.pid)
        )
        self._osascript(script)
        time.sleep(0.08)

    @staticmethod
    def _gui():
        try:
            import pyautogui
        except Exception:
            raise ComputerError(
                "macOS synthetic input needs the optional pyautogui package. "
                "Install it with: python -m pip install pyautogui")
        try:
            pyautogui.FAILSAFE = False
        except Exception:
            pass
        return pyautogui

    def move(self, x, y):
        self._gui().moveTo(int(x), int(y))

    def click(self, x, y, button="left", clicks=1):
        self._gui().click(int(x), int(y), clicks=int(clicks), interval=0.08, button=button)

    def drag(self, x1, y1, x2, y2, button="left"):
        gui = self._gui()
        gui.moveTo(int(x1), int(y1))
        gui.mouseDown(button=button)
        try:
            gui.moveTo(int(x2), int(y2), duration=0.35)
        finally:
            gui.mouseUp(button=button)

    def scroll(self, x, y, direction, amount):
        gui = self._gui()
        gui.moveTo(int(x), int(y))
        if direction == "up":
            gui.scroll(int(amount))
        elif direction == "down":
            gui.scroll(-int(amount))
        elif direction == "right":
            gui.hscroll(int(amount))
        else:
            gui.hscroll(-int(amount))

    def type_text(self, text):
        # System Events types Unicode text reliably; pyautogui.write cannot type arbitrary Unicode.
        gui = None
        for part in re.split(r"(\r\n|\r|\n|\t)", text):
            if not part:
                continue
            if part in ("\r\n", "\r", "\n"):
                gui = gui or self._gui()
                gui.press("enter")
            elif part == "\t":
                gui = gui or self._gui()
                gui.press("tab")
            else:
                escaped = part.replace("\\", "\\\\").replace('"', '\\"')
                self._osascript('tell application "System Events" to keystroke "%s"' % escaped)

    def press_key(self, combo):
        mods, token = _parse_combo(combo)
        gui = self._gui()
        mac_mods = {"ctrl": "ctrl", "alt": "option", "shift": "shift", "win": "command"}
        names = [mac_mods[m] for m in mods]
        ch = _key_token_char(token)
        if token in _MAC_KEY_NAMES:
            key = _MAC_KEY_NAMES[token]
        elif ch is not None:
            key = ch
        elif len(token) == 1:
            key = token
        else:
            raise ComputerError("Unknown key %r for macOS." % token)
        gui.hotkey(*(names + [key]))

    def capture(self, window, out_path, max_side):
        try:
            return _pillow_capture(window.x, window.y, window.width, window.height,
                                   out_path, max_side)
        except Exception:
            pass
        try:
            proc = _run([
                "screencapture", "-x", "-R",
                "%d,%d,%d,%d" % (window.x, window.y, window.width, window.height),
                str(out_path),
            ], timeout=30)
        except FileNotFoundError:
            raise ComputerError("Screenshot failed: screencapture was not found and Pillow is not installed.")
        if proc.returncode != 0 or not Path(out_path).is_file():
            detail = (proc.stderr or proc.stdout or "").strip()[-400:]
            raise ComputerError("Screenshot failed: %s" % (detail or "screencapture produced no image"))
        try:
            return _image_size(out_path)
        except Exception as e:
            raise ComputerError("Screenshot failed: %s" % e)


# ------------------------- Linux/X11 backend -------------------------

_LINUX_KEY_NAMES = {
    "enter": "Return", "tab": "Tab", "esc": "Escape", "space": "space", "backspace": "BackSpace",
    "delete": "Delete", "insert": "Insert", "home": "Home", "end": "End",
    "pageup": "Prior", "pagedown": "Next", "up": "Up", "down": "Down", "left": "Left",
    "right": "Right", "capslock": "Caps_Lock", "printscreen": "Print",
}
for _n in range(1, 25):
    _LINUX_KEY_NAMES["f%d" % _n] = "F%d" % _n


class LinuxBackend:
    name = "linux"

    def _need(self, program):
        path = shutil.which(program)
        if not path:
            raise ComputerError(
                "Linux CUA needs %s (X11 helpers: wmctrl, xdotool and Pillow for screenshots)." % program)
        return path

    def _process_name(self, pid):
        try:
            return (Path("/proc") / str(int(pid)) / "comm").read_text(encoding="utf-8").strip()
        except Exception:
            try:
                return _run(["ps", "-p", str(int(pid)), "-o", "comm="], timeout=5).stdout.strip()
            except Exception:
                return "pid-%s" % pid

    def list_windows(self):
        self._need("wmctrl")
        proc = _run(["wmctrl", "-l", "-G", "-p"], timeout=10)
        if proc.returncode != 0:
            raise ComputerError("wmctrl could not list windows: %s" % (proc.stderr or "").strip()[:300])
        found = []
        for line in (proc.stdout or "").splitlines():
            parts = line.split(None, 8)
            if len(parts) < 9:
                continue
            try:
                wid = int(parts[0], 16)
                pid = int(parts[2])
                x, y, width, height = (int(parts[i]) for i in (3, 4, 5, 6))
            except ValueError:
                continue
            if width < 40 or height < 40:
                continue
            title = _clean(parts[8])
            if not title:
                continue
            found.append(DesktopWindow(
                id=wid, title=title, app=_clean(self._process_name(pid)),
                pid=pid, x=x, y=y, width=width, height=height, focused=False,
            ))
        active = None
        try:
            active = _run(["xdotool", "getactivewindow"], timeout=5).stdout.strip()
        except Exception:
            pass
        if active:
            try:
                active_id = int(active)
                for window in found:
                    if window.id == active_id:
                        window.focused = True
                        break
            except ValueError:
                pass
        found.sort(key=lambda w: (not w.focused, w.app.lower(), w.title.lower()))
        return found

    def active_window(self):
        try:
            active = _run(["xdotool", "getactivewindow"], timeout=5)
        except Exception:
            return None
        if active.returncode != 0 or not active.stdout.strip():
            return None
        try:
            active_id = int(active.stdout.strip())
        except ValueError:
            return None
        for window in self.list_windows():
            if window.id == active_id:
                window.focused = True
                return window
        return None

    def focus(self, window):
        self._need("wmctrl")
        proc = _run(["wmctrl", "-ia", _window_id_text(int(window.id))], timeout=10)
        if proc.returncode != 0:
            raise ComputerError("wmctrl could not focus the window: %s" % (proc.stderr or "").strip()[:300])
        time.sleep(0.08)

    def move(self, x, y):
        self._need("xdotool")
        _run(["xdotool", "mousemove", "--sync", str(int(x)), str(int(y))], timeout=10)

    def click(self, x, y, button="left", clicks=1):
        self._need("xdotool")
        button_num = {"left": 1, "middle": 2, "right": 3}[button]
        _run(["xdotool", "mousemove", "--sync", str(int(x)), str(int(y)),
              "click", "--repeat", str(int(clicks)), "--delay", "80", str(button_num)], timeout=20)

    def drag(self, x1, y1, x2, y2, button="left"):
        self._need("xdotool")
        button_num = {"left": 1, "middle": 2, "right": 3}[button]
        _run(["xdotool", "mousemove", "--sync", str(int(x1)), str(int(y1)),
              "mousedown", str(button_num), "mousemove", "--sync", str(int(x2)), str(int(y2)),
              "mouseup", str(button_num)], timeout=20)

    def scroll(self, x, y, direction, amount):
        self._need("xdotool")
        button_num = {"up": 4, "down": 5, "left": 6, "right": 7}[direction]
        _run(["xdotool", "mousemove", "--sync", str(int(x)), str(int(y)),
              "click", "--repeat", str(int(amount)), "--delay", "40", str(button_num)], timeout=30)

    def type_text(self, text):
        self._need("xdotool")
        _run(["xdotool", "type", "--delay", "12", "--clearmodifiers", "--", text], timeout=120)

    def press_key(self, combo):
        self._need("xdotool")
        mods, token = _parse_combo(combo)
        ch = _key_token_char(token)
        if token in _LINUX_KEY_NAMES:
            key = _LINUX_KEY_NAMES[token]
        elif ch is not None:
            key = ch
        elif len(token) == 1:
            key = token
        else:
            raise ComputerError("Unknown key %r for X11." % token)
        parts = []
        for mod in mods:
            parts.append({"ctrl": "ctrl", "alt": "alt", "shift": "shift", "win": "super"}[mod])
        parts.append(key)
        _run(["xdotool", "key", "--clearmodifiers", "+".join(parts)], timeout=20)

    def capture(self, window, out_path, max_side):
        try:
            return _pillow_capture(window.x, window.y, window.width, window.height,
                                   out_path, max_side)
        except Exception:
            pass
        crop = "%dx%d+%d+%d" % (window.width, window.height, window.x, window.y)
        for cmd in (
            ["import", "-window", "root", "-crop", crop, "+repage", str(out_path)],
            ["scrot", "-o", "-a", "%d,%d,%d,%d" % (window.x, window.y, window.width, window.height),
             str(out_path)],
        ):
            if not shutil.which(cmd[0]):
                continue
            try:
                proc = _run(cmd, timeout=30)
            except Exception:
                continue
            if proc.returncode == 0 and Path(out_path).is_file():
                try:
                    return _image_size(out_path)
                except Exception as e:
                    raise ComputerError("Screenshot failed: %s" % e)
        raise ComputerError("Screenshot failed: install Pillow (pip install pillow) or use X11 "
                            "with ImageMagick import/scrot.")


_BACKEND = None
_BACKEND_LOCK = threading.Lock()


def backend():
    """Return the platform backend, initializing it on first use."""
    global _BACKEND
    with _BACKEND_LOCK:
        if _BACKEND is not None:
            return _BACKEND
        if IS_WINDOWS:
            _BACKEND = WindowsBackend()
        elif IS_MACOS:
            _BACKEND = MacBackend()
        elif IS_LINUX:
            _BACKEND = LinuxBackend()
        else:
            raise ComputerError("Computer use is not supported on this platform.")
        return _BACKEND


# ------------------------- Per-run consent and screenshot state -------------------------

_LOCK = threading.RLock()
_GRANTS = {}        # run_id -> {app_key: {"status": "approved"|"denied", "app": str, "title": str}}
_LAST_SHOTS = {}    # run_id -> {app_key: screenshot record}
_ACTION_COUNTS = {}  # run_id -> number of actions in this run
_OUT_DIRS = {}      # run_id -> Path
_COUNTERS = {}      # run_id -> screenshot sequence number


def reset_run(run_id):
    """Forget per-run consent, coordinate state and counters before a new user request.

    App approval is intentionally scoped to one agent run.  A follow-up message asks again, so
    an earlier approval can never silently authorize a later task.
    """
    rid = str(run_id or "")
    with _LOCK:
        _GRANTS.pop(rid, None)
        _LAST_SHOTS.pop(rid, None)
        _ACTION_COUNTS.pop(rid, None)
        _OUT_DIRS.pop(rid, None)
        _COUNTERS.pop(rid, None)


def drop_run(run_id):
    """Release per-run memory after the agent loop finishes."""
    reset_run(run_id)


def reset_backend():
    """Test hook: forget the cached backend instance."""
    global _BACKEND
    with _BACKEND_LOCK:
        _BACKEND = None


def _grants_for(run_id):
    return _GRANTS.setdefault(str(run_id), {})


def _grant_state(run_id, app_key):
    with _LOCK:
        rec = _grants_for(run_id).get(app_key)
        return rec.get("status") if rec else None


def _ensure_app_grant(run_id, window, wfile, pending_ids):
    """Require user approval the first time an app is viewed or controlled in this run."""
    if not config.COMPUTER_USE_APP_CONSENT:
        return
    rid = str(run_id)
    key = _app_key(window)
    with _LOCK:
        rec = _grants_for(rid).get(key)
        state = rec.get("status") if rec else None
    if state == "approved":
        return
    if state == "denied":
        raise ComputerError(
            'The user denied access to application "%s" in this task. Do not ask again; '
            'continue without it or ask the user why.' % _display_app(window))
    if wfile is None:
        raise ComputerError(
            "Computer use needs an active Agent run to ask the user for application access.")
    app = _display_app(window)
    title = _clean(window.title, 90)
    command = "computer_use -- %s" % app
    description = (
        'Allow the agent to view and control "%s" (%s) for this task? It will bring the app '
        "to the foreground and can send mouse clicks, scrolling and keyboard input inside it. "
        "This covers windows of this application until the task ends; other applications stay "
        "blocked, and the approval is forgotten afterwards."
        % (app, title or "window")
    )
    status, _final = _request_approval(
        wfile, command, description, "computer_use", "cua_app", pending_ids=pending_ids)
    granted = (status == "approved")
    with _LOCK:
        _grants_for(rid)[key] = {
            "status": "approved" if granted else "denied",
            "app": app,
            "title": title,
        }
    if not granted:
        raise ComputerError(
            'Access to application "%s" was not approved. The action was not performed; do not '
            "repeat it without the user's permission." % app)


def _count_action(run_id):
    rid = str(run_id)
    with _LOCK:
        count = int(_ACTION_COUNTS.get(rid, 0)) + 1
        _ACTION_COUNTS[rid] = count
    if count > config.COMPUTER_USE_MAX_ACTIONS:
        raise ComputerError(
            "Computer-use action limit reached (%d actions in this task). Stop, summarize the "
            "current state, and ask the user how to continue." % config.COMPUTER_USE_MAX_ACTIONS)


def _out_dir(root, run_id):
    rid = str(run_id)
    with _LOCK:
        existing = _OUT_DIRS.get(rid)
    if existing is not None:
        return existing
    stamp = time.strftime("%Y%m%d-%H%M%S")
    safe_id = re.sub(r"[^A-Za-z0-9_-]+", "", rid)[-8:] or uuid.uuid4().hex[:8]
    path = Path(root).resolve() / ".kungfu" / "cua" / ("%s-%s" % (stamp, safe_id))
    path.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        _OUT_DIRS[rid] = path
    return path


def _next_shot_path(root, run_id, window):
    rid = str(run_id)
    slug = re.sub(r"[^A-Za-z0-9]+", "-", _display_app(window)).strip("-")[:32] or "window"
    with _LOCK:
        number = int(_COUNTERS.get(rid, 0)) + 1
        _COUNTERS[rid] = number
    return _out_dir(root, rid) / ("%03d-%s.png" % (number, slug))


def _emit(emit, wfile, event):
    try:
        if emit is not None:
            emit(event)
        elif wfile is not None:
            _sse(wfile, event)
    except (BrokenPipeError, ConnectionResetError):
        pass


def _capture_shot(backend_obj, root, run_id, window, action, emit=None, wfile=None):
    out_path = _next_shot_path(root, run_id, window)
    max_side = max(320, int(config.COMPUTER_USE_SCREENSHOT_MAX_SIDE))
    width, height = backend_obj.capture(window, out_path, max_side)
    width, height = int(width or 0), int(height or 0)
    if width <= 0 or height <= 0:
        try:
            width, height = _image_size(out_path)
        except Exception as e:
            raise ComputerError("Screenshot was saved but its dimensions could not be read: %s" % e)
    app = _display_app(window)
    title = _clean(window.title, 100)
    caption = "%s — %s (%s)" % (app, title or "window", action)
    shot = {
        "path": str(Path(out_path).resolve()),
        "name": Path(out_path).name,
        "caption": caption,
        "width": width,
        "height": height,
        "source_x": int(window.x),
        "source_y": int(window.y),
        "source_width": int(window.width),
        "source_height": int(window.height),
        "window_id": int(window.id),
        "window_title": title,
        "app": app,
        "pid": int(window.pid),
        "action": action,
        "kind": "cua",
        "mime": "image/png",
    }
    with _LOCK:
        _LAST_SHOTS.setdefault(str(run_id), {})[_app_key(window)] = shot
    _emit(emit, wfile, {"type": "cua_screenshot", **shot})
    return shot


def _model_images(shot):
    return [{
        "path": shot["path"], "mime": shot.get("mime", "image/png"),
        "width": shot.get("width"), "height": shot.get("height"),
        "caption": shot.get("caption", ""),
    }]


def _last_shot(run_id, window):
    with _LOCK:
        return (_LAST_SHOTS.get(str(run_id)) or {}).get(_app_key(window))


def _same_bounds(shot, window, tolerance=2):
    return (
        abs(int(shot.get("source_x", 0)) - int(window.x)) <= tolerance
        and abs(int(shot.get("source_y", 0)) - int(window.y)) <= tolerance
        and abs(int(shot.get("source_width", 0)) - int(window.width)) <= tolerance
        and abs(int(shot.get("source_height", 0)) - int(window.height)) <= tolerance
    )


def _shot_geometry_text(shot):
    return (
        "Screenshot image: %s (%dx%d), captured from the window at screen position "
        "x=%d y=%d size %dx%d." % (
            shot.get("path", ""), int(shot.get("width") or 0), int(shot.get("height") or 0),
            int(shot.get("source_x") or 0), int(shot.get("source_y") or 0),
            int(shot.get("source_width") or 0), int(shot.get("source_height") or 0))
    )


def _shot_summary(shot, action_text="", prefix="", window=None):
    lines = []
    if prefix:
        lines.append(prefix)
    if action_text:
        lines.append("Action: " + action_text)
    lines.extend([
        "Window: %s — %s (id %s, app %s)" % (
            _display_app(window) if window is not None else shot.get("app", ""),
            shot.get("window_title", ""), _window_id_text(shot.get("window_id", 0)),
            shot.get("app", "")),
        "A fresh screenshot of the authorized app is attached below.",
        _shot_geometry_text(shot),
        "Coordinate system: x/y refer to pixels in THIS screenshot image (0,0 is its top-left; "
        "x grows right, y grows down). Always use coordinates from the latest screenshot.",
    ])
    return "\n".join(lines)


def _resolve_window(backend_obj, target):
    raw = _clean(target, 300)
    if not raw:
        raise ComputerError("`target` is required: pass a window ID from list_windows, or a unique "
                            "app/title fragment.")
    windows = backend_obj.list_windows()
    if not windows:
        raise ComputerError("No visible application windows were found. Ask the user to open the "
                            "app (or start it first), then call list_windows again.")
    if re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", raw):
        wanted = int(raw, 0)
        for window in windows:
            if int(window.id) == wanted:
                return window
        raise ComputerError("Window id %s was not found. Call list_windows for the current IDs." % raw)
    query = raw.lower()
    matches = [w for w in windows
               if query in _clean(w.app, 200).lower() or query in _clean(w.title, 300).lower()]
    if not matches:
        raise ComputerError('No visible window matches target "%s". Call list_windows.' % raw)
    if len(matches) > 1:
        exact = [w for w in matches if _clean(w.app, 200).lower() == query]
        if len(exact) == 1:
            return exact[0]
        sample = "; ".join("%s (%s)" % (_window_id_text(w.id), _display_app(w))
                           for w in matches[:5])
        raise ComputerError(
            'Target "%s" matches %d windows: %s. Use a window ID or a more specific target.'
            % (raw, len(matches), sample))
    return matches[0]


def _prepare_window(backend_obj, requested, action):
    """Bring the requested app forward and return the window the action will actually target.

    The requested window is explicitly activated.  If the OS then keeps another window of the
    same approved app in front (a modal Save dialog opened by the previous click, for example),
    that visible window is the target.  This lets modal dialogs work without granting access to
    other applications while still honoring an explicitly chosen window whenever it can be raised.
    """
    key = _app_key(requested)
    backend_obj.focus(requested)
    time.sleep(0.08)
    effective = backend_obj.active_window()
    if effective is None:
        raise ComputerError(
            "Could not confirm which window is in the foreground (the desktop may be locked or "
            "focus is blocked). The action was not performed; ask the user to unlock/restore the "
            "desktop and retry.")
    if _app_key(effective) != key:
        raise ComputerError(
            "Could not bring %s to the foreground (the current foreground is %s). "
            "Ask the user to focus the app, then retry."
            % (_display_app(requested), _display_app(effective)))
    return effective


def _point_in_window(shot, image_x, image_y):
    try:
        ix = float(image_x)
        iy = float(image_y)
    except (TypeError, ValueError):
        raise ComputerError("x and y must be numeric coordinates from the latest screenshot.")
    img_w, img_h = int(shot.get("width") or 0), int(shot.get("height") or 0)
    if img_w <= 0 or img_h <= 0:
        raise ComputerError("The latest screenshot has no usable dimensions; take a new screenshot.")
    # Allow coordinates at the far edge (models sometimes return the lower-right boundary).
    if ix < 0 or iy < 0 or ix > img_w or iy > img_h:
        raise ComputerError(
            "Coordinate (%s, %s) is outside the latest %dx%d screenshot. Use coordinates from the "
            "latest screenshot image." % (image_x, image_y, img_w, img_h))
    src_w, src_h = int(shot["source_width"]), int(shot["source_height"])
    px = int(shot["source_x"]) + int(round(ix * src_w / float(img_w)))
    py = int(shot["source_y"]) + int(round(iy * src_h / float(img_h)))
    # Clamp to the captured window to absorb rounding at the border.
    px = max(int(shot["source_x"]), min(int(shot["source_x"]) + src_w - 1, px))
    py = max(int(shot["source_y"]), min(int(shot["source_y"]) + src_h - 1, py))
    return px, py


def _list_windows_text(backend_obj, run_id):
    windows = backend_obj.list_windows()
    if not windows:
        return ("No visible application windows were found. Ask the user to open the app first, "
                "then call list_windows again.")
    with _LOCK:
        grants = {key: rec.get("status") for key, rec in _grants_for(str(run_id)).items()}
    lines = []
    for window in windows[:MAX_WINDOWS_LISTED]:
        access = grants.get(_app_key(window)) or "not requested"
        # Window titles can reveal document names and browsing activity.  Hide them until the
        # user has approved that app in this task; the app name and window ID are enough to ask.
        title = (_clean(window.title, 160)
                 if access == "approved" or not config.COMPUTER_USE_APP_CONSENT
                 else "(hidden until approved)")
        flags = []
        if window.focused:
            flags.append("focused")
        flags.append("access=" + access)
        lines.append(
            "id=%s app=%r title=%r pid=%d bounds=(%d,%d,%d,%d) %s" % (
                _window_id_text(window.id), _display_app(window), title,
                int(window.pid), int(window.x), int(window.y), int(window.width),
                int(window.height), " ".join(flags)))
    note = ""
    if len(windows) > MAX_WINDOWS_LISTED:
        note = ("\n(%d more windows are not shown; list_windows is capped at %d.)"
                % (len(windows) - MAX_WINDOWS_LISTED, MAX_WINDOWS_LISTED))
    return (
        "Visible desktop windows (use a window ID as `target`, or a unique app/title fragment). "
        "Listing is read-only; the first screenshot or action on an app asks the user to approve "
        "that app. Titles are hidden for apps that have not been approved in this task; they "
        "appear after approval.\n" + "\n".join(lines) + note
    )


def _get_number(value, name, default=None):
    if value is None:
        if default is not None:
            return default
        raise ComputerError("%s is required for this action." % name)
    if isinstance(value, bool):
        raise ComputerError("%s must be a number." % name)
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ComputerError("%s must be a number." % name)


def _get_int(value, name, default=None, minimum=None, maximum=None):
    number = int(round(_get_number(value, name, default)))
    if minimum is not None and number < minimum:
        raise ComputerError("%s must be at least %d." % (name, minimum))
    if maximum is not None and number > maximum:
        raise ComputerError("%s must be at most %d." % (name, maximum))
    return number


def tool_computer(root, args, run_id=None, wfile=None, pending_ids=None, emit=None):
    """Execute one native computer-use action and return a ``CuaResult``.

    The result always contains a text description; successful actions (and geometry-change
    refusals) also carry a fresh screenshot in ``result.images``.  Application consent is checked
    here rather than in the permission table, so it applies even in full-auto Agent mode.
    """
    rid = str(run_id or "_adhoc")
    try:
        if not isinstance(args, dict):
            args = {}
        action = str(args.get("action") or "").strip().lower()
        if action not in ACTIONS:
            return CuaResult("Error: unknown computer action %r. Use one of: %s."
                             % (action, ", ".join(ACTIONS)))
        backend_obj = backend()

        if action == "list_windows":
            return CuaResult(_list_windows_text(backend_obj, rid))

        if action == "wait":
            seconds = float(_get_number(args.get("seconds"), "seconds", 1.0))
            if seconds < 0 or seconds > 30:
                return CuaResult("Error: wait seconds must be between 0 and 30.")
            time.sleep(seconds)
            target = args.get("target")
            if target:
                _count_action(rid)
                requested = _resolve_window(backend_obj, target)
                _ensure_app_grant(rid, requested, wfile, pending_ids)
                effective = _prepare_window(backend_obj, requested, action)
                shot = _capture_shot(backend_obj, root, rid, effective, action, emit, wfile)
                return CuaResult(_shot_summary(shot, "waited %.1f seconds" % seconds,
                                               window=effective), images=_model_images(shot))
            return CuaResult("Waited %.1f seconds." % seconds)

        _count_action(rid)
        target = _clean(args.get("target"), 300)
        requested = _resolve_window(backend_obj, target)
        _ensure_app_grant(rid, requested, wfile, pending_ids)

        if action == "screenshot":
            effective = _prepare_window(backend_obj, requested, action)
            shot = _capture_shot(backend_obj, root, rid, effective, action, emit, wfile)
            return CuaResult(_shot_summary(shot, "screenshot", window=effective),
                             images=_model_images(shot))

        if action == "focus":
            effective = _prepare_window(backend_obj, requested, action)
            shot = _capture_shot(backend_obj, root, rid, effective, action, emit, wfile)
            return CuaResult(_shot_summary(shot, "brought the window to the foreground",
                                           window=effective), images=_model_images(shot))

        # All remaining actions operate on the app's currently visible window.  They require a
        # screenshot from this run so the model never types/clicks blindly.
        effective = _prepare_window(backend_obj, requested, action)
        previous = _last_shot(rid, effective)
        if previous is None:
            raise ComputerError(
                "No screenshot has been taken for %s in this task yet. Call action=\"screenshot\" "
                "with this target first, inspect it, then act." % _display_app(effective))
        if not _same_bounds(previous, effective):
            fresh = _capture_shot(backend_obj, root, rid, effective, action, emit, wfile)
            return CuaResult(
                "Error: the window geometry changed since the last screenshot, so the old "
                "coordinates are stale and the action was NOT performed. A fresh screenshot is "
                "attached; inspect it and retry using coordinates from the new image.",
                images=_model_images(fresh))

        if action == "type":
            text = args.get("text")
            if not isinstance(text, str) or text == "":
                return CuaResult("Error: `text` (non-empty) is required for type.")
            if len(text) > config.COMPUTER_USE_MAX_TYPE_CHARS:
                return CuaResult("Error: text is too long to type in one call (max %d characters)."
                                 % config.COMPUTER_USE_MAX_TYPE_CHARS)
            backend_obj.type_text(text)
            desc = "typed %d character(s)" % len(text)

        elif action == "key":
            key = str(args.get("key") or "").strip()
            if not key:
                return CuaResult("Error: `key` is required for key (for example 'enter' or 'ctrl+s').")
            backend_obj.press_key(key)
            desc = "pressed %s" % key

        elif action == "click":
            button = str(args.get("button") or "left").lower()
            if button not in MOUSE_BUTTONS:
                return CuaResult("Error: button must be left, right or middle.")
            clicks = _get_int(args.get("clicks"), "clicks", 1, 1, 3)
            x, y = args.get("x"), args.get("y")
            screen_x, screen_y = _point_in_window(previous, x, y)
            backend_obj.click(screen_x, screen_y, button, clicks)
            desc = "%s click (%s, %s) x%d" % (button, x, y, clicks)

        elif action == "move":
            x, y = args.get("x"), args.get("y")
            screen_x, screen_y = _point_in_window(previous, x, y)
            backend_obj.move(screen_x, screen_y)
            desc = "moved the pointer to (%s, %s)" % (x, y)

        elif action == "drag":
            button = str(args.get("button") or "left").lower()
            if button not in MOUSE_BUTTONS:
                return CuaResult("Error: button must be left, right or middle.")
            x, y = args.get("x"), args.get("y")
            to_x, to_y = args.get("to_x"), args.get("to_y")
            sx, sy = _point_in_window(previous, x, y)
            ex, ey = _point_in_window(previous, to_x, to_y)
            backend_obj.drag(sx, sy, ex, ey, button)
            desc = "%s drag from (%s, %s) to (%s, %s)" % (button, x, y, to_x, to_y)

        elif action == "scroll":
            direction = str(args.get("direction") or "down").lower()
            if direction not in SCROLL_DIRECTIONS:
                return CuaResult("Error: direction must be up, down, left or right.")
            amount = _get_int(args.get("amount"), "amount", 3, 1, 50)
            if args.get("x") is not None or args.get("y") is not None:
                if args.get("x") is None or args.get("y") is None:
                    return CuaResult("Error: provide both x and y for scroll, or omit both to use "
                                     "the screenshot center.")
                x, y = args.get("x"), args.get("y")
            else:
                x, y = previous["width"] / 2.0, previous["height"] / 2.0
            sx, sy = _point_in_window(previous, x, y)
            backend_obj.scroll(sx, sy, direction, amount)
            desc = "scrolled %s x%d at (%s, %s)" % (direction, amount, x, y)

        else:
            return CuaResult("Error: unsupported computer action %r." % action)

        time.sleep(max(0, config.COMPUTER_USE_ACTION_SETTLE_MS) / 1000.0)

        # Only capture if the approved app is still foreground.  Never capture an unrelated app's
        # screen just because our target closed or a click opened something else.
        foreground = backend_obj.active_window()
        if foreground is None or _app_key(foreground) != _app_key(effective):
            other = ""
            if foreground is not None:
                other = " The foreground is now %s." % _display_app(foreground)
            return CuaResult(
                "Action executed: %s.%s No screenshot was taken because the authorized app is no "
                "longer in the foreground. Call list_windows (and request access to another app "
                "if needed) before continuing." % (desc, other))
        try:
            shot = _capture_shot(backend_obj, root, rid, foreground, action, emit, wfile)
        except Exception as e:
            return CuaResult(
                "Action executed: %s. The post-action screenshot failed: %s. Do not assume the "
                "action failed; call action=\"screenshot\" (or list_windows if the window closed)."
                % (desc, e))
        return CuaResult(
            _shot_summary(shot, desc, window=foreground), images=_model_images(shot))

    except ComputerError as e:
        return CuaResult("Error: " + str(e))
    except (BrokenPipeError, ConnectionResetError):
        raise
    except Exception as e:
        return CuaResult("Error: computer_use failed: %s" % e)
