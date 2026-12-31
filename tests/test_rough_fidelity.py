"""Compare a recovered, disordered fixture with pristine, independently read PPTX cells."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ppt-gardener/scripts'))
from package_io import R, links, ns, order, read, xml
from recovery import restore
from upgrade import inspect_deck


def _slide(parts, index):
    return order(parts)[0][index - 1]


def _notes(parts, index):
    note, = (path for kind, path in links(parts, _slide(parts, index)).values()
             if kind == 'notesSlide')
    return parts[note]


def _pictures(parts):
    """Physical, row-major order of the native gallery, independent of the recovery plan."""
    path = _slide(parts, 1)
    rels = links(parts, path)
    pictures = []
    for pic in xml(parts[path]).findall('p:cSld/p:spTree/p:pic', ns):
        off = pic.find('p:spPr/a:xfrm/a:off', ns)
        meta = pic.find('p:nvPicPr/p:cNvPr', ns)
        rid = pic.find('p:blipFill/a:blip', ns).get('{%s}embed' % R)
        part = rels[rid][1]
        pictures.append(((int(off.get('y')), int(off.get('x'))),
                         (meta.get('descr') or meta.get('name'), hashlib.sha256(parts[part]).hexdigest())))
    return [image for _, image in sorted(pictures)]


def _table(parts, index):
    tbl, = xml(parts[_slide(parts, index)]).findall('.//a:tbl', ns)
    rows = [row.findall('a:tc', ns) for row in tbl.findall('a:tr', ns)]
    return [[ ''.join(c.xpath('a:txBody//a:t/text()', namespaces=ns))
              for c in row] for row in rows]


def _metric(label):
    # Only the permitted wording variants share a key. Units stay part of the key.
    key = ''.join(label.split())
    return {'총정지시간(분)': '정지시간(분)', '최장정지시간(분)': '최장정지(분)'}.get(key, key)


def _record_cells(headers, rows):
    return {(row[0], _metric(headers[j])): v for row in rows
            for j, v in enumerate(row) if j > 0}


def _matrix_cells(table):
    # In a native two-level header the horizontally merged line label occurs
    # only in the leftmost cell. Repeat it over its shift columns.
    line = ''
    keys = []
    for group, shift in zip(table[0][1:], table[1][1:]):
        line = group or line
        keys.append((line, shift))
    return {(row[0], *key): v for row in table[2:] for key, v in zip(keys, row[1:])}


class RoughFidelity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        demo = ROOT / 'tests' / 'fixtures'
        source = demo / 'rough.pptx'
        plan = json.loads((demo / 'rough-plan.json').read_text(encoding='utf8'))
        cls.rough = read(source)
        cls.restored, _ = restore(cls.rough.copy(), hashlib.sha256(source.read_bytes()).hexdigest(), plan)
        report = inspect_deck(cls.restored, 'auto')
        cls.regions = {(r['slide'], r['kind']): r for r in report['regions']}
        # Neither pristine deck is supplied to the recovery implementation.
        cls.photos = read(demo / 'before.pptx')
        cls.factory = read(demo / 'report-before.pptx')

    def test_messy_input_has_no_tables_or_workbook(self):
        self.assertEqual(len(order(self.rough)[0]), 3)
        self.assertFalse(any(k.startswith(('ppt/charts/', 'ppt/embeddings/')) for k in self.rough))
        for key, content in self.rough.items():
            if key.endswith('.xml'):
                self.assertIsNone(xml(content).find('.//a:tbl', ns), key)
        self.assertEqual(inspect_deck(self.rough, 'auto')['regions'], [])
        self.assertEqual(set(self.regions), {(1,'gallery'), (2,'records'), (3,'matrix')})

    def test_stoppage_numbers_by_machine_measure_and_unit(self):
        gold = _table(self.factory, 2)
        expected = _record_cells(gold[0], gold[1:])
        self.assertEqual(len(expected), 28)
        native = _table(self.restored, 2)
        self.assertEqual([len(r) for r in native], [5]*8)
        self.assertEqual(_record_cells(native[0], native[1:]), expected)
        detail = self.regions[2, 'records']
        self.assertEqual(_record_cells(detail['headers'], [i['values'] for i in detail['items']]), expected)

    def test_yields_by_step_line_and_shift_including_decimal_precision(self):
        expected = _matrix_cells(_table(self.factory, 1))
        self.assertEqual(len(expected), 84)
        native = _table(self.restored, 3)
        self.assertEqual([len(r) for r in native], [13]*9)
        self.assertEqual(_matrix_cells(native), expected)
        region = self.regions[3, 'matrix']
        cells = {(row[0]['text'], item['label'], region['headings'][j]): row[j]['text']
                 for item in region['items'] for j in item['columns'] for row in region['grid']}
        self.assertEqual(cells, expected)

    def test_photo_content_labels_and_order(self):
        expected = _pictures(self.photos)
        self.assertEqual(len(expected), 9)
        self.assertEqual(len({h for _,h in expected}), 9)
        self.assertCountEqual(_pictures(self.rough), expected)
        self.assertNotEqual(_pictures(self.rough), expected)
        self.assertEqual(_pictures(self.restored), expected)
        gallery = self.regions[1, 'gallery']
        self.assertEqual([(item['label'], hashlib.sha256(self.restored[item['part']]).hexdigest())
                          for item in gallery['items']], expected)

    def test_linked_notes_unchanged(self):
        for new_slide, reference, old_slide in [(1, self.photos, 1), (2, self.factory, 2), (3, self.factory, 1)]:
            original = _notes(reference, old_slide)
            self.assertEqual(_notes(self.rough, new_slide), original)
            self.assertEqual(_notes(self.restored, new_slide), original)
