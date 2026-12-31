"""Check that an unmatched quotation cannot move between columns."""
from pathlib import Path
import unittest,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ppt-gardener/scripts'))
from package_io import A,P,E,box_for
from columns import detect_columns
from quality import contract
from upgrade import build_html

def block(i,left,top,txt,kind,h,unsafe=''):
    n=E.Element('{%s}sp'%P)
    p=E.SubElement(E.SubElement(n,'{%s}txBody'%P),'{%s}p'%A)
    if kind=='main':E.SubElement(E.SubElement(p,'{%s}pPr'%A),'{%s}buChar'%A,char='•')
    r=E.SubElement(p,'{%s}r'%A)
    if kind=='title':E.SubElement(r,'{%s}rPr'%A,b='1')
    E.SubElement(r,'{%s}t'%A).text=txt
    return dict(id=i,kind='sp',name='text',unsafe=unsafe,text=txt,box=[left,top,440,h],node=n)

def sample():
    out=[]
    for j,name in enumerate(['Delivery','Support']):
        x=j*468+20
        out.extend([block(3*j+1,x,100,name,'title',44),
                    block(3*j+2,x,153,'These findings reflect reported experiences. '*8,'main',280),
                    block(3*j+3,x,440,'“'+name+' was helpful.” — Participant','quote',100)])
    return out

class Columns(unittest.TestCase):
    def test_alignment(self):
        s=sample()
        r,=detect_columns(s)
        self.assertEqual(r['ids'],[1,2,3,4,5,6])
        self.assertIn('Support was helpful',r['items'][1]['detail'])
        self.assertNotIn('Delivery was helpful',r['items'][1]['detail'])
        r.update(tone=dict(paper='#FFFFFF',ink='#252629',accent='#56585A',font='Arial'),
                 box=box_for(s,r['ids'],[1000,720]))
        contract(r,{})
        self.assertIn('Support was helpful',build_html(r,{}))
    def test_unpaired_body(self):
        s=sample();s[4]['box'][0]-=60
        self.assertFalse(list(detect_columns(s)))
    def test_no_reassignment_of_long_note(self):
        s=sample()
        s[-1]=block(6,488,440,'Notes and limitations.','quote',100)
        self.assertFalse(list(detect_columns(s)))
    def test_unselected_overlay(self):
        s=sample()
        s.append(block(7,25,370,'source','quote',100))
        r,=detect_columns(s)
        with self.assertRaises(ValueError):box_for(s,r['ids'],[1000,720])
