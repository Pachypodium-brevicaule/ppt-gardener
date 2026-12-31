"""Small independent OOXML fixtures. No downloaded report is required."""
import unittest,sys
from pathlib import Path
from colorsys import rgb_to_hls
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ppt-gardener/scripts'))
from package_io import E,A,P,ns,box_for,read,order,xml,dump
from ranking import rankings
from survey import surveys
from native import normalize,verify,relative,soften
from quality import readable,contract
from upgrade import build_html

def shape(rows,merges):
    frame=E.Element('{%s}graphicFrame'%P)
    table=E.SubElement(frame,'{%s}tbl'%A)
    for i,values in enumerate(rows):
        row=E.SubElement(table,'{%s}tr'%A)
        for j,v in enumerate(values):
            attrs={}
            for y,x,h,w in merges:
                if y<=i<y+h and x<=j<x+w:
                    if h>1 and i==y:attrs['rowSpan']=str(h)
                    if w>1 and j==x:attrs['gridSpan']=str(w)
                    if j>x:attrs['hMerge']='1'
                    if i>y:attrs['vMerge']='1'
            el=E.SubElement(row,'{%s}tc'%A,**attrs)
            for t in ('txBody','p','r','t'):el=E.SubElement(el,'{%s}%s'%(A,t))
            el.text=v
    return dict(id=5,kind='graphicFrame',node=frame,unsafe='',box=[5,6,926,450],text='',name='source')

def ranked():
    rows=[['Rank','Unit','Count','Service','Quality','Overall','Q1','Q2','Q3','Q4'],
          ['Total','','150','90.04','-','91.10','93.4','89.2','91.5','92.18']]
    rows+=[[str(i//2+1),f'Unit {i}','30','85.0','99.0','94.4','.', '83.0','91.5','92.9'] for i in range(5)]
    return shape(rows,[(1,0,1,2)])

def grouped():
    rows=[['Group','','Overall','Indicators']+['']*7,['','','']+list('ABCDEFGH')]
    rows+=[['Area' if not i else '',f'zone {i}','77.7']+['81.2','–']*4 for i in range(4)]
    rows+=[['All','','73.6']+['82.6','-']*4]
    return shape(rows,[(0,0,2,2),(0,2,2,1),(0,3,1,8),(2,0,4,1),(6,0,1,2)])

class Blind(unittest.TestCase):
    def test_rank_missing_token_and_ties(self):
        r,=rankings([ranked()])
        self.assertEqual(r['grid'][1][6]['text'],'.')
        self.assertEqual([row[0]['text'] for row in r['grid'][1:3]],['1','1'])
        self.assertEqual(r['headings'][3],'Overall')
        self.assertEqual(sorted(r['source_columns']),list(range(10)))
    def test_no_guessed_period(self):
        s=ranked()
        s['node'].findall('.//a:t',ns)[8].text='Q9'
        self.assertFalse(list(rankings([s])))
    def test_grouped_labels(self):
        s=grouped()
        r,=surveys([s])
        self.assertEqual(r['grid'][0][0]['rows'],4)
        self.assertEqual(r['grid'][-1][0]['cols'],2)
        self.assertEqual(r['items'][-1]['columns'],[8,9,10])
        r.update(tone=dict(paper='#FFFFFF',ink='#202020',accent='#556060',font='Arial'),box=s['box'])
        contract(r,{})
        self.assertIn('colspan="2"',build_html(r,{}))
    def test_ambiguous_cells(self):
        s=grouped()
        s['node'].findall('.//a:t',ns)[1].text='unexpected'
        self.assertFalse(list(surveys([s])))
    def test_opaque_overlay_blocked(self):
        s=ranked()
        n=E.fromstring(('<p:sp xmlns:p="%s" xmlns:a="%s"><p:spPr><a:prstGeom prst="rect"/><a:solidFill/></p:spPr></p:sp>'%(P,A)).encode())
        bg=dict(s,id=6,kind='sp',node=n,box=[0,0,960,480])
        with self.assertRaises(ValueError):box_for([bg,s],[5],[960,540])
        n.find('./p:spPr/a:solidFill',ns).tag='{%s}noFill'%A
        self.assertEqual(box_for([bg,s],[5],[960,540]),s['box'])
        with self.assertRaises(ValueError):box_for([s,bg],[5],[960,540])
    def test_low_chroma(self):
        for c in ('#FF00FF','#00FF66','#FFC439','#7117FF','#AEDAFD'):
            t=readable(dict(style='auto',accent=c,paper='#FED5FD',ink='#80FF00'),{})
            self.assertEqual(t['paper'],'#FFFFFF')
            rgb=bytes.fromhex(t['accent'][1:])
            self.assertLess(rgb_to_hls(*(v/255 for v in rgb))[2],.24)
    def test_native_preserves_luminance(self):
        for c in ['3B00D4','03B2BB','88D6FF','006AB8']:
            self.assertNotEqual(soften(c),c)
            self.assertLess(abs(relative(bytes.fromhex(c))-relative(bytes.fromhex(soften(c)))),.005)
    def test_native_detects_content_change(self):
        parts=read(Path(__file__).resolve().parents[1]/'tests/fixtures/report-before.pptx')
        path=order(parts)[0][0]
        before=xml(parts[path])
        for fill in before.xpath('.//a:tr[1]/a:tc/a:tcPr/a:solidFill/a:srgbClr',namespaces=ns):
            fill.set('val','1A87C9')
        parts[path]=dump(before)
        result,changes=normalize(parts)
        self.assertTrue(changes)
        verify(parts,result)
        r=xml(result[path]);r.find('.//a:t',ns).text='Incorrect'
        result[path]=dump(r)
        with self.assertRaises(ValueError):verify(parts,result)
