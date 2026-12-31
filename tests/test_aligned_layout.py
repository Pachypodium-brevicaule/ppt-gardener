"""Test native relayout with generic synthetic input, including blocked cases."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ppt-gardener/scripts'))
from package_io import A, P, E, intersect, ns
from aligned_layout import propose


def shape(i, box, text='', kind='sp', geom='rect', ink='FFFFFF'):
    n = E.Element('{%s}%s' % (P, kind))
    pr = E.SubElement(n, '{%s}spPr' % P)
    E.SubElement(pr, '{%s}prstGeom' % A, prst=geom)
    E.SubElement(E.SubElement(pr, '{%s}solidFill' % A), '{%s}srgbClr' % A, val='223344')
    if text:
        p = E.SubElement(E.SubElement(n, '{%s}txBody' % P), '{%s}p' % A)
        E.SubElement(p, '{%s}pPr' % A, algn='ctr')
        r = E.SubElement(p, '{%s}r' % A)
        f = E.SubElement(E.SubElement(r, '{%s}rPr' % A), '{%s}solidFill' % A)
        E.SubElement(f, '{%s}srgbClr' % A, val=ink)
        E.SubElement(r, '{%s}t' % A).text = text
    return dict(id=i, box=box, text=text, kind=kind, node=n, unsafe='')


def numbered():
    shapes = []
    for i, x in enumerate([40, 270, 500, 730]):
        shapes.extend(
            [
                shape(i + 1, [x + 10, 150, 210, 340], "Step instructions"),
                shape(i + 51, [x, 140, 40, 40], str(i + 1)),
                shape(i + 61, [x + 130, 410, 60, 72], kind='pic'),
            ]
        )
    return shapes


def paired():
    shapes = [shape(99, [50, 220, 520, 90], "25%, 30%, 45%")]
    for i, y in enumerate([120, 380]):
        shapes.extend(
            [
                shape(i + 11, [610, y, 240, 56], geom='roundRect'),
                shape(i + 21, [655, y + 3, 120, 90], 'Survey results'),
                shape(i + 31, [590, y + 24, 370, 180], kind='pic'),
            ]
        )
    return shapes


def summary():
    shapes = [
        shape(111, [20, 20, 960, 54], 'Report'),
        shape(222, [355, 245, 290, 65], 'Occluded text'),
        shape(333, [20, 200, 960, 130], geom='roundRect'),
        shape(444, [20, 365, 960, 40], 'Next steps'),
    ]
    for i, x in enumerate([20, 355, 690]):
        shapes.extend(
            [
                shape(10 + i, [x, 355, 290, 30], 'Result ' + str(i), ink='555555'),
                shape(20 + i, [x, 460, 290, 80], geom='roundRect'),
            ]
        )
    return shapes


class NativeRelayout(unittest.TestCase):
    size = (1000, 720)

    def test_four_steps_retain_native_pictures_without_overlap(self):
        changes = propose(numbered(), self.size)['moves']
        self.assertEqual(12, len(changes))
        for i, m in enumerate(changes):
            self.assertFalse(any(intersect(m['box'], o['box']) for o in changes[:i]))
            if m['id'] >= 61:
                self.assertAlmostEqual(m['box'][2] / m['box'][3], 60 / 72, places=4)

    def test_reject_interactive_or_missing_picture(self):
        s = numbered()
        s[-1]['unsafe'] = 'animation or connector'
        self.assertIsNone(propose(s, self.size))
        self.assertIsNone(propose(s[:-1], self.size))

    def test_never_uncover_an_unrelated_hidden_element(self):
        s = [shape(501, [110, 166, 40, 40], 'Private')] + numbered()
        self.assertIsNone(propose(s, self.size))

    def test_paired_heading_moved_clear_of_figures(self):
        moves = {m['id']: m['box'] for m in propose(paired(), self.size)['moves']}
        self.assertNotIn(99, moves)
        for i in range(2):
            self.assertFalse(intersect(moves[21 + i], moves[31 + i]))
        self.assertEqual(moves[31][0], moves[32][0])

    def test_paired_different_captions_abstain(self):
        s = paired()
        s[-2]['text'] = 'Details'
        self.assertIsNone(propose(s, self.size))

    def test_keep_occluded_summary_content_and_panels_untouched(self):
        moves = {m['id']: m for m in propose(summary(), self.size)['moves']}
        self.assertEqual(set(moves), {444, 10, 11, 12})
        for i in [10, 11, 12]:
            self.assertFalse(intersect(moves[444]['box'], moves[i]['box']))
            self.assertTrue(moves[i]['font_color'])

    def test_skip_light_layout_and_hidden_label(self):
        s = summary()
        s[2]['node'].find('p:spPr/a:solidFill/a:srgbClr', ns).set('val', 'FFFFFF')
        self.assertIsNone(propose(s, self.size))
        s = summary()
        s[4]['unsafe'] = 'hidden'
        self.assertIsNone(propose(s, self.size))
