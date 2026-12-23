# BestDownloader — Product Truth

## What it is
Windows desktop app to download video/audio/playlists (YouTube, TikTok, Facebook,
Instagram) at the best available quality, with optional H.265 compression and ZIP
archiving. Arabic-first (RTL) UI with English support.

## Who it's for
Non-technical users who just want to paste a link and get a file. They will not
read manuals, fix paths, or install runtimes.

## Primary task (the only one that matters)
Paste a link → pick quality → download finishes → file is findable and playable.

## Success looks like
- Single `BestDownloader.exe` copied anywhere works with zero setup.
- First paint < 2s after unpack on a typical machine; no blank window ever.
- A first-time user completes a download without asking for help.
- Failures explain themselves in Arabic and offer one clear next action (retry).

## Non-goals
- No account system, no cloud sync, no browser extension.
- No bundled Python/Node on the target machine; no admin rights.
- No light theme in v3.0 (dark only; tokens must allow it later).

## Constraints (hard)
- Windows 10/11 x64 only. WebView2 Evergreen Runtime may be absent → handled, not assumed.
- Downloads go to the user's Downloads folder by default; never a hardcoded drive.
- Portable mode: settings/data live beside the exe when writable, else `%LOCALAPPDATA%\BestDownloader`.
- Offline UI: fonts/icons vendored; internet only for the download itself and optional update check.

## Brand commitments
- Name is exactly **BestDownloader** everywhere user-visible.
- Arabic default, RTL-first layout, Cairo for Arabic + Inter for Latin, JetBrains Mono for numbers.
