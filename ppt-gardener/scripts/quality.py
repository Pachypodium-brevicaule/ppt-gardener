"""Shared, non-prompt checks for supported, locally authored templates."""
import re, base64
from decimal import Decimal
from package_io import require
from matrix import accent_for
from visual_checks import check_frame

from palette import report_colors

VERSION='2.2'
SCALES=(1.0,.70)
# Registry is code, not a template or script provided by the deck.
LIMITS={'periods':(4,5),'bygroup':(2,6),'reader':(2,6),'gallery':(4,12),'years':(2,10),'matrix':(2,8),
        'records':(5,11),'sections':(2,6),'focus':(3,6)}

def readable(tone,region):
    colors=report_colors(tone,region.get('header_color'))
    def lum(s):
        rgb=[v/255 for v in bytes.fromhex(s[1:])]
        return sum(v*(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for v,c in zip((.2126,.7152,.0722),rgb))
    bg=lum(colors['paper'])
    for name in ['ink','accent']:
        fg=lum(colors[name])
        if (max(bg,fg)+.05)/(min(bg,fg)+.05)<4.5:
            colors[name]=accent_for(colors[name],colors['paper'])
    return colors

def contract(region,parts):
    kind=region['kind']
    require(kind in LIMITS,'Unregistered template')
    low,high=LIMITS[kind]
    rows=region['items']
    if kind=='gallery' and region.get('variant')=='captioned':
        low,high=3,5
        require(len(region['ids'])==2*len(rows) and all(i['label'] for i in rows),'Missing photo caption')
    require(low<=len(rows)<=high,'Unsupported item count')
    if kind=='gallery':
        for item in rows:
            b=parts[item['part']]
            require(b.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')),'Need JPEG or PNG')
    if kind=='years':
        require(region['unit'] and region['title'],'Missing title or unit')
        require(min(i['value'] for i in rows)>=0 and max(i['value'] for i in rows)>0,'Needs another axis')
    if kind in ('matrix','periods'):
        all_cols=[j for item in rows for j in item['columns']]
        require(all_cols==list(range(region['fixed'],len(region['headings']))),'Incomplete matrix')
    if kind=='records':
        require(all(len(item['values'])==len(region['headers']) for item in rows),'Missing record value')
    x,y,w,h=region['box']
    require(w<=4096 and h<=2304,'Unusually large region')
    region['template']=kind+'@'+VERSION

def norm(s):
    return ' '.join(str(s).split())

def check_state(page,r,i,parts=None):
    item=r['items'][i]
    kind=r['kind']
    if i==0 and kind in ('sections','records','gallery','years'):
        require(page.locator('div[hidden] > script#seed[type="application/json"]').count()==1,
                'Data must be nested under a hidden element for the PowerPoint host')
    if kind=='records':
        require(page.evaluate("""() => {
          const b=document.querySelector('main').getBoundingClientRect();
          return Math.abs(b.width-innerWidth)<=1 && Math.abs(b.height-innerHeight)<=1 &&
                 Math.abs(b.left)<=1 && Math.abs(b.top)<=1;
        }"""),'Record card must fill the host frame')
    def exact(selector,value):
        el=page.locator(selector)
        require(el.count()==1 and el.is_visible() and norm(el.inner_text())==norm(value),
                f'{kind} item {i+1} mismatch in {selector}')
    selected=page.locator('button[data-index][aria-pressed="true"]')
    require(selected.count()==1 and selected.get_attribute('data-index')==str(i),'Selector mismatch')
    if kind=='periods':
        from layout_views import check_periods
        check_periods(page,r,i)
    elif kind=='gallery' and r.get('variant')=='documents':
        from layout_views import check_documents
        check_documents(page,r,i,parts)
    elif kind=='bygroup':
        from bygroup import check_group
        check_group(page,r,i)
    elif kind=='reader':
        from reader import check_reader
        check_reader(page,r,i)
    elif kind=='gallery':
        page.evaluate('Promise.all([...document.images].map(i => i.decode()))')
        require(page.evaluate("i=>document.querySelector('#photo').src===document.querySelectorAll('nav img')[i].src",i),'Wrong photo')
        if parts is not None:
            data=page.locator('#photo').get_attribute('src').split(',',1)[1]
            require(base64.b64decode(data,validate=True)==parts[item['part']],'Changed source photo')
        if item['label']: exact('#caption',item['label'])
    elif kind=='years':
        exact('#year',str(item['year'])+'년')
        require(Decimal(page.locator('#value').inner_text().replace(',','').strip())==Decimal(str(item['value'])),'Wrong value')
        exact('#unit',r['unit'])
        exact('#heading',item['heading'])
        exact('#detail',item['detail'])
    elif kind=='sections':
        if r.get('variant')=='columns':
            for j,v in enumerate(r['items']):exact(f'nav button[data-index="{j}"]',v['heading'])
        else:exact('#heading',item['heading'])
        exact('#detail',item['detail'])
    elif kind=='focus':
        exact(f'button[data-index="{i}"] .label',item['label'])
    elif kind=='records':
        for col,value in enumerate(item['values']): exact(f'[data-cell="{col}"]',value)
    elif kind=='matrix':
        exact(f'#b{i}',item['label'])
        data=page.evaluate("""()=>{
            const tables=Array.from(document.querySelectorAll('table')).filter(t=>t.checkVisibility())
            if (tables.length!==1) throw Error('Visible table count')
            const table=tables[0]
            return {cells:[...table.querySelectorAll('td')].map(e=>[e.dataset.ref,e.textContent,e.rowSpan,e.colSpan,
                getComputedStyle(e).textDecorationLine.includes('underline'),getComputedStyle(e).fontStyle==='italic']),
              head:[...table.querySelectorAll('th')].map(e=>[+e.dataset.col,e.firstElementChild.textContent,e.lastElementChild.textContent,e.colSpan])}
        }""")
        cols=list(range(r['fixed']))+item['columns']
        survey=r.get('variant')=='survey'
        if survey:exact('#band',r['band'])
        headers=[[j,r['headings'][j],r['counts'][j],2 if survey and j==0 else 1] for j in cols if not survey or j!=1]
        cells=[[f'{k}.{j}',row[j]['text'],row[j]['rows'],row[j].get('cols',1),row[j]['style'][1],row[j]['style'][2]]
               for k,row in enumerate(r['grid']) for j in cols if row[j] is not None]
        require(headers==data['head'] and cells==data['cells'],'Matrix headings, values, spans or emphasis changed')
    else: raise ValueError('Unknown view')

def measure(page,r,scale,index):
    if r.get('variant') in ('documents','continuation','quotations'):
        require(page.evaluate("""()=> {
          const root=document.querySelector('#clippings,#detailView'),b=root.getBoundingClientRect();
          const paragraph=root.querySelector('article:not([hidden]) strong');
          return getComputedStyle(root).position==='fixed' && Math.abs(b.left)<1 && Math.abs(b.top)<1 &&
            Math.abs(b.width-innerWidth)<1 && Math.abs(b.height-innerHeight)<1 &&
            root.scrollHeight<=innerHeight+2 && root.scrollWidth<=innerWidth+2 &&
            (!paragraph || parseFloat(getComputedStyle(paragraph).fontSize)>=Math.min(innerHeight*.045,innerWidth*.024));
        }"""),'Misaligned or undersized Office detail')
    issues=check_frame(page,scale=scale)
    if issues:
        raise ValueError(f"{r['kind']} state {index+1} at {scale:.0%}: "+' / '.join(issues[:5]))
