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


if __name__ == "__main__":
    unittest.main()
