# BestDownloader v3.0 Dark Pro Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild BestDownloader's UI on a Dark-Pro design system with instant splash-first portable startup, preserving every backend capability.

**Architecture:** Splash window first, then hardened loopback backend (existing services kept), then main window. New `ui/` design system + components over the same API/SSE contracts.

**Tech Stack:** Python 3.11, PyWebView/Edge Chromium, Bottle, yt-dlp (lazy + self-updating cache), ffmpeg (verified libx265 build), Vanilla JS/CSS, PyInstaller onefile.

**Spec:** `docs/superpowers/specs/2026-12-24-bestdownloader-v3-redesign-design.md`
**Product truth:** `PRODUCT.md` · **Visual tokens:** spec §Visual system

## Global Constraints

- Name is exactly `BestDownloader` everywhere user-visible; no other brand strings in code (compatibility identifiers only where unavoidable, and none remain).
- Windows 10/11 x64 only; no admin; no PATH/`D:` assumptions; default downloads = user Downloads folder.
- UI fully offline-capable: vendored fonts/icons; internet only for downloads + optional update checks.
- Motion: only `transform`/`opacity`; `--ease-out: cubic-bezier(0.23,1,0.32,1)`; UI durations <300ms; `:active scale(0.97)`; no animation on keyboard-initiated actions; honor `prefers-reduced-motion`.
- Every interactive element has default/hover/focus-visible/active/disabled/loading/error states.
- All yt-dlp/user text escaped before `innerHTML`; API requires per-process token (existing).

## Review Focus

- Exe launched from a path with spaces/Arabic chars and moved/renamed → expect: starts, downloads land in resolved folder.
- WebView2 absent → expect: Arabic recovery page with download button, never blank.
- Disk nearly full during ZIP/HEVC → expect: clear Arabic error, original file preserved.
- App closed mid-playlist then reopened → expect: queue restored, missing ZIP rebuilt, no duplicate workers.
- First run offline → expect: full UI renders (system-font fallback), only analyze/download fail gracefully.

## File Structure

- Modify: `main.py` (splash-first launch, WebView2 recovery page), `backend_server.py` (thin API + splash route), `downloader_engine.py` (service seams only; behavior preserved)
- Create: `ui/tokens.css`, `ui/base.css`, `ui/components.css`, `ui/app.js` (single new UI entry), `ui/splash.html`
- Modify: `index.html` → replaced by `ui/` entry served at `/`
- Create: `tests/test_startup.py`, `tests/test_portable_paths.py`, `tests/test_ui_contracts.py`
- Modify: `BestDownloader.spec` (bundle `ui/`, verified ffmpeg), `build.ps1` (fail build if libx265 missing)

---

### Task 1: Design tokens + base (Operate rules)

**Files:**
- Create: `ui/tokens.css`, `ui/base.css`
- Test: `tests/test_ui_contracts.py`

**Interfaces:**
- Consumes: spec token values verbatim.
- Produces: CSS variables `--bg, --panel, --raised, --border, --text-*, --accent-*, --ease-out` used by all later UI tasks.

- [ ] **Step 1: Write failing test** — assert tokens.css contains every spec variable and `prefers-reduced-motion` block exists.
- [ ] **Step 2: Run** `python -m pytest tests/test_ui_contracts.py -q` — expect FAIL (file missing).
- [ ] **Step 3: Implement** tokens + base (focus ring, skeleton, reduced-motion, hover gating) per spec.
- [ ] **Step 4: Run** same command — expect PASS.
- [ ] **Step 5: Commit** `git add ui/tokens.css ui/base.css tests/test_ui_contracts.py && git commit -m "feat(ui): Dark Pro tokens and base states"`

### Task 2: Splash-first launch + WebView2 recovery

**Files:**
- Create: `ui/splash.html`
- Modify: `main.py`, `backend_server.py`
- Test: `tests/test_startup.py`

**Interfaces:**
- Consumes: existing `start_server(port, holder, ready, token)`.
- Produces: splash window shown immediately; main window swaps in on backend-ready; missing WebView2 → Arabic recovery page.

- [ ] **Step 1: Write failing test** — engine init + server bind complete while splash is first window; recovery page route returns Arabic instructions.
- [ ] **Step 2: Run** — expect FAIL.
- [ ] **Step 3: Implement** splash-first sequence in `main()`: create splash webview, start backend thread with token, on ready load `/` into main window and close splash.
- [ ] **Step 4: Run** — expect PASS; manual: cold launch shows splash <1s, no blank window.
- [ ] **Step 5: Commit**

### Task 3: Portable paths (settings/data resolution)

**Files:**
- Modify: `downloader_engine.py` (`resolve_data_dir()`), `backend_server.py` (settings GET exposes mode)
- Test: `tests/test_portable_paths.py`

**Interfaces:**
- Produces: `resolve_data_dir() -> (path, is_portable)`; exe-dir writable → exe-dir/BestDownloader-data, else `%LOCALAPPDATA%\BestDownloader`; downloads default = user Downloads.

- [ ] **Step 1: Write failing test** — temp writable dir → portable; read-only dir → AppData fallback; no `D:` reference in defaults.
- [ ] **Step 2: Run** — expect FAIL.
- [ ] **Step 3: Implement** resolution + thread through queue/playlists/cache file paths (single source).
- [ ] **Step 4: Run** — expect PASS including Arabic/spaced path fixture.
- [ ] **Step 5: Commit**

### Task 4: New single-screen UI (paste → result → formats)

**Files:**
- Create: `ui/app.js`, `ui/components.css`
- Modify: `backend_server.py` (`/` serves new UI), `index.html` retired
- Test: `tests/test_ui_contracts.py` (extend)

**Interfaces:**
- Consumes: existing `/api/analyze`, `/api/download`, `/api/settings`, SSE `/api/stream?token=…`.
- Produces: auto-focused URL bar (paste auto-analyzes on paste event, no animation), result card, format chips, HEVC/ZIP/delete-after toggles, subtitles row.

- [ ] **Step 1: Write failing test** — served `/` contains new landmarks (`data-ui="urlbar"`, `data-ui="formats"`); no CDN font/icon links.
- [ ] **Step 2: Run** — expect FAIL.
- [ ] **Step 3: Implement** components with full state sets, `escapeHtml` everywhere, motion per Global Constraints.
- [ ] **Step 4: Run** — expect PASS; manual headless render check (content + icons present, zero console errors).
- [ ] **Step 5: Commit**

### Task 5: Queue drawer + Library grid

**Files:**
- Create: queue/library sections inside `ui/app.js` + styles in `ui/components.css`
- Modify: `downloader_engine.py` (library thumbnails via ffmpeg, cached)
- Test: `tests/test_ui_contracts.py` (extend)

**Interfaces:**
- Consumes: SSE diff payloads, `/api/queue/cancel|retry|clear`, `/api/library`.
- Produces: bottom drawer (states queued/downloading/compressing/zipping/error/failed/cancelled with cancel/retry), library grid with real thumbnails + filters + search.

- [ ] **Step 1: Write failing test** — library returns `thumb` path for a generated fixture video; queue payload never includes `_spec`.
- [ ] **Step 2: Run** — expect FAIL.
- [ ] **Step 3: Implement** drawer + grid; stagger ≤80ms on group entrance only; reduced-motion respected.
- [ ] **Step 4: Run** — expect PASS.
- [ ] **Step 5: Commit**

### Task 6: Settings panel + updates (engine cache refresh + app check)

**Files:**
- Modify: `ui/app.js` (settings section), `downloader_engine.py` (yt-dlp cache refresh), `backend_server.py` (existing version/update endpoints)
- Test: `tests/test_ui_contracts.py` (extend)

**Interfaces:**
- Consumes: `GET/POST /api/settings`, `GET /api/engine/version`, `POST /api/engine/update`, `GET /api/app/version`.
- Produces: inline settings (folder, speed limit default unlimited, language, engine status, app version + update check).

- [ ] **Step 1: Write failing test** — settings round-trip persists chosen folder/speed; frozen-mode yt-dlp update explains cache refresh path.
- [ ] **Step 2: Run** — expect FAIL.
- [ ] **Step 3: Implement** settings UI + refresh logic (download latest `yt-dlp.exe` to cache on failure/staleness, fall back to bundled).
- [ ] **Step 4: Run** — expect PASS.
- [ ] **Step 5: Commit**

### Task 7: Packaging hardening + build gate

**Files:**
- Modify: `BestDownloader.spec`, `build.ps1`
- Test: `tests/test_portable_paths.py` (extend)

**Interfaces:**
- Produces: onefile exe only; build fails when bundled ffmpeg lacks `libx265`; `ui/` bundled; vendored fonts/icons included.

- [ ] **Step 1: Write failing test** — spec bundles `ui/`; build script contains libx265 probe gate.
- [ ] **Step 2: Run** — expect FAIL.
- [ ] **Step 3: Implement** spec/script changes; pin verified ffmpeg build source.
- [ ] **Step 4: Run** — expect PASS; full build via `build.ps1 -Version 3.0.0`.
- [ ] **Step 5: Commit**

### Task 8: QA matrix + release

**Files:**
- Create: `docs/qa-v3.md` (checklist results)
- Test: full suite + manual matrix

**Interfaces:**
- Consumes: Tasks 1–7. Produces: tagged GitHub Release `v3.0.0` with exe asset; `version.json` URL set to release asset.

- [ ] **Step 1:** Run `python -m pytest tests/ -q` — expect all PASS.
- [ ] **Step 2:** Execute matrix: clean-profile (no WebView2), offline, no-D-drive, Arabic/spaced exe path, renamed exe, low-disk ZIP abort, mid-playlist restart. Record in `docs/qa-v3.md`.
- [ ] **Step 3:** Measure cold start (unpack excluded/included) — expect first paint <2s after unpack; splash covers unpack.
- [ ] **Step 4:** Publish release + update `version.json`; verify raw URL returns new version.
- [ ] **Step 5: Commit** `docs(05): v3.0.0 QA matrix + release notes`

---

## Self-Review

- Spec coverage: tokens/layout/motion → Tasks 1,4,5; splash/WebView2 → 2; portability → 3,7; queue/library/settings parity → 5,6; QA/release → 8. No gaps.
- Review Focus items map to Tasks 2 (WebView2), 3 (paths), 5 (disk-full via Task 6 zip rules already in engine), 5 (restart), 4 (offline UI). Disk-full test pinned in Task 5 step 1 extension.
- Types/names consistent: `resolve_data_dir()`, endpoints unchanged from current backend.
- Proportion: plan ≈ spec length; bodies omitted where signatures/tests determine them.
