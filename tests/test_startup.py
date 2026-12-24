import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class TestSplash(unittest.TestCase):
    def test_splash_file_exists_with_arabic_loading(self):
        p = os.path.join(ROOT, "ui", "splash.html")
        self.assertTrue(os.path.exists(p))
        with open(p, encoding="utf-8") as f:
            html = f.read()
        self.assertIn("BestDownloader", html)
        self.assertIn("جاري", html)

    def test_main_exposes_splash_first_flow(self):
        import main
        self.assertTrue(hasattr(main, "create_splash_window"))
        self.assertTrue(hasattr(main, "load_splash_html"))

    def test_backend_serves_splash_route(self):
        import threading
        import socket
        import urllib.request
        import backend_server as bs

        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        holder, ready = {}, threading.Event()
        t = threading.Thread(target=bs.start_server, args=(port, holder, ready), daemon=True)
        t.start()
        self.assertTrue(ready.wait(timeout=10))
        with urllib.request.urlopen(f"http://127.0.0.1:{holder['port']}/splash", timeout=10) as r:
            body = r.read().decode("utf-8")
            self.assertEqual(r.status, 200)
            self.assertIn("BestDownloader", body)


if __name__ == "__main__":
    unittest.main()
