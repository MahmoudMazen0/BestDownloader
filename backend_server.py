# BestDownloader - Real Local Backend Server

import os
import sys
import json
import threading
from bottle import Bottle, request, response, static_file, run, abort
from downloader_engine import RealDownloaderEngine

app = Bottle()

# Security: only these extensions may be served from /downloads.
# Blocks .json (queue file), .py, .db, dotfiles, executables, etc.
ALLOWED_DOWNLOAD_EXTS = frozenset({
    '.mp4', '.mkv', '.webm', '.avi', '.mov',
    '.mp3', '.m4a', '.flac', '.wav', '.ogg',
    '.srt', '.vtt', '.zip',
    '.jpg', '.jpeg', '.png', '.webp',
})

BLOCKED_NAMES = frozenset({
    '.bestdownloader_queue.json',
    '.bestdownloader_playlists.json',
    '.bestdownloader_ffmpeg.json',
})


def _is_within_directory(base_dir, target_path):
    try:
        base = os.path.abspath(base_dir)
        target = os.path.abspath(target_path)
        return os.path.commonpath([base, target]) == base
    except Exception:
        return False


def _is_local_host():
    host = (request.get_header('Host') or '').split(':')[0].strip().lower()
    return host in ('127.0.0.1', 'localhost', '::1')


def _is_allowed_origin(origin):
    if not origin:
        return True  # same-origin / non-browser (pywebview) has no Origin
    o = origin.strip().lower()
    return (
        o.startswith('http://127.0.0.1:') or o.startswith('http://localhost:')
        or o in ('http://127.0.0.1', 'http://localhost')
    )


def _queue_light(tasks):
    """SSE/queue payload: strip thumbnails (unrendered) and retry specs (server-only)."""
    light = []
    for t in tasks:
        if isinstance(t, dict):
            c = {k: v for k, v in t.items() if k not in ('thumbnail', '_spec')}
        else:
            c = t
        light.append(c)
    return light

def get_base_dir():
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

BASE_DIR = get_base_dir()
engine = RealDownloaderEngine()

APP_VERSION = "3.0.0"
# Static JSON hosted by you, e.g. {"version": "2.7.0", "url": "https://...", "notes": "..."}.
# Empty = update check disabled (settings shows current version only).
UPDATE_CHECK_URL = os.environ.get(
    'BESTDOWNLOADER_UPDATE_URL',
    'https://raw.githubusercontent.com/MahmoudMazen0/BestDownloader/main/version.json',
)

# Local auth token (defense-in-depth beyond Host/Origin checks).
# main.py generates a per-process token and injects it into index.html;
# API calls must present it as X-App-Token (or ?token= for SSE).
# When None (dev/tests running backend directly), API stays open on loopback.
_APP_TOKEN = None


def set_app_token(tok):
    global _APP_TOKEN
    _APP_TOKEN = tok or None


def _check_app_token():
    if not _APP_TOKEN:
        return True
    if request.method == 'OPTIONS':
        return True  # CORS preflight carries no custom headers
    if request.get_header('X-App-Token') == _APP_TOKEN:
        return True
    if request.query.get('token') == _APP_TOKEN:
        return True
    return False

@app.hook('before_request')
def enforce_local_only():
    # Mitigate DNS-rebinding: browser may resolve attacker domain to 127.0.0.1,
    # but Host header will then be the attacker domain -> reject it.
    if not _is_local_host():
        abort(403, 'Forbidden')
    origin = request.get_header('Origin')
    referer = request.get_header('Referer')
    if origin and not _is_allowed_origin(origin):
        abort(403, 'Forbidden origin')
    if referer and not (
        referer.lower().startswith('http://127.0.0.1:')
        or referer.lower().startswith('http://localhost:')
    ):
        abort(403, 'Forbidden referer')
    if request.path.startswith('/api/') and not _check_app_token():
        abort(403, 'Invalid app token')


@app.hook('after_request')
def enable_cors():
    # Same-origin app does not need wildcard CORS. Reflect only local origins
    # so random websites cannot read API responses.
    origin = request.get_header('Origin')
    if origin and _is_allowed_origin(origin):
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Vary'] = 'Origin'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, X-Requested-With, X-App-Token'

@app.route('/api/<path:path>', method=['OPTIONS'])
def options_handler(path):
    return {}

# ----------------- Static Frontend Routes -----------------

@app.route('/splash')
def serve_splash():
    return static_file('splash.html', root=os.path.join(BASE_DIR, 'ui'))


@app.route('/ui/<filename:path>')
def serve_ui(filename):
    return static_file(filename, root=os.path.join(BASE_DIR, 'ui'))


@app.route('/')
def serve_index():
    # v3 UI (ui/index.html) when present; fall back to legacy index.html.
    ui_index = os.path.join(BASE_DIR, 'ui', 'index.html')
    index_path = ui_index if os.path.exists(ui_index) else os.path.join(BASE_DIR, 'index.html')
    try:
        with open(index_path, 'r', encoding='utf-8') as f:
            html = f.read()
    except Exception:
        return static_file('index.html', root=BASE_DIR)
    if _APP_TOKEN:
        # Inject per-process token for JS API calls (meta read by utils.js).
        # Token is alphanumeric (urlsafe), safe to embed in attribute.
        safe = _APP_TOKEN.replace('"', '')
        html = html.replace(
            '</head>',
            f'<meta name="app-token" content="{safe}"></head>',
            1,
        )
    response.headers['Content-Type'] = 'text/html; charset=utf-8'
    response.headers['Cache-Control'] = 'no-store'
    return html

@app.route('/css/<filename:path>')
def serve_css(filename):
    return static_file(filename, root=os.path.join(BASE_DIR, 'css'))

@app.route('/js/<filename:path>')
def serve_js(filename):
    return static_file(filename, root=os.path.join(BASE_DIR, 'js'))

@app.route('/thumbs/<filename:path>')
def serve_thumbs(filename):
    base_name = os.path.basename(filename.replace('\\', '/'))
    if not base_name.lower().endswith('.jpg'):
        abort(403, 'Forbidden')
    returns_dir = os.path.join(getattr(engine, 'data_dir', engine.download_dir), 'thumbs')
    if not _is_within_directory(returns_dir, os.path.abspath(os.path.join(returns_dir, base_name))):
        abort(403, 'Forbidden')
    return static_file(base_name, root=returns_dir)


@app.route('/downloads/<filename:path>')
def serve_downloaded_media(filename):
    # Block dotfiles / queue DB / absolute paths / traversal attempts
    base_name = os.path.basename(filename.replace('\\', '/'))
    if not base_name or base_name.startswith('.') or base_name in BLOCKED_NAMES:
        abort(403, 'Forbidden')
    _, ext = os.path.splitext(base_name)
    if ext.lower() not in ALLOWED_DOWNLOAD_EXTS:
        abort(403, 'File type not allowed')
    # Ensure resolved path stays inside download_dir
    full = os.path.abspath(os.path.join(engine.download_dir, filename))
    if not _is_within_directory(engine.download_dir, full):
        abort(403, 'Forbidden')
    return static_file(filename, root=engine.download_dir)

# ----------------- REST API Endpoints -----------------

@app.route('/api/system', method='GET')
def api_system():
    disk_info = engine.get_disk_info()
    queue = engine.get_queue()
    active_speed = round(sum((q.get('speedMBs') or 0) for q in queue if q.get('status') == 'downloading'), 2)
    try:
        caps = engine.get_capabilities()
    except Exception:
        caps = {"ffmpeg_available": False, "hevc_supported": False, "hevc_checking": False}
    return {
        "status": "ok",
        "disk": disk_info,
        "active_speed_mb": active_speed,
        "download_dir": engine.download_dir,
        "ffmpeg_available": caps.get("ffmpeg_available", False),
        "hevc_supported": caps.get("hevc_supported", False),
        "hevc_checking": bool(caps.get("hevc_checking", False)),
    }

@app.route('/api/analyze', method='POST')
def api_analyze():
    data = request.json or {}
    url = (data.get('url') or '').strip()
    if not url:
        return {"error": "يرجى كتابة أو لصق رابط فيديو صالح"}
    if len(url) > 2048 or not url.lower().startswith(('http://', 'https://')):
        return {"error": "يرجى كتابة أو لصق رابط فيديو صالح"}
    return engine.analyze_url(url)

@app.route('/api/download', method='POST')
def api_download():
    task_data = request.json or {}
    url = (task_data.get('url') or '').strip()
    if not url or len(url) > 2048 or not url.lower().startswith(('http://', 'https://')):
        return {"error": "بيانات التنزيل غير مكتملة"}
    task_data['url'] = url
    # Cap title length to avoid oversized queue JSON / filesystem issues
    if task_data.get('title') and len(str(task_data['title'])) > 300:
        task_data['title'] = str(task_data['title'])[:300]
    task_record = engine.start_download(task_data)
    return {"status": "started", "task": {k: v for k, v in task_record.items() if k not in ('thumbnail', '_spec')}}

@app.route('/api/queue', method='GET')
def api_queue():
    # Strip thumbnails: queue UI never renders them (saves bandwidth on big batches)
    return {"queue": _queue_light(engine.get_queue())}

@app.route('/api/queue/clear', method='POST')
def api_queue_clear():
    engine.clear_queue()
    return {"status": "ok"}

@app.route('/api/queue/cancel', method='POST')
def api_queue_cancel():
    data = request.json or {}
    task_id = data.get('task_id')
    if not task_id:
        return {"error": "task_id required"}
    success = engine.cancel_download(task_id)
    return {"status": "ok" if success else "not_found"}

@app.route('/api/queue/retry', method='POST')
def api_queue_retry():
    data = request.json or {}
    task_id = data.get('task_id')
    if not task_id or not isinstance(task_id, str) or len(task_id) > 128:
        return {"error": "task_id required"}
    record = engine.retry_download(task_id)
    if record is None:
        return {"error": "المهمة غير قابلة لإعادة المحاولة"}
    return {"status": "restarted", "task": {k: v for k, v in record.items() if k not in ('thumbnail', '_spec')}}

@app.route('/api/library', method='GET')
def api_library():
    return {"library": engine.get_library()}

@app.route('/api/open-folder', method='POST')
def api_open_folder():
    data = request.json or {}
    fpath = data.get('path') or engine.download_dir
    # Only allow opening paths inside the download directory
    if not _is_within_directory(engine.download_dir, os.path.abspath(fpath)):
        return {"status": "error", "error": "مسار غير مسموح"}
    success = engine.open_path(fpath)
    return {"status": "ok" if success else "error"}

@app.route('/api/open-file', method='POST')
def api_open_file():
    data = request.json or {}
    fpath = data.get('path')
    if not fpath:
        return {"error": "الملف غير موجود على القرص"}
    full = os.path.abspath(fpath)
    if not _is_within_directory(engine.download_dir, full):
        return {"error": "مسار غير مسموح"}
    _, ext = os.path.splitext(full)
    if ext.lower() not in ALLOWED_DOWNLOAD_EXTS:
        return {"error": "نوع الملف غير مسموح"}
    if os.path.isfile(full):
        try:
            engine.open_path(full)
            return {"status": "ok"}
        except Exception:
            return {"error": "تعذر فتح الملف"}
    return {"error": "الملف غير موجود على القرص"}

@app.route('/api/settings', method='GET')
def api_settings_get():
    return {
        "status": "ok",
        "downloadFolder": engine.download_dir,
        "maxSpeedMBs": getattr(engine, 'max_speed_mbps', 0),
        "dataDir": getattr(engine, 'data_dir', ''),
        "portable": bool(getattr(engine, 'portable_mode', False)),
    }


@app.route('/api/settings', method='POST')
def api_settings():
    data = request.json or {}
    new_dir = data.get('downloadFolder')
    if new_dir:
        if not isinstance(new_dir, str) or len(new_dir) > 260:
            return {"error": "مسار غير صالح"}
        new_dir = new_dir.strip()
        if not os.path.isabs(new_dir):
            return {"error": "يجب أن يكون المسار مطلقا"}
        # Block obvious system locations
        lowered = os.path.normpath(new_dir).lower()
        system_prefixes = ('c:\\windows', 'c:\\program files', 'c:\\program files (x86)')
        if lowered in ('c:\\', 'c:\\windows') or lowered.startswith(system_prefixes):
            return {"error": "لا يمكن استخدام مجلدات النظام"}
        abs_new = os.path.abspath(new_dir)
        if os.path.exists(abs_new) and not os.path.isdir(abs_new):
            return {"error": "المسار يشير إلى ملف وليس مجلد"}
        try:
            os.makedirs(abs_new, exist_ok=True)
            engine.set_download_dir(abs_new)
        except Exception as e:
            return {"error": str(e)}
    if 'maxSpeedMBs' in data:
        try:
            engine.set_speed_limit(data.get('maxSpeedMBs') or 0)
        except ValueError:
            return {"error": "سرعة غير صالحة (0-1000)"}
    return {"status": "ok", "downloadFolder": engine.download_dir, "maxSpeedMBs": getattr(engine, 'max_speed_mbps', 0)}

_engine_update = {"running": False, "last": None}


def _ytdlp_version():
    try:
        import yt_dlp.version as _v
        return getattr(_v, '__version__', 'unknown')
    except Exception:
        return 'unknown'


def _parse_version(v):
    try:
        return tuple(int(x) for x in str(v).strip().split('.')[:3])
    except Exception:
        return (0,)


@app.route('/api/app/version', method='GET')
def api_app_version():
    info = {"status": "ok", "version": APP_VERSION, "update_configured": bool(UPDATE_CHECK_URL)}
    if not UPDATE_CHECK_URL:
        return info
    try:
        import urllib.request as _u
        req = _u.Request(UPDATE_CHECK_URL, headers={'User-Agent': 'BestDownloader/' + APP_VERSION})
        with _u.urlopen(req, timeout=10) as r:
            body = r.read(8192).decode('utf-8', 'ignore')
        data = json.loads(body)
        latest = str(data.get('version', ''))
        info.update({
            "latest": latest,
            "update_available": bool(latest) and _parse_version(latest) > _parse_version(APP_VERSION),
            "download_url": str(data.get('url', ''))[:500],
            "notes": str(data.get('notes', ''))[:500],
        })
    except Exception as e:
        info["check_error"] = str(e)[:200]
    return info


@app.route('/api/engine/version', method='GET')
def api_engine_version():
    try:
        caps = engine.get_capabilities()
    except Exception:
        caps = {"ffmpeg_available": False, "hevc_supported": False, "hevc_checking": False}
    return {
        "status": "ok",
        "ytdlp_version": _ytdlp_version(),
        "ffmpeg_available": bool(caps.get("ffmpeg_available")),
        "hevc_supported": bool(caps.get("hevc_supported")),
        "hevc_checking": bool(caps.get("hevc_checking", False)),
        "frozen": bool(getattr(sys, 'frozen', False)),
        "update": dict(_engine_update),
    }


def _run_ytdlp_update():
    _engine_update["running"] = True
    _engine_update["last"] = None
    try:
        old = _ytdlp_version()
        if getattr(sys, 'frozen', False):
            # Frozen exe cannot pip-upgrade: cache the latest standalone engine
            # for the next packaging; bundled module stays active this run.
            try:
                from downloader_engine import refresh_ytdlp_cache
                cached = refresh_ytdlp_cache(getattr(engine, 'data_dir', None))
                _engine_update["last"] = {
                    "status": "ok", "old": old, "new": "cached",
                    "restart_required": False,
                    "log": f"Standalone yt-dlp cached at {cached}; bundled engine remains active until next app release.",
                }
            except Exception as e:
                _engine_update["last"] = {"status": "error", "error": f"تعذر تنزيل أحدث محرك: {str(e)[:300]}"}
            return
        import subprocess as _sp
        proc = _sp.run(
            [sys.executable, '-m', 'pip', 'install', '--upgrade', 'yt-dlp'],
            capture_output=True, text=True, timeout=300,
        )
        new = _ytdlp_version()
        # Re-import version module to pick up new metadata if files changed on disk
        try:
            import importlib as _il
            import yt_dlp.version as _vm
            _il.reload(_vm)
            new = getattr(_vm, '__version__', new)
        except Exception:
            pass
        if proc.returncode == 0:
            _engine_update["last"] = {
                "status": "ok", "old": old, "new": new,
                "restart_required": True,
                "log": (proc.stdout or '')[-1000:],
            }
        else:
            _engine_update["last"] = {
                "status": "error",
                "error": ((proc.stderr or proc.stdout) or 'pip failed')[-500:],
            }
    except Exception as e:
        _engine_update["last"] = {"status": "error", "error": str(e)[:500]}
    finally:
        _engine_update["running"] = False


@app.route('/api/engine/update', method='POST')
def api_engine_update():
    if _engine_update.get("running"):
        return {"status": "running"}
    t = threading.Thread(target=_run_ytdlp_update, daemon=True)
    t.start()
    return {"status": "started"}

@app.route('/api/stream', method='GET')
def api_stream():
    response.headers['Content-Type'] = 'text/event-stream'
    response.headers['Cache-Control'] = 'no-cache'

    def generate():
        import time as _t
        try:
            last_payload = None
            last_push = 0.0
            while True:
                disk_info = engine.get_disk_info()
                queue = _queue_light(engine.get_queue())
                active_speed = round(sum(q.get('speedMBs', 0) or 0 for q in queue if q.get('status') == 'downloading'), 2)

                current_state = {
                    "disk": disk_info,
                    "queue": queue,
                    "active_speed_mb": active_speed,
                    "download_dir": engine.download_dir
                }

                # Diff-based push: only send when changed; heartbeat every 10s
                # keeps the connection alive and refreshes disk info when idle.
                payload = json.dumps(current_state, sort_keys=True, default=str)
                now = _t.time()
                if payload != last_payload or (now - last_push) >= 10:
                    last_payload = payload
                    last_push = now
                    yield f"data: {payload}\n\n".encode('utf-8')
                _t.sleep(0.5)
        except Exception as e:
            import traceback as _tb
            _tb.print_exc()
            try:
                from downloader_engine import logger as _log
                _log.exception("SSE stream failed")
            except Exception:
                pass
            yield f"data: {{\"error\": \"{str(e)}\"}}\n\n".encode('utf-8')

    return generate()

from bottle import ServerAdapter
from wsgiref.simple_server import make_server, WSGIRequestHandler
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer

class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True

class ThreadedServer(ServerAdapter):
    def run(self, handler):
        server = make_server(self.host, self.port, handler, server_class=ThreadingWSGIServer, handler_class=WSGIRequestHandler)
        server.serve_forever()

def start_server(port=54321, _holder=None, _ready=None, _token=None):
    """Start the local server. If the port is busy, try the next 20 ports.

    When _holder/_ready are provided (used by main.py), the actual bound
    port is stored in _holder['port'] and _ready is set, so the WebView
    opens the correct URL instead of racing get_free_port().
    _token enables per-process API auth (None = open loopback, dev/tests).
    """
    if _token:
        set_app_token(_token)
    app.catchall = False
    last_err = None
    for candidate in range(int(port), int(port) + 20):
        try:
            if _holder is not None:
                # Bind manually so we know the real port even on retry
                server = make_server(
                    '127.0.0.1', candidate, app,
                    server_class=ThreadingWSGIServer,
                    handler_class=WSGIRequestHandler,
                )
                _holder['port'] = server.server_address[1]
                if _ready is not None:
                    _ready.set()
                server.serve_forever()
                return
            run(app, host='127.0.0.1', port=candidate, server=ThreadedServer, debug=False)
            return
        except OSError as e:
            last_err = e
            continue
    if _ready is not None:
        _holder['error'] = str(last_err) if last_err else 'bind failed'
        _ready.set()
    raise RuntimeError(f"Could not bind local server starting at port {port}: {last_err}")

if __name__ == '__main__':
    start_server(54321)
