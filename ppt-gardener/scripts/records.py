"""Compact record tables. Keep the row identity and first measure in view."""
import json
import re
import unicodedata

from package_io import ns


_NUMBER = re.compile(r'[+−±-]?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.]\d+)?[%‰]?')
_MERGES = ('gridSpan', 'rowSpan', 'hMerge', 'vMerge')


def _width(text):
    return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in text)


def _extract(shape, table):
    rows = [r.findall('a:tc', ns) for r in table.findall('a:tr', ns)]
    n = len(table.findall('a:tblGrid/a:gridCol', ns))
    if not (3 <= n <= 6 and 6 <= len(rows) <= 12 and all(len(r) == n for r in rows)):
        return
    if table.xpath('.//a:br|.//a:fld|.//a:buChar|.//a:buAutoNum|.//a:blip|.//a:highlight|'
                   './/*[@baseline and @baseline!="0" or @strike and @strike!="noStrike"]', namespaces=ns):
        return
    text, marks, merges = [], [], []
    for row in rows:
        values, signs, spans = [], [], []
        for cell in row:
            paragraphs = cell.findall('a:txBody/a:p', ns)
            if len(paragraphs) != 1:
                return
            value = ''.join(paragraphs[0].itertext())
            if value != value.strip() or any(ch in value for ch in '\t\n\r'):
                return
            # Preserve a separately underlined + as printed in confidence intervals.
            marked = cell.xpath('.//a:rPr[@u and @u!="none"]', namespaces=ns)
            if marked and not (len(marked) == 1 and marked[0].get('u') == 'sng'
                               and marked[0].getparent() is paragraphs[0].find('a:r', ns)
                               and marked[0].getparent().findtext('a:t', '', ns) == '+'):
                return
            values.append(value)
            signs.append(bool(marked))
            spans.append({k: cell.get(k) for k in _MERGES if k in cell.attrib})
        text.append(values)
        marks.append(signs)
        merges.append(spans)

    title = ''
    # Only a single, unambiguous shared title above all value columns.
    if (merges[0] == [{'rowSpan': '2'}, {'gridSpan': str(n-1)}] + [{'hMerge': '1'}]*(n-2)
            and merges[1][0] == {'vMerge': '1'} and not text[0][0] and not text[1][0]
            and text[0][1] and not any(text[0][2:]) and not any(marks[0])):
        title = text.pop(0)[1]
        marks.pop(0)
        merges.pop(0)
        merges[0][0] = {}
    if any(any(row) for row in merges) or any(marks.pop(0)):
        return
    headers = text.pop(0)
    if any(not h for h in headers[int(bool(title)):]) or any(not all(r) for r in text):
        return
    counts = {next((i for i, v in enumerate(row) if _NUMBER.fullmatch(v)), n) for row in text}
    if len(counts) != 1:
        return
    k = counts.pop()
    if k not in (1, 2) or not 2 <= n-k <= 4 or (title and k != 1):
        return
    for col in zip(*(r[k:] for r in text)):
        units = {v[-1] if v[-1] in '%‰' else '' for v in col}
        if not all(_NUMBER.fullmatch(v) for v in col) or len(units) != 1:
            return
    # Repeated secondary labels belong beneath the corresponding unique measure.
    metrics = headers[k:]
    if not title and all(_NUMBER.fullmatch(v) for v in metrics):
        props = table.find('a:tblPr', ns)
        if props is None or props.get('firstRow') not in ('1', 'true'):
            return
    paired = len(metrics) == 4 and metrics[1] == metrics[3] and len(set(metrics)) == 3
    if len({s.casefold() for s in headers}) != n - int(paired):
        return
    w, h = shape['box'][2:]
    panel_height = 360 if len(metrics) == 3 or (len(metrics) == 4 and not paired) else 280
    if (w < 575 or h < max(panel_height, 48 + len(text)*(39 if k == 2 else 31))
            or _width(title) > 40 or any(_width(v) > 40 for v in headers[:k])
            or any(_width(v) > (w*.18-12)/7 for v in metrics)
            or any(_width(v) > min(11, (w*.18-12)/12) for row in text for v in row[k:])
            or any(_width(v) > (w*.45-95)/8 for row in text for v in row[:k])):
        return
    items = [dict(label=' · '.join(row[:k]), values=row, underlined=signs)
             for row, signs in zip(text, marks)]
    if len(set(item['label'].casefold() for item in items)) != len(items):
        return
    return dict(kind='records', ids=[shape['id']], title=title, headers=headers, items=items,
                label_count=k, paired=paired, design=[round(w), round(h)],
                reason='첫 수치를 행별로 비교하고 선택한 행의 모든 항목을 함께 확인합니다.')


def detect_records(shapes):
    found = []
    for shape in shapes:
        if shape.get('unsafe') or shape['kind'] != 'graphicFrame' or not shape.get('box'):
            continue
        table = shape['node'].find('./a:graphic/a:graphicData/a:tbl', ns)
        if table is not None:
            region = _extract(shape, table)
            if region:
                found.append(region)
    return found


def render_records(region, tone):
    data = {key: region[key] for key in ('headers', 'items', 'label_count', 'title', 'paired', 'design')}
    data['initial'] = region.get('initial', 0)
    if type(data['initial']) is not int or not 0 <= data['initial'] < len(data['items']):
        raise ValueError('Invalid opening item')
    if not all(re.fullmatch('#[0-9a-fA-F]{6}', tone[k]) for k in ('paper', 'ink', 'accent')):
        raise ValueError('Expected a six-digit RGB color')
    data['font'] = tone['font']
    seed = json.dumps(data, ensure_ascii=False, allow_nan=False).replace('<', r'\u003c').replace('>', r'\u003e').replace('&', r'\u0026')
    colors = ':root{' + ''.join('--' + k + ':' + tone[k] + ';' for k in ('ink', 'accent', 'paper')) + '}'
    return _HTML.replace('@colors', colors).replace('@data', seed)


_HTML = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
@colors
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:var(--paper);font:14rem/1.15 sans-serif;
 --wash:color-mix(in srgb,var(--ink) 4%,var(--paper));
 --rule:color-mix(in srgb,var(--ink) 18%,var(--paper));font-variant-numeric:tabular-nums}
main{position:fixed;inset:0;display:grid;grid-template-columns:46% 1fr;width:100vw;height:100vh}
nav{display:grid;border-right:1rem solid var(--rule)}
button,.head{display:flex;justify-content:space-between;align-items:center;padding:0 13rem;gap:8rem}
button{border:0;border-top:1rem solid var(--rule);text-align:left;cursor:pointer;
 color:inherit;background:var(--paper);font:inherit;font-variant-numeric:inherit}
button:hover{background:var(--wash)}
button[aria-pressed=true]{color:var(--paper);background:var(--ink);box-shadow:none}
button:focus-visible{outline:2rem solid var(--accent);outline-offset:-3rem}
.head{font-size:12.5rem;font-weight:600;background:var(--wash)}
button strong{white-space:pre;font-size:16rem}
small{display:block;font-size:12.5rem;margin-bottom:1rem}
article{display:flex;flex-direction:column;justify-content:space-evenly;padding:0 19rem;
 background:var(--paper);gap:7rem}
.title{font-size:18rem;font-weight:600;padding-bottom:9rem;border-bottom:3rem solid var(--accent)}
.identity{display:grid;gap:9rem}
.key{font-size:13rem}
.name{font-size:22rem;font-weight:650;margin-top:2rem}
.metrics{display:grid;gap:9rem 23rem;grid-template-columns:repeat(2,minmax(0,1fr))}
.metrics.single{grid-template-columns:1fr}
.measure{display:grid;align-content:start;gap:6rem;background:var(--paper);
 border-top:1rem solid var(--rule);padding:13rem 0}
.number{font-size:clamp(21rem,4.5vw,34rem);font-weight:bold;white-space:pre}
.base{margin-top:9rem;border-top:1rem solid var(--rule);padding-top:10rem}
.base+.number{font-size:19rem}
.roomy .name{font-size:25rem}
.roomy button,.roomy .key,.roomy .head{font-size:16rem}
.roomy button strong{font-size:19rem}
</style></head><body>
<main><nav></nav><article aria-live="polite"></article></main>
<div hidden><script type="application/json" id="seed">@data</script></div>
<script>
(()=>{
const data=JSON.parse(document.getElementById('seed').textContent);
const {items,headers,title,label_count:k,design:[w,h]}=data;
const nav=document.querySelector('nav'), card=document.querySelector('article');
function resize(){
  document.documentElement.style.fontSize=Math.min(innerWidth/w,innerHeight/h)+'px';
}
resize(); window.addEventListener('resize',resize);
document.body.style.fontFamily='"'+data.font.replace(/["\\]/g,'')+'", "Malgun Gothic", sans-serif';
if(w>750) document.body.className='roomy';
function add(parent,tag,cls='',text=''){
  const e=document.createElement(tag);
  e.className=cls; e.textContent=text; parent.appendChild(e); return e;
}
function write(e,item,i){
  const v=item.values[i];
  if(item.underlined[i]){
    add(e,'u','','+'); e.append(document.createTextNode(v.slice(1)));
  } else e.textContent=v;
}
nav.style.gridTemplateRows='45rem repeat('+items.length+',1fr)';
const head=add(nav,'div','head');
const corner=add(head,'div');
headers.slice(0,k).forEach(label=>add(corner,'div','',label||title));
add(head,'span','',headers[k]);
const buttons=items.map((item,i)=>{
  const b=add(nav,'button'); b.dataset.index=i;
  const name=add(b,'span');
  if(k===2) add(name,'small','',item.values[0]);
  add(name,'b','',item.values[k-1]);
  write(add(b,'strong'),item,k);
  b.addEventListener('click',()=>select(i));
  return b;
});
function select(i){
  const item=items[i];
  buttons.forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));
  card.replaceChildren();
  if(title) add(card,'div','title',title);
  const identity=add(card,'div','identity');
  const metrics=add(card,'div','metrics'+(headers.length-k===3?' single':''));
  let box;
  headers.forEach((key,j)=>{
    const label=j<k, base=data.paired && (j-k)%2===1;
    if(label) box=add(identity,'div');
    else if(!base) box=add(metrics,'div','measure');
    if(key) add(box,'div',base?'key base':'key',key);
    const cell=add(box,'div',label?'name':'number');
    cell.dataset.cell=j; write(cell,item,j);
  });
  document.body.dataset.active=i;
}
select(data.initial);
})();
</script></body></html>"""
