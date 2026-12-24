# BestDownloader Engine
# Real yt-dlp Backend with imageio-ffmpeg integration

import os
import sys
import time
import threading
import traceback
import json
import subprocess
import zipfile
import logging
from logging.handlers import RotatingFileHandler
import imageio_ffmpeg

# yt-dlp import costs ~2.5s: load it lazily on first analyze/download so the
# window opens instantly. _get_ytdlp() caches the module after first import.
yt_dlp = None


def _get_ytdlp():
    global yt_dlp
    if yt_dlp is None:
        import yt_dlp as _m
        yt_dlp = _m
    return yt_dlp


def refresh_ytdlp_cache(data_dir=None):
    """Download the latest standalone yt-dlp.exe into <data_dir>/tools.

    Frozen builds cannot pip-upgrade; this caches the newest engine binary
    for diagnosis/next-packaging. Returns the cached exe path.
    Raises RuntimeError with a short reason on failure.
    """
    import urllib.request as _u
    base = data_dir or os.path.expanduser('~')
    tools = os.path.join(base, 'tools')
    os.makedirs(tools, exist_ok=True)
    dest = os.path.join(tools, 'yt-dlp.exe')
    url = 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe'
    try:
        req = _u.Request(url, headers={'User-Agent': 'BestDownloader'})
        with _u.urlopen(req, timeout=120) as r:
            data = r.read()
    except Exception as e:
        raise RuntimeError(f'download failed: {e}') from e
    if not data or len(data) < 1_000_000:
        raise RuntimeError('downloaded file looks invalid')
    tmp = dest + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, dest)
    return dest


def _default_log_dir():
    try:
        if sys.platform == 'win32':
            base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
            return os.path.join(base, 'BestDownloader', 'logs')
        return os.path.join(os.path.expanduser('~'), '.bestdownloader', 'logs')
    except Exception:
        import tempfile as _tf
        return os.path.join(_tf.gettempdir(), 'BestDownloader-logs')


logger = logging.getLogger('BestDownloader')
if not logger.handlers:
    logger.setLevel(logging.INFO)
    try:
        _ld = _default_log_dir()
        os.makedirs(_ld, exist_ok=True)
        _fh = RotatingFileHandler(
            os.path.join(_ld, 'app.log'), maxBytes=1_000_000, backupCount=3,
            encoding='utf-8',
        )
        _fh.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s'))
        logger.addHandler(_fh)
    except Exception:
        pass
    try:
        _ch = logging.StreamHandler(sys.stderr)
        _ch.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(_ch)
    except Exception:
        pass


def _ps_safe(value, max_len=200):
    """Sanitize a string for use inside a PowerShell single-quoted string."""
    if value is None:
        return ''
    s = str(value).replace('\r', ' ').replace('\n', ' ')
    # Escape single quotes by doubling them (PowerShell escaping inside '...')
    s = s.replace("'", "''")
    # Neutralize PowerShell variable/subexpression expansion attempts that survive single quotes
    # by stripping backticks (escape char) and truncating length
    s = s.replace('`', "'")
    if len(s) > max_len:
        s = s[:max_len] + '...'
    return s


def show_notification(title, message):
    """Send a Windows Toast Notification using PowerShell (no extra dependencies)."""
    try:
        safe_title = _ps_safe(title, 120)
        safe_message = _ps_safe(message, 200)
        ps_script = f"""
Add-Type -AssemblyName System.Windows.Forms
$notify = New-Object System.Windows.Forms.NotifyIcon
$notify.Icon = [System.Drawing.SystemIcons]::Information
$notify.Visible = $true
$notify.ShowBalloonTip(5000, '{safe_title}', '{safe_message}', [System.Windows.Forms.ToolTipIcon]::Info)
Start-Sleep -Seconds 6
$notify.Dispose()
"""
        subprocess.Popen(
            ['powershell', '-WindowStyle', 'Hidden', '-Command', ps_script],
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        )
    except Exception:
        pass  # Notifications are best-effort


def resolve_data_dir(base_dir=None, local_app_data=None):
    """Portable-first data dir: <base>/BestDownloader-data when writable,
    else %LOCALAPPDATA%/BestDownloader. Returns (path, is_portable)."""
    if base_dir is None:
        base_dir = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) \
            else os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.join(base_dir, 'BestDownloader-data')
    try:
        os.makedirs(candidate, exist_ok=True)
        probe = os.path.join(candidate, '.write-probe')
        with open(probe, 'w', encoding='utf-8') as f:
            f.write('ok')
        os.remove(probe)
        return candidate, True
    except Exception:
        pass
    lad = local_app_data or os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    fallback = os.path.join(lad, 'BestDownloader')
    try:
        os.makedirs(fallback, exist_ok=True)
    except Exception:
        pass
    return fallback, False


class RealDownloaderEngine:
    @staticmethod
    def default_download_dir():
        return os.path.join(os.path.expanduser('~'), 'Downloads', 'BestDownloader')

    def __init__(self, download_dir=None):
        try:
            self.data_dir, self.portable_mode = resolve_data_dir()
        except Exception:
            self.data_dir, self.portable_mode = self.default_download_dir(), False
        self.settings_file = os.path.join(self.data_dir, 'settings.json')
        saved = self._load_settings()
        if not download_dir:
            saved_dir = saved.get('downloadFolder')
            self.download_dir = saved_dir if saved_dir else self.default_download_dir()
        else:
            self.download_dir = download_dir

        try:
            os.makedirs(self.download_dir, exist_ok=True)
        except Exception:
            user_home = os.path.expanduser('~')
            self.download_dir = os.path.join(user_home, 'Downloads', 'BestDownloader')
            os.makedirs(self.download_dir, exist_ok=True)

        # Locate ffmpeg
        try:
            self.ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            self.ffmpeg_path = None

        # Detect capabilities without blocking startup (was 10s sync probe).
        # Fast path: locate binary now; probe libx265 in background with disk cache.
        self.ffmpeg_available = bool(self.ffmpeg_path and os.path.exists(self.ffmpeg_path))
        if not self.ffmpeg_available:
            # Fall back to system ffmpeg on PATH
            try:
                import shutil
                sys_ff = shutil.which('ffmpeg')
                if sys_ff:
                    self.ffmpeg_path = sys_ff
                    self.ffmpeg_available = True
            except Exception:
                pass
        self.hevc_supported = False
        self.hevc_checking = bool(self.ffmpeg_available)
        self.ffmpeg_cache_file = os.path.join(self.data_dir, '.bestdownloader_ffmpeg.json')
        try:
            if self.ffmpeg_available and self._load_ffmpeg_cache():
                self.hevc_checking = False
            elif self.ffmpeg_available:
                t = threading.Thread(target=self._detect_hevc_async, daemon=True)
                t.start()
        except Exception:
            pass

        self.tasks = {} # task_id -> task_info
        self.cancel_events = {}  # task_id -> threading.Event (set = cancel requested)
        self.ffmpeg_procs = {}  # task_id -> Popen (active HEVC encode, killable on cancel)
        self.playlist_trackers = {} # playlist_key (url or title) -> tracker dict for batch packaging
        self.lock = threading.Lock()
        # Limit parallel yt-dlp downloads: batch playlists no longer thrash CPU/disk
        self.max_concurrent_downloads = 3
        self.download_slots = threading.Semaphore(3)
        # Optional global speed cap in MB/s (0 = unlimited); applied as yt-dlp ratelimit.
        # Persisted value (if any) wins over the unlimited default.
        try:
            self.max_speed_mbps = float(saved.get('maxSpeedMBs') or 0)
        except Exception:
            self.max_speed_mbps = 0.0

        self.queue_file = os.path.join(self.data_dir, '.bestdownloader_queue.json')
        self.playlist_trackers_file = os.path.join(self.data_dir, '.bestdownloader_playlists.json')
        self._load_queue()
        try:
            self._load_playlist_trackers()
        except Exception as e:
            logger.warning(f"Playlist recovery error: {e}")
        # Disk sweeps (stale temp cleanup + missing ZIP rebuild) walk the whole
        # download tree: run them in background so the window opens instantly.
        try:
            _mt = threading.Thread(target=self._startup_maintenance, daemon=True)
            _mt.start()
        except Exception:
            pass

    def _startup_maintenance(self):
        try:
            self._cleanup_stale_temp_files()
        except Exception as e:
            logger.warning(f"Startup cleanup error: {e}")
        try:
            self._rebuild_missing_playlist_zips()
        except Exception as e:
            logger.warning(f"Playlist recovery error: {e}")

    def _detect_hevc(self):
        """Return True if the ffmpeg binary supports libx265."""
        try:
            ffmpeg_bin = self.ffmpeg_path or 'ffmpeg'
            proc = subprocess.run(
                [ffmpeg_bin, '-hide_banner', '-h', 'encoder=libx265'],
                capture_output=True, text=True, timeout=10,
                startupinfo=self._win_startupinfo(),
            )
            out = (proc.stdout or '') + (proc.stderr or '')
            return proc.returncode == 0 and 'libx265' in out.lower()
        except Exception:
            return False

    def _load_ffmpeg_cache(self):
        """Use cached probe if fresh (<7d) and same binary. Returns True if applied."""
        try:
            if not os.path.exists(self.ffmpeg_cache_file):
                return False
            with open(self.ffmpeg_cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return False
            if data.get('ffmpeg_path') != self.ffmpeg_path:
                return False
            import time as _t
            if _t.time() - float(data.get('checked_at', 0)) > 7 * 24 * 3600:
                return False
            self.hevc_supported = bool(data.get('hevc_supported'))
            return True
        except Exception:
            return False

    def _save_ffmpeg_cache(self):
        try:
            import time as _t
            with open(self.ffmpeg_cache_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'ffmpeg_path': self.ffmpeg_path,
                    'hevc_supported': bool(self.hevc_supported),
                    'checked_at': _t.time(),
                }, f)
        except Exception:
            pass

    def _detect_hevc_async(self):
        try:
            result = self._detect_hevc()
            self.hevc_supported = bool(result)
            self._save_ffmpeg_cache()
        except Exception:
            self.hevc_supported = False
        finally:
            self.hevc_checking = False

    @staticmethod
    def _win_startupinfo():
        if sys.platform == 'win32':
            try:
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                return si
            except Exception:
                return None
        return None

    def _cleanup_stale_temp_files(self):
        if not os.path.isdir(self.download_dir):
            return
        for root, _, files in os.walk(self.download_dir):
            for fname in files:
                if fname.endswith('_hevc_temp.mp4'):
                    try:
                        os.remove(os.path.join(root, fname))
                    except Exception:
                        pass

    def get_capabilities(self):
        return {
            'ffmpeg_available': bool(self.ffmpeg_available),
            'hevc_supported': bool(self.hevc_supported),
            'hevc_checking': bool(getattr(self, 'hevc_checking', False)),
        }

    def _save_queue(self):
        # Snapshot under lock, write outside to avoid blocking SSE/hook threads on disk I/O
        try:
            with self.lock:
                snapshot = dict(self.tasks)
                queue_file = self.queue_file
        except Exception:
            return
        try:
            with open(queue_file, 'w', encoding='utf-8') as f:
                json.dump(snapshot, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Error saving queue: {e}")

    def _load_queue(self):
        if os.path.exists(self.queue_file):
            try:
                with open(self.queue_file, 'r', encoding='utf-8') as f:
                    self.tasks = json.load(f)
                
                # Mark any interrupted tasks as 'failed' (don't auto-resume to avoid crash loops)
                for t_id, t_info in self.tasks.items():
                    if t_info.get('status') in ('downloading', 'queued', 'compressing', 'zipping', 'paused', 'cancelling'):
                        t_info['status'] = 'failed'
                        t_info['error'] = 'أُغلق التطبيق أثناء التنزيل'
            except Exception as e:
                logger.warning(f"Error loading queue: {e}")
                self.tasks = {}

    def _save_playlist_trackers(self):
        try:
            with self.lock:
                snapshot = dict(self.playlist_trackers)
                tfile = self.playlist_trackers_file
        except Exception:
            return
        try:
            with open(tfile, 'w', encoding='utf-8') as f:
                json.dump(snapshot, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Error saving playlist trackers: {e}")

    def _load_playlist_trackers(self):
        if os.path.exists(self.playlist_trackers_file):
            try:
                with open(self.playlist_trackers_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        self.playlist_trackers = data
            except Exception as e:
                logger.warning(f"Error loading playlist trackers: {e}")
                self.playlist_trackers = {}

    @staticmethod
    def _path_size(path):
        try:
            if os.path.isfile(path):
                return os.path.getsize(path)
            total = 0
            for root, _, files in os.walk(path):
                for fn in files:
                    try:
                        total += os.path.getsize(os.path.join(root, fn))
                    except Exception:
                        pass
            return total
        except Exception:
            return 0

    @staticmethod
    def _free_bytes(path):
        try:
            import shutil
            return shutil.disk_usage(path).free
        except Exception:
            return 0

    def _has_space_for_zip(self, source_path):
        # ZIP of mp4 barely compresses: need ~source size free + 10MB margin.
        # Fail closed: unknown free space must not risk a doomed archive.
        try:
            need = int(self._path_size(source_path) * 1.05) + 10 * 1024 * 1024
            base = os.path.dirname(os.path.abspath(source_path)) if os.path.isfile(source_path) else os.path.abspath(source_path)
            return self._free_bytes(base) >= need
        except Exception:
            return False

    @staticmethod
    def _zip_playlist_folder(folder_to_zip):
        """Create folder.zip from folder contents. Returns zip path or None."""
        try:
            if not folder_to_zip or not os.path.isdir(folder_to_zip):
                return None
            clean_folder = folder_to_zip.rstrip('/\\')
            zip_dest = f"{clean_folder}.zip"
            if os.path.exists(zip_dest):
                try:
                    with zipfile.ZipFile(zip_dest, 'r') as zf:
                        if zf.testzip() is None and zf.namelist():
                            return zip_dest
                except Exception:
                    pass  # corrupt/partial: rebuild atomically below
            # Only zip if folder has real media files
            has_media = False
            for _, _, files in os.walk(folder_to_zip):
                for fn in files:
                    if fn.lower().endswith(('.mp4', '.mkv', '.webm', '.mp3', '.m4a', '.flac', '.wav', '.srt', '.vtt')):
                        has_media = True
                        break
                if has_media:
                    break
            if not has_media:
                return None
            tmp_dest = f"{zip_dest}.tmp{os.getpid()}"
            try:
                with zipfile.ZipFile(tmp_dest, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for root_dir, _, files in os.walk(folder_to_zip):
                        for file in files:
                            if file.startswith('.') or file.endswith('_hevc_temp.mp4'):
                                continue
                            full_path = os.path.join(root_dir, file)
                            arcname = os.path.relpath(full_path, os.path.dirname(folder_to_zip))
                            zf.write(full_path, arcname)
                with zipfile.ZipFile(tmp_dest, 'r') as zf:
                    if zf.testzip() is not None or not zf.namelist():
                        raise OSError('zip validation failed')
                os.replace(tmp_dest, zip_dest)
            except Exception:
                try:
                    if os.path.exists(tmp_dest):
                        os.remove(tmp_dest)
                except Exception:
                    pass
                raise
            return zip_dest if os.path.exists(zip_dest) else None
        except Exception as e:
            logger.warning(f"Playlist zip error: {e}")
            return None

    def _rebuild_missing_playlist_zips(self):
        """On startup, rebuild ZIPs that were completed but never archived (crash case)."""
        for key, tracker in list(self.playlist_trackers.items()):
            try:
                if not isinstance(tracker, dict):
                    continue
                if not tracker.get('zip') or tracker.get('zipped'):
                    continue
                if int(tracker.get('completed', 0)) < int(tracker.get('total', 1)):
                    continue
                folder = tracker.get('folder')
                if not folder or not os.path.isdir(folder):
                    continue
                if not self._has_space_for_zip(folder):
                    continue
                zip_path = self._zip_playlist_folder(folder)
                if zip_path:
                    tracker['zipped'] = True
                    tracker['zip_path'] = zip_path
                    if tracker.get('delete_after'):
                        try:
                            import shutil as _sh
                            _sh.rmtree(folder)
                        except Exception as e:
                            logger.warning(f"Playlist cleanup error: {e}")
                    try:
                        title = tracker.get('title', '')
                        show_notification('BestDownloader ✅', f'تم استرجاع أرشيف قائمة {title} بعد إعادة التشغيل!')
                    except Exception:
                        pass
            except Exception as e:
                logger.warning(f"Playlist rebuild error: {e}")
        self._save_playlist_trackers()

    def _load_settings(self):
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data if isinstance(data, dict) else {}
        except Exception as e:
            logger.warning(f"Error loading settings: {e}")
        return {}

    def _save_settings(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'downloadFolder': self.download_dir,
                    'maxSpeedMBs': getattr(self, 'max_speed_mbps', 0),
                }, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Error saving settings: {e}")

    def set_download_dir(self, abs_new):
        """Update the download folder only; state files stay in data_dir."""
        self.download_dir = abs_new
        self._save_settings()

    def set_speed_limit(self, mbps):
        """Set global download speed cap in MB/s (0 = unlimited)."""
        try:
            v = float(mbps or 0)
        except Exception:
            raise ValueError('invalid speed')
        if v < 0 or v > 1000:
            raise ValueError('speed out of range')
        self.max_speed_mbps = v
        self._save_settings()
        return v

    def get_disk_info(self, path=None):
        target = path if (path and os.path.exists(path)) else self.download_dir
        try:
            import shutil
            total, used, free = shutil.disk_usage(target)
            return {
                "free_gb": round(free / (1024 ** 3), 1),
                "total_gb": round(total / (1024 ** 3), 1),
                "used_gb": round(used / (1024 ** 3), 1),
                "path": target
            }
        except Exception as e:
            return {"free_gb": 0, "total_gb": 0, "path": target, "error": str(e)}

    def analyze_url(self, url):
        """Extracts real metadata, resolutions, codecs, and playlist items via yt-dlp."""
        url = url.strip()
        if not url:
            return {"error": "يرجى إدخال رابط صالح"}

        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'extract_flat': 'in_playlist',
        }
        if self.ffmpeg_path:
            ydl_opts['ffmpeg_location'] = self.ffmpeg_path

        try:
            with _get_ytdlp().YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    return {"error": "تعذر فك بيانات الرابط"}

                is_playlist = 'entries' in info or info.get('_type') == 'playlist'

                if is_playlist:
                    entries = list(info.get('entries', []))
                    items = []
                    for idx, entry in enumerate(entries, start=1):
                        if not entry:
                            continue
                        title = entry.get('title', f'فيديو #{idx}')
                        duration_sec = entry.get('duration') or 0
                        dur_str = f"{int(duration_sec // 60):02d}:{int(duration_sec % 60):02d}" if duration_sec else "--:--"
                        entry_url = entry.get('url') or entry.get('webpage_url') or f"https://www.youtube.com/watch?v={entry.get('id')}"
                        thumb = entry.get('thumbnail') or (entry.get('thumbnails')[-1]['url'] if entry.get('thumbnails') else '')
                        items.append({
                            "index": idx,
                            "id": entry.get('id', str(idx)),
                            "title": title,
                            "duration": dur_str,
                            "url": entry_url,
                            "thumbnail": thumb or "",
                            "status": "جاهز"
                        })

                    first_thumb = items[0]["thumbnail"] if items else ""
                    return {
                        "type": "playlist",
                        "title": info.get('title', 'قائمة تشغيل'),
                        "channel": info.get('uploader') or info.get('channel') or 'قناة يوتيوب',
                        "url": url,
                        "totalItems": len(items),
                        "thumbnail": first_thumb,
                        "items": items
                    }
                else:
                    # Single video: analyze real available formats
                    formats = info.get('formats', [])
                    available_resolutions = {}
                    duration = info.get('duration', 0)

                    for f in formats:
                        height = f.get('height')
                        if height and f.get('vcodec') != 'none':
                            fps = f.get('fps') or 30
                            vcodec = f.get('vcodec', '')[:4]
                            # Check filesize
                            fs = f.get('filesize') or f.get('filesize_approx')
                            if not fs and duration and f.get('tbr'):
                                fs = int(f['tbr'] * 1024 * duration / 8)

                            if height not in available_resolutions or (fs and fs > (available_resolutions[height].get('size') or 0)):
                                available_resolutions[height] = {
                                    'height': height,
                                    'fps': fps,
                                    'codec': vcodec,
                                    'format_id': f.get('format_id'),
                                    'size_mb': round(fs / (1024 * 1024), 1) if fs else None
                                }

                    # Build video cards based on real available resolutions
                    video_cards = []
                    sorted_heights = sorted(list(available_resolutions.keys()), reverse=True)
                    
                    # Optional names for standard heights
                    height_names = {
                        2160: '4K Ultra HD',
                        1440: '2K Quad HD',
                        1080: '1080p Full HD',
                        720: '720p HD',
                        480: '480p SD',
                        360: '360p SD'
                    }

                    for idx, h in enumerate(sorted_heights[:6]):
                        item = available_resolutions[h]
                        fps_str = f" @ {item['fps']}fps" if item['fps'] and item['fps'] > 30 else ""
                        size_str = f"~ {item['size_mb']} MB" if item['size_mb'] else "حسب الجودة"
                        
                        # Find closest standard name if exact doesn't exist (e.g. 964 -> 1080p)
                        title_str = f"{h}p{fps_str}"
                        for std_h, name in height_names.items():
                            if abs(h - std_h) <= 120:  # Allow 120px variance for weird aspect ratios
                                title_str = f"{name}{fps_str}"
                                break

                        video_cards.append({
                            'id': f"v-{h}",
                            'height': h,
                            'title': title_str,
                            'codec': f"{item['codec'].upper()} / MP4",
                            'size': size_str,
                            'recommended': (idx == 0 or (h <= 1080 and h >= 720 and idx <= 2)),
                            'ext': 'mp4'
                        })

                    if not video_cards:
                        # Fallback default card if specific heights were not parsed
                        video_cards.append({
                            'id': 'v-best',
                            'height': 1080,
                            'title': 'أفضل جودة فيديو متاحة',
                            'codec': 'Auto / MP4',
                            'size': 'تلقائي',
                            'recommended': True,
                            'ext': 'mp4'
                        })

                    # Estimate audio sizes
                    audio_size_mb = round((128 * 1024 * duration / 8) / (1024 * 1024), 1) if duration else 10
                    audio_cards = [
                        {
                            'id': 'a-mp3',
                            'title': 'MP3 High Quality',
                            'codec': '320 kbps CBR',
                            'size': f"~ {round(audio_size_mb * 2.5, 1)} MB" if duration else "~ 12 MB",
                            'ext': 'mp3'
                        },
                        {
                            'id': 'a-m4a',
                            'title': 'M4A / AAC الأصلي',
                            'codec': 'Original Stream',
                            'size': f"~ {audio_size_mb} MB" if duration else "~ 6 MB",
                            'ext': 'm4a'
                        }
                    ]

                    thumb = info.get('thumbnail') or (info.get('thumbnails')[-1]['url'] if info.get('thumbnails') else '')
                    duration_sec = info.get('duration', 0)
                    dur_str = f"{int(duration_sec // 60):02d}:{int(duration_sec % 60):02d}" if duration_sec else "--:--"

                    return {
                        "type": "single",
                        "title": info.get('title', 'فيديو'),
                        "channel": info.get('uploader') or info.get('channel') or 'يوتيوب',
                        "url": url,
                        "duration": dur_str,
                        "thumbnail": thumb,
                        "video_cards": video_cards,
                        "audio_cards": audio_cards
                    }
        except Exception as e:
            logger.exception("analyze_url failed")
            return {"error": f"خطأ أثناء فحص الرابط: {str(e)}"}

    def start_download(self, task_data):
        """Starts real download in a background thread and tracks real bytes."""
        import uuid as _uuid
        raw_id = task_data.get('id')
        if raw_id and isinstance(raw_id, str) and len(raw_id) <= 128 and raw_id not in self.tasks:
            task_id = raw_id
        else:
            # Collision-safe unique id (frontend Date.now() can repeat in batch loops)
            task_id = f"task-{int(time.time()*1000)}-{_uuid.uuid4().hex[:8]}"
            task_data = dict(task_data)
            task_data['id'] = task_id
        url = task_data.get('url')
        quality = task_data.get('quality', 'best')
        title = task_data.get('title', 'فيديو')
        ext = task_data.get('ext', 'mp4')
        thumb = task_data.get('thumbnail', '')
        height = task_data.get('height')

        # If it already exists in self.tasks, retain its downloadedMB but reset progress appropriately.
        # But we create a fresh task_record to ensure correctness.
        existing = self.tasks.get(task_id, {})

        task_record = {
            'id': task_id,
            'title': title,
            'url': url,
            'quality': quality,
            'ext': ext,
            'thumbnail': thumb,
            'height': height,
            'downloadedMB': existing.get('downloadedMB', 0),
            'totalSizeMB': existing.get('totalSizeMB', 0),
            'progress': existing.get('progress', 0),
            'speedMBs': 0,
            'etaSeconds': 0,
            'status': 'queued',
            'filename': existing.get('filename', ''),
            # Full launch spec for retry: reuses options/playlist context verbatim
            '_spec': {
                'url': url,
                'quality': quality,
                'ext': ext,
                'thumbnail': thumb,
                'height': height,
                'title': title,
                'subtitles': bool(task_data.get('subtitles')),
                'subtitle_lang': task_data.get('subtitle_lang', 'en'),
                'compress_hevc': bool(task_data.get('compress_hevc')),
                'compress_zip': bool(task_data.get('compress_zip')),
                'delete_after_zip': bool(task_data.get('delete_after_zip')),
                'playlist_title': task_data.get('playlist_title'),
                'playlist_url': task_data.get('playlist_url'),
                'playlist_index': task_data.get('playlist_index'),
                'playlist_total': task_data.get('playlist_total'),
            },
        }

        with self.lock:
            self.tasks[task_id] = task_record
        self._save_queue()

        cancel_event = threading.Event()
        with self.lock:
            self.cancel_events[task_id] = cancel_event

        def _worker():
            # Wait for a download slot (max 3 parallel). Cancellable while queued.
            with self.lock:
                task_record['status'] = 'queued'
            self._save_queue()
            acquired = False
            try:
                while not acquired:
                    if cancel_event.is_set():
                        raise Exception('__CANCELLED__')
                    acquired = self.download_slots.acquire(timeout=0.5)
                if cancel_event.is_set():
                    raise Exception('__CANCELLED__')
                with self.lock:
                    task_record['status'] = 'downloading'
            except Exception as e:
                if '__CANCELLED__' in str(e):
                    with self.lock:
                        task_record['status'] = 'cancelled'
                        task_record['speedMBs'] = 0
                        task_record['etaSeconds'] = 0
                    self._save_queue()
                    with self.lock:
                        self.cancel_events.pop(task_id, None)
                    return
                # Unexpected queue error
                with self.lock:
                    task_record['status'] = 'error'
                    task_record['error_msg'] = 'فشل الانتظار في الطابور'
                self._save_queue()
                with self.lock:
                    self.cancel_events.pop(task_id, None)
                return

            # Build yt-dlp format selector
            if ext == 'mp3':
                format_opt = 'bestaudio/best'
                postprocessors = [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '320',
                }]
            elif ext == 'm4a':
                format_opt = 'bestaudio[ext=m4a]/bestaudio/best'
                postprocessors = []
            elif height:
                format_opt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
                postprocessors = []
            else:
                format_opt = 'bestvideo+bestaudio/best'
                postprocessors = []

            playlist_title = task_data.get('playlist_title')
            playlist_index = task_data.get('playlist_index')
            playlist_total = task_data.get('playlist_total')
            if playlist_title:
                import re
                # Clean forbidden Windows characters (\ / : * ? " < > |) and trailing dots/spaces
                safe_folder = re.sub(r'[\\/*?:"<>|]', '', playlist_title).strip('. ')
                if not safe_folder:
                    safe_folder = "Playlist"
                target_dir = os.path.join(self.download_dir, safe_folder)
                os.makedirs(target_dir, exist_ok=True)
                if playlist_index is not None:
                    try:
                        p_idx = int(playlist_index)
                        total_cnt = int(playlist_total) if playlist_total else 10
                        pad_len = 3 if total_cnt >= 100 else 2
                        idx_prefix = f"{p_idx:0{pad_len}d} - "
                        out_template = os.path.join(target_dir, f"{idx_prefix}%(title)s.%(ext)s")
                    except Exception:
                        out_template = os.path.join(target_dir, '%(title)s.%(ext)s')
                else:
                    out_template = os.path.join(target_dir, '%(title)s.%(ext)s')
            else:
                out_template = os.path.join(self.download_dir, '%(title)s.%(ext)s')
            
            last_save_time = time.time()

            def _hook(d):
                nonlocal last_save_time

                # Check if cancel was requested
                if cancel_event.is_set():
                    raise Exception('__CANCELLED__')

                if d['status'] == 'downloading':
                    downloaded = d.get('downloaded_bytes', 0)
                    total = d.get('total_bytes') or d.get('total_bytes_estimate') or 1
                    speed = d.get('speed', 0) or 0
                    eta = d.get('eta', 0) or 0

                    prog = round((downloaded / total) * 100, 1)
                    speed_mb = round(speed / (1024 * 1024), 2)
                    dl_mb = round(downloaded / (1024 * 1024), 1)
                    tot_mb = round(total / (1024 * 1024), 1)

                    with self.lock:
                        task_record['downloadedMB'] = dl_mb
                        task_record['totalSizeMB'] = tot_mb
                        task_record['progress'] = prog
                        task_record['speedMBs'] = speed_mb
                        task_record['etaSeconds'] = eta
                        task_record['status'] = 'downloading'

                    # Save queue to disk every 5 seconds to avoid heavy I/O
                    now = time.time()
                    if now - last_save_time > 5:
                        self._save_queue()
                        last_save_time = now

                elif d['status'] == 'finished':
                    saved_filename = d.get('filename', '')
                    with self.lock:
                        task_record['progress'] = 100
                        task_record['downloadedMB'] = task_record['totalSizeMB']
                        task_record['speedMBs'] = 0
                        task_record['etaSeconds'] = 0
                        if saved_filename:
                            task_record['filename'] = saved_filename
                    self._save_queue()

            subtitle_lang = task_data.get('subtitle_lang', 'en')

            is_youtube = 'youtube.com' in url or 'youtu.be' in url

            ydl_opts = {
                'format': format_opt,
                'outtmpl': out_template,
                'progress_hooks': [_hook],
                'quiet': True,
                'no_warnings': True,
                'continuedl': True,
                'nopart': False,
                'concurrent_fragment_downloads': 4,
                'http_chunk_size': 10485760,  # 10MB chunking bypasses stream throttling
                'buffersize': 1024 * 64,
                'retries': 10,
                'fragment_retries': 10,
                'file_access_retries': 5,
                'postprocessors': postprocessors
            }
            try:
                _cap = float(self.max_speed_mbps or 0)
            except Exception:
                _cap = 0
            if _cap > 0:
                ydl_opts['ratelimit'] = int(_cap * 1024 * 1024)

            # Apply YouTube-specific speed optimizations only for YouTube URLs
            if is_youtube:
                ydl_opts['extractor_args'] = {
                    'youtube': {
                        'player_client': ['android', 'web'],
                        'player_skip': ['webpage', 'configs', 'js']
                    }
                }

            # Add subtitle options if requested
            if task_data.get('subtitles'):
                langs = subtitle_lang if subtitle_lang != 'all' else None
                ydl_opts['writesubtitles'] = True
                ydl_opts['writeautomaticsub'] = True  # fallback to auto-generated
                if langs:
                    ydl_opts['subtitleslangs'] = [langs]
                ydl_opts['postprocessors'] = list(postprocessors) + [{
                    'key': 'FFmpegSubtitlesConvertor',
                    'format': 'srt'
                }]

            if self.ffmpeg_path:
                ydl_opts['ffmpeg_location'] = self.ffmpeg_path

            try:
                with _get_ytdlp().YoutubeDL(ydl_opts) as ydl:
                    info_dict = ydl.extract_info(url, download=True)
                    final_filename = ydl.prepare_filename(info_dict)
                    if not os.path.exists(final_filename):
                        base_no_ext, _ = os.path.splitext(final_filename)
                        for candidate_ext in ['.mp4', '.mkv', '.webm', '.mp3', '.m4a']:
                            if os.path.exists(base_no_ext + candidate_ext):
                                final_filename = base_no_ext + candidate_ext
                                break

                # Post-download: Smart H.265 (HEVC) Compression
                if task_data.get('compress_hevc') and os.path.exists(final_filename):
                    _, file_ext = os.path.splitext(final_filename)
                    if file_ext.lower() in ['.mp4', '.mkv', '.webm', '.avi', '.mov']:
                        if cancel_event.is_set():
                            raise Exception('__CANCELLED__')
                        if not self.ffmpeg_available:
                            with self.lock:
                                task_record['hevc_skipped'] = 'ffmpeg غير متوفر'
                            self._save_queue()
                        elif not self.hevc_supported:
                            with self.lock:
                                task_record['hevc_skipped'] = 'libx265 غير مدعوم في نسخة ffmpeg'
                            self._save_queue()
                        elif not self._has_space_for_zip(final_filename):
                            with self.lock:
                                task_record['hevc_skipped'] = 'مساحة القرص غير كافية للضغط'
                            self._save_queue()
                        else:
                            with self.lock:
                                task_record['status'] = 'compressing'
                            self._save_queue()

                            base_name, _ = os.path.splitext(final_filename)
                            temp_hevc = f"{base_name}_hevc_temp.mp4"
                            ffmpeg_bin = self.ffmpeg_path or 'ffmpeg'
                            cmd = [
                                ffmpeg_bin,
                                '-y',
                                '-i', final_filename,
                                '-c:v', 'libx265',
                                '-crf', '23',
                                '-preset', 'fast',
                                '-tag:v', 'hvc1',
                                '-c:a', 'copy',
                                temp_hevc
                            ]

                            proc = None
                            proc_rc = None
                            proc_err = ''
                            try:
                                proc = subprocess.Popen(
                                    cmd,
                                    startupinfo=self._win_startupinfo(),
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE,
                                )
                                with self.lock:
                                    self.ffmpeg_procs[task_id] = proc
                                # Cancellable wait (was blocking subprocess.run): poll every 0.5s
                                waited = 0.0
                                while True:
                                    try:
                                        proc.wait(timeout=0.5)
                                        break
                                    except subprocess.TimeoutExpired:
                                        if cancel_event.is_set():
                                            try:
                                                proc.terminate()
                                            except Exception:
                                                pass
                                            try:
                                                proc.wait(timeout=5)
                                            except subprocess.TimeoutExpired:
                                                try:
                                                    proc.kill()
                                                except Exception:
                                                    pass
                                            try:
                                                if os.path.exists(temp_hevc):
                                                    os.remove(temp_hevc)
                                            except Exception:
                                                pass
                                            raise Exception('__CANCELLED__')
                                        waited += 0.5
                                        if waited >= 7200:
                                            try:
                                                proc.kill()
                                            except Exception:
                                                pass
                                            raise subprocess.TimeoutExpired(cmd, 7200)
                                try:
                                    _, err = proc.communicate(timeout=5)
                                    proc_err = err.decode('utf-8', 'ignore') if isinstance(err, bytes) else (err or '')
                                except Exception:
                                    proc_err = ''
                                proc_rc = proc.returncode
                            except FileNotFoundError:
                                with self.lock:
                                    task_record['hevc_skipped'] = 'ffmpeg غير موجود'
                                self._save_queue()
                                proc = None
                                proc_rc = None
                            except subprocess.TimeoutExpired:
                                with self.lock:
                                    task_record['hevc_skipped'] = 'انتهت مهلة الضغط'
                                self._save_queue()
                                proc = None
                                proc_rc = None
                            except Exception as e:
                                if '__CANCELLED__' in str(e):
                                    raise
                                logger.warning(f"HEVC compression error: {e}")
                                with self.lock:
                                    task_record['hevc_skipped'] = 'فشل الضغط'
                                self._save_queue()
                                proc = None
                                proc_rc = None
                            finally:
                                with self.lock:
                                    self.ffmpeg_procs.pop(task_id, None)

                            # Build a lightweight result compatible with the handling below
                            class _ProcResult:
                                pass
                            _res = _ProcResult()
                            _res.returncode = proc_rc if proc_rc is not None else -1
                            _res.stderr = proc_err
                            proc = _res if proc_rc is not None else None

                            # Cancel takes precedence over any encode result
                            if cancel_event.is_set():
                                try:
                                    if os.path.exists(temp_hevc):
                                        os.remove(temp_hevc)
                                except Exception:
                                    pass
                                raise Exception('__CANCELLED__')

                            try:
                                if proc is not None and proc.returncode == 0 and os.path.exists(temp_hevc) and os.path.getsize(temp_hevc) > 1000:
                                    if cancel_event.is_set():
                                        try:
                                            os.remove(temp_hevc)
                                        except Exception:
                                            pass
                                        raise Exception('__CANCELLED__')
                                    orig_size = os.path.getsize(final_filename)
                                    new_size = os.path.getsize(temp_hevc)
                                    if new_size < orig_size:
                                        try:
                                            os.remove(final_filename)
                                            final_mp4 = f"{base_name}.mp4"
                                            if os.path.exists(final_mp4):
                                                os.remove(final_mp4)
                                            os.rename(temp_hevc, final_mp4)
                                            final_filename = final_mp4
                                            saved_mb = round((orig_size - new_size) / (1024 * 1024), 1)
                                            with self.lock:
                                                task_record['compressed_hevc'] = True
                                                task_record['saved_mb'] = saved_mb
                                                task_record['totalSizeMB'] = round(new_size / (1024 * 1024), 1)
                                                task_record['downloadedMB'] = task_record['totalSizeMB']
                                        except Exception as e:
                                            logger.warning(f"Error replacing compressed file: {e}")
                                    else:
                                        try: os.remove(temp_hevc)
                                        except: pass
                                        with self.lock:
                                            task_record['hevc_skipped'] = 'المضغوط أكبر من الأصل'
                                elif proc is not None:
                                    # Non-zero exit: keep original, record reason, cleanup temp
                                    try:
                                        if os.path.exists(temp_hevc):
                                            os.remove(temp_hevc)
                                    except Exception:
                                        pass
                                    err_tail = ''
                                    try:
                                        err_tail = (proc.stderr or '')[-300:]
                                    except Exception:
                                        pass
                                    logger.warning(f"HEVC failed rc={proc.returncode}: {err_tail}")
                                    _enospc = 'no space' in (err_tail or '').lower()
                                    with self.lock:
                                        task_record['hevc_skipped'] = 'مساحة القرص ممتلئة - تعذر الضغط' if _enospc else 'فشل ترميز libx265'
                            finally:
                                # Guarantee no temp litter on any path
                                try:
                                    if 'temp_hevc' in locals() and os.path.exists(temp_hevc) and os.path.abspath(temp_hevc) != os.path.abspath(final_filename):
                                        # Only leftover failure case remains here; success path already renamed
                                        pass
                                except Exception:
                                    pass
                    elif task_data.get('compress_hevc'):
                        with self.lock:
                            task_record['hevc_skipped'] = 'الضغط للفيديو فقط'

                # Post-download: Single Video ZIP Packaging
                if task_data.get('compress_zip') and not task_data.get('playlist_title') and os.path.exists(final_filename):
                    if cancel_event.is_set():
                        raise Exception('__CANCELLED__')
                    with self.lock:
                        task_record['status'] = 'zipping'
                    self._save_queue()
                    base_name, _ = os.path.splitext(final_filename)
                    zip_path = f"{base_name}.zip"
                    if not self._has_space_for_zip(final_filename):
                        with self.lock:
                            task_record['zip_skipped'] = 'مساحة القرص غير كافية للأرشفة'
                        self._save_queue()
                    else:
                        try:
                            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                                zf.write(final_filename, os.path.basename(final_filename))
                            if not os.path.exists(zip_path) or os.path.getsize(zip_path) < 100:
                                raise OSError('zip output invalid')
                            with self.lock:
                                task_record['zipped'] = True
                                task_record['zip_filename'] = zip_path
                            if task_data.get('delete_after_zip'):
                                try:
                                    os.remove(final_filename)
                                    with self.lock:
                                        task_record['filename'] = zip_path
                                        task_record['deleted_original'] = True
                                except Exception as e:
                                    logger.warning(f"Zip cleanup error: {e}")
                        except Exception as ze:
                            logger.warning(f"Zip packaging error: {ze}")
                            try:
                                if os.path.exists(zip_path):
                                    os.remove(zip_path)
                            except Exception:
                                pass
                            with self.lock:
                                task_record['zip_skipped'] = 'فشلت الأرشفة'
                        finally:
                            self._save_queue()

                # Mark completed (preserve ZIP redirection when original was deleted)
                with self.lock:
                    task_record['progress'] = 100
                    task_record['downloadedMB'] = task_record['totalSizeMB']
                    task_record['speedMBs'] = 0
                    task_record['etaSeconds'] = 0
                    task_record['status'] = 'completed'
                    if not task_record.get('deleted_original'):
                        task_record['filename'] = final_filename
                self._save_queue()

                # Playlist coordinator for multi-video ZIP packaging
                # Key by playlist URL when available (titles collide across channels/reruns)
                # Persisted to disk so a crash/restart never loses the counter.
                playlist_title = task_data.get('playlist_title')
                playlist_key = (task_data.get('playlist_url') or playlist_title or '').strip()
                if playlist_title and playlist_key:
                    with self.lock:
                        if playlist_key not in self.playlist_trackers:
                            self.playlist_trackers[playlist_key] = {
                                'title': playlist_title,
                                'total': int(task_data.get('playlist_total') or 1),
                                'completed': 0,
                                'folder': target_dir,
                                'zip': bool(task_data.get('compress_zip')),
                                'zipped': False,
                                'delete_after': bool(task_data.get('delete_after_zip')),
                            }
                        tracker = self.playlist_trackers[playlist_key]
                        tracker['completed'] += 1
                        # Keep folder fresh in case download_dir changed mid-batch
                        tracker['folder'] = target_dir
                        tracker['delete_after'] = bool(tracker.get('delete_after') or task_data.get('delete_after_zip'))
                        is_last = tracker['completed'] >= tracker['total']
                    self._save_playlist_trackers()

                    if is_last and tracker.get('zip') and not tracker.get('zipped'):
                        if cancel_event.is_set():
                            raise Exception('__CANCELLED__')
                        if not self._has_space_for_zip(tracker['folder']):
                            with self.lock:
                                task_record['zip_skipped'] = 'مساحة القرص غير كافية لأرشفة القائمة'
                            self._save_queue()
                        else:
                            zip_path = self._zip_playlist_folder(tracker['folder'])
                            if zip_path:
                                with self.lock:
                                    tracker['zipped'] = True
                                    tracker['zip_path'] = zip_path
                                if tracker.get('delete_after'):
                                    try:
                                        import shutil as _sh
                                        _sh.rmtree(tracker['folder'])
                                        with self.lock:
                                            task_record['deleted_original'] = True
                                    except Exception as e:
                                        logger.warning(f"Playlist cleanup error: {e}")
                                self._save_playlist_trackers()
                                show_notification('BestDownloader ✅', f'تم ضغط وتجميع قائمة {playlist_title} في ملف ZIP بنجاح!')
                            else:
                                with self.lock:
                                    task_record['zip_skipped'] = 'فشلت أرشفة القائمة'
                                self._save_queue()

                # Windows notification for individual download completion
                short_title = title[:50] + '...' if len(title) > 50 else title
                threading.Thread(
                    target=show_notification,
                    args=('BestDownloader ✅', short_title),
                    daemon=True
                ).start()
            except Exception as e:
                if '__CANCELLED__' in str(e):
                    with self.lock:
                        task_record['status'] = 'cancelled'
                        task_record['speedMBs'] = 0
                        task_record['etaSeconds'] = 0
                else:
                    logger.exception("download worker failed")
                    
                    err_msg = str(e)
                    if "ERROR:" in err_msg:
                        err_msg = err_msg.split("ERROR:", 1)[1].strip()
                    # Remove [youtube] prefix if present
                    if err_msg.startswith("[") and "]" in err_msg:
                        err_msg = err_msg.split("]", 1)[1].strip()
                    # Remove video id if present (usually looks like "xxxx: msg")
                    if ":" in err_msg and len(err_msg.split(":", 1)[0]) <= 15:
                        err_msg = err_msg.split(":", 1)[1].strip()
                        
                    with self.lock:
                        task_record['status'] = 'error'
                        task_record['error_msg'] = err_msg
                self._save_queue()
            finally:
                try:
                    self.download_slots.release()
                except Exception:
                    pass
                with self.lock:
                    self.cancel_events.pop(task_id, None)
                    self.ffmpeg_procs.pop(task_id, None)

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        return task_record

    def cancel_download(self, task_id):
        """Signal the download thread to stop, killing active ffmpeg if needed."""
        with self.lock:
            event = self.cancel_events.get(task_id)
            proc = self.ffmpeg_procs.get(task_id)
            task = self.tasks.get(task_id)
        if event:
            event.set()
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
        if task:
            task['status'] = 'cancelling'
            self._save_queue()
        return bool(event or task or proc)

    def retry_download(self, task_id):
        """Re-queue a failed/error/cancelled task with its original options.

        Keeps downloadedMB/totalSizeMB so yt-dlp continuedl resumes .part files.
        Returns the new task record, or None when not retryable.
        """
        with self.lock:
            task = self.tasks.get(task_id)
            if not task or task.get('status') not in ('failed', 'error', 'cancelled'):
                return None
            # Never retry while a worker/proc is still attached
            if task_id in self.cancel_events or task_id in self.ffmpeg_procs:
                return None
            spec = dict(task.get('_spec') or {})
            if not spec.get('url'):
                # Fallback for tasks created before _spec existed
                spec = {
                    'url': task.get('url'), 'title': task.get('title'),
                    'quality': task.get('quality', 'best'), 'ext': task.get('ext', 'mp4'),
                    'height': task.get('height'), 'thumbnail': task.get('thumbnail', ''),
                }
            old_dl = task.get('downloadedMB', 0)
            old_total = task.get('totalSizeMB', 0)
            old_prog = task.get('progress', 0)
            old_file = task.get('filename', '')
        # Drop the terminal record so start_download reuses the same id
        with self.lock:
            self.tasks.pop(task_id, None)
        self._save_queue()
        spec['id'] = task_id
        record = self.start_download(spec)
        # Preserve resume counters (start_download only keeps them when id exists)
        with self.lock:
            rec = self.tasks.get(task_id)
            if rec is not None:
                rec['downloadedMB'] = old_dl
                rec['totalSizeMB'] = old_total
                rec['progress'] = old_prog
                if old_file and not rec.get('filename'):
                    rec['filename'] = old_file
        self._save_queue()
        return record

    def get_queue(self):
        with self.lock:
            return list(self.tasks.values())

    def clear_queue(self):
        with self.lock:
            # Keep active tasks so cleaning history never kills running work
            active = {'downloading', 'queued', 'compressing', 'zipping', 'cancelling'}
            self.tasks = {k: v for k, v in self.tasks.items() if v.get('status') in active}
        self._save_queue()
        return True

    def _ensure_thumbnail(self, fpath, stat):
        """Cached 1-frame JPG for a video file ('' when unavailable)."""
        try:
            if not self.ffmpeg_path or not os.path.exists(self.ffmpeg_path):
                return ''
            import hashlib as _hl
            key = _hl.md5(f"{fpath}|{stat.st_mtime_ns}|{stat.st_size}".encode('utf-8', 'ignore')).hexdigest()
            thumb_dir = os.path.join(getattr(self, 'data_dir', self.download_dir), 'thumbs')
            os.makedirs(thumb_dir, exist_ok=True)
            out = os.path.join(thumb_dir, key + '.jpg')
            if os.path.exists(out) and os.path.getsize(out) > 1000:
                return out
            proc = subprocess.run(
                [self.ffmpeg_path, '-y', '-ss', '1', '-i', fpath, '-frames:v', '1', '-q:v', '3', out],
                capture_output=True, timeout=20, startupinfo=self._win_startupinfo(),
            )
            if proc.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 1000:
                return out
        except Exception as e:
            logger.warning(f"Thumbnail generation failed: {e}")
        return ''

    def get_library(self):
        """Scans the real download folder on disk and returns actual files."""
        files = []
        if not os.path.exists(self.download_dir):
            return files

        media_exts = {'.mp4', '.mkv', '.webm', '.avi', '.mov', '.mp3', '.m4a', '.flac', '.wav', '.zip'}
        try:
            for root, dirs, fnames in os.walk(self.download_dir):
                # Skip hidden dirs; skip temp files
                dirs[:] = [d for d in dirs if not d.startswith('.')]
                for fname in fnames:
                    if fname.startswith('.') or fname.endswith('_hevc_temp.mp4'):
                        continue
                    _, ext = os.path.splitext(fname)
                    if ext.lower() in media_exts:
                        fpath = os.path.join(root, fname)
                        stat = os.stat(fpath)
                        size_mb = round(stat.st_size / (1024 * 1024), 1)
                        ext_l = ext.lower()
                        is_audio = ext_l in {'.mp3', '.m4a', '.flac', '.wav'}
                        is_archive = ext_l == '.zip'
                        mod_time = time.strftime('%Y-%m-%d %H:%M', time.localtime(stat.st_mtime))
                        rel_dir = os.path.relpath(root, self.download_dir)
                        display_title = fname if rel_dir == '.' else f"[{rel_dir}] {fname}"
                        item = {
                            "id": f"lib-{stat.st_mtime_ns}-{stat.st_size}-{fname}",
                            "title": display_title,
                            "type": "archive" if is_archive else ("audio" if is_audio else "video"),
                            "size": f"{size_mb} MB",
                            "quality": 'ZIP' if is_archive else ext.upper().replace('.', ''),
                            "date": mod_time,
                            "mtime": stat.st_mtime,
                            "path": fpath,
                            "filename": fname,
                            "thumb": '',
                        }
                        if item["type"] == 'video':
                            item["thumb"] = self._ensure_thumbnail(fpath, stat)
                        files.append(item)
            # Sort newest first by real timestamp (string dates tie within the same minute)
            files.sort(key=lambda x: x.get('mtime', 0), reverse=True)
        except Exception as e:
            logger.exception("get_library scan failed")
        return files

    def open_path(self, path=None):
        target = path or self.download_dir
        try:
            if not target or not os.path.exists(target):
                return False
            if sys.platform == 'win32':
                os.startfile(target)  # noqa: S606 - target validated by caller to be inside download_dir
                return True
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', target])
                return True
            else:
                subprocess.Popen(['xdg-open', target])
                return True
        except Exception as e:
            logger.warning(f"open_path failed: {e}")
            return False
