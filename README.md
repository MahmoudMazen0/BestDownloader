# BestDownloader - Fast & Smart Compressed Media Downloader

تطبيق ويندوز مكتبي لتنزيل الفيديو والصوت وقوائم التشغيل (YouTube, TikTok, Facebook, Instagram)
بأعلى جودة، مع ضغط H.265 وأرشفة ZIP وإدارة طابور لحظية — عربي/إنجليزي.

Windows desktop app for downloading video/audio/playlists in top quality,
with H.265 compression, ZIP archiving and a live queue — Arabic/English.

## التشغيل من السورس (Run from source)

```powershell
pip install bottle pywebview pystray pillow yt-dlp imageio-ffmpeg
python main.py
```

## البناء (Build)

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1 -Version 2.6.0
```

الناتج: `dist\BestDownloader-v2.6.0.exe` (ملف واحد، لا يحتاج تثبيت).
المتطلب الوحيد على جهاز المستلم: Microsoft Edge WebView2 Runtime.

## فحص التحديثات (Update check)

يقارن التطبيق نسخته مع `version.json` المنشور:

```json
{"version": "2.7.0", "url": "https://رابط-النسخة", "notes": "ملاحظات"}
```

اضبط الرابط في `backend_server.py` (`UPDATE_CHECK_URL`) أو عبر متغير البيئة
`BESTDOWNLOADER_UPDATE_URL`. القيمة الافتراضية تشير لملف `version.json`
في هذا المستودع.

## البنية (Architecture)

انظر `ARCHITECTURE.md`، وسجل الإصدارات في `CHANGELOG.md`.
