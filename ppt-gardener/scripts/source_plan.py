"""Expose PPTX text runs and media IDs. Plans refer to those IDs, never to external inputs."""
import re
from package_io import ns, order, slide_objects, digest, require
from detect import _picture, _rels

NUMBER=re.compile(r'[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[ \t]*[%％‰])?')
UNIT=re.compile(r'[ \t]*(시간|분|초|회|건|번|개|명|원|대|호|년|월|일|kg|km|cm|mm|min(?:utes?)?\b|USD|KRW)')
def plain(s):
    return '\n'.join(''.join(t.text or '' if t.tag.endswith('}t') else '\n'
        for t in p.xpath('./a:r/a:t|./a:br',namespaces=ns))
        for p in s['node'].findall('./p:txBody/a:p',ns))

def tokens(ident,text):
    out=[]
    for i,m in enumerate(NUMBER.finditer(text),1):
        raw=m.group()
        u=UNIT.match(text,m.end())
        unit=raw[-1] if raw.endswith(('%','％','‰')) else (u[1] if u else '')
        out.append(dict(ref=f'{ident}:{i}',value=raw,unit=unit,start=m.start(),end=m.end()))
    return out

def contributes(s):
    return not s['unsafe'] and s['kind']=='sp' and bool(s['text']) and not s['node'].xpath(
        './/a:fld|.//a:hlinkMouseOver|.//a:buAutoNum|.//a:buBlip|.//a:blip|.//a:highlight|'
        './/a:rPr[@strike and @strike!="noStrike" or @baseline and @baseline!="0"]',namespaces=ns)

def hints(shapes,links):
    pics=[s['id'] for s in shapes if not s['unsafe'] and s['kind']=='pic' and min(s['box'][2:])>=45
          and max(s['box'][2:])<=4*min(s['box'][2:]) and _picture(s,links)]
    opts=[]
    if 4<=len(pics)<=12:opts.append(dict(kind='photos',ids=pics))
    notes=[s['id'] for s in shapes if contributes(s) and len(s['text'])>=70 and len(NUMBER.findall(plain(s)))>=8]
    if notes:opts.append(dict(kind='numeric_notes',ids=notes))
    return opts

def scan(parts,sha):
    pages,size=order(parts)
    slides=[]
    for i,path in enumerate(pages,1):
        root,_,shapes=slide_objects(parts,path)
        if root.get('show') in ('0','false'):continue
        rel=_rels(parts,path)
        objects=[]
        for s in shapes:
            d=dict(id=s['id'],box=[round(v,2) for v in s['box']] if s['box'] else None)
            if s['kind']=='pic' and not s['unsafe']:
                photo=_picture(s,rel)
                if photo:
                    objects.append(dict(**d,type='photo',label=photo['label'],sha256=digest(parts[photo['part']])))
                    continue
            if s['text']:
                value=plain(s)
                objects.append(dict(**d,type='text' if contributes(s) else 'protected',text=value,
                    tokens=[dict(ref=t['ref'],raw=t['value'],unit=t['unit']) for t in tokens(s['id'],value)]))
            else:objects.append(dict(**d,type='protected'))
        slides.append(dict(slide=i,objects=objects,hints=hints(shapes,rel)))
    return dict(source_sha256=sha,size=size,slides=slides)

def label(v):
    require(isinstance(v,str) and v==v.strip() and 0<len(v)<=80 and not re.search(r'[\x00-\x1f]',v),'Invalid label')
    return v
def labels(values,lo,hi):
    require(type(values)==list and lo<=len(values)<=hi,'Unsupported number of labels')
    require(len({label(c).casefold() for c in values})==len(values),'Duplicate label')
    return values

def _anchor(text,name,lo=0,hi=None):
    index=[m.span() for m in re.finditer(r'\s*'.join(map(re.escape,name.split())),text[lo:hi])]
    require(len(index)==1,'Missing or ambiguous source label: '+name)
    a,b=index[0]
    return lo+a,lo+b

def _compatible(header,unit):
    expected=re.search(r'[(（]([^()（）]+)[)）]$',header)
    if unit in ('%','％','‰'):return not expected or expected[1]==unit
    if not unit:return expected is None
    if not expected:return False
    return unit==expected[1] or {unit,expected[1]}<={'건','회','번'}

def _metric_cues(text,signals,headings,metric):
    # A count and a replacement count, or a total and a maximum, can share units.
    # Only enforce unambiguous cues found in both the prose and the proposed schema.
    for cue,title in signals:
        targets=[h for h in headings if re.search(title,h)]
        if len(targets)==1 and re.search(cue,text):
            require(metric==targets[0],'Source phrase disagrees with '+metric+': '+text.strip())

SIGNALS=[(r'최장|최대|가장\s*(?:긴|길게|큰|크게)|한\s*번에',r'최장|최대'),
         (r'합쳐서|합계|총\s*(?:\w+\s*)?$',r'합계|총'),
         (r'교체|부품[을은이]?\s*$',r'교체'),
         (r'횟수',r'횟수')]

def bind_table(selected,plan):
    """Cover each numeric token exactly once, preserving entity, group and metric order."""
    text='';lookup={}
    for s in selected:
        require(contributes(s),'Ineligible text source')
        t=plain(s)
        for n in tokens(s['id'],t):
            lookup[n['ref']]=dict(n,pos=len(text)+n['start'],shape=s['id'])
        text+=t+'\n'
    rows=plan['rows'];kind=plan['kind']
    require(type(rows)==list and rows and all(type(r)==list and r for r in rows),'Need rows')
    names=labels([r[0] for r in rows],3,15)
    if kind=='records':
        headers=labels(plan['headers'],3,5)
        data=dict(kind=kind,headers=headers)
        groups=[''];metrics=headers[1:]
    else:
        groups=labels(plan['groups'],2,6);metrics=labels(plan['metrics'],2,10)
        data=dict(kind=kind,stub=label(plan['stub']),groups=groups,metrics=metrics)
    require(all(len(r)==1+len(groups)*len(metrics) for r in rows),'Incomplete row')
    require(all(type(v)==str for r in rows for v in r),'Use token references, not literal data')
    used=set();source_map=[]
    def reserve(start,end):
        for ref,t in lookup.items():
            if start<=t['pos']<end:
                require(ref not in used,'Ambiguous label token')
                used.add(ref)
    bands=[_anchor(text,g) for g in groups] if kind=='matrix' else [(0,0)]
    require(bands==sorted(bands),'Keep group order')
    values=[[name] for name in names]
    for g,(a,b) in enumerate(bands):
        reserve(a,b)
        end=bands[g+1][0] if g+1<len(bands) else len(text)
        starts=[_anchor(text,n,b,end) for n in names]
        first=min(k for k,_ in starts)
        if kind=='matrix':
            # No implicit interpretation of a run of percentages.
            axes=[_anchor(text,m,b,first) for m in metrics]
            require(axes==sorted(axes),'Unclear metric order')
            for pair in axes:reserve(*pair)
        for i,(aa,bb) in enumerate(starts):
            reserve(aa,bb)
            stop=min([k for k,_ in starts if k>aa]+[end])
            prev=-1
            for j,metric in enumerate(metrics):
                col=g*len(metrics)+j+1
                ref=rows[i][col]
                require(ref in lookup and ref not in used,'Missing or reused numeric token '+ref)
                t=lookup[ref]
                require(bb<=t['pos']<stop,'Wrong source row or group for '+ref)
                if kind=='matrix':
                    require(t['pos']>prev,'Changed metric order')
                    prev=t['pos']
                else:
                    prior=max([bb]+[k['pos']+len(k['value'])+len(k['unit']) for k in lookup.values()
                                    if bb<=k['pos']<t['pos']])
                    clause=text[prior:t['pos']].rsplit('.',1)[-1].rsplit(',',1)[-1]
                    _metric_cues(clause,SIGNALS,metrics,metric)
                require(_compatible(metric,t['unit']),'Unverified unit '+ref+' / '+metric)
                v=re.sub(r'\s+','',t['value']).replace('％','%')
                used.add(ref);values[i].append(v)
                source_map.append(dict(ref=ref,shape=t['shape'],start=t['start'],end=t['end'],
                    row=names[i],group=groups[g],metric=metric,value=v,unit=t['unit'],
                    context=text[max(0,t['pos']-13):t['pos']+len(v)+9].strip()))
    require(set(lookup)==used,'Unassigned source numbers: '+str(sorted(set(lookup)-used)[:8]))
    require({s['id'] for s in selected}=={v['shape'] for v in source_map},'Every selected text box must contribute values')
    data['rows']=values
    return data,source_map
