# -*- coding: utf-8 -*-
"""Visual testing for web and desktop apps.

Web pages are driven interactively in a headless Chrome/Edge (Playwright when installed, else a
built-in DevTools client, see ``browser_driver``): each page is scrolled segment by segment,
optional agent-specified steps are executed (click/hover/type/...), and menus, tabs and dialog
triggers are explored automatically. Load timing, UI response times, console errors and failed
requests are collected. Desktop GUIs are captured from the system screen. Screenshots are saved
inside the working folder, described with the vision model, and streamed to the UI as SSE events.
Every dependency is optional/soft: without a browser driver the tool falls back to a static
headless screenshot, and without any capture method it returns a clear explanation.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import command_runs
from tools import browser_driver, vision_tools

MAX_URLS = 8
DEFAULT_WAIT = 2.0
MIN_WAIT_SECONDS = 0.5
MAX_WAIT_SECONDS = 60.0
DEFAULT_MAX_SCROLL_SHOTS = 12
MAX_SCROLL_SHOTS_CAP = 50
DEFAULT_EXPLORE_LIMIT = 12
MAX_VISION_SHOTS = 20
SLOW_LOAD_MS = 3000
SLOW_RESPONSE_MS = 1000
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

# Local-file URLs are only allowed inside the working folder. This keeps a prompt-injected or
# mistaken URL (file:///C:/Users/.../.ssh/id_rsa, javascript:, data:, ...) away from the vision API.
_WINDOWS_PATH_RE = re.compile(r"^[A-Za-z]:[\\/]")
_HOST_PORT_RE = re.compile(r"^(?:[A-Za-z0-9.-]+|\[[0-9A-Fa-f:]+\]):\d+(?:[/?#].*)?$")
_ALLOWED_URL_SCHEMES = ("http", "https", "file")


def _find_browser():
    """Return a Chrome/Chromium/Edge executable for headless screenshots (or "")."""
    for name in ("chrome", "google-chrome", "chromium", "chromium-browser",
                 "msedge", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            return found
    candidates = []
    if os.name == "nt":
        for env_name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_name)
            if not base:
                continue
            candidates += [
                Path(base) / "Google/Chrome/Application/chrome.exe",
                Path(base) / "Microsoft/Edge/Application/msedge.exe",
            ]
        local = os.environ.get("LOCALAPPDATA")
        if local:
            for pattern in ("ms-playwright/chromium-*/chrome-win/chrome.exe",
                            "ms-playwright/chromium_headless_shell-*/chrome-win/chrome.exe"):
                candidates += sorted(Path(local).glob(pattern))
    else:
        candidates += [
            Path("/usr/bin/google-chrome"), Path("/usr/bin/chromium"),
            Path("/usr/bin/chromium-browser"),
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        ]
    for cand in candidates:
        try:
            if Path(cand).is_file():
                return str(cand)
        except OSError:
            pass
    return ""


def _slug(text, fallback="shot"):
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", text or fallback).strip("-")
    return (text or fallback)[:40]


def _relative(root, path):
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve()))
    except Exception:
        return str(path)


def _local_file_url(path, folder):
    """Return (uri, error) for a local path; the path must live inside *folder*."""
    try:
        resolved = Path(path).expanduser().resolve()
        root = Path(folder).expanduser().resolve()
    except (OSError, ValueError) as e:
        return "", "Could not resolve local path %r: %s" % (str(path), e)
    try:
        resolved.relative_to(root)
        inside = True
    except ValueError:
        inside = resolved == root
    if not inside:
        return "", ("Local file URLs are limited to the working folder: %s "
                    "(visually test the app's own files instead)" % resolved)
    return resolved.as_uri(), ""


def _file_url_to_path(url):
    """Convert a file:// URL to a local filesystem path (and return its parsed parts)."""
    parsed = urllib.parse.urlsplit(url)
    path = urllib.request.url2pathname(parsed.path)
    if parsed.netloc and parsed.netloc.lower() not in ("", "localhost"):
        path = "//" + parsed.netloc + path
    if os.name == "nt" and re.match(r"^/[A-Za-z]:", path):
        path = path[1:]  # file:///C:/x -> C:/x
    return path, parsed


def _validate_url(url, folder, base_url=None):
    """Validate/normalise a visual-test URL. Returns ``(normalised_url, error)``.

    http(s) is allowed for any host (staging sites are legitimate). file: URLs are allowed only
    for paths inside *folder*; javascript:, data:, chrome:, edge:, ftp:, ... are always rejected.
    Relative URLs are resolved against *base_url* (the current page) when one is given. A bare
    Windows path or an existing local file is converted with ``Path.as_uri()`` rather than being
    prefixed with http://.
    """
    raw = str(url or "").strip()
    if not raw:
        return "", "empty URL"
    # A Windows drive path (C:\x or C:/x) is a file, not a URL with scheme "c".
    if _WINDOWS_PATH_RE.match(raw) or raw.startswith("\\\\"):
        return _local_file_url(raw, folder)

    scheme_match = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*):", raw)
    if scheme_match and not _HOST_PORT_RE.match(raw):
        scheme = scheme_match.group(1).lower()
        if scheme in ("http", "https"):
            parsed = urllib.parse.urlsplit(raw)
            if not parsed.netloc:
                return "", "URL is missing a host: %s" % raw
            return raw, ""
        if scheme == "file":
            path, parsed = _file_url_to_path(raw)
            normalised, error = _local_file_url(path, folder)
            if error:
                return "", error
            if parsed.query:
                normalised += "?" + parsed.query
            if parsed.fragment:
                normalised += "#" + parsed.fragment
            return normalised, ""
        if scheme == "about" and raw.lower().replace(" ", "") == "about:blank":
            return "about:blank", ""
        return "", ("Unsupported URL scheme %r: only http, https and local files inside the "
                    "working folder are allowed" % (scheme + ":"))

    # Relative URLs in goto/navigation steps resolve against the current page URL.
    if base_url:
        joined = urllib.parse.urljoin(str(base_url), raw)
        if joined and joined != raw:
            return _validate_url(joined, folder)

    if raw.startswith("//"):
        return _validate_url("http:" + raw, folder)
    # Obvious filesystem paths (absolute POSIX paths, ./x, ../x, backslash paths) are files.
    if (raw.startswith(("/", "./", "../", ".\\", "..\\"))
            or "\\" in raw or Path(raw).expanduser().is_absolute()):
        return _local_file_url(raw, folder)
    # An existing local file without a scheme is a file, not a bare host name.
    folder_file = Path(folder).expanduser() / raw
    if folder_file.is_file():
        return _local_file_url(folder_file, folder)
    plain = Path(raw).expanduser()
    if plain.is_file():
        return _local_file_url(plain, folder)
    if _HOST_PORT_RE.match(raw):
        return _validate_url("http://" + raw, folder)
    # Legacy behaviour: a bare host such as "staging.example.test" means http://.
    return _validate_url("http://" + raw, folder)


def _command_env():
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _start_command(command, folder, log_file):
    return subprocess.Popen(
        command, shell=True, cwd=folder, stdin=subprocess.DEVNULL,
        stdout=log_file, stderr=subprocess.STDOUT, env=_command_env(),
        creationflags=CREATE_NO_WINDOW,
    )


def _stop_command(proc):
    if proc is None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, timeout=10,
                           creationflags=CREATE_NO_WINDOW)
        else:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
    except Exception:
        pass


def _capture_url(browser, url, out_path, wait_seconds):
    """Screenshot a URL with headless Chrome/Edge; returns (ok, error)."""
    budget = max(1000, int((wait_seconds or DEFAULT_WAIT) * 1000))
    base = [
        browser, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--disable-dev-shm-usage", "--hide-scrollbars",
        "--force-device-scale-factor=1", "--window-size=1440,900",
        "--virtual-time-budget=%d" % budget,
    ]
    attempts = [base, [browser, "--headless"] + base[2:]]
    last_err = ""
    for args in attempts:
        try:
            subprocess.run(args + ["--screenshot=" + str(out_path), url],
                           capture_output=True, timeout=60,
                           creationflags=CREATE_NO_WINDOW)
        except Exception as e:
            last_err = str(e)
            continue
        if Path(out_path).is_file() and Path(out_path).stat().st_size > 0:
            return True, ""
        last_err = "browser did not produce a screenshot"
    return False, last_err


def _capture_desktop(out_path):
    """Capture the whole screen (Pillow first, PowerShell fallback on Windows)."""
    try:
        from PIL import ImageGrab
        ImageGrab.grab().save(str(out_path))
        if Path(out_path).is_file():
            return True, ""
    except Exception as e:
        pillow_err = str(e)
    if os.name == "nt":
        script = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
            "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
            "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
            "$g=[System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size); "
            "$bmp.Save('%s',[System.Drawing.Imaging.ImageFormat]::Png);"
            % str(out_path).replace("'", "''")
        )
        try:
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, timeout=30,
                           creationflags=CREATE_NO_WINDOW)
            if Path(out_path).is_file():
                return True, ""
        except Exception as e:
            return False, "screen capture failed: %s" % e
    return False, "screen capture unavailable (install Pillow or run on Windows): %s" % pillow_err


def _analyze_image(path):
    """Return {width, height, blank, colors} plus a warning when the screen is nearly empty."""
    info = {"width": 0, "height": 0, "blank": False, "colors": 0}
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
        info["width"], info["height"] = img.size
        small = img.resize((64, 64))
        pixels = list(small.getdata())
        distinct = len(set(pixels))
        info["colors"] = distinct
        white = sum(1 for p in pixels if sum(p) > 735)
        black = sum(1 for p in pixels if sum(p) < 30)
        info["blank"] = distinct <= 2 or white > len(pixels) * 0.97 or black > len(pixels) * 0.97
    except Exception:
        pass
    return info


def _describe(folder, rel_path, context=""):
    """Ask Flash to describe the screenshot; best-effort (empty string on failure)."""
    try:
        text = vision_tools.tool_vision_read(folder, {
            "path": rel_path,
            "question": (
                "You are reviewing an application screenshot. " + (context.strip() + " " if context else "")
                + "Describe what is visible. "
                "Then point out any functional problem, broken/overlapping layout, missing content, "
                "poor contrast, clipping, overflow, placeholder text, or usability issue. "
                "Be concise: 2-4 sentences, then a short bullet list of issues (or 'No obvious issues')."
            ),
        })
        if text.startswith("vision_read failed") or text.startswith("Error:"):
            return ""
        return text[:1400]
    except Exception:
        return ""


def _finish_shot(folder, out_path, caption):
    info = _analyze_image(out_path)
    return {
        "path": str(Path(out_path).resolve()),
        "rel": _relative(folder, out_path),
        "name": Path(out_path).name,
        "caption": caption or Path(out_path).name,
        "width": info["width"],
        "height": info["height"],
        "blank": bool(info["blank"]),
        "colors": info["colors"],
        "description": "",
    }


# ------------------------- Interactive web testing -------------------------
# JavaScript probes shared by both browser drivers. Each is a single expression; promises are
# awaited by the driver.

_STATE_FN = r"""function () {
  const vis = e => { const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
    const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || '1') > 0.01; };
  const q = s => { try { return [...document.querySelectorAll(s)]; } catch (e) { return []; } };
  const dialogs = q('dialog[open],[role=dialog],[role=alertdialog],[aria-modal=true],.modal.show,.modal.in,.modal.open,.modal.active,.drawer.open,.popup.open')
    .concat(q(':popover-open')).filter(vis).length;
  const sc = document.scrollingElement || document.documentElement;
  let form = 0; q('input:not([type=hidden]),textarea,select').forEach(e => {
    const v = String(e.value || '') + (e.checked ? '\u2713' : '') + '\u0001';
    for (let i = 0; i < v.length; i++) form = (Math.imul(form, 31) + v.charCodeAt(i)) | 0; });
  const txt = ((document.body && document.body.innerText) || '');
  let textHash = 0;  // content fingerprint: a ticking clock changes it even at a constant length
  for (let i = 0; i < txt.length; i++) textHash = (Math.imul(textHash, 31) + txt.charCodeAt(i)) | 0;
  return {href: location.href, title: document.title, dialogs: dialogs,
          expanded: q('[aria-expanded=true]').length, open: q('details[open]').length, form: form,
          text: txt.length, textHash: textHash, scrollY: Math.round(sc.scrollTop)};
}"""

_STATE_JS = "(%s)()" % _STATE_FN

_MARK_JS = r"""(() => { const w = window; try { if (w.__kfwObs) w.__kfwObs.disconnect(); } catch (e) {}
  w.__kfwT0 = performance.now(); w.__kfwLast = w.__kfwT0; w.__kfwMuts = 0;
  w.__kfwObs = new MutationObserver(m => { w.__kfwLast = performance.now(); w.__kfwMuts += m.length; });
  w.__kfwObs.observe(document.documentElement, {subtree: true, childList: true, attributes: true, characterData: true});
  return (%s)(); })()""" % _STATE_FN

# Resolves once the DOM has been quiet for QUIET ms and finite animations finished (or MAX ms).
_SETTLE_JS = r"""new Promise(res => { const w = window; const start = performance.now(); let reset = false;
  if (w.__kfwT0 === undefined) { reset = true; w.__kfwT0 = start; w.__kfwLast = start; w.__kfwMuts = 0;
    w.__kfwObs = new MutationObserver(m => { w.__kfwLast = performance.now(); w.__kfwMuts += m.length; });
    w.__kfwObs.observe(document.documentElement, {subtree: true, childList: true, attributes: true, characterData: true}); }
  const busy = () => { try { return document.getAnimations().some(a => a.playState === 'running' && a.effect
      && isFinite(a.effect.getComputedTiming().endTime)); } catch (e) { return false; } };
  const tick = () => { const now = performance.now();
    if ((now - w.__kfwLast >= %(quiet)d && !busy()) || now - start >= %(max)d) {
      try { w.__kfwObs.disconnect(); } catch (e) {}
      const out = {ms: Math.max(0, Math.round(w.__kfwLast - w.__kfwT0)), reset: reset, muts: w.__kfwMuts,
                   timedOut: now - start >= %(max)d, state: (%(state)s)()};
      delete w.__kfwT0; res(out);
    } else setTimeout(tick, 50); };
  setTimeout(tick, 50); })"""

_TIMING_JS = r"""(() => { const n = (performance.getEntriesByType('navigation') || [])[0];
  const r = performance.getEntriesByType('resource') || [];
  const fcp = (performance.getEntriesByName('first-contentful-paint') || [])[0];
  const R = v => (v == null || !isFinite(v) || v <= 0) ? null : Math.round(v);
  let bytes = 0; r.forEach(x => { bytes += x.transferSize || 0; });
  return {ttfb: n ? R(n.responseStart) : null, dcl: n ? R(n.domContentLoadedEventEnd) : null,
          load: n ? R(n.loadEventEnd) : null, fcp: fcp ? R(fcp.startTime) : null, resources: r.length,
          kb: Math.round(bytes / 1024), nodes: document.getElementsByTagName('*').length}; })()"""

# Picks what to scroll: the window, or (for app shells with a fixed body) the largest scrollable
# element, which is tagged with data-kfw-scroll for _SCROLL_TO_JS.
_SCROLL_INFO_JS = r"""(() => { const sc = document.scrollingElement || document.documentElement; const vh = window.innerHeight;
  document.querySelectorAll('[data-kfw-scroll]').forEach(e => e.removeAttribute('data-kfw-scroll'));
  const ov = getComputedStyle(document.documentElement).overflowY + ' ' + (document.body ? getComputedStyle(document.body).overflowY : '');
  if (sc.scrollHeight > vh + 4 && !/hidden|clip/.test(ov)) return {mode: 'window', total: sc.scrollHeight, view: vh, label: 'page'};
  let best = null, area = 0;
  for (const el of document.querySelectorAll('body *')) {
    if (el.clientHeight < 120 || el.scrollHeight <= el.clientHeight + 40) continue;
    if (!/(auto|scroll|overlay)/.test(getComputedStyle(el).overflowY)) continue;
    const r = el.getBoundingClientRect(); const a = r.width * r.height;
    if (a > area) { area = a; best = el; } }
  if (!best) return {mode: 'none', total: sc.scrollHeight, view: vh, label: 'page'};
  best.setAttribute('data-kfw-scroll', '1');
  const cls = (best.getAttribute('class') || '').trim().split(/\s+/)[0];
  return {mode: 'element', total: best.scrollHeight, view: best.clientHeight,
          label: best.id ? '#' + best.id : best.tagName.toLowerCase() + (cls ? '.' + cls : '')}; })()"""

_SCROLL_TO_JS = r"""((y) => { const el = document.querySelector('[data-kfw-scroll]');
  if (el) { el.scrollTo({top: y, left: 0, behavior: 'instant'}); return {pos: Math.round(el.scrollTop), total: el.scrollHeight}; }
  window.scrollTo({top: y, left: 0, behavior: 'instant'}); const sc = document.scrollingElement || document.documentElement;
  return {pos: Math.round(sc.scrollTop), total: sc.scrollHeight}; })(%s)"""

# Finds an element by CSS selector or by visible text/label (innermost match, interactive first).
# Open shadow roots are traversed; closed shadow roots and cross-origin iframes cannot be.
_FIND_FN = r"""function (sel, text) {
  const vis = e => { const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
    const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || '1') > 0.01; };
  const clean = s => String(s || '').replace(/\s+/g, ' ').trim();
  const texts = e => [e.innerText, e.getAttribute('aria-label'), e.value, e.title, e.placeholder, e.alt]
    .map(t => clean(t).toLowerCase()).filter(Boolean);
  const deepAll = (selector) => { const out = [];
    const visit = (root) => { out.push(...root.querySelectorAll(selector));
      for (const el of root.querySelectorAll('*')) if (el.shadowRoot) visit(el.shadowRoot); };
    visit(document); return out; };
  if (sel) { let all; try { all = deepAll(sel); }
    catch (e) { return {error: 'invalid CSS selector: ' + sel}; }
    const el = all.find(vis) || all[0];
    return el ? {el: el} : {error: 'no element matches ' + sel}; }
  const want = clean(text).toLowerCase();
  const inner = arr => arr.find(e => !arr.some(o => o !== e && e.contains(o))) || null;
  const pick = list => { list = list.filter(vis);
    const exact = list.filter(e => texts(e).includes(want)); if (exact.length) return inner(exact);
    const part = list.filter(e => texts(e).some(t => t.includes(want))); return part.length ? inner(part) : null; };
  const all = deepAll('*');
  const interactive = all.filter(e => e.matches('a,button,input,select,textarea,summary,label,option,[role],[onclick],[tabindex],[contenteditable=true]'));
  const leaves = all.filter(e => e !== document.body && e !== document.documentElement
    && (e.children.length === 0 || (e.innerText || '').length < 200));
  const el = pick(interactive) || pick(leaves);
  return el ? {el: el} : {error: 'no visible element with text "' + text + '" (it may be inside a '
    + 'closed shadow root, a cross-origin iframe, or a canvas)'};
}"""

_LOCATE_JS = r"""((sel, text) => { const f = (%s)(sel, text); if (!f.el) return {ok: false, error: f.error};
  const el = f.el; el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return {ok: false, error: 'element is not visible'};
  const x = r.left + r.width / 2, y = r.top + r.height / 2; const top = document.elementFromPoint(x, y);
  const name = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + ((e.getAttribute('class') || '').trim() ? '.' + e.getAttribute('class').trim().split(/\s+/)[0] : '');
  const label = String(el.getAttribute('aria-label') || el.innerText || el.value || el.title || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  return {ok: true, x: x, y: y, tag: el.tagName.toLowerCase(), label: label || name(el),
          covered: (top && top !== el && !el.contains(top) && !top.contains(el)) ? name(top) : ''}; })(%%s, %%s)""" % _FIND_FN

_SELECT_JS = r"""((sel, text, value) => { const f = (%s)(sel, text); if (!f.el) return {ok: false, error: f.error};
  const el = f.el; if (el.tagName !== 'SELECT') return {ok: false, error: 'element is not a <select>'};
  const want = String(value).trim().toLowerCase();
  const opt = [...el.options].find(o => o.value.toLowerCase() === want || o.text.trim().toLowerCase() === want);
  if (!opt) return {ok: false, error: 'no option "' + value + '"'};
  el.value = opt.value; el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true}));
  return {ok: true, label: opt.text.trim()}; })(%%s, %%s, %%s)""" % _FIND_FN

_SELECT_ALL_JS = r"""(() => { const a = document.activeElement; if (!a) return false;
  if (typeof a.select === 'function') { a.select(); return true; }
  if (a.isContentEditable) { document.execCommand('selectAll'); return true; } return false; })()"""

# Kept in sync with the hint/danger regexes inside _DISCOVER_JS. These pure helpers document the
# policy and are unit-tested without a browser.
_OPENING_HINT_RE = re.compile(
    r"(?:^|[^A-Za-z0-9])(?:menu|more|settings?|options?|preferences?|open|add|new|create|edit|"
    r"filter|sort|help|about|info|details?|view|show|expand|log ?in|sign ?in|sign ?up|register|"
    r"profile|account|share|config(?:uration)?|tools?|tabs?)(?:$|[^A-Za-z0-9])"
    r"|[☰⋮⋯…≡+⚙]|菜单|更多|设置|选项|新建|添加|编辑|筛选|帮助|关于|详情|登录|注册|账户|分享",
    re.I,
)

_DANGER_LABEL_RE = re.compile(
    r"delete|remove|log ?out|sign ?out|reset|clear|erase|drop|destroy|purchase|buy|pay|"
    r"checkout|order|book|reserve|publish|deploy|migrat|upgrad|install|uninstall|archive|"
    r"approve|reject|confirm|apply|run|execute|unsubscribe|submit|send|save|upload|download|"
    r"print|exit|quit|close|cancel|dismiss|löschen|"
    r"删除|移除|退出|注销|清空|重置|提交|发送|保存|关闭|取消|下载|上传|支付|购买",
    re.I,
)


def _is_opening_label(label):
    """True when a visible label/title suggests opening a menu, panel, tab or dialog."""
    return bool(_OPENING_HINT_RE.search(str(label or "")))


def _is_danger_label(label):
    """True when a label looks destructive/navigating; such controls are never auto-clicked."""
    return bool(_DANGER_LABEL_RE.search(str(label or "")))


# Discovers menus, tabs and dialog triggers worth opening. Only disclosure/navigation widgets
# (strong selectors) and hint-labelled weak controls are auto-clicked; destructive/navigating
# controls (delete/logout/publish/migrate/...), disabled controls and anything inside a <form>
# are skipped. The generic "every button" bucket is intentionally gone.
_DISCOVER_JS = r"""((limit) => {
  const vis = e => { const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
    const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || '1') > 0.01; };
  const clean = s => String(s || '').replace(/\s+/g, ' ').trim();
  const strong = '[aria-haspopup]:not([aria-haspopup=false]),[aria-expanded],[aria-controls],details>summary,[role=tab],[popovertarget],[commandfor],'
    + '[data-toggle],[data-bs-toggle],[data-target],[data-bs-target],[data-modal],[data-modal-target],[data-dialog],[data-open],'
    + '.dropdown-toggle,.navbar-toggler,.menu-toggle,.nav-toggle,.hamburger';
  // Weak candidates are only considered when their own label/title carries an opening hint.
  const weak = 'button,[role=button],[role=menuitem],input[type=button],a[href^="#"]:not([href="#"]),[onclick]';
  const hint = /(?:^|[^A-Za-z0-9])(?:menu|more|settings?|options?|preferences?|open|add|new|create|edit|filter|sort|help|about|info|details?|view|show|expand|log ?in|sign ?in|sign ?up|register|profile|account|share|config(?:uration)?|tools?|tabs?)(?:$|[^A-Za-z0-9])|[☰⋮⋯…≡+⚙]|菜单|更多|设置|选项|新建|添加|编辑|筛选|帮助|关于|详情|登录|注册|账户|分享/i;
  const danger = /delete|remove|log ?out|sign ?out|reset|clear|erase|drop|destroy|purchase|buy|pay|checkout|order|book|reserve|publish|deploy|migrat|upgrad|install|uninstall|archive|approve|reject|confirm|apply|run|execute|unsubscribe|submit|send|save|upload|download|print|exit|quit|close|cancel|dismiss|löschen|删除|移除|退出|注销|清空|重置|提交|发送|保存|关闭|取消|下载|上传|支付|购买/i;
  const label = e => clean(e.getAttribute('aria-label') || e.innerText || e.value || e.title || '').slice(0, 60);
  const one = s => { try { return document.querySelectorAll(s).length === 1; } catch (e) { return false; } };
  const path = e => { const parts = []; let n = e;
    while (n && n.nodeType === 1 && n !== document.body && n !== document.documentElement) {
      if (n.id && one('#' + CSS.escape(n.id))) { parts.unshift('#' + CSS.escape(n.id)); return parts.join(' > '); }
      let i = 1, s = n; while ((s = s.previousElementSibling)) if (s.tagName === n.tagName) i++;
      parts.unshift(n.tagName.toLowerCase() + ':nth-of-type(' + i + ')'); n = n.parentElement; }
    parts.unshift('body'); return parts.join(' > '); };
  const seen = new Set(), labels = new Set(), out = [];
  const add = (e, score, requireHint) => { if (seen.has(e)) return; seen.add(e);
    if (!vis(e) || e.disabled || e.hasAttribute('disabled') || e.getAttribute('aria-disabled') === 'true') return;
    if (e.closest('form')) return;  // never automate controls inside a form, even non-submit ones
    const text = label(e) + ' ' + (e.getAttribute('title') || '');
    const meta = text + ' ' + (e.getAttribute('class') || '') + ' ' + (e.id || '');
    if (danger.test(meta)) return;
    if (requireHint && !hint.test(text)) return;
    const key = clean(label(e)).toLowerCase(); if (key && labels.has(key)) return; if (key) labels.add(key);
    out.push({path: path(e), label: label(e) || e.tagName.toLowerCase(), score: score, order: out.length}); };
  document.querySelectorAll(strong).forEach(e => add(e, 3, false));
  document.querySelectorAll(weak).forEach(e => add(e, 2, true));
  out.sort((a, b) => (b.score - a.score) || (a.order - b.order));
  return limit > 0 ? out.slice(0, limit) : out; })(%d)"""


_ISSUE_LABELS = {"console": "Console error", "exception": "Uncaught exception",
                 "network": "Network failure", "dialog": "JavaScript dialog"}


def _js(value):
    return json.dumps(value, ensure_ascii=False)


def _fmt_timing(t):
    parts = []
    for key, label in (("ttfb", "TTFB"), ("fcp", "first paint"), ("dcl", "DOMContentLoaded"),
                       ("load", "load")):
        if t.get(key) is not None:
            parts.append("%s %d ms" % (label, t[key]))
    if t.get("wall_ms") is not None:
        parts.append("ready in %d ms" % t["wall_ms"])
    if t.get("resources") is not None:
        parts.append("%d resources (%d KB)" % (t["resources"], t.get("kb") or 0))
    if t.get("nodes") is not None:
        parts.append("%d DOM nodes" % t["nodes"])
    return " · ".join(parts)


_STRUCTURAL_STATE_KEYS = ("href", "dialogs", "expanded", "open", "title", "form", "scrollY")


def _state_differs(a, b):
    if not a or not b:
        return True
    return any(a.get(k) != b.get(k) for k in ("href", "dialogs", "expanded", "open", "text", "title", "form"))


def _text_changed(before, after):
    return bool(before and after and before.get("text") != after.get("text"))


def _describe_change(before, after, muts, structural_only=False):
    """Describe the visible change between two state snapshots.

    With ``structural_only`` (pages that update continuously) text-length drift and raw mutation
    counts are ignored: a ticking clock/animation must not look like a successful click.
    """
    if not before or not after:
        return "page reloaded or navigated" if after else ""
    parts = []
    if after.get("href") != before.get("href"):
        parts.append("navigated to " + str(after.get("href")))
    for key, more, less in (("dialogs", "opened %d dialog/popup", "closed %d dialog/popup"),
                            ("expanded", "expanded %d menu/section", "collapsed %d menu/section"),
                            ("open", "opened %d disclosure", "closed %d disclosure")):
        diff = int(after.get(key) or 0) - int(before.get(key) or 0)
        if diff > 0:
            parts.append(more % diff)
        elif diff < 0:
            parts.append(less % -diff)
    if after.get("title") != before.get("title"):
        parts.append("title changed to %r" % after.get("title"))
    if not structural_only:
        diff = int(after.get("text") or 0) - int(before.get("text") or 0)
        if diff:
            parts.append("visible text %+d chars" % diff)
    if after.get("form") != before.get("form"):
        parts.append("form values changed")
    if after.get("scrollY") != before.get("scrollY"):
        parts.append("scrolled to y=%s" % after.get("scrollY"))
    if not parts and not structural_only and muts and muts > 0:
        parts.append("%d DOM update(s)" % muts)
    return ", ".join(parts)


class _WebRun:
    """Drives one browser session over the requested URLs and records evidence."""

    MAX_STEPS = 60

    def __init__(self, driver, folder, out_dir, emit, wait_seconds, max_scroll, explore_limit):
        self.d = driver
        self.folder = folder
        self.out_dir = out_dir
        self.emit = emit
        self.wait_ms = int(_clamp_wait(wait_seconds) * 1000)
        self.max_scroll = max_scroll
        self.explore_limit = explore_limit
        self.shots = []
        self.errors = []
        self.warnings = []
        self.pages = []

    # ---- helpers ----
    def log(self, level, message):
        self.emit({"type": "visual_test_log", "level": level, "message": message})

    def warn(self, message):
        self.warnings.append(message)
        self.log("info", "Warning: " + message)

    def error(self, message):
        self.errors.append(message)
        self.log("error", message)

    def eval(self, expression, default=None):
        try:
            return self.d.evaluate(expression)
        except Exception:
            return default

    def settle(self, quiet=300, max_ms=3000):
        try:
            return self.d.evaluate(_SETTLE_JS % {"quiet": quiet, "max": max_ms, "state": _STATE_FN})
        except Exception:
            # The page navigated mid-wait; wait for the new document instead.
            self.d.wait_ready(15)
            return None

    def collect_issues(self, page, phase):
        seen = {(item.get("kind"), item.get("text")) for item in page["issues"]}
        for item in self.d.drain_issues():
            key = (item.get("kind"), item.get("text"))
            if key in seen:  # the same console/network problem can repeat across phases
                continue
            seen.add(key)
            item["phase"] = phase
            page["issues"].append(item)
            label = _ISSUE_LABELS.get(item["kind"], item["kind"])
            message = "%s (%s): %s" % (label, phase, item["text"])
            if item["kind"] == "dialog":
                self.log("info", message)
            else:
                self.error(message)

    def shot(self, page, suffix, caption, context, interaction=False):
        out_path = self.out_dir / ("%s-%s.png" % (page["base"], suffix))
        try:
            self.d.screenshot(out_path)
        except Exception as e:
            self.error("Screenshot failed (%s): %s" % (caption, e))
            return None
        shot = _finish_shot(self.folder, out_path, caption)
        shot["context"] = context
        shot["page_url"] = page["url"]  # not "url": the UI treats shot.url as the image source
        shot["interaction"] = bool(interaction)
        self.shots.append(shot)
        page["shots"] += 1
        self.emit({"type": "visual_test_screenshot", **shot})
        if shot["blank"]:
            if page["shots"] == 1:
                self.error("Page appears blank or nearly empty: " + caption)
            else:
                # Lower scroll segments or overlays can legitimately be mostly whitespace.
                self.warn("Screenshot is nearly empty (large blank area?): " + caption)
        return shot

    def _page_is_live(self):
        """True when the page changes by itself (clock, animation): text/mutations are unreliable."""
        first = self.eval(_STATE_JS)
        if not isinstance(first, dict):
            return False
        try:
            self.d.wait(0.35)
        except Exception:
            return False
        second = self.eval(_STATE_JS)
        if not isinstance(second, dict):
            return False
        # textHash catches clocks whose formatted text keeps the same length.
        return (_state_differs(first, second)
                or first.get("textHash") != second.get("textHash"))

    def load(self, page, url, record=True, collect=True):
        t0 = time.time()
        try:
            self.d.goto(url)
        except Exception as e:
            self.collect_issues(page, "page load")
            self.error("Could not load %s: %s" % (url, e))
            return False
        self.settle(quiet=400, max_ms=self.wait_ms)
        if record:
            timing = self.eval(_TIMING_JS, {}) or {}
            timing["wall_ms"] = int((time.time() - t0) * 1000)
            page["timing"] = timing
            self.log("ok", "Loaded %s — %s" % (url, _fmt_timing(timing)))
            if (timing.get("load") or 0) > SLOW_LOAD_MS:
                self.warn("Slow page load (%d ms): %s" % (timing["load"], url))
            page["live"] = self._page_is_live()
            if page["live"]:
                page["notes"].append("page updates continuously; only structural changes are "
                                     "used as interaction change signals")
                self.log("info", "Page updates continuously; change detection will use structural "
                                 "signals only (text/mutation drift is ignored).")
        if collect:
            self.collect_issues(page, "page load")
        else:
            self.d.drain_issues()  # a reset reload repeats problems already reported
        return True

    # ---- whole-page coverage ----
    def capture_scroll(self, page, prefix, caption, context):
        try:
            info = self.eval(_SCROLL_INFO_JS, {}) or {}
            total, view = int(info.get("total") or 0), int(info.get("view") or 0)
            if info.get("mode") in (None, "none") or total <= view + 4:
                self.shot(page, prefix + "1", caption + " — full view", context)
                page["scroll"].append("%s fits in one viewport" % caption)
                return
            step = max(200, int(view * 0.85))
            pos, n, last = 0, 0, -1
            while True:
                result = self.eval(_SCROLL_TO_JS % pos, {}) or {}
                self.settle(quiet=250, max_ms=1500)
                pos, total = int(result.get("pos") or 0), int(result.get("total") or total)
                if pos == last:
                    break
                last = pos
                n += 1
                estimate = max(n, -(-(total - view) // step) + 1)
                self.shot(page, "%s%d" % (prefix, n),
                          "%s — scroll %d/%d (y=%dpx of %dpx)" % (caption, n, estimate, pos, total),
                          "%s This is scroll segment %d of about %d (offset %dpx of %dpx, scrolling %s)."
                          % (context, n, estimate, pos, total, info.get("label") or "page"))
                if pos + view >= total - 4:
                    break
                if self.max_scroll and n >= self.max_scroll:
                    self.warn("Stopped after %d scroll screenshots at y=%dpx of %dpx (%s); raise "
                              "max_scroll_shots to cover the rest." % (n, pos, total, caption))
                    break
                pos += step
            page["scroll"].append("%s: %d segment(s) over %dpx (%s)"
                                  % (caption, n, total, info.get("label") or "page"))
            self.eval(_SCROLL_TO_JS % 0)
        finally:
            # 404s that appear while lazy-loading lower segments belong to the scroll phase.
            self.collect_issues(page, "scroll")

    # ---- interactions ----
    def interact(self, page, description, action, suffix, shot_mode, expect_change, context):
        """Run `action`, wait for the UI to settle and record response time and visible change."""
        before = self.eval(_MARK_JS)
        t0 = time.time()
        try:
            action()
        except Exception as e:
            self.collect_issues(page, description)
            self.error("Step failed — %s: %s" % (description, e))
            page["interactions"].append({"action": description, "error": str(e)})
            return None
        result = self.settle(quiet=300, max_ms=max(3000, self.wait_ms))
        wall_ms = int((time.time() - t0) * 1000)  # includes the action and the settle wait
        if result is None:
            result = {"ms": wall_ms, "muts": 0, "state": self.eval(_STATE_JS)}
        after = result.get("state")
        live = bool(page.get("live"))
        # On a page that updates by itself, text-length drift and mutation counts are meaningless.
        change = _describe_change(before, after, result.get("muts"), structural_only=live)
        ms = int(result.get("ms") or 0)
        if change and (ms == 0 or result.get("reset")):
            # The in-page mark was reset by a navigation or reports 0 ms: use wall time instead of
            # claiming the UI settled in 0 ms.
            ms = max(ms, wall_ms)
        entry = {"action": description, "ms": ms, "change": change,
                 "busy": bool(result.get("timedOut"))}
        live_note = ""
        if live and not change and (_text_changed(before, after)
                                    or int(result.get("muts") or 0) > 0):
            live_note = "no reliable change signal (page updates continuously)"
            entry["note"] = live_note
            entry["no_signal"] = True
        page["interactions"].append(entry)
        self.collect_issues(page, description)
        line = "%s → %s" % (description, change or live_note or "no visible change")
        if change:
            line += " (UI settled in %d ms)" % entry["ms"]
        self.log("ok" if change or not expect_change else "info", line)
        if live_note:
            pass  # continuous updates are a known property of the page, not a broken control
        elif expect_change and not change:
            self.warn("No visible change after %s — the control may be broken or need another "
                      "trigger (%s)." % (description, page["url"]))
        elif entry["busy"]:
            entry["note"] = "UI kept changing (animation or live content)"
        elif change and entry["ms"] > SLOW_RESPONSE_MS:
            self.warn("Slow UI response: %s took %d ms to settle." % (description, entry["ms"]))
        if shot_mode == "always" or (shot_mode == "on_change" and change):
            ctx = "%s It was taken right after: %s (detected: %s). Check that the result (menu, " \
                  "dialog, panel or new content) appears complete, correctly positioned, readable " \
                  "and usable." % (context, description, change or "no visible change")
            self.shot(page, suffix, "%s — %s" % (page["label"], description), ctx,
                      interaction=True)
        return entry

    def locate(self, selector, text):
        found = self.eval(_LOCATE_JS % (_js(selector or None), _js(text or None)))
        if not isinstance(found, dict):
            return {"ok": False, "error": "could not query the page"}
        return found

    def run_steps(self, page, steps, context):
        if len(steps) > self.MAX_STEPS:
            self.warn("Only the first %d of %d steps are run." % (self.MAX_STEPS, len(steps)))
        for i, raw in enumerate(steps[:self.MAX_STEPS], 1):
            step = raw if isinstance(raw, dict) else {"action": "click", "text": str(raw)}
            sel = str(step.get("selector") or "").strip()
            text = str(step.get("text") or "").strip()
            action = str(step.get("action") or ("click" if sel or text else "")).strip().lower()
            want_shot = step.get("screenshot")
            target = sel or (repr(text) if text else "")
            desc = "step %d: %s%s" % (i, action, " " + target if target else "")
            suffix = "step%02d" % i

            def mode(default):
                if want_shot is None:
                    return "always" if default else "never"
                return "always" if want_shot else "never"

            if action in ("click", "hover", "type", "fill"):
                loc = self.locate(sel, text)
                if not loc.get("ok"):
                    self.error("Step failed — %s: %s" % (desc, loc.get("error")))
                    page["interactions"].append({"action": desc, "error": loc.get("error")})
                    continue
                if loc.get("covered") and action == "click":
                    self.warn("%s: the target is covered by %s at its centre; the click may hit "
                              "the overlay instead." % (desc, loc["covered"]))
                x, y = loc["x"], loc["y"]
                if action == "click":
                    self.interact(page, desc, lambda: self.d.click(x, y), suffix, mode(True), True, context)
                elif action == "hover":
                    self.interact(page, desc, lambda: self.d.mouse_move(x, y), suffix, mode(True), False, context)
                else:
                    value = str(step.get("value") if step.get("value") is not None else "")

                    def do_type():
                        self.d.click(x, y)
                        self.eval(_SELECT_ALL_JS)
                        self.d.insert_text(value)
                    self.interact(page, "%s = %r" % (desc, value[:40]), do_type, suffix, mode(False), False, context)
            elif action == "select":
                value = str(step.get("value") or "")

                def do_select():
                    res = self.d.evaluate(_SELECT_JS % (_js(sel or None), _js(text or None), _js(value)))
                    if not (res or {}).get("ok"):
                        raise RuntimeError((res or {}).get("error") or "select failed")
                self.interact(page, "%s = %r" % (desc, value), do_select, suffix, mode(False), True, context)
            elif action == "press":
                key = str(step.get("key") or step.get("value") or "Enter")
                self.interact(page, "step %d: press %s" % (i, key), lambda: self.d.press(key),
                              suffix, mode(False), False, context)
            elif action == "scroll":
                to = step.get("to", step.get("y", "bottom"))
                if sel or text:
                    def do_scroll():
                        loc = self.locate(sel, text)
                        if not loc.get("ok"):
                            raise RuntimeError(loc.get("error"))
                else:
                    y = 10 ** 9 if str(to).lower() == "bottom" else 0 if str(to).lower() in ("top", "none") else to

                    def do_scroll():
                        self.d.evaluate(_SCROLL_INFO_JS)
                        self.d.evaluate(_SCROLL_TO_JS % int(float(y)))
                self.interact(page, desc + ("" if target else " to %s" % to), do_scroll, suffix, mode(True), False, context)
            elif action == "wait":
                seconds = float(step.get("seconds") or step.get("value") or 1)
                self.d.wait(min(30.0, max(0.0, seconds)))
                self.collect_issues(page, desc)
                if mode(False) == "always":
                    self.shot(page, suffix, "%s — %s" % (page["label"], desc), context)
            elif action in ("goto", "navigate", "open"):
                current = self.eval("location.href", page["url"]) or page["url"]
                target_url, url_error = _validate_url(
                    str(step.get("url") or step.get("value") or ""), self.folder,
                    base_url=current)
                if url_error:
                    self.error("Step failed — %s: %s" % (desc, url_error))
                    page["interactions"].append({"action": desc, "error": url_error})
                    continue
                t0 = time.time()
                if self.load(page, target_url, record=False):
                    ms = int((time.time() - t0) * 1000)
                    page["interactions"].append({"action": "%s → %s" % (desc, target_url), "ms": ms,
                                                 "change": "navigated"})
                    self.log("ok", "%s → %s loaded in %d ms" % (desc, target_url, ms))
                    if mode(True) == "always":
                        self.shot(page, suffix, "%s — %s" % (page["label"], desc),
                                  "%s It shows %s after navigating there." % (context, target_url))
            elif action == "screenshot":
                caption = "%s — %s" % (page["label"], step.get("caption") or desc)
                if step.get("full"):
                    self.capture_scroll(page, suffix + "-", caption, context)
                else:
                    self.shot(page, suffix, caption, context)
            else:
                self.error("Step failed — %s: unknown action %r (use click, hover, type, select, "
                           "press, scroll, wait, goto, screenshot)." % (desc, action))

    def explore(self, page, url, context):
        candidates = self.eval(_DISCOVER_JS % self.explore_limit, []) or []
        if not candidates:
            self.log("info", "No menus, tabs or dialog triggers detected on " + url)
            page["notes"].append("no menus/tabs/dialog triggers detected (auto-explore does not "
                                 "traverse closed shadow roots or iframes)")
            return
        self.log("info", "Auto-exploring %d control(s): %s" % (
            len(candidates), ", ".join(repr(c.get("label")) for c in candidates)))
        self.eval(_SCROLL_TO_JS % 0)
        baseline = self.eval(_STATE_JS)
        for j, cand in enumerate(candidates, 1):
            if _state_differs(self.eval(_STATE_JS), baseline):
                # Reset to the initial page so each control is checked from the same state.
                if not self.load(page, url, record=False, collect=False):
                    return
            loc = self.locate(cand.get("path"), "")
            if not loc.get("ok"):
                page["notes"].append("skipped %r (%s)" % (cand.get("label"), loc.get("error")))
                continue
            x, y = loc["x"], loc["y"]
            desc = "click %r" % cand.get("label")
            entry = self.interact(page, desc, lambda: self.d.click(x, y), "e%02d" % j,
                                  "on_change", True, context)
            if entry and entry.get("change") and "navigated" not in entry["change"]:
                try:
                    self.d.press("Escape")
                    self.settle(quiet=200, max_ms=1500)
                except Exception:
                    pass
            self.collect_issues(page, desc)
        if _state_differs(self.eval(_STATE_JS), baseline):
            self.load(page, url, record=False, collect=False)

    def run_page(self, idx, url, steps, explore):
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme == "file":
            label = Path(urllib.parse.unquote(parsed.path)).name or url
        else:
            label = (parsed.netloc + parsed.path.rstrip("/")) or url
        page = {"url": url, "label": label, "base": _slug("%02d-%s" % (idx + 1, label)),
                "timing": {}, "scroll": [], "interactions": [], "issues": [], "notes": [],
                "live": False, "shots": 0}
        self.pages.append(page)
        self.log("info", "Loading " + url)
        if not self.load(page, url):
            return
        context = "Page: %s (viewport %dx%d)." % (url, browser_driver.VIEWPORT[0], browser_driver.VIEWPORT[1])
        self.capture_scroll(page, "s", label, context)
        if steps:
            self.run_steps(page, steps, context)
        if explore:
            if steps and not self.load(page, url, record=False, collect=False):
                return
            self.explore(page, url, context)
        # Lazy loads and late timers can still surface problems after the last interaction.
        self.collect_issues(page, "page")

    def page_reports(self):
        lines = []
        for page in self.pages:
            # Drain anything the driver recorded after the last explicit phase collection.
            self.collect_issues(page, "page")
            lines.append("Page %s:" % page["url"])
            if page["timing"]:
                lines.append("  Performance: " + _fmt_timing(page["timing"]))
            for item in page["scroll"]:
                lines.append("  Scroll coverage: " + item)
            if page["interactions"]:
                lines.append("  Interactions:")
                for it in page["interactions"]:
                    if it.get("error"):
                        lines.append("   - %s → FAILED: %s" % (it["action"], it["error"]))
                    else:
                        extra = "" if it.get("no_signal") else (
                            " (%s)" % it["note"] if it.get("note") else "")
                        lines.append("   - %s → %s%s" % (
                            it["action"],
                            ("%s, settled in %d ms" % (it["change"], it["ms"])) if it.get("change")
                            else it.get("note") if it.get("no_signal")
                            else "no visible change", extra))
            counts = {}
            for item in page["issues"]:
                counts.setdefault(item["kind"], []).append(item)
            for kind, items in counts.items():
                lines.append("  %s (%d):" % (_ISSUE_LABELS.get(kind, kind), len(items)))
                for item in items[:10]:
                    lines.append("   - [%s] %s" % (item["phase"], item["text"]))
                if len(items) > 10:
                    lines.append("   - … %d more" % (len(items) - 10))
            if not page["issues"]:
                if page.get("timing"):
                    lines.append("  No console errors or failed requests.")
                else:
                    lines.append("  Page did not finish loading; no console/network data was "
                                 "collected.")
            for note in page["notes"]:
                lines.append("  Note: " + note)
        return lines


def _static_capture(urls, browser, folder, out_dir, wait_seconds, emit, shots, errors):
    """Fallback: one headless --screenshot per URL when no interactive driver is available."""
    for idx, url in enumerate(urls):
        parsed = urllib.parse.urlparse(url)
        name = _slug("%02d-%s%s" % (idx + 1, parsed.netloc, parsed.path)) + ".png"
        out_path = out_dir / name
        emit({"type": "visual_test_log", "level": "info", "message": "Capturing " + url})
        ok, err = _capture_url(browser, url, out_path, wait_seconds)
        if not ok:
            errors.append("Screenshot failed for %s: %s" % (url, err))
            emit({"type": "visual_test_log", "level": "error",
                  "message": "Screenshot failed for %s: %s" % (url, err)})
            continue
        shot = _finish_shot(folder, out_path, url)
        shots.append(shot)
        emit({"type": "visual_test_screenshot", **shot})
        if shot["blank"]:
            msg = "Page appears blank or nearly empty: " + url
            errors.append(msg)
            emit({"type": "visual_test_log", "level": "error", "message": msg})
        else:
            emit({"type": "visual_test_log", "level": "ok",
                  "message": "Captured %dx%d: %s" % (shot["width"], shot["height"], url)})


def _int_arg(value, default):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _clamp_wait(value, default=DEFAULT_WAIT):
    """Clamp the per-load wait to a sane range so a huge value cannot stall the whole run."""
    try:
        seconds = float(value if value is not None else default)
    except (TypeError, ValueError):
        seconds = float(default)
    return min(MAX_WAIT_SECONDS, max(MIN_WAIT_SECONDS, seconds))


def _clamp_max_scroll(value):
    """Return ``(max_scroll_shots, capped_from_zero)``; 0 means unlimited -> absolute cap."""
    count = _int_arg(value, DEFAULT_MAX_SCROLL_SHOTS)
    if count == 0:
        return MAX_SCROLL_SHOTS_CAP, True
    return count, False


def _select_vision_shots(shots, limit=MAX_VISION_SHOTS):
    """Pick which screenshots to describe. Returns ``(selected, skipped_count)``.

    The first *limit* shots are kept; interaction screenshots taken after a change are swapped
    in when there would otherwise be more than *limit* reviews.
    """
    if limit <= 0:
        return [], len(shots)
    if len(shots) <= limit:
        return list(shots), 0
    chosen = list(shots[:limit])
    changed = [shot for shot in shots[limit:] if shot.get("interaction")]
    if changed:
        reserve = min(len(changed), limit)
        chosen = list(shots[:limit - reserve]) + changed[:reserve]
    return chosen, len(shots) - len(chosen)


def run_visual_test(args, folder, emit):
    """Run a visual test and stream events; returns a plain-text summary for the agent."""
    title = str(args.get("title") or "Visual test").strip()[:120]
    command = str(args.get("command") or "").strip()
    desktop = bool(args.get("desktop"))
    wait_seconds = _clamp_wait(args.get("wait_seconds"))
    urls = args.get("urls") or []
    if isinstance(urls, str):
        urls = [urls]
    single = str(args.get("url") or "").strip()
    if single:
        urls = [single] + list(urls)
    raw_urls = [str(u).strip() for u in urls if str(u).strip()][:MAX_URLS]
    steps = args.get("steps") or []
    if isinstance(steps, (str, dict)):
        steps = [steps]
    steps = list(steps) if isinstance(steps, (list, tuple)) else []
    explore = args.get("explore")
    explore = (not steps) if explore is None else bool(explore)
    max_scroll, scroll_was_unlimited = _clamp_max_scroll(args.get("max_scroll_shots"))
    explore_limit = _int_arg(args.get("explore_limit"), DEFAULT_EXPLORE_LIMIT)

    urls, rejected_urls = [], []
    for raw in raw_urls:
        normalised, problem = _validate_url(raw, folder)
        if problem:
            rejected_urls.append("URL %r was not tested: %s" % (raw, problem))
        else:
            urls.append(normalised)
    if steps and not urls:
        rejected_urls.append("Steps were provided but no URL was given, so the %d step(s) could "
                             "not run. Pass url/urls with the page to test." % len(steps))

    # Each invocation owns a unique folder (even when two sessions start in the same second).
    # output_dir lets a per-character workflow keep its visual evidence inside its own folder.
    folder_root = Path(folder).resolve()
    out_base = folder_root / ".visual_tests"
    output_subdir = str(args.get("output_dir") or "").strip()
    if output_subdir:
        try:
            out_base = (folder_root / output_subdir).resolve()
            out_base.relative_to(folder_root)
        except (OSError, ValueError):
            return "Error: visual_test output_dir must stay inside the working folder: " + output_subdir
        if out_base.exists() and not out_base.is_dir():
            return "Error: visual_test output_dir is not a folder: " + output_subdir
        out_base.mkdir(parents=True, exist_ok=True)
    out_dir = out_base / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    out_dir.mkdir(parents=True, exist_ok=True)
    emit({"type": "visual_test_start", "title": title, "command": command,
          "desktop": desktop, "urls": urls, "folder": str(Path(folder).resolve())})
    emit({"type": "visual_test_log", "level": "info",
          "message": "Visual test started: " + title})

    shots = []
    errors = []
    warnings = []
    page_lines = []
    driver_name = ""
    command_tail = ""
    proc = None
    log_file = None
    log_path = out_dir / "command.log"
    visual_cmd_run_id = None
    if scroll_was_unlimited:
        warnings.append("max_scroll_shots=0 (unlimited) would never stop on an infinite-scroll "
                        "page; using the absolute cap of %d." % MAX_SCROLL_SHOTS_CAP)
    for rejected in rejected_urls:
        errors.append(rejected)
        emit({"type": "visual_test_log", "level": "error", "message": rejected})
    try:
        if command:
            emit({"type": "visual_test_log", "level": "info",
                  "message": "Starting app: " + command})
            visual_cmd_run_id = command_runs.begin_external_command(
                command, folder, tool_name="visual_test",
                description="App server started by visual_test", timeout_sec=wait_seconds)
            log_file = open(log_path, "w", encoding="utf-8", errors="replace")
            proc = _start_command(command, folder, log_file)
            emit({"type": "visual_test_log", "level": "info",
                  "message": "Waiting %.1fs for the app to start…" % wait_seconds})
            time.sleep(wait_seconds)

        browser = _find_browser()
        if urls:
            driver = None
            run = None
            try:
                driver, notes = browser_driver.open_driver(
                    browser, log=lambda m: emit({"type": "visual_test_log", "level": "info",
                                                 "message": m}))
                if driver is None:
                    for note in notes:
                        emit({"type": "visual_test_log", "level": "info", "message": note})
                    if browser:
                        warnings.append("Interactive testing unavailable (static screenshots only): "
                                        + "; ".join(notes))
                        _static_capture(urls, browser, folder, out_dir, wait_seconds, emit,
                                        shots, errors)
                    else:
                        errors.append("No Chrome/Edge installation found for web screenshots.")
                        emit({"type": "visual_test_log", "level": "error",
                              "message": "No Chrome/Edge found; cannot capture web pages."})
                else:
                    driver_name = driver.name
                    emit({"type": "visual_test_log", "level": "info",
                          "message": "Interactive browser session ready (%s driver)." % driver.name})
                    run = _WebRun(driver, folder, out_dir, emit, wait_seconds, max_scroll,
                                  explore_limit)
                    for idx, url in enumerate(urls):
                        run.run_page(idx, url, steps if idx == 0 else [], explore)
            finally:
                # Collect evidence before closing: a close error must not discard screenshots
                # or findings, and any exception above still closes the driver.
                try:
                    if run is not None:
                        page_lines = run.page_reports()
                finally:
                    if run is not None:
                        shots.extend(run.shots)
                        errors.extend(run.errors)
                        warnings.extend(run.warnings)
                    if driver is not None:
                        try:
                            driver.close()
                        except Exception as e:
                            warnings.append("Closing the browser session failed: %s" % e)

        if desktop or (command and not urls):
            out_path = out_dir / "screen.png"
            emit({"type": "visual_test_log", "level": "info", "message": "Capturing the desktop…"})
            ok, err = _capture_desktop(out_path)
            if not ok:
                errors.append("Desktop capture failed: " + err)
                emit({"type": "visual_test_log", "level": "error",
                      "message": "Desktop capture failed: " + err})
            else:
                shot = _finish_shot(folder, out_path, "Desktop")
                shots.append(shot)
                emit({"type": "visual_test_screenshot", **shot})
                if shot["blank"]:
                    errors.append("Desktop screenshot appears blank.")
                    emit({"type": "visual_test_log", "level": "error",
                          "message": "Desktop screenshot appears blank."})
                else:
                    emit({"type": "visual_test_log", "level": "ok",
                          "message": "Captured desktop %dx%d" % (shot["width"], shot["height"])})

        # Close the app's log file before reading its tail, then describe screenshots with vision.
        if log_file is not None:
            try:
                log_file.close()
            except Exception:
                pass
            log_file = None
        if proc is not None:
            _stop_command(proc)
            proc = None
        command_tail = ""
        if log_path.is_file():
            try:
                command_tail = log_path.read_text(encoding="utf-8", errors="replace")[-1800:]
            except Exception:
                command_tail = ""
            if command_tail.strip():
                emit({"type": "visual_test_log", "level": "info",
                      "message": "App output (tail):\n" + command_tail.strip()[-1200:]})

        pending = []
        for shot in shots:
            if shot["blank"]:
                shot["description"] = "The screenshot appears blank or nearly empty."
            else:
                pending.append(shot)
        selected, skipped = _select_vision_shots(pending)
        if skipped:
            unselected = [s for s in pending if id(s) not in {id(x) for x in selected}]
            message = ("Vision review is capped at %d screenshots per run; %d screenshot(s) were "
                       "not described (%s)."
                       % (MAX_VISION_SHOTS, skipped,
                          ", ".join(s["rel"] for s in unselected)[:300]))
            warnings.append(message)
            emit({"type": "visual_test_log", "level": "info", "message": "Warning: " + message})
        if selected:
            emit({"type": "visual_test_log", "level": "info",
                  "message": "Analyzing %d screenshot(s) with vision…" % len(selected)})
            # Reviews run in parallel; events are emitted from this thread only, in shot order.
            with ThreadPoolExecutor(max_workers=min(4, len(selected))) as pool:
                futures = [pool.submit(_describe, folder, s["rel"], s.get("context", ""))
                           for s in selected]
                for shot, future in zip(selected, futures):
                    try:
                        shot["description"] = future.result()
                    except Exception:
                        shot["description"] = ""
                    if shot["description"]:
                        emit({"type": "visual_test_log", "level": "info",
                              "message": "Vision review for %s:\n%s"
                                         % (shot["caption"], shot["description"])})
    except BrokenPipeError:
        pass
    except Exception as e:
        errors.append("Visual test error: %s" % e)
        emit({"type": "visual_test_log", "level": "error",
              "message": "Visual test error: %s" % e})
    finally:
        _stop_command(proc)
        if log_file is not None:
            try:
                log_file.close()
            except Exception:
                pass

    if visual_cmd_run_id:
        try:
            _vt_output = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
            if not _vt_output and errors:
                _vt_output = "\n".join(errors)
            command_runs.finish_external_command(
                visual_cmd_run_id, _vt_output,
                status=("succeeded" if not errors else "failed"),
                returncode=(0 if not errors else 1),
            )
        except Exception:
            pass
    ok = bool(shots) and not errors
    summary_parts = ["Visual test: " + title]
    if driver_name:
        summary_parts.append("Web pages were driven interactively (%s driver, viewport %dx%d): "
                             "scrolled segment by segment, %s." % (
                                 driver_name, browser_driver.VIEWPORT[0], browser_driver.VIEWPORT[1],
                                 ", ".join(filter(None, [
                                     "scripted steps run on the first URL" if steps else "",
                                     "menus/tabs/dialog triggers auto-explored" if explore else "",
                                 ])) or "no interactions requested"))
    summary_parts.extend(page_lines)
    if shots:
        summary_parts.append("Screenshots saved under %s (%d):" % (
            str(out_dir.relative_to(Path(folder).resolve())), len(shots)))
        for shot in shots:
            line = "- %s — %s (%dx%d)%s" % (shot["rel"], shot["caption"], shot["width"],
                                            shot["height"], " [blank]" if shot["blank"] else "")
            if shot.get("description"):
                line += "\n  " + shot["description"].replace("\n", "\n  ")
            summary_parts.append(line)
    if errors:
        summary_parts.append("Problems to fix:\n- " + "\n- ".join(errors))
    if warnings:
        summary_parts.append("Warnings:\n- " + "\n- ".join(warnings))
    if command_tail.strip():
        summary_parts.append("App output (tail):\n" + command_tail.strip()[-1200:])
    summary_parts.append(
        "The screenshots are shown live in the app and saved in the conversation. Review the "
        "descriptions, interaction results, console/network problems and timings for "
        "functionality, performance, professional appearance and usability; fix any issues and "
        "run visual_test again before finalizing."
    )
    summary = "\n".join(summary_parts)
    if visual_cmd_run_id:
        try:
            _vt_meta = command_runs.last_record()
            if _vt_meta and _vt_meta.get("id") == visual_cmd_run_id:
                summary += command_runs.result_note(_vt_meta)
        except Exception:
            pass
    emit({"type": "visual_test_end", "ok": ok, "screenshots": shots, "summary": summary,
          "errors": errors, "warnings": warnings, "folder": str(Path(folder).resolve()),
          "title": title})
    return summary
