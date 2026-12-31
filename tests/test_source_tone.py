"""Small, synthetic XML snapshots for source-aware colour selection."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'ppt-gardener/scripts'))
from package_io import A, P, E, EMU, dump, slide_objects
from palette import PALETTES
from source_tone import adapt, _contrast, _hls


def child(node, prefix, name, **attributes):
    return E.SubElement(node, '{%s}%s' % (prefix, name), **attributes)


def fill(node, color):
    tag = 'srgbClr' if color.startswith('#') else 'schemeClr'
    return child(child(node, A, 'solidFill'), A, tag, val=color.lstrip('#'))


class SourceToneTests(unittest.TestCase):
    path = 'ppt/slides/s.xml'

    def setUp(self):
        self.root = E.Element('{%s}sld' % P)
        self.slide = child(self.root, P, 'cSld')
        self.tree = child(self.slide, P, 'spTree')
        self.parts = {}

    def shape(self, ident, box, label='', *, heading=False, panel=None, color=None, font='Arial', hidden=False):
        shape = child(self.tree, P, 'sp')
        nv = child(shape, P, 'nvSpPr')
        child(nv, P, 'cNvPr', id=str(ident), hidden=str(int(hidden)))
        if heading:
            child(child(nv, P, 'nvPr'), P, 'ph', type='title')
        sp = child(shape, P, 'spPr')
        xf = child(sp, A, 'xfrm')
        x,y,w,h = [str(v*EMU) for v in box]
        child(xf, A, 'off', x=x, y=y)
        child(xf, A, 'ext', cx=w, cy=h)
        if panel:
            fill(sp, panel)
        if label:
            run = child(child(child(shape, P, 'txBody'), A, 'p'), A, 'r')
            rp = child(run, A, 'rPr')
            if color:
                fill(rp, color)
            child(rp, A, 'latin', typeface=font)
            child(run, A, 't').text = label
        return shape

    def colors(self, style='auto', **region):
        self.parts[self.path] = dump(self.root)
        before = self.parts.copy()
        r, _, ss = slide_objects(self.parts, self.path)
        original = dump(r)
        region.setdefault('ids', [10])
        result = adapt(self.parts, self.path, ss, region, style)
        self.assertEqual(dump(r), original)
        self.assertEqual(self.parts, before)
        self.assertEqual(set(result), {'paper', 'ink', 'font', 'accent', 'style'})
        self.assertGreaterEqual(_contrast(result['ink'],result['paper']), 4.5)
        self.assertGreaterEqual(_contrast(result['accent'],result['paper']), 4.5)
        return result

    def test_title_overrides_unrelated_fill_and_ignores_hidden(self):
        self.shape(3,[0,0,800,70],'Review',heading=True,color='#305941')
        self.shape(4,[0,78,800,60],'Draft',heading=True,color='#990000',hidden=True)
        self.shape(10,[10,140,780,350],'Detail',font='Report Sans',color='#333333')
        result = self.colors()
        self.assertGreater(_hls(result['accent'])[0],.31)
        self.assertLess(_hls(result['accent'])[0],.46)
        self.assertEqual(result['ink'],'#333333')
        self.assertEqual(result['font'],'Report Sans')

    def test_table_accent_precedes_title_and_unsafe_font_is_excluded(self):
        self.shape(3,[0,0,800,70],'Report',heading=True,color='#990000',font='Wingdings')
        self.shape(10,[10,150,780,350],'Data',font='a";url(x)')
        result = self.colors(header_color='#31536A')
        self.assertLess(_hls(result['accent'])[2],.24)
        self.assertTrue(.5 < _hls(result['accent'])[0] < .65)
        self.assertEqual(result['font'],'Malgun Gothic')

    def test_readable_original_surface_and_muted_accent_kept(self):
        fill(child(child(self.slide,P,'bg'),P,'bgPr'),'#FAF8F4')
        self.shape(10,[0,95,600,300],'Data')
        result = self.colors(header_color='#4A5A6A')
        self.assertEqual(result['paper'],'#FAF8F4')
        self.assertEqual(result['accent'],'#4A5A6A')

    def test_dark_cover_respects_layer_order(self):
        self.shape(1,[0,0,900,650], panel='#20252C')
        self.shape(10,[110,90,620,370],'Report',color='#F8F8F8')
        self.shape(12,[0,0,900,650],panel='#FFFFFF')
        result = self.colors(ids=[900],source_ids=[10],header_color='#FFE284')
        self.assertEqual(result['paper'],'#20252C')
        self.assertEqual(result['ink'],'#F8F8F8')
        self.assertLess(_hls(result['accent'])[2],.24)

    def test_local_heading_and_colormap(self):
        self.parts['ppt/theme/theme1.xml'] = (
            f'<a:theme xmlns:a="{A}"><a:clrScheme>'
            '<a:accent1><a:srgbClr val="005500"/></a:accent1>'
            '<a:accent2><a:srgbClr val="900060"/></a:accent2>'
            '</a:clrScheme></a:theme>').encode()
        child(child(self.root,P,'clrMapOvr'),A,'overrideClrMapping',accent1='accent2')
        self.shape(2,[100,25,650,55],panel='accent1')
        self.shape(3,[870,10,50,53],panel='#0044FF')
        self.shape(10,[100,85,650,370],'Detail')
        self.assertGreater(_hls(self.colors()['accent'])[0],.8)

    def test_bad_header_cannot_enter_css(self):
        self.shape(10,[25,85,560,420],'Detail')
        self.assertRegex(self.colors(header_color='#ffda00; }')['accent'], r'^#[\da-fA-F]{6}$')

    def test_explicit_styles(self):
        self.shape(10,[25,85,560,420],'Report',color='#F3FBFF',panel='#212326')
        for style in ('paper','ink'):
            result = self.colors(style)
            self.assertEqual({k:result[k] for k in PALETTES[style]},PALETTES[style])


if __name__ == '__main__':
    unittest.main()
