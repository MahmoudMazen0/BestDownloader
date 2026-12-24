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


def ensure_webview2():
    """Block startup with a clear Arabic dialog when WebView2 is missing."""
    if is_webview2_installed():
        return
    try:
        MB_YESNO = 0x04
        MB_ICONWARNING = 0x30
        IDYES = 6
        msg = (
            "تعذر العثور على Microsoft Edge WebView2 Runtime وهو ضروري لعرض واجهة البرنامج.\n\n"
            "هل تريد فتح صفحة التحميل الرسمية الآن؟\n"
            "(اختر (لا) للمتابعة على أي حال - قد تظهر نافذة فارغة)"
        )
        res = ctypes.windll.user32.MessageBoxW(None, msg, "BestDownloader", MB_YESNO | MB_ICONWARNING)
        if res == IDYES:
            os.startfile(WEBVIEW2_DOWNLOAD_URL)
            sys.exit(0)
    except SystemExit:
        raise
    except Exception:
        pass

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
    ensure_webview2()

    preferred_port = get_free_port()

    # Splash first: window paints immediately, backend loads behind it.
    window = create_splash_window()

    # Per-process API token (backend enforces it on /api/* when set).
    import secrets as _secrets
    app_token = _secrets.token_urlsafe(32)

    # Start Bottle backend with retry; learn the real bound port (fixes race
    # where get_free_port() result is stolen between check and bind).
    holder = {}
    ready = threading.Event()
    t = threading.Thread(
        target=start_server, args=(preferred_port, holder, ready, app_token), daemon=True
    )
    t.start()
    if not ready.wait(timeout=8):
        print(f"Backend did not start on port {preferred_port}", file=sys.stderr)
        sys.exit(1)
    if 'error' in holder:
        print(f"Backend bind failed: {holder['error']}", file=sys.stderr)
        sys.exit(1)
    PORT = holder.get('port', preferred_port)

    # Swap splash for the real UI in the same window (no second blank window).
    window.load_url(f'http://127.0.0.1:{PORT}')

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

    # Force Chromium/Edge backend (supports CSS variables, modern JS)
    # Fallback to any available backend if edgechromium fails
    try:
        webview.start(debug=False, gui='edgechromium')
    except Exception:
        webview.start(debug=False)

if __name__ == '__main__':
    main()
