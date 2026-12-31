"""Native figure spacing, with synthetic diagrams unrelated to the field files."""
import sys
import unittest
from pathlib import Path

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ppt-gardener" / "scripts"))
from diagram_layout import _ends, _line, _map, propose
from package_io import A, P, intersect


class Diagram(unittest.TestCase):
    def setUp(self):
        self.root = ET.Element(f"{{{P}}}sld")
        self.shapes = []
        self.size = (1000, 600)

    def add(self, kind, box, **attrs):
        node = ET.SubElement(self.root, f"{{{P}}}{kind}")
        props = ET.SubElement(node, f"{{{P}}}spPr")
        ET.SubElement(props, f"{{{A}}}xfrm", **attrs)
        shape = dict(id=300+len(self.shapes), kind=kind, node=node, box=box,
                     text='Test' if kind == 'sp' else '')
        self.shapes.append(shape)
        return shape

    def atlas(self):
        for y in (100, 320):
            self.add('pic', [80, y, 255, 185])
            self.add('pic', [450, y, 370, 180])
            self.add('pic', [510, y+120, 160, 40])
            self.add('sp', [790, y, 185, 70])
            self.add('sp', [350, y+30, 105, 40])
            self.add('cxnSp', [240, y+40, 260, 35], flipV='true')

    def revised(self):
        original = ET.tostring(self.root)
        plan = propose(list(reversed(self.shapes)), self.size)
        self.assertTrue(plan)
        self.assertEqual(ET.tostring(self.root), original)
        boxes = {m['id']:m['box'] for m in plan['moves']}
        self.assertEqual(len(boxes), len(plan['moves']))
        shapes = []
        for shape in self.shapes:
            old = shape['box']
            x, y, w, h = box = boxes.get(shape['id'], old)
            self.assertGreaterEqual(min(box), 0)
            self.assertLessEqual(x+w, self.size[0])
            self.assertLessEqual(y+h, self.size[1])
            if shape['kind'] == 'pic':
                self.assertAlmostEqual(w/h, old[2]/old[3])
            shapes.append(dict(shape, box=box))
        self.assertIsNone(propose(shapes, self.size))
        return shapes

    def test_atlas(self):
        self.atlas()
        result = self.revised()
        for i in (0, 6):
            photo, figure, legend, text, label, line = result[i:i+6]
            self.assertFalse(intersect(figure['box'], text['box']))
            original = self.shapes[i+1]['box']
            self.assertEqual(legend['box'][:2], _map([510, original[1]+120], original, figure['box']))
            ends = _ends(self.shapes[i+5])
            self.assertEqual(_ends(line), [ends[0], _map(ends[1], original, figure['box'])])

    def test_unsafe(self):
        self.atlas()
        self.assertTrue(propose(self.shapes, self.size))
        for ns, name in ((P,'animMotion'), (P,'animRot'), (A,'stCxn'), (A,'hlinkClick')):
            node = ET.SubElement(self.root, f"{{{ns}}}{name}")
            self.assertIsNone(propose(self.shapes, self.size), name)
            self.root.remove(node)
        self.shapes[-1]['id'] = self.shapes[0]['id']
        self.assertIsNone(propose(self.shapes, self.size))

    def test_refuse_new_overlap(self):
        self.atlas()
        self.assertTrue(propose(self.shapes, self.size))
        self.add("sp", [350, 112, 12, 14])
        self.assertIsNone(propose(self.shapes, self.size))

    def test_horizontal_and_reversed(self):
        horiz = self.add('cxnSp', [50, 50, 70, 0], flipH='1')
        self.assertEqual(_ends(horiz), [[120, 50], [50, 50]])
        self.assertEqual(_line(horiz, [[110, 50],[30, 50]]), [30, 50, 80, 0])
        with self.assertRaises(ValueError):
            _line(horiz, [[30, 50], [110, 50]])

    def test_hub(self):
        self.add('pic', [220, 150, 540, 365])
        self.add('pic', [315, 385, 320, 170])
        self.add('pic', [445, 20, 210, 110])
        self.add('pic', [30, 180, 135, 120])
        self.add('pic', [30, 350, 135, 120])
        self.add('pic', [830, 180, 120, 290])
        self.add('sp', [270, 55, 155, 28])
        for x in (340, 400, 500):
            self.add('cxnSp', [165, 170, x-165, 125])
            self.add('cxnSp', [x, 160, 800-x, 130], flipV='1')
        core, plot, inset = self.revised()[:3]
        self.assertFalse(intersect(core['box'], plot['box']))
        self.assertFalse(intersect(core['box'], inset['box']))

    def test_two_flanks(self):
        self.add('grpSp', [385, 95, 280, 490])
        self.add('pic', [60, 100, 220, 140])
        self.add('pic', [40, 350, 245, 165])
        self.add('pic', [210, 420, 148, 154])
        self.add('pic', [690, 120, 270, 245])
        self.add('pic', [730, 345, 210, 190])
        self.add('sp', [60, 226, 260, 32])
        self.add('sp', [45, 355, 110, 28])
        self.add('sp', [290, 302, 80, 25], rot='200000')
        for y in (380, 405):
            self.add('cxnSp', [285, 300, 240, y-300], flipV='1')
        self.add('cxnSp', [605, 140, 90, 0])
        group, upper, sketch, chart, diagram, axis, caption = self.revised()[:7]
        self.assertEqual(group['box'], self.shapes[0]['box'])
        for a, b in ((upper, caption), (sketch, chart), (diagram, axis)):
            self.assertFalse(intersect(a['box'], b['box']))


if __name__ == '__main__':
    unittest.main()
