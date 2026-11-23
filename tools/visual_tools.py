# -*- coding: utf-8 -*-
"""Visual testing for web and desktop apps.

Screenshots are captured with a locally installed Chrome/Edge in headless mode (web) or the
system screen (desktop), saved inside the working folder, described with the vision model, and
streamed to the UI as SSE events. Every dependency is optional/soft: if no browser or screen
capture is available the tool returns a clear explanation instead of crashing.
"""
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

from tools import vision_tools

MAX_URLS = 8
DEFAULT_WAIT = 2.0
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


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


def _describe(folder, rel_path):
    """Ask Flash to describe the screenshot; best-effort (empty string on failure)."""
    try:
        text = vision_tools.tool_vision_read(folder, {
            "path": rel_path,
            "question": (
                "You are reviewing an application screenshot. Describe what is visible. "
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


def run_visual_test(args, folder, emit):
    """Run a visual test and stream events; returns a plain-text summary for the agent."""
    title = str(args.get("title") or "Visual test").strip()[:120]
    command = str(args.get("command") or "").strip()
    desktop = bool(args.get("desktop"))
    wait_seconds = args.get("wait_seconds")
    try:
        wait_seconds = max(0.5, float(wait_seconds if wait_seconds is not None else DEFAULT_WAIT))
    except (TypeError, ValueError):
        wait_seconds = DEFAULT_WAIT
    urls = args.get("urls") or []
    if isinstance(urls, str):
        urls = [urls]
    single = str(args.get("url") or "").strip()
    if single:
        urls = [single] + list(urls)
    urls = [str(u).strip() for u in urls if str(u).strip()][:MAX_URLS]

    out_dir = Path(folder).resolve() / ".visual_tests" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    emit({"type": "visual_test_start", "title": title, "command": command,
          "desktop": desktop, "urls": urls, "folder": str(Path(folder).resolve())})
    emit({"type": "visual_test_log", "level": "info",
          "message": "Visual test started: " + title})

    shots = []
    errors = []
    proc = None
    log_file = None
    log_path = out_dir / "command.log"
    try:
        if command:
            emit({"type": "visual_test_log", "level": "info",
                  "message": "Starting app: " + command})
            log_file = open(log_path, "w", encoding="utf-8", errors="replace")
            proc = _start_command(command, folder, log_file)
            emit({"type": "visual_test_log", "level": "info",
                  "message": "Waiting %.1fs for the app to start…" % wait_seconds})
            time.sleep(wait_seconds)

        browser = _find_browser()
        if urls and not browser:
            errors.append("No Chrome/Edge installation found for web screenshots.")
            emit({"type": "visual_test_log", "level": "error",
                  "message": "No Chrome/Edge found; cannot capture web pages."})
        for idx, url in enumerate(urls):
            if not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", url):
                url = "http://" + url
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

        for shot in shots:
            if shot["blank"]:
                shot["description"] = "The screenshot appears blank or nearly empty."
                continue
            emit({"type": "visual_test_log", "level": "info",
                  "message": "Analyzing screenshot with vision: " + shot["caption"]})
            shot["description"] = _describe(folder, shot["rel"])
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

    ok = bool(shots) and not errors
    summary_parts = ["Visual test: " + title]
    if shots:
        summary_parts.append("Screenshots saved under %s (%d):" % (
            str(out_dir.relative_to(Path(folder).resolve())), len(shots)))
        for shot in shots:
            line = "- %s (%dx%d)%s" % (shot["rel"], shot["width"], shot["height"],
                                       " [blank]" if shot["blank"] else "")
            if shot.get("description"):
                line += "\n  " + shot["description"].replace("\n", "\n  ")
            summary_parts.append(line)
    if errors:
        summary_parts.append("Warnings:\n- " + "\n- ".join(errors))
    if command_tail.strip():
        summary_parts.append("App output (tail):\n" + command_tail.strip()[-1200:])
    summary_parts.append(
        "The screenshots are shown live in the app and saved in the conversation. Review the "
        "descriptions for functionality, professional appearance and usability; fix any issues and "
        "run visual_test again before finalizing."
    )
    summary = "\n".join(summary_parts)
    emit({"type": "visual_test_end", "ok": ok, "screenshots": shots, "summary": summary,
          "errors": errors, "folder": str(Path(folder).resolve()),
          "title": title})
    return summary
