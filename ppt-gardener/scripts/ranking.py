"""Ranked score tables with a distinct overall result, metric columns and repeated periods."""
import re
from matrix import txt, span, cell_style, continuation, unit_width
from package_io import ns,require

def _ranking(s):
    tb=s['node'].find('.//a:tbl',ns)
    if tb is None or not s['box'] or s['box'][2]<780:return
    rows=[r.findall('a:tc',ns) for r in tb.findall('a:tr',ns)]
    if not 6<=len(rows)<=17 or not 9<=len(rows[0])<=16:return
    if all(not txt(c) and not set(c.attrib).intersection({'gridSpan','rowSpan','hMerge','vMerge'}) for c in rows[-1]):
        rows.pop()  # entirely blank end padding, never an incomplete observation
    n=len(rows[0])
    head=[txt(c) for c in rows[0]]
    kr=head[0]=='순위'
    if not (kr or head[0].lower()=='rank'):return
    require(len(set(head))==n and all(head),'Ambiguous columns')
    require(head[2].replace(' ','').lower() in ('사례수','표본수','응답수','건수','base','sample','n','count'),'Missing sample size')
    require(not tb.xpath('.//a:fld|.//a:buChar|.//a:blip|.//a:hlinkClick',namespaces=ns),'Rich cells')
    totals=[j for j,h in enumerate(head) if re.fullmatch(r'(?:[12]\d{3}년?\s*)?(?:종합(?:점수)?|합계|전체|overall|total)',h,re.I)]
    require(len(totals)==1 and 5<=totals[0]<=8,'Ambiguous total')
    overall=totals[0]
    periods=[re.fullmatch(r'(?:([12]\d{3})년?\s*)?(?:(\d+)\s*(차|분기|월)|([QH])(\d+))',h,re.I) for h in head[overall+1:]]
    require(2<=len(periods)<=6 and all(periods),'Unknown periods')
    require(len({(m[1],m[3],m[4]) for m in periods})==1 and
            [int(m[2] or m[5]) for m in periods]==list(range(1,len(periods)+1)),'Inconsistent periods')
    year=re.search('[12][0-9]{3}',head[overall])
    require(not year or not periods[0][1] or year[0]==periods[0][1],'Mixed years')
    require(all(len(r)==n for r in rows) and s['box'][3]>53+19*(len(rows)-1),'Missing rows or too dense')
    order=[0,1,2,overall]+list(range(3,overall))+list(range(overall+1,n))
    grid=[]
    for i,row in enumerate(rows):
        total=i==1 and span(row[0],'gridSpan')==2
        for j,c in enumerate(row):
            require(span(c,'rowSpan')==1 and not continuation(c,'v') and
                span(c,'gridSpan')==(2 if total and j==0 else 1) and
                continuation(c,'h')==(total and j==1),'Broken totals row')
        if not i:continue
        if total:
            require(txt(row[0]).replace(' ','').lower() in ('전체','계','합계','overall','total') and not txt(row[1]),'Ambiguous base')
        else:
            require(re.fullmatch(r'\d+',txt(row[0])) and 0<unit_width(txt(row[1]))<=16,'Non-ranked row')
        require(re.fullmatch(r'\d[\d,]*',txt(row[2])),'Missing sample')
        cells=[]
        for j in order:
            if total and j==1:
                cells.append(None)
                continue
            v=txt(row[j])
            if j>=3:require(re.fullmatch(r'(?:[-+−]?\d[\d,.]*%?|[-–—.])',v),'Value outside scale')
            cells.append(dict(text=v,rows=1,cols=2 if total and j==0 else 1,style=cell_style(row[j])))
        grid.append(cells)
    labels=('항목별','회차별' if periods[0][3]=='차' else '기간별') if kr else ('Measures','Periods')
    options=[dict(label=labels[0],columns=list(range(4,overall+1))),
             dict(label=labels[1],columns=list(range(overall+1,n)))]
    return dict(kind='matrix',variant='ranked',ids=[s['id']],fixed=4,widths=[55,233,83,112],
        items=options,headings=[head[j] for j in order],counts=['']*n,grid=grid,source_columns=order,
        reason='원래 순위와 항목명, 표본 수, 종합 수치를 고정하고 세부 지표와 기간별 결과를 전환합니다.')

def rankings(shapes):
    for s in shapes:
        if s['kind']!='graphicFrame' or s['unsafe']:continue
        try:
            r=_ranking(s)
            if r:yield r
        except (ValueError,IndexError,OverflowError):continue
