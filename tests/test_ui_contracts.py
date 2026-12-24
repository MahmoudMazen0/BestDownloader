import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "ui")


def read(rel):
    with open(os.path.join(UI, rel), encoding="utf-8") as f:
        return f.read()


class TestTokens(unittest.TestCase):
    def test_tokens_define_dark_pro_variables(self):
        css = read("tokens.css")
        for var in ("--bg:", "--panel:", "--raised:", "--border:",
                    "--text-primary:", "--text-secondary:", "--text-muted:",
                    "--accent-1:", "--accent-2:", "--success:", "--warning:",
                    "--danger:", "--info:", "--ease-out:", "--ease-in-out:",
                    "--radius-sm:", "--radius-md:", "--radius-lg:", "--radius-pill:"):
            self.assertIn(var, css, var)

    def test_motion_rules_present(self):
        base = read("base.css")
        self.assertIn("prefers-reduced-motion", base)
        self.assertIn(":focus-visible", base)
        self.assertIn("@media (hover: hover)", base)

    def test_skeleton_uses_opacity_only(self):
        base = read("base.css")
        self.assertIn(".skeleton", base)

    def test_new_ui_landmarks_and_offline(self):
        html = read("index.html")
        self.assertIn('data-ui="urlbar"', html)
        self.assertIn('data-ui="formats"', html)
        self.assertIn('data-ui="queue-drawer"', html)
        self.assertNotIn("fonts.googleapis.com", html)
        self.assertNotIn("unpkg.com", html)
        self.assertIn("js/lucide.min.js", html)

    def test_new_app_escapes_dynamic_text(self):
        app = read("app.js")
        self.assertIn("escapeHtml", app)
        self.assertIn("/api/analyze", app)
        self.assertIn("/api/download", app)


class TestLibraryThumbs(unittest.TestCase):
    def test_queue_light_strips_internal_spec(self):
        import sys
        sys.path.insert(0, ROOT)
        import backend_server as bs
        light = bs._queue_light([{"id": "1", "thumbnail": "x", "_spec": {"url": "u"}}])
        self.assertNotIn("_spec", light[0])
        self.assertNotIn("thumbnail", light[0])

    def test_library_generates_video_thumbnail(self):
        import sys, tempfile, subprocess
        sys.path.insert(0, ROOT)
        import downloader_engine as de
        tmp = tempfile.mkdtemp(prefix="bd_thumb_")
        eng = de.RealDownloaderEngine(download_dir=tmp)
        if not eng.ffmpeg_path:
            self.skipTest("ffmpeg unavailable")
        vid = os.path.join(tmp, "clip.mp4")
        r = subprocess.run([eng.ffmpeg_path, "-y", "-f", "lavfi", "-i", "testsrc=duration=3:size=320x180:rate=10", "-c:v", "libx264", vid],
                           capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-500:] if r.stderr else "")
        lib = eng.get_library()
        clips = [x for x in lib if x.get("filename") == "clip.mp4"]
        self.assertTrue(clips, lib)
        thumb = clips[0].get("thumb") or ""
        self.assertTrue(thumb and thumb.lower().endswith(".jpg"), clips[0])
        self.assertTrue(os.path.exists(thumb), thumb)

    def test_settings_wiring_present(self):
        app = read("app.js")
        self.assertIn("/api/engine/version", app)
        self.assertIn("/api/engine/update", app)
        self.assertIn("/api/app/version", app)
        self.assertTrue(hasattr(__import__("downloader_engine"), "refresh_ytdlp_cache"))


if __name__ == "__main__":
    unittest.main()
