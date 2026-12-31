"""Negative tests for AI-supplied references. No model or network required."""
import json
from pathlib import Path
from copy import deepcopy
import sys, unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ppt-gardener/scripts'))
from package_io import read, order, digest, slide_objects, dump, ns
from source_plan import scan
from upgrade import inspect_deck
from recovery import restore,match,explicit_units
from audit import audit
import tempfile
from fixture_tools import convert, FIXTURES

class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path=ROOT/'tests/fixtures/rough.pptx'
        cls.parts=read(cls.path)
        cls.sha=digest(cls.path.read_bytes())
        cls.source=json.loads((ROOT/'tests/fixtures/rough-plan.json').read_text('utf8'))
    def setUp(self):
        self.plan=deepcopy(self.source)
        self.gallery,self.record,self.matrix=self.plan['regions']
    def reject(self,r):
        with self.assertRaises(ValueError):
            restore(self.parts,self.sha,dict(source_sha256=self.sha,regions=[r]))
    def test_hash(self):
        with self.assertRaises(ValueError):restore(self.parts,'changed',self.plan)
    def test_needs_review(self):
        report=inspect_deck(self.parts,'auto')
        self.assertFalse(report['regions'])
        self.assertEqual([r['slide'] for r in report['recovery_candidates']],[1,2,3])
        m=scan(self.parts,self.sha)
        self.assertEqual([len(next(o for o in page['objects'] if o['id']==4)['tokens'])
                          for page in m['slides'][1:]],[28,88])
    def test_repeat_photo(self):
        self.gallery['ids'][-1]=4
        self.reject(self.gallery)
    def test_photo_bounds(self):
        self.gallery['ids'].pop()
        self.reject(self.gallery)
    def test_extra_fields(self):
        self.gallery['src']='somefile.jpg'
        self.reject(self.gallery)
    def test_wrong_label_and_literal(self):
        self.record['rows'][0][0]='foreign label'
        self.reject(self.record)
        self.matrix['rows'][0][1]='99.6%'
        self.reject(self.matrix)
    def test_duplicate_and_missing(self):
        self.matrix['rows'][0][1]=self.matrix['rows'][0][2]
        self.reject(self.matrix)
        self.record['rows'].pop()
        self.reject(self.record)
    def test_swap(self):
        for i,j in [(1,2),(2,3),(1,4)]:
            with self.subTest(i=i,j=j):
                r=deepcopy(self.record)
                row=r['rows'][0]
                row[i],row[j]=row[j],row[i]
                self.reject(r)
    def test_bad_group_or_row(self):
        for i,j in [(0,4),(0,2),(1,1)]:
            with self.subTest(i=i,j=j):
                r=deepcopy(self.matrix)
                a,b=r['rows'][0],r['rows'][i]
                a[1],b[j]=b[j],a[1]
                self.reject(r)
    def test_wrong_order(self):
        self.matrix['metrics'].reverse()
        self.reject(self.matrix)
    def test_count_unit_follows_explicit_source(self):
        self.record['headers'][1]='정지 횟수 (회)'
        _,m=restore(self.parts,self.sha,self.plan)
        self.assertEqual(explicit_units(self.plan,m),self.source)
        self.assertEqual(self.record['headers'][1],'정지 횟수 (회)')
    def test_wrong_unit(self):
        self.record['headers'][2]='총 정지 시간 (초)'
        self.reject(self.record)
    def test_other_object_in_target(self):
        parts=self.parts.copy()
        slide=order(parts)[0][0]
        root,_,shapes=slide_objects(parts,slide)
        other=next(s for s in shapes if s['kind']=='sp' and s['box'] and s['box'][0]>800)
        other['node'].find('p:spPr/a:xfrm/a:off',ns).set('x',str(750*9525))
        parts[slide]=dump(root)
        with self.assertRaisesRegex(ValueError,'overlap'):restore(parts,self.sha,self.plan)
    def test_initial(self):
        p,m=restore(self.parts,self.sha,self.plan)
        regions=inspect_deck(p,'auto')['regions']
        match(m,regions)
        self.assertEqual([r.get('initial',0) for r in regions],[0,5,2])
    def test_demo_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=convert(tmp, 'recovered.pptx', '--plan', str(FIXTURES/'rough-plan.json'), source='rough.pptx')
            result=audit(self.path,out)
        self.assertEqual(result['recovery'],{'photos':9,'cells':112})
        self.assertEqual(result['recorded_browser_checks'],40)
