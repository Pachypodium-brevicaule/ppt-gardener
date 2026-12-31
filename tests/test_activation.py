"""Automatic intensity controls, protected context and exact native fallbacks."""
import json,sys,unittest,tempfile
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ppt-gardener/scripts'))
from test_selective import source
from activation import select,preview,replay,compile_plan,crowded,LEVELS
import layout,upgrade
from package_io import order,slide_objects,read,digest,save,ns
from recovered_activity import policy,keep_native
from recovery import restore
from audit import audit

def fixture(num,chars=1400,opt=True,paired=False,kind='reader'):
    return dict(slide=num,key=f'{num}.1',kind=kind,opt_in=opt,paired_artwork=paired,
                items=[dict(parts=[dict(text='x'*chars)])])

class ActivityTests(unittest.TestCase):
    def test_default_preserves_local_priority_and_high_does_not_duplicate(self):
        p=source()
        plans=layout.catalog(p)
        report=dict(regions=[fixture(1,opt=False),fixture(2,1200,opt=False),fixture(3,650,opt=False)])
        self.assertEqual(select(p,report,plans,'medium')[1]['regular'],[])
        self.assertEqual(select(p,report,plans,'high')[1]['regular'],['2.1'])
        self.assertEqual(select(p,report,plans,'high','pages',[1])[1]['regular'],[])
        with self.assertRaises(ValueError):select(p,report,plans,'high','pages',[2])
    def test_protected_even_on_high(self):
        entries=[fixture(1,2000,paired=True),fixture(2,kind='focus'),fixture(3,kind='matrix')]
        for level in LEVELS:
            self.assertEqual(select(source(),dict(regions=entries),[],level)[1]['regular'],[])
    def test_extra_limit_and_original_order(self):
        rows=[fixture(i,i*100) for i in [10,11,12,13,14]]
        self.assertEqual(select(source(),dict(regions=rows),[],'high')[1]['regular'],['12.1','13.1','14.1'])
    def test_full_native_paragraphs(self):
        parts=source()
        props=layout.catalog(parts)
        original=deepcopy(props)
        d=dict(regions=[])
        plans,pol,counts=preview(parts,d,props,'low')
        self.assertEqual(counts['low'],dict(html=0,native=1))
        self.assertEqual(counts['medium'],dict(html=1,native=0))
        self.assertEqual(props,original)
        out,regions=compile_plan(parts,d,plans,pol,'auto')
        self.assertFalse(regions)
        path=order(parts)[0][0]
        self.assertEqual([s['text'] for s in slide_objects(parts,path)[2]],
                         [s['text'] for s in slide_objects(out,path)[2]])
        self.assertNotIn('keep',plans[0])
    def test_changed_level_rejected(self):
        p=source()
        plans,dec=select(p,dict(regions=[]),layout.catalog(p),'low')
        dec['level']='high'
        with self.assertRaises(ValueError):
            replay(p,dict(layout=plans,activation=dec,regions=[],style='auto',template_version=layout.VERSION),lambda *_:dict(regions=[]))
    def test_only_dense_regular(self):
        rows=[fixture(1,550,opt=False),fixture(2,1700,opt=False)]
        numbers=[len(select(source(),dict(regions=rows),[],v)[1]['regular']) for v in LEVELS]
        self.assertEqual(numbers,[1,2,2])
    def test_structured_without_html(self):
        src=ROOT/'tests/fixtures/rough.pptx'
        plan=json.loads((ROOT/'tests/fixtures/rough-plan.json').read_text('utf8'))
        plan['regions']=[plan['regions'][1]]
        sha=digest(src.read_bytes())
        parts,mapping=restore(read(src),sha,plan)
        rep=upgrade.inspect_deck(parts,'auto')
        rep['source_sha256']=sha
        rep['recovery_active']=policy(mapping,rep['regions'],'low')
        self.assertEqual(rep['recovery_active']['html'],[])
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'result.pptx'
            keep_native(SimpleNamespace(output=out,style='auto'),parts,rep,(plan,mapping))
            self.assertEqual(read(out),parts)
            self.assertEqual(audit(src,out)['mode'],'structured')
    def test_low_recovery_selection(self):
        path=ROOT/'tests/fixtures/rough.pptx'
        plan=json.loads((ROOT/'tests/fixtures/rough-plan.json').read_text('utf8'))
        parts,mapping=restore(read(path),digest(path.read_bytes()),plan)
        rs=upgrade.inspect_deck(parts,'auto')['regions']
        self.assertEqual(policy(mapping,rs,'low')['native'],[2])
        for level in ['medium','high']:self.assertEqual(len(policy(mapping,rs,level)['html']),3)

if __name__=='__main__':unittest.main()
