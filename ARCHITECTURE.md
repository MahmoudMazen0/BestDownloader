# BestDownloader - وثيقة البنية المعمارية (Architecture Documentation)

## 1. نظرة عامة (System Overview)
**BestDownloader** هو تطبيق مكتبي متكامل فائق السرعة والأداء مصمم لتنزيل ومعالجة وضغط مقاطع الفيديو والقوائم الصوتية وقوائم التشغيل من مختلف المنصات (مثل YouTube, TikTok, Facebook, Instagram) بأعلى درجات الكفاءة.

يعتمد النظام على بنية هجينة تجمع بين:
- **واجهة مستخدم حديثة وسريعة (Modern UI):** مبنية بـ HTML5 / Modern CSS / Vanilla JavaScript بدون أطر عمل ثقيلة لضمان استجابة لحظية وخفة استهلاك الذاكرة.
- **إطار عرض أصلي (Native WebView):** يستخدم `PyWebView` للارتباط بمحرك Edge Chromium (WebView2) المدمج في ويندوز.
- **خادم داخلي متعدد المسارات (Multithreaded Local Server):** مبني عبر `Bottle` مع `ThreadingMixIn WSGIServer` للتواصل اللحظي عبر Server-Sent Events (SSE).
- **محرك تنزيل ومعالجة وسائط متقدم (Media Processing Pipeline):** مدعوم بـ `yt-dlp` و `FFmpeg (HEVC/H.265)` مع خوارزميات تجاوز خنق السرعة والأرشفة التلقائية بـ `zipfile`.

---

## 2. مخطط تدفق البيانات (Data Flow Architecture)

```mermaid
flowchart TD
    User([المستخدم]) -->|لصق الرابط واختيار الجودة والضغط| UI[واجهة المستخدم - HTML/JS/CSS]
    UI -->|REST + X-App-Token لكل عملية| BottleServer[خادم Bottle المحلي]
    BottleServer -->|طابور بحد 3 مهام متوازية وحالات queued| Engine[Downloader Engine]
    Engine -->|استخراج التدفقات وتنزيل فائق السرعة مع استئناف| YTDLP[محرك yt-dlp]
    YTDLP -->|بث مباشر للملفات| Disk[التخزين المحلي - القرص الصلب]
    
    Engine -->|إذا تم اختيار الضغط الاحترافي| FFmpeg[FFmpeg Encoder libx265]
    FFmpeg -->|تقليل الحجم 30-50% بنفس الجودة| Disk
    
    Engine -->|إذا تم اختيار أرشفة ZIP| ZipModule[محرك الأرشفة zipfile]
    ZipModule -->|توليد ملف .zip منظم| Disk
    
    Engine -.->|بث تفاضلي للحالة كل تغير + heartbeat| SSEStream[Server-Sent Events /api/stream]
    SSEStream -.->|تحديث فوري لواجهة المستخدم| UI
    Engine -->|إشعار نجاح في الويندوز| WinToast[Windows Toast Notifications]
```

---

## 3. المكونات الأساسية وتفاصيلها التقنية

### 3.1 طبقة الواجهة الأمامية (Frontend Layer)
- **`index.html`**: الهيكل الأساسي للبرنامج، يحتوي على الحاوية التفاعلية والشريط الجانبي ولوحات التحكم.
- **`js/state.js`**: يدير الحالة المركزية للتطبيق (Single Source of Truth) ويستمع لتدفق SSE عبر `EventSource` لتحديث السرعة والقرص والطابور بدون Polling.
- **`js/i18n.js`**: نظام التدويل متعدد اللغات (دعم كامل للعربية والإنجليزية) وحفظ التفضيل في `localStorage`.
- **`js/components/`**:
  - `analyzer.js`: فحص الروابط الذكي والتفريق التلقائي بين الفيديو الفردي وقوائم التشغيل.
  - `mediaMatrix.js`: شبكة بطاقات الجودة وخيارات الصوت والترجمة وخيارات الضغط الاحترافي (H.265 و ZIP).
  - `playlistHub.js`: مركز تحكم البلايليست (البحث، الفلترة، تحديد النطاق، والتحميل الجماعي المرمز).
  - `queueManager.js`: إدارة الطابور مع حساب دقيق للوقت المتبقي (`formatETA`) وحالات الضغط والأرشفة.
  - `library.js`: مستكشف الملفات المحملة مع البحث والفحص التكراري للمجلدات الفرعية.

### 3.2 طبقة الخادم المحلي (Backend Server)
- **الملف:** `backend_server.py`
- يعتمد على خادم WSGI متعدد الخيوط `ThreadingWSGIServer` لخدمة اتصالات SSE المتزامنة دون حجب طلبات الـ REST API.
- تخصيص منفذ ديناميكي مع إعادة المحاولة على 20 منفذاً وإبلاغ `main.py` بالمنفذ الفعلي (يمنع سباق `get_free_port`).
- يوفر نقاط نهاية REST لعمليات الفحص، بدء التنزيل، إلغاء المهام، إدارة الطابور، فتح المجلدات، تعديل المسار، نسخة المحرك (`/api/engine/version`) وتحديثه (`/api/engine/update`).
- **الأمان (انظر §4):** فحص `Host/Origin/Referer` ضد `DNS-rebinding`، `CORS` للمنشأ المحلي فقط، توكن `X-App-Token` لكل عملية، `allowlist` امتدادات `/downloads` وحجب ملفات الحالة.

### 3.3 محرك التنزيل والمعالجة (Downloader Engine)
- **الملف:** `downloader_engine.py`
- **التزامن والاستئناف:**
  - `Semaphore(3)` بحد أقصى 3 تحميلات متوازية، والباقي حالة `queued` قابلة للإلغاء أثناء الانتظار.
  - `continuedl: True` مع ملفات `.part` لاستئناف المقاطعات، وخفض `concurrent_fragment_downloads` إلى 4 لكل مهمة.
  - معرفات مهام فريدة `uuid4` تمنع تصادم حلقات البلايليست السريعة.
- **تجاوز خنق السرعة:** 
  - إعداد `extractor_args` لاستخدام عملاء `['android', 'web']` لتجاوز تقييد سرعة YouTube.
  - ضبط حجم القطع `http_chunk_size` إلى 10MB وسعة المخزن المؤقت للشبكة `buffersize` إلى 64KB.
- **الضغط الاحترافي (Smart H.265 Compression):**
  - تشغيل مسار معالجة بعد التحميل عبر FFmpeg:
    `-c:v libx265 -crf 23 -preset fast -tag:v hvc1 -c:a copy`
  - وسم `hvc1` يضمن تشغيل الفيديو مباشرة على مشغلات ويندوز وماك وهواتف أندرويد وآيفون دون برامج خارجية.
  - استبدال تلقائي بالملف المضغوط في حال كان حجمه أقل، مع حفظ بيانات المساحة الموفرة.
  - كشف `libx265` في الخلفية مع كاش 7 أيام (بدء فوري)، والإلغاء يقتل عملية `ffmpeg` فعلياً ويمسح المؤقت.
- **أرشفة قوائم التشغيل (Playlist ZIP Coordinator):**
  - إنشاء مجلد منظم باسم القائمة مع ترقيم تسلسلي للمقاطع (`01 - `, `02 - `).
  - تعقب مثابر على القرص (`.bestdownloader_playlists.json`) بمفتاح رابط القائمة، يعيد بناء الأرشيف الناقص بعد الكراش.
  - فحص مساحة مسبق (`الحجم × 1.05 + 10MB`) وخيار حذف الأصل بعد نجاح الأرشفة.
  - المكتبة تعرض `.zip` كنوع `archive` مع فلتر مستقل.

### 3.4 مشغل التطبيق ومثيلات النظام (Application Lifecycle)
- **الملف:** `main.py`
- نظام **Win32 Named Mutex** بنطاق `Local\` (يعمل بدون صلاحيات إدارية) يمنع تشغيل نسختين في نفس الوقت.
- عند محاولة فتح التطبيق مجدداً، يتم البحث عن النافذة القائمة واستعادتها من وضع التصغير والتركيز عليها تلقائياً ثم إنهاء العملية المكررة.
- أيقونة في شريط المهام (System Tray Icon) للتحكم السريع والإخفاء/الإظهار، مع تنبيه أول إخفاء يوضح أن الإغلاق النهائي من الأيقونة.
- توكن `secrets.token_urlsafe(32)` لكل عملية يُمرر للخادم ويُحقن في `index.html`.
- فحص `WebView2` عند الإقلاع: غيابه يعرض رسالة عربية مع رابط التثبيت الرسمي بدل نافذة فارغة.
- سكربت `build.ps1` الموحد ينتج `dist\BestDownloader.exe` (والمجلدان `build/dist` القديمة محذوفة من السورس مع `.gitignore`).

---

## 4. التقوية الأمنية والموثوقية (Security & Reliability Hardening)

- **حقن XSS:** وحدة `js/utils.js` (`escapeHtml/escapeAttr/sanitizeUrl` + `PLACEHOLDER_THUMB` محلي) وتعقيم كل عناوين/روابط `yt-dlp` قبل `innerHTML`، والصور ترفض `javascript:/data:text/html`.
- **حقن PowerShell:** تعقيم `_ps_safe` (مضاعفة `'`, إزالة backticks/newlines, قص 200 حرف) قبل `ShowBalloonTip`.
- **الخادم المحلي:** رفض `Host` غير محلي (DNS-rebinding)، `Origin/Referer` محلي فقط، `CORS` يعكس المنشأ المحلي فقط، توكن عملية على `/api/*` (هيدر أو `?token=` للـ SSE)، وتحقق `commonpath` أن كل فتح/خدمة داخل مجلد التنزيل.
- **الاستقرار:** فتح الملفات cross-platform، تنظيف `*_hevc_temp.mp4` الشاردة، `_save_queue` بنسخة خارج القفل، `debug=False`، سجل دوّار `BestDownloader/logs/app.log`.
- **الأوفلاين:** أيقونات `lucide v1.53.0` محلية (`js/lucide.min.js`) مع CDN احتياطي وstub، وصور بديلة `SVG inline` بدل `unsplash`، والخطوط تحسين تدريجي فوق خطوط النظام.
