"""Render only the changeable detail, with persistent comparative context."""
from html import escape
from base64 import b64encode,b64decode
import json
from package_io import require

JS="""
const buttons=[...document.querySelectorAll('button[data-index]')];
function show(i){
 buttons.forEach((b,j)=>{b.setAttribute('aria-pressed',String(i===j))});
 draw(i);document.body.dataset.active=i;
}
buttons.forEach((b,i)=>{
 b.onclick=()=>show(i);
 b.onkeydown=e=>{if(!['ArrowRight','ArrowLeft'].includes(e.key))return;
 e.preventDefault();const j=(i+(e.key==='ArrowRight'?1:-1)+buttons.length)%buttons.length;
 show(j);buttons[j].focus()}
});
"""
def headings(r,i):
    labels=r['headings']
    result=[labels[0]]
    selected=r['items'][i]
    result.extend(labels[c] for c in selected['columns'][:-1])
    return result

def cols(r,i):
    return [0]+r['items'][i]['columns'][:-1]

def render_periods(r,tone):
    ko='합계' in r['headings'] or '누계' in r['headings']
    tabs=''.join(f'<button data-index="{i}">{escape(g["label"])}</button>' for i,g in enumerate(r['items']))
    tables=''
    for i in range(len(r['items'])):
        hdr=''.join('<th>'+escape(t)+'</th>' for t in headings(r,i))
        rows=[]
        for j,row in enumerate(r['grid']):
            tr=''
            for col in cols(r,i):
                cell=row[col]
                value=escape(cell['text'])
                for flag,tag in zip(cell['style'],'bui'):
                    if flag:value=f'<{tag}>'+value+f'</{tag}>'
                tr+=f'<td data-ref="{j}.{col}">{value}</td>'
            rows.append('<tr>'+tr+'</tr>')
        tables+='<table hidden><thead><tr>'+hdr+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table>'
    return f"""<!doctype html><html lang="{'ko' if ko else 'en'}"><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0}}body{{background:{tone['paper']};color:{tone['ink']};font-family:"Malgun Gothic",Arial,sans-serif;font-variant-numeric:tabular-nums}}
nav{{display:flex;height:14vh;align-items:stretch;border-bottom:2px solid;font-size:min(6.7vh,3.4vw)}}
header{{align-self:center;font-weight:bold;margin-right:auto}}
button{{cursor:pointer;background:none;color:inherit;font:inherit;border:0;padding:0 2.8vw}}button:hover{{text-decoration:underline}}
button[aria-pressed=true]{{color:{tone['paper']};background:{tone['accent']}}}
table{{width:100%;table-layout:fixed;border-collapse:collapse;height:86vh;font-size:min(6.6vh,3vw)}}
th,td{{white-space:pre;text-align:right;padding:0 1vw;border-bottom:1px solid color-mix(in srgb,currentColor 30%,transparent)}}
th{{font-size:.86em;line-height:1.18;color:{tone['accent']};height:13vh;border-bottom:1px solid}}
:is(th,td):first-child{{text-align:left;padding-left:0;width:23%;font-weight:bold}}
tbody tr{{height:{73/len(r['grid'])}vh}}
</style><body><nav><header>{'분기별 내역' if ko else 'Quarterly detail'}</header>{tabs}</nav>
{tables}<script>{JS}
function draw(i){{document.querySelectorAll('table').forEach((t,j)=>t.hidden=i!==j)}}
show({r['initial']});
</script></body></html>"""

def check_periods(page,r,i):
    data=page.evaluate("""()=>[...document.querySelectorAll('table')].filter(e=>e.checkVisibility()).map(t=>[
    [...t.querySelectorAll('th')].map(x=>x.textContent),[...t.querySelectorAll('td')].map(x=>[x.dataset.ref,x.textContent])])""")
    rows=[[f'{j}.{c}',row[c]['text']] for j,row in enumerate(r['grid']) for c in cols(r,i)]
    require(data==[[headings(r,i),rows]],'Quarter or aggregate mismatch')
    require(page.locator('button[aria-pressed=true]').inner_text()==r['items'][i]['label'],'Wrong year')

def documents(r,parts):
    items=r['items'];tone=r['tone']
    data=parts[items[0]['part']]
    require(all(parts[t['part']]==data for t in items),'Different scans')
    mime='jpeg' if data[:2]==b'\xff\xd8' else 'png'
    src='data:image/'+mime+';base64,'+b64encode(data).decode()
    seed=json.dumps([[v['crop'],v['aspect']] for v in items])
    buttons=''.join(f'<button data-index="{i}"><canvas></canvas>{escape(t["label"])}</button>' for i,t in enumerate(items))
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0}}body{{background:{tone['paper']};color:{tone['ink']};font-family:"Malgun Gothic",sans-serif;overflow:hidden}}
#clippings{{position:fixed;inset:0;width:100vw;height:100vh;display:flex;align-items:center;overflow:hidden;background:{tone['paper']}}}
nav{{width:38vw;height:100vh;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;align-items:center;gap:1vw;padding:2vh 1vw}}
button{{padding:1vh .5vw;font-size:min(4.2vh,2.4vw);color:inherit;background:none;cursor:pointer;border:2px solid transparent}}
button[aria-pressed=true]{{border-color:{tone['accent']};font-weight:bold}}
canvas{{display:block;margin:auto}}button canvas{{margin-bottom:1vh;width:15.5vw;height:auto}}
main{{display:grid;place-items:center;width:62vw;height:100vh}}
</style><body><div hidden><script id="seed" type="application/json">{seed}</script><img id="scan" src="{src}"></div>
<div id="clippings"><nav>{buttons}</nav><main><canvas id="photo"></canvas></main></div>
<script>{JS}
const rows=JSON.parse(document.querySelector('#seed').textContent),photo=document.querySelector('#photo'),scan=document.querySelector('#scan');
function paint(c,i){{
 const [[l,t,r,b],aspect]=rows[i],x=scan.naturalWidth/100000,y=scan.naturalHeight/100000;
 c.width=Math.round(772*aspect);c.height=772;
 c.getContext('2d').drawImage(scan,x*l,y*t,x*(100000-l-r),y*(100000-t-b),0,0,c.width,c.height);
 c.dataset.index=i
}}
function draw(i){{
 paint(photo,i);photo.style.width='min(61vw,'+rows[i][1]*98+'vh)';photo.setAttribute('aria-label',buttons[i].textContent)
}}
function start(){{buttons.forEach((b,i)=>paint(b.firstElementChild,i));show(0)}}
if(scan.complete)start();else scan.onload=start;
</script></body></html>"""

def check_documents(page,r,i,parts):
    source=page.locator('#scan').get_attribute('src')
    require(b64decode(source.split(',',1)[1],validate=True)==parts[r['items'][i]['part']],'Scan bytes changed')
    require(json.loads(page.locator('#seed').text_content())==[[v['crop'],v['aspect']] for v in r['items']],'Wrong crop')
    require(page.evaluate("""i=>{
      const p=document.querySelector('#photo'),b=p.getBoundingClientRect();
      return b.x>=0&&b.right<=innerWidth+1&&b.bottom<=innerHeight+1&&b.width>innerWidth*.46&&
        p.dataset.index===String(i)&&p.toDataURL()===document.querySelectorAll('nav canvas')[i].toDataURL()
      }""",i),'Scan selection or framing mismatch')
