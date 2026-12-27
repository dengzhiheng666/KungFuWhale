#!/usr/bin/env node
/* Deterministic local HTML/CSS/GSAP frame renderer. No network, no model code shortcuts.
 * Usage: node video_web_render.cjs --html <doc> --out <mp4> --frames-dir <dir> --width 1920 --height 864 --fps 30 --duration 12 --ffmpeg <ffmpeg.exe> [--custom 1]
 */
"use strict";
const fs = require("fs");
const path = require("path");
const os = require("os");
const { spawnSync } = require("child_process");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright-core");

function arg(name, fallback) {
  const i = process.argv.indexOf("--" + name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : fallback;
}
function findChrome() {
  if (process.env.KFW_CHROME && fs.existsSync(process.env.KFW_CHROME)) return process.env.KFW_CHROME;
  const base = path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), "AppData", "Local"), "ms-playwright");
  if (fs.existsSync(base)) {
    const dirs = fs.readdirSync(base).filter(x => /^chromium-\d+$/.test(x)).sort().reverse();
    for (const d of dirs) {
      for (const rel of ["chrome-win64/chrome.exe", "chrome-win/chrome.exe"]) {
        const p = path.join(base, d, rel);
        if (fs.existsSync(p)) return p;
      }
    }
  }
  for (const p of [
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
  ]) if (fs.existsSync(p)) return p;
  return null;
}
function fail(message) {
  process.stdout.write("KFW_HTML_ERROR " + JSON.stringify({message: String(message).slice(0, 3000)}) + "\n");
  process.exit(1);
}
(async () => {
  const started = Date.now();
  try {
    const htmlPath = path.resolve(arg("html", ""));
    const outPath = path.resolve(arg("out", ""));
    const framesDir = path.resolve(arg("frames-dir", path.join(os.tmpdir(), "kfw-web-frames")));
    const ffmpeg = arg("ffmpeg", "ffmpeg");
    const width = Number(arg("width", "1920")), height = Number(arg("height", "1080"));
    const fps = Number(arg("fps", "30")), duration = Number(arg("duration", "1"));
    const custom = arg("custom", "0") === "1";
    if (!fs.existsSync(htmlPath) || !Number.isFinite(width) || !Number.isFinite(height) || !Number.isFinite(fps) || !Number.isFinite(duration) || duration <= 0) throw new Error("Invalid renderer arguments.");
    const exe = findChrome();
    if (!exe) throw new Error("No local Chromium/Chrome runtime found. Run `npx playwright install chromium` or set KFW_CHROME.");
    fs.mkdirSync(framesDir, {recursive: true});
    for (const f of fs.readdirSync(framesDir)) if (/^f_\d+\.png$/.test(f)) fs.unlinkSync(path.join(framesDir, f));
    const browser = await chromium.launch({executablePath: exe, headless: true, args: ["--hide-scrollbars", "--force-color-profile=srgb", "--disable-dev-shm-usage", "--font-render-hinting=none"]});
    let pageErrors = [];
    try {
      const context = await browser.newContext({viewport: {width, height}, deviceScaleFactor: 1, offline: true, javaScriptEnabled: true});
      const mainUrl = pathToFileURL(htmlPath).href;
      // Structured documents are entirely inline. Optional custom HTML is forbidden from loading network/local resources.
      await context.route("**/*", route => {
        const u = route.request().url();
        if (u === mainUrl || u.startsWith("data:") || u.startsWith("blob:")) route.continue().catch(() => {});
        else route.abort().catch(() => {});
      });
      const page = await context.newPage();
      page.on("pageerror", e => pageErrors.push(String(e && e.message || e)));
      await page.goto(mainUrl, {waitUntil: "load", timeout: 40000});
      await page.waitForFunction(() => window.__ready === true && typeof window.__seek === "function", null, {timeout: custom ? 25000 : 30000});
      await page.evaluate(() => document.fonts && document.fonts.ready ? document.fonts.ready.then(() => true) : true);
      const frameCount = Math.max(1, Math.round(duration * fps));
      for (let i = 0; i < frameCount; i++) {
        const t = i / fps;
        await page.evaluate(tt => window.__seek(tt), t);
        const buf = await page.screenshot({type: "png", clip: {x: 0, y: 0, width, height}});
        fs.writeFileSync(path.join(framesDir, "f_" + String(i + 1).padStart(5, "0") + ".png"), buf);
        if (i === 0 || i === frameCount - 1 || i % Math.max(1, Math.floor(fps * 2)) === 0) process.stderr.write(`frame ${i + 1}/${frameCount}\n`);
      }
      if (pageErrors.length) throw new Error("Page JavaScript errors: " + pageErrors.slice(0, 4).join(" | "));
      fs.mkdirSync(path.dirname(outPath), {recursive: true});
      try { fs.unlinkSync(outPath); } catch (_) {}
      const enc = spawnSync(ffmpeg, ["-hide_banner", "-loglevel", "error", "-y", "-framerate", String(fps), "-start_number", "1", "-i", path.join(framesDir, "f_%05d.png"), "-frames:v", String(frameCount), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", String(fps), "-movflags", "+faststart", "-an", outPath], {encoding: "utf8", timeout: 300000});
      if (enc.status !== 0 || !fs.existsSync(outPath) || fs.statSync(outPath).size < 500) throw new Error("FFmpeg frame encode failed: " + String(enc.stderr || "").slice(-900));
      process.stdout.write("KFW_HTML_RESULT " + JSON.stringify({ok: true, engine: "html-css-gsap-playwright", width, height, fps, duration, frame_count: frameCount, render_seconds: Math.round((Date.now() - started) / 100) / 10, chrome: path.basename(exe), mode: custom ? "custom-sandboxed" : "structured", bytes: fs.statSync(outPath).size}) + "\n");
    } finally {
      await browser.close().catch(() => {});
    }
  } catch (err) {
    fail(err && err.stack || err);
  }
})();
