"""Offline Chromium tests for visual checks. No PowerPoint installation required."""
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ppt-gardener/scripts'))
from upgrade import browser, inspect_deck, build_html
from package_io import read
from visual_checks import check_frame


class VisualChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.app = browser(pw)
        cls.addClassCleanup(cls.app.close)

    def setUp(self):
        self.page = self.app.new_page(offline=True, service_workers='block',
                                      viewport={'width': 744, 'height': 488})
        self.addCleanup(self.page.close)
        self.page.route('**/*', lambda route: route.abort())

    def check(self, body, scale=1.0):
        self.page.set_content('<!doctype html><style>body{margin:0;background:white}</style>' + body)
        return '\n'.join(check_frame(self.page, scale=scale))

    def test_demo_selections(self):
        deck = read(ROOT / 'tests/fixtures/before.pptx')
        regions = inspect_deck(deck, 'auto')['regions']
        self.assertEqual([r['kind'] for r in regions], ['gallery', 'years'])
        for region in regions:
            name = region['kind']
            w, h = region['box'][2:]
            html = build_html(region, deck)
            for scale in [1, 0.7]:
                self.page.set_viewport_size(dict(width=round(w*scale), height=round(h*scale)))
                self.page.set_content(html)
                self.page.evaluate('document.fonts.ready')
                buttons = self.page.locator('button[data-index]').all()
                self.assertTrue(buttons)
                for i, button in enumerate(buttons):
                    with self.subTest(name=name, scale=scale, index=i):
                        button.click()
                        self.assertEqual(check_frame(self.page, scale=scale), [])

    def test_clipping_and_scroll(self):
        result = self.check("""
          <article style="overflow:hidden;height:30px">
            <h2 id="heading">Title</h2><p>Clipped</p>
          </article>
          <p id="amount" style="width:32px;white-space:nowrap">1,200,000</p>
          <div style="overflow:hidden;width:70px">
            <span id="unit" style="position:relative;left:-40px">Units</span>
          </div>""")
        self.assertIn('text clipped: p in article', result)
        self.assertIn('content overflow: #amount', result)
        self.assertIn('text clipped: #unit', result)

    def test_real_bounds_and_collision(self):
        result = self.check("""
          <span id="first" style="position:absolute;top:30px">2024</span>
          <label id="second" style="position:absolute;top:31px">2025</label>
          <p id="edge" style="position:fixed;left:-15px;top:80px">Missing</p>""")
        self.assertIn('text overlap: #first and #second', result)
        self.assertIn('text outside viewport: #edge', result)

    def test_controls_and_scale(self):
        body = """
          <button data-index="0" style="height:18px;width:20px;padding:0"></button>
          <span id="year" style="font-size:9px">2020</span>"""
        result = self.check(body)
        self.assertIn('small control: button[data-index="0"]', result)
        self.assertIn('small text: #year', result)
        self.assertEqual(self.check(body, 0.7), '')
        self.assertIn('small text', self.check('<p style="transform:scale(.2)">Small label</p>'))
        self.assertIn('control outside viewport', self.check(
            '<div role="tab" style="position:fixed;bottom:-20px;width:40px;height:40px"></div>'))

    def test_solid_backgrounds(self):
        result = self.check("""
          <div style="background:color-mix(in srgb, black 95%, white)">
            <span id="dark" style="color:#333">Dark</span>
            <span id="light" style="color:#fff">Light</span>
          </div>
          <span id="faint" style="color:rgba(0,0,0,.1)">Faint</span>
          <p style="opacity:.1"><span id="pale">Pale</span></p>""")
        self.assertIn('low contrast: #dark', result)
        self.assertIn('low contrast: #faint', result)
        self.assertIn('low contrast: #pale', result)
        self.assertNotIn('#light', result)

    def test_ignore_hidden_and_uncertain_backgrounds(self):
        self.assertEqual(self.check("""
          <style>p {color:white;background-image:linear-gradient(black,#333)}</style>
          <div hidden><button data-index="0">Hidden</button></div>
          <div style="opacity:0"><span style="font-size:5px">Invisible</span></div>
          <p>Photo <b>caption</b></p>
          <div style="position:relative">
            <img alt="" style="position:absolute;width:180px;height:30px">
            <span style="position:relative;color:white">Overlay</span>
          </div>"""), '')


if __name__ == '__main__':
    unittest.main()
