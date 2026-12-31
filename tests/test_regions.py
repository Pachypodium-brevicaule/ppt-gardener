"""Run with python -m unittest discover -s tests. No desktop actions."""
from pathlib import Path
import unittest, sys, json, base64, re
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ppt-gardener/scripts'))
from package_io import read, order, validate, xml, dump, relfile, ns, TYPES, digest, slide_objects, E
from upgrade import inspect_deck
from render import render
import tempfile
from fixture_tools import convert

class Regions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out=convert(tmp.name,"after.pptx")
        cls.static=convert(tmp.name,"static.pptx","--mode","static")
    def setUp(self):
        self.b=read(ROOT/'tests/fixtures/before.pptx')
        self.a=read(self.out)
        self.pages=order(self.b)[0]
        self.report=json.loads((self.out.with_suffix('.assets')/'report.json').read_text(encoding='utf8'))
    def candidates(self,style='auto'):
        return inspect_deck(self.b,style)['regions']
    def test_discovery(self):
        g,y=self.candidates()
        self.assertEqual(g['ids'],list(range(4,13)))
        self.assertEqual(y['ids'],list(range(4,11)))
        self.assertEqual(y['unit'],'억 원')
        self.assertEqual([x['year'] for x in y['items']],list(map(str,range(2021,2027))))
        self.assertEqual([x['value'] for x in y['items']],[120,144,168,198,240,300])
        self.assertEqual(len({self.candidates(style)[0]['tone']['accent'] for style in ['auto','ink','paper']}),3)
    def test_preservation(self):
        self.assertEqual(validate(self.b,self.a,self.report['regions'])['identical_parts'],51)
        self.assertEqual(self.report['file_sha256'],digest((self.out).read_bytes()))
        self.assertEqual(len(self.candidates()),2)
        self.assertFalse(any('webextension' in k for k in read(self.static)))
    def test_slide_order(self):
        root=xml(self.b['ppt/presentation.xml'])
        ids=root.find('p:sldIdLst',ns)
        ids.insert(0,ids[-1])
        self.b['ppt/presentation.xml']=dump(root)
        self.assertEqual([x['kind'] for x in self.candidates()],['years','gallery'])
    def test_overlap(self):
        p=self.pages[0]
        root=xml(self.b[p])
        root.find('.//p:sp/p:spPr/a:xfrm/a:off',ns).set('x','7100000')
        self.b[p]=dump(root)
        self.assertEqual([x['kind'] for x in self.candidates()],['years'])
    def test_flips(self):
        p=self.pages[0]
        root=xml(self.b[p])
        for x in root.findall('.//p:pic/p:spPr/a:xfrm',ns): x.set('flipV','true')
        self.b[p]=dump(root)
        self.assertEqual([x['kind'] for x in self.candidates()],['years'])
    def test_wrong_cache(self):
        key=next(k for k in self.b if k.endswith('chart1.xml'))
        self.b[key]=self.b[key].replace(b'>120<',b'>123<')
        self.assertEqual([x['kind'] for x in self.candidates()],['gallery'])
    def test_reject_duplicate_year(self):
        self.b[self.pages[1]]=self.b[self.pages[1]].replace(b'2022',b'2021')
        self.assertEqual([x['kind'] for x in self.candidates()],['gallery'])
    def test_validate_rejects_damage(self):
        for part in (TYPES,relfile(self.pages[0]),'ppt/presentation.xml'):
            bad=self.a.copy()
            bad[part]=b'<bad/>'
            with self.assertRaises((ValueError,AttributeError)): validate(self.b,bad,self.report['regions'])
    def test_literals_remain_data(self):
        g,y=self.candidates()
        raw='</script><script>alert(1)</script>'
        y['items'][0]['heading']=raw
        output=render(y,self.b,y['tone'])
        self.assertNotIn(raw,output)
        self.assertIn('+60억 원 (+25%)',output)
        html=render(g,self.b,g['tone'])
        for item in g['items']:
            self.assertIn(base64.b64encode(self.b[item['part']]).decode(),html)
if __name__=='__main__': unittest.main()
