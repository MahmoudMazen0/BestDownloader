import os
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class TestFinalFixes(unittest.TestCase):
    def test_corrupt_existing_playlist_zip_is_rebuilt_not_accepted(self):
        import downloader_engine as de
        tmp = tempfile.mkdtemp(prefix="bd_c1_")
        folder = os.path.join(tmp, "PL")
        os.makedirs(folder)
        with open(os.path.join(folder, "01.mp4"), "w") as f:
            f.write("x" * 2000)
        with open(folder + ".zip", "wb") as f:
            f.write(b"garbage-partial")
        out = de.RealDownloaderEngine._zip_playlist_folder(folder)
        self.assertTrue(out and os.path.exists(out), out)
        with zipfile.ZipFile(out) as zf:
            self.assertIsNone(zf.testzip())
            self.assertIn("PL/01.mp4", zf.namelist())
        self.assertTrue(os.path.isdir(folder), "folder must survive rebuild")

    def test_failed_playlist_zip_leaves_no_partial_and_keeps_folder(self):
        import downloader_engine as de
        tmp = tempfile.mkdtemp(prefix="bd_c1b_")
        folder = os.path.join(tmp, "PL2")
        os.makedirs(folder)
        with open(os.path.join(folder, "01.mp4"), "w") as f:
            f.write("x" * 2000)
        orig = zipfile.ZipFile
        def boom(*a, **k):
            raise OSError("No space left on device")
        de.zipfile.ZipFile = boom
        try:
            out = de.RealDownloaderEngine._zip_playlist_folder(folder)
        finally:
            de.zipfile.ZipFile = orig
        self.assertIsNone(out)
        self.assertFalse(os.path.exists(folder + ".zip"))
        self.assertTrue(os.path.isdir(folder))

    def test_webview2_recovery_html_has_arabic_download_action(self):
        import main
        html = main.webview2_recovery_html()
        self.assertIn("WebView2", html)
        self.assertIn(main.WEBVIEW2_DOWNLOAD_URL, html)
        self.assertIn("تحميل", html)

    def test_app_version_is_3(self):
        import backend_server as bs
        self.assertEqual(bs.APP_VERSION, "3.0.0")

    def test_settings_persist_and_queue_lives_in_data_dir(self):
        import downloader_engine as de
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "dl")
            eng = de.RealDownloaderEngine(download_dir=dl)
            self.assertTrue(eng.queue_file.startswith(eng.data_dir), eng.queue_file)
            eng.set_speed_limit(4.5)
            eng2 = de.RealDownloaderEngine(download_dir=dl)
            self.assertEqual(eng2.max_speed_mbps, 4.5)

    def test_has_space_fails_closed_on_error(self):
        import downloader_engine as de
        eng = de.RealDownloaderEngine(download_dir=tempfile.mkdtemp(prefix="bd_sp_"))
        orig = de.RealDownloaderEngine._free_bytes
        de.RealDownloaderEngine._free_bytes = staticmethod(lambda p: (_ for _ in ()).throw(OSError("boom")))
        try:
            self.assertFalse(eng._has_space_for_zip(eng.download_dir))
        finally:
            de.RealDownloaderEngine._free_bytes = orig

    def test_new_ui_has_playlist_picker_and_sse_and_safe_escape(self):
        with open(os.path.join(ROOT, "ui", "app.js"), encoding="utf-8") as f:
            app = f.read()
        self.assertIn("/api/stream", app)
        self.assertIn("playlist-list", app)
        self.assertIn("&amp;", app)  # local escape fallback, not raw String()
        self.assertIn("download_url", app)  # validated before href use (checked in code review fix)


if __name__ == "__main__":
    unittest.main()
