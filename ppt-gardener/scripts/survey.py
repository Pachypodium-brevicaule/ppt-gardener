"""Wide survey cross-tabs with nested row labels and one merged indicator header."""
from matrix import span,continuation,txt,cell_style
from package_io import ns,require
import re

def survey(s):
    t=s['node'].find('.//a:tbl',ns)
    if t is None or not s.get('box') or s['box'][2]<785:return
    rows=[r.findall('a:tc',ns) for r in t.findall('a:tr',ns)]
    if not 6<=len(rows)<=17 or not 10<=len(rows[0])<=27:return
    n=len(rows[0])
    if span(rows[0][0],'gridSpan')!=2:return
    require(all(len(row)==n for row in rows) and s['box'][3]>=26*len(rows)+52,'Dimensions')
    require(not t.xpath('.//a:fld|.//a:buChar|.//a:blip|.//a:hlinkClick',namespaces=ns),'Rich cells')
    # Validate every continuation in the expanded band before using an anchor.
    def merged(i,j,h,w):
        for a in range(i,i+h):
            for b in range(j,j+w):
                c=rows[a][b]
                require(continuation(c,'h')==(b!=j) and continuation(c,'v')==(a!=i)
                    and span(c,'gridSpan')==(w if b==j else 1)
                    and span(c,'rowSpan')==(h if a==i else 1),'Invalid span')
                if (i,j)!=(a,b):require(not txt(c),'Hidden continuation text')
    merged(0,0,2,2);merged(0,2,2,1);merged(0,3,1,n-3)
    band=txt(rows[0][3])
    heads=[txt(rows[0][0]),'',txt(rows[0][2])]+[txt(c) for c in rows[1][3:]]
    require(0<len(band)<=48 and all(heads[:1]+heads[2:]) and len(set(heads[3:]))==n-3,'Unclear headings')
    for j in range(3,n):merged(1,j,1,1)
    grid=[];pend=0
    for i,row in enumerate(rows[2:],2):
        cells=[]
        for j,c in enumerate(row):
            if j==0 and pend:
                pend-=1;cells.append(None);continue
            if j==1 and continuation(c,'h'):
                require(cells[0] and cells[0]['cols']==2,'Invalid total')
                cells.append(None);continue
            h,w=span(c,'rowSpan'),span(c,'gridSpan')
            require(h==1 or (j==0 and w==1 and 1<h<=len(rows)-i),'Label rows')
            require(w==1 or (j==0 and w==2 and h==1 and i in [2,len(rows)-1]),'Horizontal merge')
            merged(i,j,h,w)
            value=txt(c)
            require(0<len(value)<=50,'Long or empty cell')
            if j>=2:require(re.fullmatch(r'[-+−]?\d+(?:[.,]\d+)?%?|[-–—.]',value),'Non-numeric cell')
            if j==0:pend=h-1
            cells.append(dict(text=value,rows=h,cols=w,style=cell_style(c)))
        grid.append(cells)
    tabs=[]
    for j in range(3,n,5):
        end=min(n,j+5)
        tabs.append(dict(label=f'{j-2}–{end-3}' if end>j+1 else str(j-2),columns=list(range(j,end))))
    return dict(kind='matrix',variant='survey',ids=[s['id']],grid=grid,headings=heads,band=band,
        widths=[82,132,111],fixed=3,counts=['']*n,items=tabs,
        reason=f'두 단계로 묶인 행과 기준 점수를 고정하고 지표 {n-3}개를 원래 순서대로 나눕니다.')

def surveys(shapes):
    for s in shapes:
        if s['kind']!='graphicFrame' or s['unsafe']:continue
        try:
            r=survey(s)
            if r:yield r
        except (ValueError,IndexError,OverflowError):continue
