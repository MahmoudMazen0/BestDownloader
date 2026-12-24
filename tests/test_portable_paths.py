import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class TestPortablePaths(unittest.TestCase):
    def test_default_download_is_user_downloads_not_fixed_drive(self):
        import downloader_engine as de
        import shutil
        tmp = tempfile.mkdtemp(prefix="bd_paths_")
        try:
            eng = de.RealDownloaderEngine(download_dir=os.path.join(tmp, "dl"))
            self.assertTrue(hasattr(eng, "default_download_dir"))
            p = eng.default_download_dir()
            self.assertTrue(p.endswith(os.path.join("Downloads", "BestDownloader")), p)
            self.assertNotIn("D:", p)
        finally:
            del eng
            shutil.rmtree(tmp, ignore_errors=True)

    def test_resolve_data_dir_prefers_writable_exe_dir(self):
        import downloader_engine as de
        with tempfile.TemporaryDirectory() as tmp:
            path, portable = de.resolve_data_dir(base_dir=tmp)
            self.assertTrue(portable)
            self.assertEqual(path, os.path.join(tmp, "BestDownloader-data"))
            self.assertTrue(os.path.isdir(path))

    def test_resolve_data_dir_falls_back_when_unwritable(self):
        import downloader_engine as de
        with tempfile.TemporaryDirectory() as tmp:
            blocker = os.path.join(tmp, "blocker-file")
            with open(blocker, "w", encoding="utf-8") as f:
                f.write("x")
            # base_dir is a file -> cannot create BestDownloader-data under it
            path, portable = de.resolve_data_dir(base_dir=blocker, local_app_data=tmp)
            self.assertFalse(portable)
            self.assertEqual(path, os.path.join(tmp, "BestDownloader"))

    def test_spec_bundles_ui_and_build_gates_libx265(self):
        with open(os.path.join(ROOT, "BestDownloader.spec"), encoding="utf-8") as f:
            spec = f.read()
        self.assertIn("('ui', 'ui')", spec)
        with open(os.path.join(ROOT, "build.ps1"), encoding="utf-8") as f:
            build = f.read()
        self.assertIn("libx265", build)
        self.assertIn("encoder=libx265", build)


if __name__ == "__main__":
    unittest.main()
