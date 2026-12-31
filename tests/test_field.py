"""Report regressions. Use a small local fixture rather than distributing source decks."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ppt-gardener/scripts'))
from test_blind import shape
from package_io import E,ns,P,A,read,order,slide_objects
from bygroup import parse,display,render_bygroup
from reader import chunks,paired_artwork
from strip_photos import captioned_rows
from source_plan import hints
from detect import _rels
from upgrade import build_html,capture,browser
from quality import contract,readable
from playwright.sync_api import sync_playwright

def wide():
    rows=[['2024','','응답 수']+[f'질문 {j}' for j in range(7)],['전체','','400']+['-']*7]
    for i in range(8):
        rows.append([('분류 '+str(i//4+1)) if i%4==0 else '',f'항목 {i}','(50)*']+
                     [f'{i}{j}.0' for j in range(7)])
    return shape(rows,[(0,0,1,2),(1,0,1,2),(2,0,4,1),(6,0,4,1)])

def prose():
    values=['Observations','“'+'Example of an observation. '*10+'”','Findings','“'+'Another distinct observation. '*8+'”']
    node=E.Element('{%s}sp'%P);body=E.SubElement(node,'{%s}txBody'%P)
    for text in values:
        para=E.SubElement(body,'{%s}p'%A)
        run=E.SubElement(para,'{%s}r'%A)
        E.SubElement(run,'{%s}t'%A).text=text
    return dict(kind='sp',id=2,node=node,text='\n'.join(values),unsafe='',box=[130,35,720,440])

class FieldTests(unittest.TestCase):
    def test_source_coordinates(self):
        r=parse(wide())
        self.assertTrue(r['transpose'])
        for group in r['items']:
            view=display(r,group)
            self.assertEqual(view[0][1],(1,0))
            self.assertEqual(view[1][1],(1,2))
            for row in group['rows']:
                for col in range(1,10):self.assertIn((row,col),sum(view,[]))
    def test_hidden_merge_data_rejected(self):
        s=wide()
        s['node'].findall('.//a:tr',ns)[3].find('.//a:t',ns).text='102.44'
        self.assertIsNone(parse(s))
    def test_missing_anchor_rejected(self):
        s=wide()
        s['node'].findall('.//a:tr',ns)[2][0].set('rowSpan','5')
        self.assertIsNone(parse(s))
    def test_quote_with_heading(self):
        r=chunks(prose())
        self.assertEqual([v['label'] for v in r['items']],['1–2','3–4'])
        self.assertEqual([v['parts'][0]['text'] for v in r['items']],['Observations','Findings'])
    def test_artwork_preserved(self):
        s=prose()
        pics=[dict(kind='pic',box=[50,35+i*105,68,63]) for i in range(4)]
        self.assertTrue(paired_artwork(s,pics))
        self.assertFalse(paired_artwork(s,pics[:1]))
    def test_comparison_preserved(self):
        s=prose()
        other=dict(s,box=[1020,40,720,447])
        self.assertTrue(paired_artwork(s,[other,dict(kind='grpSp',box=[868,70,140,390])]))
    def test_mismatched_photos(self):
        parts=read(Path(__file__).resolve().parents[1]/'tests/fixtures/rough.pptx')
        paths,size=order(parts)
        pics=[s for s in slide_objects(parts,paths[0])[2] if s['kind']=='pic'][:4]
        pics[0]['box']=[0,0,760,65]
        self.assertEqual(hints(pics,_rels(parts,paths[0])),[])
        self.assertFalse(list(captioned_rows(parts,paths[0],pics[1:],size)))
    def test_both_renderers(self):
        with sync_playwright() as pw:
            app=browser(pw)
            try:
                for s,r in [(wide(),parse(wide())),(prose(),chunks(prose()))]:
                    r['box']=s['box']
                    r['tone']=readable(dict(style='auto',font='Arial',accent='#232623',paper='#ffffff',ink='#202020'),r)
                    contract(r,{})
                    _,stats=capture(app,build_html(r,{}),r)
                    self.assertEqual(stats['states_tested'],4)
            finally:app.close()
