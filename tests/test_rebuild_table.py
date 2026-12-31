"""Native recovery tests with synthetic data and no source deck dependency."""
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ppt-gardener/scripts'))
from matrix import detect_matrices
from package_io import A, EMU, P, dump, geometry, ns, xml
from quality import contract, readable
from rebuild_table import build_table
from records import detect_records
from upgrade import browser, build_html, capture

BOX = [56, 163, 1168, 470]


def records():
    return dict(kind='records',
                headers=['설비', '정지 시간(분)', '정지 횟수(건)', '최장 정지(분)', '부품 교체(건)'],
                rows=[[f'제어기 {i+1}', str(34+i*2), str(i+2), str(21-i), str(i%2)]
                      for i in range(7)])


def matrix():
    return dict(kind='matrix', stub='공정',
                groups=[f'{i+1}호 라인' for i in range(4)],
                metrics=['주간', '석간', '야간'],
                rows=[[f'공정 {i+1}'] + [f'{90+i}.{j%10}%' for j in range(12)]
                      for i in range(7)])


def roundtrip(data):
    node = xml(dump(build_table(42, BOX, data)))
    shape = dict(kind='graphicFrame', id=42, box=geometry(node), node=node, unsafe='')
    region, = detect_matrices([shape]) + detect_records([shape])
    region['box'] = shape['box']
    region['tone'] = readable(dict(style='auto', font='Malgun Gothic', paper='#FFFFFF',
                                   ink='#212529', accent='#444F56'), region)
    return node, region


class NativeTables(unittest.TestCase):
    def test_editable_grid_sums_exactly(self):
        for data in (matrix(), records()):
            node = build_table(41, [81.1, 99.3, 1158.6, 439.9], data)
            self.assertEqual(node.tag, '{%s}graphicFrame' % P)
            self.assertEqual(node.find('.//p:cNvPr', ns).get('id'), '41')
            self.assertEqual(node.find('a:graphic/a:graphicData', ns).get('uri'), 'http://schemas.openxmlformats.org/drawingml/2006/table')
            self.assertEqual(sum(int(c.get('w')) for c in node.findall('.//a:gridCol', ns)),
                             round(1158.6*EMU))
            self.assertEqual(sum(int(r.get('h')) for r in node.findall('.//a:tr', ns)),
                             round(439.9*EMU))

    def test_preserve_characters_and_precision(self):
        data = records()
        data['rows'][0][:2] = ['A < B & C', '1,250.00']
        _, r = roundtrip(data)
        self.assertEqual(r['headers'], data['headers'])
        self.assertEqual([v['values'] for v in r['items']], data['rows'])

    def test_merge_expansion_and_mapping(self):
        data = matrix()
        node, r = roundtrip(data)
        self.assertEqual(geometry(node), BOX)
        self.assertEqual([v['label'] for v in r['items']], data['groups'])
        self.assertEqual(r['headings'], [data['stub']] + data['metrics']*4)
        self.assertEqual([[c['text'] for c in row] for row in r['grid']], data['rows'])
        self.assertEqual(len(node.xpath('.//a:tc[@hMerge="1"]', namespaces=ns)), 8)
        self.assertEqual(len(node.xpath('.//a:tc[@vMerge="1"]', namespaces=ns)), 1)
        self.assertEqual(len(node.xpath('.//a:tc[@gridSpan="3"]', namespaces=ns)), 4)

    def test_fail_closed(self):
        a, b, c, d, e = records(), matrix(), matrix(), records(), matrix()
        a['rows'][0].pop()
        b['rows'][0][2] = 'uncertain'
        c['metrics'][1] = c['metrics'][0]
        d['rows'][0][1] = 3.0
        e['rows'][0][0] = '이름'*60
        for data in (a, b, c, d, e):
            with self.assertRaises(ValueError):
                build_table(4, BOX, data)
        with self.assertRaises(ValueError):
            build_table(4, [0,0,300,80], records())

    def test_all_html_states_render(self):
        with sync_playwright() as pw:
            app = browser(pw)
            try:
                for data in (matrix(), records()):
                    _, r = roundtrip(data)
                    contract(r, {})
                    _, qa = capture(app, build_html(r, {}), r)
                    self.assertEqual(qa['quality'], 'pass')
                    self.assertEqual(qa['states_tested'], len(r['items'])*2)
            finally:
                app.close()
