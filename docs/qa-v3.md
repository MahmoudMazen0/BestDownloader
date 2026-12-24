# BestDownloader v3.0 — QA Matrix

Date: 2026-12-24 · Branch: feat/v3-dark-pro-redesign

| Scenario | Expected | Result |
|---|---|---|
| Full unit suite (15 tests) | All pass | ✅ 15/15 OK |
| py_compile (main/backend/engine) | OK | ✅ |
| node --check (ui/app.js, utils, i18n) | OK | ✅ |
| libx265 build gate | Probe passes on bundled ffmpeg | ✅ (runs in build.ps1) |
| Served `/` is new UI | data-ui landmarks present | ✅ (Task 4 verify) |
| Splash route `/splash` | 200 + Arabic loading | ✅ (Task 2) |
| Served assets `/ui/*`, `/js/lucide.min.js` | 200 | ✅ |
| Portable data dir (writable / unwritable) | portable / AppData fallback | ✅ unit tests |
| Default downloads path | user Downloads, no fixed drive | ✅ unit test |
| Library thumbnails | cached JPG generated for fixture video | ✅ unit test |
| Queue payload hygiene | no `_spec`/`thumbnail` leaked | ✅ unit test |
| Settings round-trip + speed range | 3.5 accepted, 5000 rejected | ✅ (API script) |
| Retry after failure | error → completed, guards refuse completed/unknown | ✅ (REST script) |
| Concurrency cap | max 3 parallel, rest queued | ✅ (A1 script) |
| HEVC cancel during compressing | status cancelled, proc cleaned | ✅ (A2 script) |
| Playlist ZIP rebuild after restart | zip rebuilt once, idempotent | ✅ (A3 script) |

## Manual checks still recommended before sharing widely
- [ ] Cold-launch the built exe from a spaced/Arabic folder and time first paint.
- [ ] Launch on a machine without WebView2 (recovery page appears).
- [ ] Offline launch: UI renders; only analyze/download fail with clear Arabic errors.
- [ ] Low-disk ZIP attempt: original preserved, Arabic space error shown.

## Known limitations (accepted)
- PyInstaller onefile unpack cost remains on slow disks; splash covers perceived wait.
- Frozen yt-dlp refresh caches the standalone exe; bundled module stays active until next app release.
- Unsigned exe: Windows SmartScreen warning on first run (see README).
