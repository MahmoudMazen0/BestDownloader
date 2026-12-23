# BestDownloader v3.0 — Dark Pro Redesign (Design Spec)

**Mode:** Operate (task tool). Familiarity beats novelty; the tool disappears into the task.

## Intent
Replace the current visual world 100% while preserving product truth (features,
endpoints, data files). One primary task: paste → analyze → download → find file.

## Design direction (chosen by user): "Dark Pro" (Linear/Raycast-inspired)
Pinterest-board references: dark dashboard UI, glassmorphism app UI, music-player UI
(search: `pinterest.com/search/pins/?q=dark+ui+dashboard`). Pinterest renders via JS,
so references were taken as trend categories, not scraped pins.

## Visual system (tokens)
- Surfaces: bg `#0A0A0F`, panel `#101018`, raised `#16161F`, border `#FFFFFF14` (white 8%).
- Text: primary `#F4F4F5`, secondary `#A1A1AA`, muted `#71717A`.
- Accent (primary actions/selection/state only): gradient cyan `#22D3EE` → violet `#8B5CF6`.
- Semantic: success `#34D399`, warning `#FBBF24`, danger `#F87171`, info `#38BDF8`.
- Type: Cairo (Arabic) + Inter (Latin), JetBrains Mono for numbers/speeds. Fixed rem scale 1.125–1.2, no fluid clamp in UI.
- Radius: 12px controls, 16px cards, 999px pills. Sidebar surface one step cooler/warmer than content.
- Elevation: 1px borders + soft shadows; no heavy blur (performance on WebView2).

## Layout (single-window task flow)
```
┌────────┬────────────────────────────────────────────┐
│ brand  │  URL bar (auto-focus, Paste btn, Analyze)  │
│ nav    │  Result card (thumb, title, meta)          │
│ ───    │  Format chips: مرئي [1080|720|480] صوت...  │
│ queue▸ │  [Download primary] (HEVC/ZIP toggles row) │
│ library│  ── Queue drawer (bottom, collapsible) ──  │
│ sett.  │  Progress bars, ETA, retry/cancel          │
│ disk   │                                            │
└────────┴────────────────────────────────────────────┘
```
- Playlist result swaps the format section for a selectable list (search/range/quality) inline — no separate tab hop.
- Library: thumbnail grid (real thumbs via ffmpeg), filters الكل/فيديو/صوت/أرشيف, search.
- Settings: inline panel (not modal-first): path, speed limit (optional, default unlimited), language, engine + app update status.

## Components & states (Operate rules)
Every interactive element: default, hover, focus-visible ring, active, disabled, loading (skeleton, not center spinner), error.
Empty states teach: "الصق رابط فيديو للبدء — Ctrl+V يلصق ويحلل تلقائياً".
Queue items always show: state label, progress, speed/ETA, cancel or retry as applicable.

## Motion (emil-design-eng rules)
- Only `transform`/`opacity`; CSS transitions for dynamic UI (never keyframes for rapidly-triggered items).
- `--ease-out: cubic-bezier(0.23,1,0.32,1)`; enter = ease-out, exit faster than enter.
- Durations: button press 100–160ms, tooltips/popovers 125–200ms, selects 150–250ms; drawers/toasts up to 400ms. UI < 300ms.
- Buttons: `:active { transform: scale(0.97) }` with 160ms ease-out. Nothing enters from `scale(0)` (min 0.95 + opacity).
- No animation on keyboard-initiated actions (paste-analyze, shortcuts). Respect `prefers-reduced-motion` (keep opacity/color, drop movement).
- Hover animations gated by `@media (hover:hover) and (pointer:fine)`.

## Technical architecture (portability-first)
Stack unchanged and proven: Python + PyWebView (Edge Chromium) + Bottle (loopback, per-process token) + yt-dlp + ffmpeg. Rebuilt modular:
- `main.py` — splash-first launch (<1s to first paint): splash window → backend ready → main window; WebView2 check with Arabic recovery page instead of blank.
- `engine/` services: downloader (lazy yt-dlp import, continuedl, semaphore=3, ratelimit), compressor (killable ffmpeg Popen), zipper (space check + delete-after), playlists (persisted trackers), library (mtime sort + thumbnails), updater (yt-dlp cache self-refresh + app version check vs GitHub `version.json`), settings store (portable-vs-AppData resolution).
- `backend_server.py` — thin API layer only; SSE diff-based.
- `ui/` — new design system (tokens/components) + components; all strings via i18n, all dynamic text escaped.

Packaging: PyInstaller onefile `BestDownloader.exe`; ffmpeg build verified to contain libx265 at build time (build fails otherwise); fonts/icons vendored (no CDN dependency for UI); download default = Windows Downloads; no admin, no PATH, no fixed drive.

## Goals / Non-goals / Anti-goals
Goals: instant first paint, zero-setup portability, one-screen task flow, Arabic clarity.
Non-goals: light theme, accounts, extensions, cross-platform.
Anti-goals: decorative motion, modal-first settings, hiding the process in tray without a visible hint, blank window on any failure.

## Approaches considered
1. **Dark Pro on current stack (chosen)** — lowest risk, reuses hardened backend/SSE/token, feels pro.
2. Media-First (Spotify-like) — friendlier, weaker as a pro tool, big thumbnails slow library.
3. Glass Bento (Pinterest glass) — prettiest, heaviest blur cost on WebView2, less scannable.
Rejected: full rewrite (Tauri/Flutter) — weeks of risk for no user-visible gain over (1); WebView2 dependency remains either way.

## Builder latitude
Exact component file split, icon choices, and micro-copy wording (within Arabic clarity rules) are the builder's calls; token values, layout regions, motion rules, and packaging constraints above are fixed.
