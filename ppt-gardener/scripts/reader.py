"""Turn a long report body into leaves at source paragraph boundaries only."""
import re
from html import escape
from package_io import ns,require,box_for
from sections import _NOTES

def chunks(s,ordinals=False):
    node=s['node']
    if (s['kind']!='sp' or s['unsafe'] or not s['box'] or len(s['text'])<350 or
        node.xpath('.//a:buAutoNum|.//a:buBlip|.//a:fld|.//a:blip|.//a:hlinkMouseOver|.//a:highlight|'
                   './/a:rPr[@strike and @strike!="noStrike" or @baseline and @baseline!="0"]',namespaces=ns)):
        return
    w,h=s['box'][2:]
    if w<450 or h<235 or len(s['text'])>4400:return
    paragraphs=[]
    for p in node.findall('p:txBody/a:p',ns):
        runs=[]
        prop=p.find('a:pPr',ns)
        level=int(prop.get('lvl','0')) if prop is not None else 0
        if level>3:return
        marker=p.find('a:pPr/a:buChar',ns)
        bullet=marker.get('char') if marker is not None else ''
        if bullet not in ('','•','▪','●','◦','-','–','‣','§','·','>','✓','✔','○','►','','','❖','ü'):return
        if bullet=='ü':
            font=p.find('a:pPr/a:buFont',ns)
            if font is None or not font.get('typeface','').lower().startswith('wingdings'):return
            bullet='✓'
        if bullet in ('§','','','·'):bullet='•'
        default=p.find('a:pPr/a:defRPr',ns)
        for r in p:
            name=r.tag.split('}')[-1]
            if name in ('pPr','endParaRPr'):continue
            if name=='br':runs.append(['\n','']);continue
            if name!='r':return
            text=r.findtext('a:t','',ns)
            rp=r.find('a:rPr',ns)
            style=''
            for attr in ('b','i','u'):
                val=(default.get(attr) if default is not None else None)
                if rp is not None:val=rp.get(attr,val)
                if val and val not in ('none','0','false'):style+=attr
            if ordinals and rp is not None and rp.get('ordinal')=='1':style+='s'
            if runs and runs[-1][1]==style:runs[-1][0]+=text
            else:runs.append([text,style])
        line=''.join(r[0] for r in runs).strip()
        if not line:continue
        if (_NOTES.match(line) and not re.match(r'(?i)^reference\s+\w',line)) or re.search(r'https?://|\t|www\.',line):return
        paragraphs.append(dict(text=line,level=level,runs=runs,bullet=bullet))
    if not 3<=len(paragraphs)<=28:return
    # No numeric tables pasted as whitespace, or a list of isolated amounts.
    if sum(len(re.findall(r'[^\W\d_]',p['text'])) for p in paragraphs)<len(s['text'])*.46:return
    groups=[]
    for i,p in enumerate(paragraphs):
        if not groups or (len(groups[-1][-1]['text'])>=43 and p['level']<=groups[-1][0]['level']):
            groups.append([p])
        else:groups[-1].append(p)
    heads=[j for j,p in enumerate(paragraphs) if len(p['text'])<=45 and not p['bullet'] and
           j+1<len(paragraphs) and len(paragraphs[j+1]['text'])>45]
    if 2<=len(heads)<=6 and heads[0]==0:
        grouped=[paragraphs[j:k] for j,k in zip(heads,heads[1:]+[len(paragraphs)])]
        if max(sum(len(p['text']) for p in group) for group in grouped)<1150:groups=grouped
    # Detect sections introduced by an explicit heading or a sequence of quotations.
    starts=[]
    for j,p in enumerate(paragraphs[:-1]):
        q=paragraphs[j+1]
        if (len(p['text'])<=85 and
             ((q['text'].startswith(('“','‘','"')) and not p['text'].startswith(('“','‘','"'))) or
              ('b' in p['runs'][0][1] and not p['bullet'] and q['bullet']) or
              (p['text'].endswith((':','：')) and len(p['text'])<46 and len(q['text'])>=44))):
            starts.append(j)
    if 2<=len(starts)<=6:
        proposed=[paragraphs[a:b] for a,b in zip(starts,starts[1:]+[len(paragraphs)])]
        if starts[0]:
            lead=paragraphs[:starts[0]]
            if sum(len(p['text']) for p in lead)<200:proposed[0]=lead+proposed[0]
            else:proposed.insert(0,lead)
        if len(proposed)<=6 and max(sum(len(p['text']) for p in g) for g in proposed)<=1200:
            groups=proposed
            heads=[0]*len(groups)
    if len(groups)==2 and len(groups[0])==1 and len(groups[0][0]['text'])<90 and len(groups[1])>=4:
        # A short lead followed by a list of terms, then a second subject.
        cuts=[j for j,p in enumerate(paragraphs[2:-1],2) if len(p['text'])<23 and not p['bullet']]
        if len(cuts)==1:groups=[paragraphs[:cuts[0]],paragraphs[cuts[0]:]]
        else:return
    if len(groups)<2:return
    weight=lambda group:sum(len(p['text'])+38 for p in group)
    target=max(2,min(6,len(groups),round(sum(map(weight,groups))/max(270,min(680,w*h/900)))))
    if heads and len(heads)==len(groups) and heads[0]==0:target=len(groups)
    # Minimize uneven page lengths. Keep headings and indented children together.
    from functools import lru_cache
    @lru_cache(None)
    def split(j,n):
        if n==1:return (sum(map(weight,groups[j:]))**2,[groups[j:]])
        return min(((sum(map(weight,groups[j:k]))**2+split(k,n-1)[0],[groups[j:k]]+split(k,n-1)[1])
                    for k in range(j+1,len(groups)-n+2)),key=lambda a:a[0])
    rows=[];start=1
    for page in split(0,target)[1]:
        pieces=sum(page,[])
        end=start+len(pieces)-1
        label=str(start) if start==end else f'{start}–{end}'
        rows.append(dict(label=label,parts=pieces))
        start=end+1
    weights=[sum(len(p['text']) for p in item['parts']) for item in rows]
    if min(weights)*4<max(weights):return
    return dict(kind='reader',ids=[s['id']],items=rows,
                reason=f'긴 본문 {len(paragraphs)}개 문단을 원문 순서로 나눠 봅니다.')

def paired_artwork(s,shapes):
    # Moving text independently of a fixed row of illustrations would destroy their alignment.
    x,y,w,h=s['box']
    # A diagram between matched columns is usually an explicit comparison.
    for other in shapes:
        if not other['box'] or other['kind']!='sp' or len(other['text'])<220:continue
        a,b,c,d=other['box']
        if abs(y-b)>22 or abs(c-w)>.18*w or min(h,d)<.65*max(h,d):continue
        lo,hi=(x+w,a) if a>x else (a+c,x)
        if hi-lo>35 and any(n['kind']=='grpSp' and n['box'] and
           lo-2<=n['box'][0]<=hi and n['box'][0]+n['box'][2]<=hi+2 and
           y<=n['box'][1]+n['box'][3]/2<=y+h for n in shapes):return True
    lines=[p for p in s['text'].splitlines() if p.strip()]
    if not 3<=len(lines)<=8:return False
    for side in (-1,1):
        mids=[]
        for p in shapes:
            if p['kind'] not in ('pic','grpSp') or not p['box']:continue
            a,b,c,d=p['box']
            gap=x-a-c if side<0 else a-x-w
            if not (0<=gap<=w*.18 and 26<=c<=w*.47 and 20<=d<=h*.55):continue
            if y<=b+d/2<=y+h:mids.append(b+d/2)
        mids.sort()
        if len(mids)==len(lines) and all(v-u>=h/len(lines)*.45 for u,v in zip(mids,mids[1:])):
            return True
    return False

def detect_reader(shapes,size):
    for s in shapes:
        item=chunks(s)
        if item:
            if paired_artwork(s,shapes):
                item['paired_artwork']=True
                item['reason']='문단에 대응할 수 있는 고정 삽화가 인접합니다. 문단 전환 전에 연결을 확인하세요.'
            if '@' in s['text'] and re.search(r'[\w.-]+@[\w.-]+\.[a-z]+',s['text'],re.I):continue
            try:box_for(shapes,item['ids'],size)
            except ValueError:continue
            yield item

def render_reader(r,tone):
    ko=bool(re.search('[가-힣]',r['items'][0]['parts'][0]['text']))
    label={'quotations':'인터뷰' if ko else 'Interview','continuation':'세부 내용' if ko else 'Further detail'}.get(r.get('variant'),'문단' if ko else 'Paragraphs')
    def run(t,style):
        body=escape(t)
        for st in style:
            if st=='s':st='sup'
            body=f'<{st}>{body}</{st}>'
        return body
    def row(p):
        prefix='<span aria-hidden="true">'+escape(p['bullet'])+'</span>' if p['bullet'] else ''
        return f'<p style="margin-left:{p["level"]*.75}em">{prefix}<strong>'+''.join(run(*v) for v in p['runs'])+'</strong></p>'
    tabs=''.join(f'<button data-index="{j}" aria-controls="r{j}">{v["label"]}</button>' for j,v in enumerate(r['items']))
    pages=''.join(f'<article id="r{j}" hidden>'+''.join(row(p) for p in v['parts'])+'</article>' for j,v in enumerate(r['items']))
    fit_width=19 if r.get('variant')=='quotations' else 28
    extra='p{white-space:pre-line;margin-left:0!important}nav{font-size:clamp(14px,2.3vw,19px)}' if r.get('variant') in ('quotations','continuation') else ''
    partial=r.get('variant') in ('continuation','quotations')
    wrapper='<div id="detailView">' if partial else ''
    if partial:
        # Office wraps supplied documents, sometimes at zero height on first layout.
        size='min(4.75vw,6.35vh)' if r['variant']=='quotations' else ('min(2.52vw,6.7vh)' if r['box'][2]/r['box'][3]>2 else 'min(3.4vw,4.8vh)')
        extra+=f"""#detailView{{position:fixed;inset:0;display:block;width:100vw;height:100vh;padding:1.4vh 2vw;background:{tone['paper']};color:{tone['ink']};font-family:"{escape(tone['font'])}",Arial,sans-serif}}
#detailView main{{font-size:{size}!important}}#detailView article[hidden]{{display:none!important}}
#detailView strong{{font-size:inherit;line-height:1.32}}"""
    return f"""<!doctype html><html lang="{'ko' if ko else 'en'}"><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0}}body{{font-family:"{escape(tone['font'])}",Arial,sans-serif;color:{tone['ink']};background:{tone['paper']};height:100vh;overflow:hidden;padding:1.4vh 2vw}}
nav{{height:clamp(32px,10vh,64px);border-bottom:1px solid currentColor;display:flex;align-items:stretch;font-size:clamp(13px,1.7vw,23px)}}
header{{align-self:center;margin-right:auto;font-weight:bold;letter-spacing:.015em}}
button{{color:inherit;font:inherit;font-weight:600;background:none;padding:0 1.35vw;min-width:31px;border:0;cursor:pointer}}
button[aria-pressed=true]{{background:{tone['accent'] if r.get('source_palette') else tone['ink']};color:{tone['paper']}}}
button:hover{{text-decoration:underline}}
main{{height:calc(97vh - clamp(32px,10vh,64px));display:grid;align-content:safe center;padding:1.6vh 0}}
p{{line-height:1.38;display:flex;white-space:pre-wrap;overflow-wrap:anywhere;text-wrap:pretty}}
p+p{{margin-top:.54em}}strong{{font-weight:400}}span{{padding-right:.5em;color:{tone['accent']}}}
{extra}</style><body>{wrapper}<nav><header>{label}</header>{tabs}</nav><main>{pages}</main>{'</div>' if partial else ''}
<script>
const btn=[...document.querySelectorAll('button')],pages=[...document.querySelectorAll('article')],main=document.querySelector('main');
function show(i){{btn.forEach((b,j)=>{{b.setAttribute('aria-pressed',String(i===j));pages[j].hidden=i!==j}});document.body.dataset.active=i}}
function fit(){{let size=Math.floor(Math.min(innerWidth/{fit_width},innerHeight/9,{23 if r.get('variant')=='continuation' else 32}));for(;size>=Math.ceil(12*Math.min(1,innerWidth/{r['box'][2]}));size--){{main.style.fontSize=size+'px';if(pages.every(p=>{{p.hidden=false;const fits=p.offsetHeight<main.clientHeight-innerHeight*.04&&p.scrollWidth<=main.clientWidth;p.hidden=true;return fits}}))break}}show(+(document.body.dataset.active||0))}}
btn.forEach((b,i)=>{{b.onclick=()=>show(i);b.onkeydown=e=>{{if(!['ArrowRight','ArrowLeft'].includes(e.key))return;e.preventDefault();const j=(i+(e.key==='ArrowRight'?1:-1)+btn.length)%btn.length;show(j);btn[j].focus()}}}});
{"show(0);" if partial else "window.addEventListener('resize',fit);fit();document.fonts.ready.then(fit);"}
</script></body></html>"""

def check_reader(page,r,i):
    rows=page.locator('article:not([hidden]) p').evaluate_all("""ps=>ps.map(p=>[p.querySelector('strong').textContent.trim(),p.querySelector('span')?.textContent||''])""")
    require(rows==[[p['text'],p['bullet']] for p in r['items'][i]['parts']],'Paragraph text or marker changed')
    require(page.locator('button[aria-pressed=true]').inner_text()==r['items'][i]['label'],'Wrong paragraph range')
