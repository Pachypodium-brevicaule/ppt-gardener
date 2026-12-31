"""Record-table detection and offline row selection, without PowerPoint."""
import sys
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ppt-gardener/scripts'))

from detect import tone
from package_io import E, ns, order, read, slide_objects
from records import detect_records, render_records
from upgrade import browser
from visual_checks import check_frame


def sample():
    def child(node, tag):
        return E.SubElement(node, '{%s}%s' % (ns['a'], tag))
    shape = E.Element('{%s}graphicFrame' % ns['p'])
    table = child(child(child(shape, 'graphic'), 'graphicData'), 'tbl')
    grid = child(table, 'tblGrid')
    data = [['Category', 'Group', '%', 'Base', 'Region %', 'Base']]
    data += [['Topic', str(chr(i+65)), f'{i+1}%', '100', '3%', '5,963'] for i in range(6)]
    for _ in data[0]:
        child(grid, 'gridCol')
    for row in data:
        tr = child(table, 'tr')
        for value in row:
            run = child(child(child(child(tr, 'tc'), 'txBody'), 'p'), 'r')
            child(run, 't').text = value
    return dict(node=shape, id=8, box=[0, 0, 600, 360], kind='graphicFrame')


def cell(shape, i, j):
    return shape['node'].findall('.//a:tr', ns)[i].findall('a:tc', ns)[j]


class Records(unittest.TestCase):
    def test_merged_title(self):
        shape = sample()
        table = shape['node'].find('.//a:tbl', ns)
        for row in [table.find('a:tblGrid', ns), *table.findall('a:tr', ns)]:
            del row[3:]
        for i, row in enumerate([['', 'Intervals', ''], ['', '2019', '2020']] +
                                [[f'Group {j}', '+ 1.5', '+2.0'] for j in range(5)]):
            for j, value in enumerate(row):
                cell(shape, i, j).find('.//a:t', ns).text = value
        cell(shape, 0, 0).set('rowSpan', '2')
        cell(shape, 1, 0).set('vMerge', '1')
        cell(shape, 0, 1).set('gridSpan', '2')
        cell(shape, 0, 2).set('hMerge', '1')
        region, = detect_records([shape])
        self.assertEqual(region['title'], 'Intervals')
        self.assertEqual(region['headers'], ['', '2019', '2020'])
        self.assertEqual(region['items'][0]['values'], ['Group 0', '+ 1.5', '+2.0'])
        cell(shape, 0, 2).find('.//a:t', ns).text = 'Ambiguous'
        self.assertFalse(detect_records([shape]))

    def test_record_values(self):
        region, = detect_records([sample()])
        self.assertEqual(region['ids'], [8])
        self.assertTrue(region['paired'])
        self.assertEqual(region['items'][1]['values'], ['Topic', 'B', '2%', '100', '3%', '5,963'])
        self.assertEqual(region['items'][1]['label'], 'Topic · B')

    def test_exclusions(self):
        for i, j, value in [(0, 1, ''), (0, 5, '%'), (2, 1, 'A'), (4, 2, '1'),
                            (3, 2, 'N/A'), (1, 1, 'A'*60), (1, 4, '9%\n')]:
            shape = sample()
            cell(shape, i, j).find('.//a:t', ns).text = value
            self.assertEqual(detect_records([shape]), [], (i, j, value))
        for changes in [dict(box=[0, 0, 240, 300]), dict(unsafe='linked object')]:
            self.assertEqual(detect_records([dict(sample(), **changes)]), [])
        shape = sample()
        cell(shape, 1, 0).set('vMerge', '1')
        self.assertEqual(detect_records([shape]), [])

    def exercise(self, app, region, colors):
        page = app.new_page(offline=True, service_workers='block')
        page.route('**/*', lambda route: route.abort())
        try:
            for scale in (1, .7):
                w, h = (round(v*scale) for v in region['design'])
                page.set_viewport_size(dict(width=w, height=h))
                page.set_content(render_records(region, colors))
                page.evaluate('document.fonts.ready')
                self.assertEqual(page.locator('body').get_attribute('data-active'), str(region.get('initial', 0)))
                for i, item in enumerate(region['items']):
                    button = page.locator(f'button[data-index="{i}"]')
                    button.click(timeout=3000)
                    self.assertEqual(page.locator('body').get_attribute('data-active'), str(i))
                    self.assertEqual(button.get_attribute('aria-pressed'), 'true')
                    self.assertEqual(page.locator('button[aria-pressed="true"]').count(), 1)
                    self.assertEqual(page.locator('[data-cell]:visible').all_text_contents(), item['values'])
                    self.assertEqual(page.locator('[data-cell] u').count(), sum(item['underlined']))
                    self.assertEqual(check_frame(page, scale=scale), [])
        finally:
            page.close()

    def test_safe_text_and_controls(self):
        shape = sample()
        cell(shape, 1, 1).find('.//a:t', ns).text = '</script><img>'
        region, = detect_records([shape])
        region['initial'] = 3
        colors = dict(ink='#192F4D', paper='#FFFFFF', accent='#275BC4', font='Arial')
        self.assertNotIn('</script><img>', render_records(region, colors))
        with sync_playwright() as pw:
            self.exercise(browser(pw), region, colors)

    @unittest.skipUnless(all((ROOT/'work/corpus/gov'/f).exists()
                             for f in ('london1.pptx', 'nisra1.pptx')), 'Optional public decks')
    def test_public_decks(self):
        with sync_playwright() as pw:
            app = browser(pw)
            for file, number, sid in [('london1', 52, 16), ('nisra1', 11, 4)]:
                parts = read(ROOT/'work/corpus/gov'/(file + '.pptx'))
                path = order(parts)[0][number-1]
                shapes = slide_objects(parts, path)[2]
                region, = detect_records(shapes)
                self.assertEqual(region['ids'], [sid])
                if sid == 4:
                    self.assertEqual(region['title'], 'Confidence Intervals')
                    self.assertEqual(region['items'][0]['values'][2], '+ 21,000')
                    self.assertTrue(all(row['underlined'] == [False, True, True] for row in region['items']))
                else:
                    self.assertTrue(region['paired'])
                    self.assertEqual(region['headers'][3::2], ['Base', 'Base'])
                self.exercise(app, region, tone(parts, path, shapes))
