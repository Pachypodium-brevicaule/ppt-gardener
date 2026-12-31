"""Explore one merged column group at a time, retaining original comparison columns."""
import re
import unicodedata as ud
from collections import Counter
from html import escape
from itertools import chain
from palette import muted
from package_io import ns, require

def txt(tc):
    paras=tc.findall('a:txBody/a:p',ns)
    return ' '.join(' '.join(''.join(t.text or '' if t.tag.endswith('}t') else ' ' for t in p.xpath('.//a:t|.//a:br',namespaces=ns)).split()) for p in paras).strip()

def span(cell,attribute):
    return int(cell.get(attribute,'1'))

def continuation(tc,direction):
    return tc.get(direction+'Merge') in ('true','1')

def cell_style(tc):
    flags=set()
    for r in tc.findall('a:txBody/a:p/a:r',ns):
        if not ''.join(r.itertext()).strip(): continue
        props=r.find('a:rPr',ns)
        if props is None: flags.add((False,False,False,''));continue
        rgb=props.find('a:solidFill/a:srgbClr',ns)
        require(props.get('strike','noStrike')=='noStrike' and props.get('baseline','0')=='0','Complex typography')
        flags.add((props.get('b') in ('1','true'),props.get('u','none')!='none',props.get('i') in ('1','true'),rgb.get('val','') if rgb is not None else ''))
    require(len(flags)<=1,'Mixed styles in numeric cell')
    return next(iter(flags),(False,False,False,''))

def unit_width(s):
    return sum(1 if ud.east_asian_width(c) in 'WF' else .54 for c in s)

def parse_matrix(shape):
    tb=shape['node'].find('.//a:tbl',ns)
    if tb is None: return
    rows=[row.findall('a:tc',ns) for row in tb.findall('a:tr',ns)]
    if not 5<=len(rows)<=16 or not 7<=len(rows[0])<=32: return
    n=len(rows[0])
    require(all(len(row)==n for row in rows),'Uneven columns')
    require(not tb.xpath('.//a:fld|.//a:buChar|.//a:blip|.//a:hlinkClick',namespaces=ns),'Unsupported cell content')
    first=next((i for i,c in enumerate(rows[0]) if span(c,'gridSpan')>1),0)
    if first<1 or first>5: return
    fixed=list(range(first))
    depth=max(span(c,'rowSpan') for c in rows[0][:first])
    require(depth in (2,3) and len(rows)-depth>=3,'Unknown header')
    groups=[]
    j=first
    while j<n:
        cell=rows[0][j]
        k=span(cell,'gridSpan')
        require(1<=k<=10 and span(cell,"rowSpan")==1 and j+k<=n and txt(cell) and not continuation(cell,'h'),'Invalid grouping')
        require(all(continuation(c,'h') for c in rows[0][j+1:j+k]),'Missing merge')
        require(all(not continuation(c,'h') and not continuation(c,'v') and span(c,'gridSpan')==1 and span(c,'rowSpan')==1 and txt(c)
                    for c in rows[1][j:j+k]),'Missing child label')
        groups.append((txt(cell),list(range(j,j+k))))
        j+=k
    if not 2<=len(groups)<=6 or len({g for g,_ in groups})!=len(groups): return
    # Continuation cells can carry invisible old data. Only the displayed anchor counts.
    titles=[]; counts=[]
    for j in range(n):
        if j<first:
            h=span(rows[0][j],'rowSpan')
            require(2<=h<=depth and all(continuation(rows[i][j],'v') for i in range(1,h)), 'Invalid fixed header')
        else: h=2
        label=txt(rows[0 if j<first else 1][j])
        require(label,'Blank header')
        titles.append(label)
        if h<depth:
            c=rows[2][j]
            require(not (continuation(c,'h') or continuation(c,'v')) and span(c,'gridSpan')==span(c,'rowSpan')==1,'Invalid subheading')
            counts.append(txt(c))
        else: counts.append('')
    if depth==3:
        require(all(re.fullmatch(r'\([\d,. ]+\)|[-–—]',s) for s in counts[first:]),'Ambiguous sample sizes')
    grid=[]; pending=[0]*n
    for i,row in enumerate(rows[depth:]):
        cells=[]
        for j,c in enumerate(row):
            require(not continuation(c,'h') and span(c,'gridSpan')==1,'Merged values')
            if pending[j]:
                require(continuation(c,'v'),'Expected a continued label')
                pending[j]-=1; cells.append(None);continue
            h=span(c,'rowSpan')
            require(not continuation(c,'v') and (h==1 or (j<first and 1<h<=len(rows)-depth-i)),'Broken vertical merge')
            value=txt(c)
            if j>=first:
                require(re.fullmatch(r'(?:[<>≤≥]?\s*[-+−]?\d[\d.,]*\s*%?|[-–—])',value),'Non numeric value')
            require(value and len(value)<=220,'Empty or long cell')
            pending[j]=h-1
            cells.append(dict(text=value,rows=h,style=cell_style(c) if j>=first else [False,False,False,'']))
        grid.append(cells)
    sw,sh=shape['box'][2:]
    require(sw>=740 and sh>=330,'Not enough room')
    # Reserve a stable width for every descriptive column, even when changing tabs.
    fixed_width=[]
    for j in fixed:
        longest=max(unit_width(c[j]['text']) for c in grid if c[j])
        fixed_width.append(max(78,min(450,round(max(longest*16+32 if longest<=20 else longest*9.2,unit_width(titles[j])*10)))))
    limit=sw*(.57 if first>=4 else .52)
    if sum(fixed_width)>limit:
        fixed_width=[w*limit/sum(fixed_width) for w in fixed_width]
    free=sw-sum(fixed_width)
    items=[]
    for label,ids in groups:
        widest=max(unit_width(titles[i]) for i in ids)
        capacity=max(1,int(free//max(66,min(206,widest*6.2+17))))
        splits=(len(ids)+capacity-1)//capacity
        for m in range(splits):
            cols=ids[len(ids)*m//splits:len(ids)*(m+1)//splits]
            items.append(dict(label=label+(f'  {m+1}/{splits}' if splits>1 else ''),columns=cols))
    require(len(items)<=8 and list(chain.from_iterable(g['columns'] for g in items))==list(range(first,n)),'Group coverage')
    fill=Counter(t.get('val') for t in tb.findall('a:tr',ns)[0].findall('a:tc/a:tcPr/a:solidFill/a:srgbClr',ns) if re.fullmatch('[A-Fa-f0-9]{6}',t.get('val','')))
    accent=next(('#'+c for c,_ in fill.most_common() if len(set(c))>=3),None)
    return dict(kind='matrix',ids=[shape['id']],items=items,headings=titles,counts=counts,
                fixed=first,widths=fixed_width,grid=grid,header_color=accent,
                reason=f'비교표 {n}열에서 앞 {first}열을 고정하고 병합 머리글 {len(groups)}개를 기준으로 나눕니다.')

def detect_matrices(shapes):
    out=[]
    for s in shapes:
        if s['kind']!='graphicFrame' or s['unsafe']:continue
        try:
            info=parse_matrix(s)
            if info:out.append(info)
        except (ValueError,IndexError,OverflowError):continue
    return out

def accent_for(raw,paper):
    """Retain an explicit comparison cue, adjusting luminance for readability."""
    def lum(c):
        a=[i/255 for i in c]
        return sum(q*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for q,v in zip((.2126,.7152,.0722),a))
    bg=lum(bytes.fromhex(paper[1:]))
    color=list(bytes.fromhex(raw.lstrip('#')))
    for _ in range(32):
        fg=lum(color)
        if (max(fg,bg)+.05)/(min(fg,bg)+.05)>=5.0:break
        color=[round(.9*v+.1*(0 if bg>.18 else 255)) for v in color]
    return '#'+bytes(color).hex()

def render_matrix(r,tone):
    start=r.get('initial',0)
    require(type(start)==int and 0<=start<len(r['items']),'Invalid initial selection')
    w,h=r['box'][2:]
    def cell(c,i,j):
        if c is None: return ''
        bold,u,it,rgb=c['style']
        styles=[]
        if bold:styles.append('font-weight:700')
        if u:styles.append('text-decoration:underline')
        if it:styles.append('font-style:italic')
        if re.fullmatch(r'[0-9A-Fa-f]{6}',rgb) and max(bytes.fromhex(rgb))-min(bytes.fromhex(rgb))>=45:
            styles.append('color:'+accent_for(muted(rgb,sum(bytes.fromhex(tone['paper'][1:]))<380),tone['paper']))
        return f'<td data-ref="{i}.{j}" rowspan="{c["rows"]}" colspan="{c.get("cols",1)}" style="{";".join(styles)}">{escape(c["text"])}</td>'
    def panel(cols,i):
        fields=list(range(r['fixed']))+cols
        widths=''.join(f'<col style="width:{v/w*100:.3f}%">' for v in ([max(150,r['widths'][0])] if w>=1500 and len(r['widths'])==1 else r['widths']))+'<col>'*len(cols)
        survey=r.get("variant")=="survey"
        heading=''.join(f'<th scope="col" data-col="{j}" colspan="{2 if survey and j==0 else 1}"><span>{escape(r["headings"][j])}</span><small>{escape(r["counts"][j])}</small></th>' for j in fields if not survey or j!=1)
        trs=''.join('<tr>'+''.join(cell(row[j],k,j) for j in fields)+'</tr>' for k,row in enumerate(r['grid']))
        return f'<table aria-labelledby="b{i}" id="p{i}" hidden><colgroup>{widths}</colgroup><thead><tr>{heading}</tr></thead><tbody>{trs}</tbody></table>'
    tabs=''.join(f'<button type="button" id="b{i}" aria-controls="p{i}" data-index="{i}">{escape(item["label"])}</button>' for i,item in enumerate(r['items']))
    if r.get('band'):tabs='<strong id="band">'+escape(r['band'])+'</strong>'+tabs
    panels=''.join(panel(item['columns'],i) for i,item in enumerate(r['items']))
    small=max(13.3,min(16,(h-104)/len(r['grid'])*.45))
    compact=r.get("variant")=="ranked"
    compact_css="""
    main{grid-template-rows:31rem 1fr;row-gap:0}
    nav{justify-content:flex-start;gap:0;border-bottom:1rem solid var(--ink)}
    button{flex:0 1 116rem;font-size:14rem}
    th,td{white-space:nowrap;font-size:13rem;line-height:1.09;padding:1rem 4rem}
    th{padding-block:4rem}
    td:not([data-ref$=".1"]){font-variant-numeric:tabular-nums}
    td[colspan="2"] {text-align:center}
    tbody tr:first-child td{border-bottom-color:var(--accent)}
    """ if compact else ""
    if w>=1500 and len(r['grid'])<=6 and not compact and not r.get('variant'):
        compact_css+='table{font-size:21rem}th{font-size:19rem}button{font-size:21rem}th,td{line-height:1.1}'
    return f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{{--ink:{tone['ink']};--paper:{tone['paper']};--accent:{tone['accent']};font-size:min({100/w:.7f}vw,{100/h:.7f}vh)}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font-family:"{escape(tone['font'])}",Arial,sans-serif;font-variant-numeric:tabular-nums}}
main{{display:grid;height:100vh;grid-template-rows:44rem 1fr;row-gap:10rem}}
nav{{display:flex;align-items:stretch;gap:4rem;border-bottom:2rem solid var(--accent)}}
button{{border:0;color:var(--ink);background:var(--paper);font:inherit;font-size:16rem;font-weight:600;padding:0 11rem;flex:1 1 auto;cursor:pointer;white-space:nowrap}}
button:hover{{background:color-mix(in srgb,var(--accent) 14%,var(--paper))}}
button[aria-pressed=true]{{background:var(--ink);color:var(--paper)}}
button:focus-visible{{outline:2rem solid currentColor;outline-offset:-5rem}}
table{{width:100%;height:100%;table-layout:fixed;border-collapse:collapse;font-size:{small:.3f}rem;line-height:1.22}}
th,td{{text-align:center;padding:2rem 5rem;word-break:keep-all;overflow-wrap:anywhere;border-bottom:1rem solid color-mix(in srgb,var(--ink) 17%,var(--paper))}}
th{{font-size:14rem;background:color-mix(in srgb,var(--ink) 6%,var(--paper));padding-block:7rem}}
small:not(:empty){{display:block;margin-top:2rem;font-size:13rem;font-weight:400}}
td[rowspan]:not([rowspan="1"]){{background:color-mix(in srgb,var(--ink) 3%,var(--paper));font-weight:bold}}
:is(td,th):nth-last-child(1){{border-right:0}}
{''.join(f'td[data-ref$=".{j}"],th[data-col="{j}"]{{text-align:left;padding-left:8rem}}' for j,v in enumerate(r['widths']) if v>=160)}
td[data-ref$=".{r['fixed']-1}"],th[data-col="{r['fixed']-1}"]{{background:color-mix(in srgb,var(--ink) 5%,var(--paper));font-weight:bold}}
tr:hover td{{background:color-mix(in srgb,var(--ink) 4%,var(--paper))}}
#band{{display:flex;align-items:center;margin-right:auto;padding-inline:8rem;font-size:16rem}}
#band~button{{flex:0 1 90rem}}
{compact_css}</style><main><nav>{tabs}</nav>{panels}</main>
<script>(()=>{{
const buttons=Array.from(document.querySelectorAll('button')), panels=Array.from(document.querySelectorAll('table'));
function show(k){{buttons.forEach((b,i)=>{{b.setAttribute('aria-pressed',String(i===k));panels[i].hidden=i!==k}});document.body.dataset.active=String(k)}}
buttons.forEach((b,i)=>{{b.onclick=()=>show(i);b.onkeydown=e=>{{if(!['ArrowRight','ArrowLeft','Home','End'].includes(e.key))return;e.preventDefault();let k=e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowRight'?1:-1)+buttons.length)%buttons.length;show(k);buttons[k].focus()}}}});show({start})
}})();</script>"""
