"""Decouple vertical group labels from measures. Preserve all original cell addresses."""
from html import escape
from package_io import ns,require

def parse(s):
    if s['kind']!='graphicFrame' or s['unsafe'] or min(s['box'][2:])<355:return
    t=s['node'].find('.//a:tbl',ns)
    if t is None or t.xpath('.//a:fld|.//a:highlight|.//a:blip|.//a:buChar|.//a:buAutoNum|.//a:br|'
        './/a:rPr[@strike and @strike!="noStrike" or @baseline and @baseline!="0"]',namespaces=ns):return
    rows=[tr.findall('a:tc',ns) for tr in t.findall('a:tr',ns)]
    if not 10<=len(rows)<=38:return
    n=len(rows[0])
    if not 5<=n<=21 or any(len(r)!=n for r in rows):return
    def value(cell):
        return ' '.join(' '.join(''.join(p.itertext()) for p in cell.findall('a:txBody/a:p',ns)).split())
    cells=[[value(c) for c in r] for r in rows]
    if not cells[0][0] or not all(cells[0][2:]):return
    def merges(c):
        return {k:v for k,v in c.attrib.items() if k in ('gridSpan','hMerge','vMerge','rowSpan')}
    if any(merges(c) for r in rows for c in r[2:]):return
    groups=[];fixed=[];i=0
    while i<len(rows):
        a,b=map(merges,rows[i][:2])
        if not cells[i][0]:return
        if a=={'gridSpan':'2'} and b=={'hMerge':'1'} and not cells[i][1]:
            fixed.append(i);i+=1;continue
        if i==0 or b or set(a)!={'rowSpan'} or not a['rowSpan'].isdigit():return
        end=i+int(a['rowSpan'])
        if not i+2<=end<=min(len(rows),i+10):return
        if any(merges(rows[j][0])!={'vMerge':'1'} or merges(rows[j][1]) or cells[j][0] for j in range(i+1,end)):return
        if not all(cells[j][1] for j in range(i,end)):return
        groups.append(dict(label=cells[i][0],rows=list(range(i,end))))
        i=end
    if not 2<=len(groups)<=6 or len({v['label'] for v in groups})!=len(groups) or len(fixed)>4:return
    wide=n>=10
    if wide and (fixed!=[0,1] or cells[1][0].lower() not in ('전체','종합','total','all','overall') or
        s['box'][2]<840 or s['box'][3]<(n-1)*23+65):return
    if not wide and (s['box'][2]<670 or n>7 or max(len(g['rows']) for g in groups)+len(fixed)>11):return
    return dict(kind='bygroup',ids=[s['id']],items=groups,cells=cells,fixed=fixed,transpose=wide,
        reason='세로로 병합된 분류별로 전환하고 전체 또는 합산 행과 원문 단위를 유지합니다.')

def bygroups(shapes):
    return [r for s in shapes if (r:=parse(s))]

def display(r,g):
    n=len(r['cells'][0])
    if r['transpose']:
        return [[(0,0),(1,0)]+[(j,1) for j in g['rows']]]+[
            [(0,c),(1,c)]+[(j,c) for j in g['rows']] for c in range(2,n)]
    return [[(j,0 if j in r['fixed'] else 1)]+[(j,c) for c in range(2,n)]
        for j in sorted(g['rows']+r['fixed'])]

def render_bygroup(r,tone):
    w,h=r['box'][2:]
    tabs=[];panels=[];covered=set()
    for i,g in enumerate(r['items']):
        j=g['rows'][0]
        covered.add((j,0))
        tabs.append(f'<button data-index="{i}" aria-controls="panel{i}">{escape(g["label"])}</button>')
        table=display(r,g)
        markup=[]
        for index,row in enumerate(table):
            tag='th' if index==0 else 'td'
            parts=[]
            for a,b in row:
                covered.add((a,b))
                parts.append(f'<{tag} data-ref="{a}.{b}">{escape(r["cells"][a][b])}</{tag}>')
            markup.append('<tr>'+''.join(parts)+'</tr>')
        panels.append(f'<table id="panel{i}" hidden>'+''.join(markup)+'</table>')
    require(all(not v or (a,b) in covered for a,row in enumerate(r['cells']) for b,v in enumerate(row)),'Hidden source value')
    return f"""<!doctype html><meta charset="utf-8"><style>
*{{box-sizing:border-box}}body{{margin:0;background:{tone['paper']};color:{tone['ink']};font:16px "{escape(tone['font'])}",Arial,sans-serif;font-variant-numeric:tabular-nums}}
nav{{display:flex;height:clamp(30px,8.3vh,60px);border-bottom:1px solid currentColor}}
button{{flex:1;color:inherit;background:none;font:inherit;font-weight:bold;font-size:clamp(12px,1.7vw,24px);border:0;cursor:pointer}}button:hover{{text-decoration:underline}}
button[aria-pressed=true]{{color:{tone['paper']};background:{tone['ink']}}}
section{{height:calc(99vh - clamp(30px,8.3vh,60px));padding-top:1vh}}
table{{width:100%;height:100%;table-layout:fixed;border-collapse:collapse;font-size:clamp(10px,{1.49 if r['transpose'] else 1.91}vw,21px)}}
th,td{{padding:.16vh .35vw;border-bottom:1px solid color-mix(in srgb,currentColor 17%,transparent);text-align:center;line-height:1.12;overflow-wrap:anywhere}}
th{{background:color-mix(in srgb,{tone['ink']} 8%,{tone['paper']});font-weight:600}}
th:first-child,td:first-child{{width:{35 if r['transpose'] else 39}%;text-align:left;padding-left:.6vw}}
{'td:nth-child(2),tr:nth-child(2){background:color-mix(in srgb,currentColor 4%,transparent);font-weight:600}' if r['transpose'] else ''}
</style><body><nav>{''.join(tabs)}</nav><section>{''.join(panels)}</section><script>
const tabs=[...document.querySelectorAll('button')],tables=[...document.querySelectorAll('table')];
function show(i){{tabs.forEach((b,j)=>{{b.setAttribute('aria-pressed',String(i===j));tables[j].hidden=i!==j}});document.body.dataset.active=i}}
tabs.forEach((b,i)=>{{b.onclick=()=>show(i);b.onkeydown=e=>{{if(!['ArrowLeft','ArrowRight'].includes(e.key))return;e.preventDefault();const j=(i+(e.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;show(j);tabs[j].focus()}}}});show(0)
</script>"""

def check_group(page,r,i):
    g=r['items'][i]
    require(page.locator('button[aria-pressed=true]').inner_text()==g['label'],'Wrong table group')
    cells=page.locator('table:not([hidden]) tr').evaluate_all("""rows=>rows.map(r=>[...r.cells].map(c=>[c.dataset.ref,c.textContent]))""")
    expected=[[[f'{j}.{k}',r['cells'][j][k]] for j,k in row] for row in display(r,g)]
    require(expected==cells,'Source cells changed')
