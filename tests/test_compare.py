"""Exercise the English example, including the comparison stored in the PPTX."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'ppt-gardener' / 'scripts'
sys.path.insert(0, str(SCRIPTS))

from audit import audit
from compare import configure, render_compare
from package_io import ns, read, xml
from source_plan import tokens
from upgrade import browser


def simple_table():
    rows = [['A', '1,234.70'], ['B', '1,235.00'], ['C', '1,234.69']]
    return dict(kind='records', key='1.1', paired=False, label_count=1, title='',
                headers=['Name', 'Time (min)'], items=[dict(values=row, underlined=[False]*2) for row in rows],
                tone=dict(paper='#ffffff', ink='#222222', accent='#444444'))


class Compare(unittest.TestCase):
    def test_numeric_column_and_scope(self):
        for col in (1, 0, -1, True, 3):
            with self.assertRaises(ValueError):
                configure([simple_table()], ['1.1'], col)
        with self.assertRaises(ValueError):
            configure([simple_table()], ['2.1'], 2)
        with self.assertRaises(ValueError):
            configure([simple_table(), simple_table()], ['1.1'], 2)
        for invalid in ('-2', '+1', '5%', '1,02', '1e3', 'NaN', '1 min'):
            r = simple_table()
            r['items'][0]['values'][1] = invalid
            with self.assertRaises(ValueError):
                configure([r], ['1.1'], 2)

    def test_precision_units_and_escaping(self):
        self.assertEqual([t['unit'] for t in tokens(4, '12 min, 2 minutes, 4 minimum')], ['min', 'minutes', ''])
        r = simple_table()
        r['items'][0]['values'][0] = '</script><script>throw 1</script>'
        configure([r], ['1.1'], 2)
        html = render_compare(r)
        self.assertNotIn('<script>throw', html)
        self.assertIn('0.30 min difference', html)
        self.assertIn('0.01 min difference', html)

    def test_english_demo_round_trip(self):
        source = ROOT / 'examples' / 'before.pptx'
        plan = ROOT / 'examples' / 'plan.json'
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'product.pptx'
            subprocess.run([sys.executable, str(SCRIPTS / 'upgrade.py'), 'clean', str(source),
                            '--plan', str(plan), '--active', 'high', '--compare-column', '3',
                            '-o', str(output)], check=True, stdout=subprocess.PIPE)
            report = output.with_suffix('.assets') / 'report.json'
            data = json.loads(report.read_text(encoding='utf8'))
            self.assertEqual(audit(source, output)['recorded_browser_checks'], 76)
            self.assertEqual(data['compare_column'], 3)
            parts = read(output)
            def embedded(region):
                root = xml(parts[region['web']])
                prop = root.find('.//we:property[@name="contentBlockHtml"]', ns)
                return json.loads(prop.get('value'))
            gallery, table = map(embedded, data['regions'])
            self.assertIn('aria-label="Next photo"', gallery)
            with sync_playwright() as pw:
                app = browser(pw)
                page = app.new_page(offline=True, viewport=dict(width=1168, height=485))
                page.set_content(table)
                self.assertEqual(page.locator('tbody tr').count(), 7)
                page.locator('tr[data-index="2"] td').first.click()
                page.locator('button[data-index="5"]').press('Enter')
                self.assertEqual(page.locator('#delta').inner_text(), '29 min difference')
                self.assertEqual(page.locator('tr[aria-selected=true]').count(), 2)
                page.locator('button[data-index="1"]').press('Space')
                self.assertEqual(page.locator('body').get_attribute('data-selected'), '5,1')
                page.keyboard.press('Escape')
                self.assertEqual(page.locator('tr[aria-selected=true]').count(), 0)
                app.close()
            data['compare_column'] = 2
            report.write_text(json.dumps(data), encoding='utf8')
            with self.assertRaises(ValueError):
                audit(source, output)


if __name__ == '__main__':
    unittest.main()
