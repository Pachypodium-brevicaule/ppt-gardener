"""Small generated OOXML cases for local reflow. No field report assets required."""
import sys,unittest,json,tempfile,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ppt-gardener/scripts'))
from package_io import (ns,A,P,E,MAIN,TYPES,PK,R,EMU,order,dump,slide_objects,save,read,digest)
from layout import catalog,prepare,replay,move
from layout_views import render_periods
from period_split import split
from quality import VERSION
from audit import audit

def tag(node,ns,key,**kw):
    return E.SubElement(node,'{%s}%s'%(ns,key),**kw)

def source(hidden=False,occupied=False,reference=False):
    main=E.Element('{%s}presentation'%P,nsmap=ns)
    tag(tag(main,P,'sldIdLst'),P,'sldId',**{'{%s}id'%R:'x'})
    tag(main,P,'sldSz',cx=str(EMU*1000),cy=str(EMU*700))
    rels=E.Element('{%s}Relationships'%PK)
    tag(rels,PK,'Relationship',Id='x',Type='slide',Target='slides/s.xml')
    root=E.Element('{%s}sld'%P,nsmap=ns,show='0' if hidden else '1')
    tree=tag(tag(root,P,'cSld'),P,'spTree')
    def add(ident,box,lines):
        node=tag(tree,P,'sp')
        tag(tag(node,P,'nvSpPr'),P,'cNvPr',id=str(ident),name='Sample')
        xfrm=tag(tag(node,P,'spPr'),A,'xfrm')
        x,y,w,h=[str(int(n*EMU)) for n in box]
        tag(xfrm,A,'off',x=x,y=y);tag(xfrm,A,'ext',cx=w,cy=h)
        body=tag(node,P,'txBody')
        tag(body,A,'bodyPr')
        for v in lines:
            para=tag(body,A,'p')
            tag(tag(para,A,'pPr'),A,'buChar',char='•')
            tag(tag(para,A,'r'),A,'t').text=v
        return node
    add(111,[22,10,890,154],['Trade observations'])
    add(125,[22,90,891,560],[str(i)+' '+'Sample text about respondents. '*8 for i in range(4)])
    if occupied:add(130,[70,410,120,120],['Comment'])
    if reference:tag(tag(root,P,'timing'),P,'spTgt',spid='125')
    return {MAIN:dump(main),TYPES:b'<Types/>','ppt/_rels/presentation.xml.rels':dump(rels),
        'ppt/slides/s.xml':dump(root),'ppt/notesSlides/notes1.xml':b'<notes/>'}

def totals():
    values=['Cost','A','B','C','D','E','F','G']
    node=E.Element('{%s}graphicFrame'%P)
    table=tag(node,A,'tbl');grid=tag(table,A,'tblGrid')
    for i in values:tag(grid,A,'gridCol')
    for v in [['Unit','2023','','','','2024','',''],['','Q1','Q2','Q3','Total','Q1','Q2','Total'],values]:
        tr=tag(table,A,'tr')
        for s in v:
            tc=tag(tr,A,'tc')
            tag(tag(tag(tag(tc,A,'txBody'),A,'p'),A,'r'),A,'t').text=s
            tag(tc,A,'tcPr')
    items=[dict(label='2023',columns=[1,2,3,4]),dict(label='2024',columns=[5,6,7])]
    return dict(node=node),dict(grid=[[dict(text=x,style=[False,False,False,'']) for x in values]],
        headings=['Unit','Q1','Q2','Q3','Total','Q1','Q2','Total'],items=items,initial=1)

class LocalReflow(unittest.TestCase):
    def test_lead_survives(self):
        p=source()
        old=copy.deepcopy(p)
        proposals=catalog(p)
        self.assertEqual([q['keep'] for q in proposals],[1])
        temp,regions=prepare(p,proposals,'auto')
        path=order(p)[0][0]
        before=slide_objects(p,path)[2][1]['text'].splitlines()
        after=slide_objects(temp,path)[2][1]['text']
        leaves=[para['text'] for item in regions[0]['items'] for para in item['parts']]
        self.assertEqual(before,[after]+leaves)
        self.assertEqual(old,p)
        self.assertEqual([125],regions[0]['source_ids'])
        self.assertEqual([k for k in p if temp[k]!=p[k]],[path])
    def test_hidden_reference_and_overlap_are_declined(self):
        for option in ('hidden','reference','occupied'):
            self.assertEqual(catalog(source(**{option:True})),[],option)
    def test_agent_cannot_supply_own_coordinates(self):
        p=source()
        q=catalog(p)
        q[0]['moves'][0]['box'][0]+=5
        with self.assertRaisesRegex(ValueError,'regenerated'):
            replay(p,dict(style='auto',template_version=VERSION,layout=q))
    def test_bad_box(self):
        p=source()
        s=slide_objects(p,order(p)[0][0])[2][0]
        with self.assertRaises(ValueError):move(s,dict(box=[-1,0,90,90]),[1000,700])
    def test_quarters_exclude_totals(self):
        frame,r=totals()
        left,right=split(frame,r,[10,100,1850,375])
        self.assertLess(left[0]+left[2],right[0])
        self.assertEqual(r['native_columns'],[0,4,7])
        rows=frame['node'].findall('.//a:tr',ns)
        self.assertEqual([''.join(v.itertext()) for v in rows[-1]],['Cost','D','G'])
        self.assertEqual(''.join(rows[1][-1].itertext()),'Total (Q1–Q2)')
        html=render_periods(r,dict(paper='white',ink='black',accent='gray'))
        for j in range(1,8):
            self.assertEqual(f'data-ref="0.{j}"' in html,j not in (4,7))
    def test_substituted_aggregate_rejected(self):
        frame,r=totals()
        r['grid'][0][7]['text']='H'
        with self.assertRaises(ValueError):split(frame,r,[10,100,1850,375])

if __name__=='__main__':unittest.main()
