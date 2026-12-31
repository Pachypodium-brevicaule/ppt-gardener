"""Synthetic photo/layout cases, independent of downloaded examples."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ppt-gardener' / 'scripts'))
from package_io import A, P, R, E, intersect, ns
from evidence_layout import document_box, propose

SIZE = (1000, 720)


def shape(i, kind, box, inner='', text='', unsafe=''):
    node = E.fromstring(f'<p:{kind} xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}">{inner}</p:{kind}>')
    return dict(id=i, kind=kind, box=box, text=text, unsafe=unsafe, node=node)


def scans():
    shapes = [shape(i, 'grpSp', [180+i*290, 160, 270, 500], '<p:sp/>'*3) for i in range(2)]
    for i in range(4):
        x, y = i % 2, i // 2
        crop = f'<a:srcRect l="{55000*x}" t="{55000*y}" r="{55000*(1-x)}" b="{55000*(1-y)}"/>'
        inner = f'<p:blipFill><a:blip r:embed="scan"/>{crop}</p:blipFill>'
        shapes.append(shape(i+2, 'pic', [195+290*x, 275+195*y, 219, 180], inner))
    return shapes


class EvidenceLayoutTests(unittest.TestCase):
    def test_only_scan_crops_are_selected(self):
        shapes = scans()
        changes = propose(shapes, SIZE)
        self.assertEqual(changes['focus'], [2, 3, 4, 5])
        for m in changes['moves']:
            shapes[m['id']]['box'] = m['box']
        self.assertGreater(document_box(shapes, changes['focus'], SIZE)[2], 700)
        shapes.append(shape(6, 'sp', [135, 370, 600, 60], text='Keep visible'))
        with self.assertRaises(ValueError):
            document_box(shapes, changes['focus'], SIZE)

    def test_duplicate_crop_and_occupied_gutter_are_rejected(self):
        shapes = scans()
        shapes[3]['node'] = shapes[2]['node']
        self.assertIsNone(propose(shapes, SIZE))
        self.assertIsNone(propose(scans()+[shape(8, 'sp', [110, 370, 40, 80], text='Note')], SIZE))

    def test_diagram_stays_native(self):
        shapes = [shape(0, 'pic', [60, 180, 275, 210]), shape(1, 'pic', [60, 394, 275, 190]),
                  shape(2, 'sp', [70, 375, 200, 36], text='Shared label'),
                  shape(3, 'sp', [390, 260, 40, 100], '<a:prstGeom prst="rightArrow"/>'),
                  shape(4, 'pic', [520, 450, 420, 170])]
        changes = propose(shapes, SIZE)
        self.assertNotIn('focus', changes)
        self.assertEqual([m['id'] for m in changes['moves']], [0, 1, 2])
        top, bottom, caption = [m['box'] for m in changes['moves']]
        self.assertFalse(intersect(top, caption) or intersect(bottom, caption))
        self.assertAlmostEqual(top[2]/top[3], 275/210)
        shapes[2]['box'][1] = 120
        self.assertIsNone(propose(shapes, SIZE))

    def test_entrance_targets_do_not_move_and_paths_are_excluded(self):
        root = E.Element(f'{{{P}}}sld')
        shapes = []
        paragraph = '<a:p><a:pPr><a:buBlip/></a:pPr><a:r><a:rPr sz="1700"/></a:r></a:p>'
        for i in range(2):
            text = shape(i, 'sp', [180, 370+205*i, 420, 100],
                         '<p:txBody>'+paragraph*3+'</p:txBody>', unsafe='animation or connector')
            root.append(text['node'])
            effect = E.SubElement(root, f'{{{P}}}animEffect')
            E.SubElement(effect, f'{{{P}}}spTgt', spid=str(i))
            shapes += [text, shape(i+2, 'grpSp', [460, 292+205*i, 290, 210])]
        changes = propose(shapes, SIZE)
        self.assertEqual(len(changes['moves']), 2)
        for m in changes['moves']:
            self.assertEqual(m['box'], shapes[m['id']*2]['box'])
            self.assertLess(m['font_scale'], 1)
        root.find('p:animEffect', ns).tag = f'{{{P}}}animMotion'
        self.assertIsNone(propose(shapes, SIZE))


if __name__ == '__main__':
    unittest.main()
