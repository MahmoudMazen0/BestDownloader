# BestDownloader Desktop App Launcher for PyInstaller

import os
import sys
import time
import threading
import webview
from backend_server import start_server

def get_base_dir():
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

import pystray
from PIL import Image, ImageDraw
import socket
import ctypes

WEBVIEW2_DOWNLOAD_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
WEBVIEW2_CLIENT_ID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def is_webview2_installed():
    """True when the Evergreen WebView2 Runtime is present (required to render the UI)."""
    if sys.platform != 'win32':
        return True
    try:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for arch in (
                r"SOFTWARE\Microsoft\EdgeUpdate\Clients",
                r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients",
            ):
                try:
                    with winreg.OpenKey(hive, arch + "\\" + WEBVIEW2_CLIENT_ID) as k:
                        pv, _ = winreg.QueryValueEx(k, "pv")
                        if pv:
                            return True
                except OSError:
                    continue
    except Exception:
        pass
    try:
        import glob as _g
        for base in (
            r"C:\Program Files\Microsoft\EdgeWebView\Application",
            r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application",
        ):
            if _g.glob(os.path.join(base, "*", "msedgewebview2.exe")):
                return True
    except Exception:
        pass
    return False


def webview2_recovery_html():
    """Arabic recovery page (never a blank window): explains + one-click download."""
    return (
        "<!DOCTYPE html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>"
        "<title>BestDownloader - مطلوب WebView2</title>"
        "<style>body{margin:0;height:100vh;background:#0A0A0F;color:#F4F4F5;"
        "font-family:'Cairo','Segoe UI',sans-serif;display:flex;align-items:center;justify-content:center}"
        ".box{max-width:520px;text-align:center;padding:24px}"
        "h1{font-size:22px}a.btn{display:inline-block;margin-top:18px;background:linear-gradient(135deg,#22D3EE,#8B5CF6);"
        "color:#fff;text-decoration:none;font-weight:700;padding:12px 26px;border-radius:999px}"
        "p{color:#A1A1AA;line-height:1.8}</style></head><body><div class='box'>"
        "<h1>يلزم تثبيت Microsoft Edge WebView2</h1>"
        "<p>واجهة التطبيق تحتاج مكون WebView2 لعرض الصفحات، وهو غير موجود على هذا الجهاز حالياً. "
        "حمّله من الزر التالي ثم أعد تشغيل التطبيق:</p>"
        f"<a class='btn' href='{WEBVIEW2_DOWNLOAD_URL}' target='_blank'>تحميل WebView2 الرسمي</a>"
        "<p style='font-size:12px'>التحميل مجاني ومن موقع مايكروسوفت الرسمي.</p>"
        "</div></body></html>"
    )


def ensure_webview2():
    """True if usable. When missing: Arabic dialog + recovery page file opened
    in the default browser, then False (caller must not open a blank window)."""
    if is_webview2_installed():
        return True
    try:
        MB_YESNO = 0x04
        MB_ICONWARNING = 0x30
        IDYES = 6
        msg = (
            "تعذر العثور على Microsoft Edge WebView2 Runtime وهو ضروري لعرض واجهة البرنامج.\n\n"
            "هل تريد فتح صفحة التحميل الرسمية الآن؟\n"
            "(اختر (لا) وسيتم فتح صفحة تعليمات في المتصفح بدل نافذة فارغة)"
        )
        res = ctypes.windll.user32.MessageBoxW(None, msg, "BestDownloader", MB_YESNO | MB_ICONWARNING)
        if res == IDYES:
            os.startfile(WEBVIEW2_DOWNLOAD_URL)
            return False
    except Exception:
        pass
    try:
        import tempfile as _tf
        p = os.path.join(_tf.gettempdir(), 'BestDownloader-WebView2.html')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(webview2_recovery_html())
        os.startfile(p)
    except Exception:
        pass
    return False


def ensure_single_instance():
    # Mutex is Windows-only; on other OSes skip (dev scenario) instead of crashing
    if sys.platform != 'win32' or not hasattr(ctypes, 'windll'):
        return None
    # Local\ works for the same user session without admin rights
    # (Global\ can fail for non-elevated users on some machines).
    MUTEX_NAME = "Local\\BestDownloader_SingleInstance_Mutex_98a72b"
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
    ERROR_ALREADY_EXISTS = 183
    if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        # Another instance is already running: focus existing window and exit
        try:
            hwnd = ctypes.windll.user32.FindWindowW(None, 'BestDownloader - تنزيل الوسائط السريعة والمضغوطة')
            if not hwnd:
                # Fallback: search for any window with BestDownloader in title
                def enum_proc(h, lParam):
                    length = ctypes.windll.user32.GetWindowTextLengthW(h)
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        ctypes.windll.user32.GetWindowTextW(h, buff, length + 1)
                        if "BestDownloader" in buff.value:
                            lParam.append(h)
                            return False
                    return True

                WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.py_object)
                found = []
                ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_proc), found)
                if found:
                    hwnd = found[0]

            if hwnd:
                SW_RESTORE = 9
                ctypes.windll.user32.ShowWindow(hwnd, SW_RESTORE)
                ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        sys.exit(0)
    return mutex

def get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

def create_image():
    # Generate an image and draw a pattern
    width = 64
    height = 64
    color1 = '#0A0F1D'
    color2 = '#06B6D4'
    image = Image.new('RGB', (width, height), color1)
    dc = ImageDraw.Draw(image)
    dc.rectangle((width // 2, 0, width, height // 2), fill=color2)
    dc.rectangle((0, height // 2, width // 2, height), fill=color2)
    return image

_app_mutex = None


def load_splash_html():
    try:
        path = os.path.join(get_base_dir(), 'ui', 'splash.html')
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception:
        return '<html><body style="background:#0A0A0F;color:#F4F4F5;font-family:sans-serif;text-align:center;padding-top:40vh"><h2>BestDownloader</h2><p>جاري التحميل…</p></body></html>'


def create_splash_window():
    """First-paint window shown instantly while the backend starts (never blank)."""
    return webview.create_window(
        title='BestDownloader - تنزيل الوسائط السريعة والمضغوطة',
        html=load_splash_html(),
        width=1020,
        height=680,
        min_size=(700, 500),
        background_color='#0A0F1D',
        resizable=True,
    )

def main():
    global _app_mutex
    _app_mutex = ensure_single_instance()
    if not ensure_webview2():
        return

    preferred_port = get_free_port()

    # Splash first: window paints immediately because the GUI loop below
    # starts right away; a loader thread swaps in the real UI when ready.
    window = create_splash_window()

    # Per-process API token (backend enforces it on /api/* when set).
    import secrets as _secrets
    app_token = _secrets.token_urlsafe(32)

    holder = {}
    ready = threading.Event()
    t = threading.Thread(
        target=start_server, args=(preferred_port, holder, ready, app_token), daemon=True
    )
    t.start()

    def _loader():
        if not ready.wait(timeout=10) or 'error' in holder:
            err = holder.get('error', 'انتهت مهلة بدء التشغيل')
            try:
                window.load_html(
                    "<body style='background:#0A0A0F;color:#F4F4F5;font-family:sans-serif;text-align:center;padding-top:35vh'>"
                    f"<h2>تعذر بدء التطبيق</h2><p>{err}</p>"
                    "<p>أغلق التطبيق وحاول مجدداً، أو تحقق من عدم وجود نسخة أخرى شغالة.</p></body>"
                )
            except Exception:
                pass
            return
        try:
            window.load_url(f"http://127.0.0.1:{holder.get('port', preferred_port)}")
        except Exception:
            pass

    threading.Thread(target=_loader, daemon=True).start()

    _hide_hint_shown = {"done": False}

    def on_closing():
        # Minimize-to-tray behavior: hiding keeps downloads running.
        # Full exit is available from the tray menu ("إغلاق نهائي").
        # First hide per session shows a hint so the background process is never a surprise.
        window.hide()
        if not _hide_hint_shown["done"]:
            _hide_hint_shown["done"] = True
            try:
                from downloader_engine import show_notification as _notify
                threading.Thread(
                    target=_notify,
                    args=('BestDownloader', 'التطبيق يعمل في الخلفية - الإغلاق النهائي من أيقونة شريط المهام'),
                    daemon=True,
                ).start()
            except Exception:
                pass
        return False

    window.events.closing += on_closing

    def show_window(icon, item):
        window.show()

    def exit_action(icon, item):
        icon.stop()
        window.destroy()
        os._exit(0)

    image = create_image()
    menu = pystray.Menu(
        pystray.MenuItem("فتح البرنامج", show_window, default=True),
        pystray.MenuItem("إغلاق نهائي", exit_action)
    )
    tray_icon = pystray.Icon("BestDownloader", image, "BestDownloader", menu)
    
    # Run in background
    tray_thread = threading.Thread(target=tray_icon.run, daemon=True)
    tray_thread.start()

    # Force Chromium/Edge backend (supports CSS variables, modern JS).
    # If no GUI backend can start, open the recovery page in the browser
    # instead of dying silently with a blank/missing window.
    try:
        webview.start(debug=False, gui='edgechromium')
    except Exception:
        try:
            webview.start(debug=False)
        except Exception as e:
            print(f"GUI start failed: {e}", file=sys.stderr)
            try:
                import tempfile as _tf
                p = os.path.join(_tf.gettempdir(), 'BestDownloader-WebView2.html')
                with open(p, 'w', encoding='utf-8') as f:
                    f.write(webview2_recovery_html())
                os.startfile(p)
            except Exception:
                pass

if __name__ == '__main__':
    main()
