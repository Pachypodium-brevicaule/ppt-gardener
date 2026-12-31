"""Plan automatic interaction from the original deck. No input-supplied coordinates."""
from copy import deepcopy
import json,re,textwrap
from package_io import require,order,slide_objects,ns,intersect
import layout

LEVELS=('low','medium','high')

def length(r):
    return sum(len(p['text']) for i in r['items'] for p in i.get('parts',[])) or sum(
        len(i.get('detail','')) for i in r['items'])

def crowded(r):
    """Lower conversion setting. Use observable load, not file names or slide numbers."""
    n=len(r['items']);kind=r['kind']
    if kind=='reader':return length(r)>=1200
    if kind=='sections':return n>=3 and length(r)>=1000
    if kind=='gallery':return n>=8
    if kind=='years':return n>=5
    if kind=='records':return n>=8
    if kind=='bygroup':return n>=4 and sum(len(v) for v in r['cells'])>=120
    if kind=='matrix':return n>=3 and len(r['headings'])>=10 and len(r['grid'])>=5
    return False

def low_native(parts,path,q,size):
    """Convert entire mixed operations to complete native alternatives, never apply half a split."""
    if q['role'] not in ('documents','lead_notes'):return q
    ss=slide_objects(parts,path)[2]
    by={s['id']:s for s in ss}
    ids=q['focus']
    if q['role']=='documents':
        frames=sorted([by[k] for k in q['native_ids']],key=lambda z:z['box'][0])
        if len(frames)!=2:return q
        moves=[]
        for j,k in enumerate(ids):
            x,y,w,h=frames[j%2]['box']
            a,b=by[k]['box'][2:]
            height=min((h*.79-14)/2,(w-20)*b/a)
            width=height*a/b
            rect=[x+(w-width)/2,y+h*.21+(j//2)*(height+6),width,height]
            if any(not s['box'] or intersect(rect,s['box']) for s in ss
                   if s['id'] not in ids and s not in frames):return q
            moves.append(dict(id=k,box=rect))
        why='원본 자르기와 장식 틀을 유지하고 네 지면을 각 열 가운데에 같은 높이로 맞춥니다.'
    else:
        body=by[ids[0]]
        moves=deepcopy(q['moves'])
        title,detail=moves
        x,y,w,h=detail['box']
        floor=min([s['box'][1]-8 for s in ss if s['id'] not in (title['id'],detail['id'])
                   and s.get('box') and s['box'][1]>y]+[size[1]*.915])
        detail['box']=[x,y,w,floor-y]
        # A conservative line estimate for short Latin bullet lists. Retain the tested split if tight.
        lines=body['text'].splitlines()
        if not all(v.isascii() or re.fullmatch(r'[\x20-\x7e\u00a0-\u024f\u2000-\u206f]+',v) for v in lines):return q
        if any(not s['box'] or any(intersect(m['box'],s['box']) for m in moves)
               for s in ss if s['id'] not in (title['id'],detail['id'])):return q
        pt=detail['font_size']
        width=max(1,int((w-50)/(pt*4/3*.55)))
        count=sum(len(textwrap.wrap(v,width)) for v in lines)
        if count*pt*4/3*1.43+18>floor-y:return q
        why='제목과 문단 사이의 간격을 정리해 모든 문단이 편집 가능한 한 화면에 남습니다.'
    return dict(slide=q['slide'],role='native_'+q['role'],action='native',native_ids=[m['id'] for m in moves],
                moves=moves,focus=[],reason=why)

def select(parts,detected,proposals,level,scope='auto',pages=None):
    require(level in LEVELS and scope in ('auto','fixed','pages'),'Bad active-content policy')
    paths,size=order(parts)
    if scope=='pages':
        require(pages and sorted(set(pages))==pages and all(type(i) is int for i in pages) and
                set(pages)<={q['slide'] for q in proposals},'No compatible layout on selected slide')
    else:require(pages is None,'Unexpected page selector')
    plans=[q for q in proposals if scope!='fixed' and (not pages or q['slide'] in pages)]
    if level=='low':
        plans=[low_native(parts,paths[q['slide']-1],q,size) for q in plans]
    reserved={q['slide'] for q in plans}
    chosen=[];held=[];extra=[]
    for r in detected['regions']:
        k=r['key'];kind=r['kind'];why=None
        if scope=='pages':why='page_boundary'
        elif r['slide'] in reserved:why='reserved_slide'
        elif r.get('paired_artwork') or kind=='focus':why='needs_explicit_selection'
        elif plans and level!='high':why='prefer_local_reflow'
        elif level=='high' and (plans or r['opt_in']):
            # Only overflow readers may cross the original pagination cap. Charts, tables
            # and grouped data on unrelated slides stay visible together.
            if kind=='reader' and length(r)>=900:
                extra.append(r)
                continue
            if not (kind=='sections' and not r['opt_in'] and len(r['items'])>=3 and length(r)>=1000):
                why='preserve_context'
        elif r['opt_in']:why='needs_explicit_selection'
        elif level=='low' and not crowded(r):why='prefer_native'
        if why:held.append(dict(key=k,reason=why))
        else:chosen.append(k)
    # Bound extra pagination across the whole deck. Never take a paired object.
    for j,r in enumerate(sorted(extra,key=lambda r:(-length(r),r['slide']))):
        if j<3:chosen.append(r['key'])
        else:held.append(dict(key=r['key'],reason='extra_limit'))
    keys=[r['key'] for r in detected['regions'] if r['key'] in chosen]
    decision=dict(level=level,scope=scope,pages=pages,regular=keys,
                  mixed=[q['slide'] for q in plans if q['focus']],
                  native=[q['slide'] for q in plans if not q['focus']],held=held)
    return plans,decision

def preview(parts,detected,proposals,level):
    all_levels={}
    for name in LEVELS:
        plans,policy=select(parts,detected,proposals,name)
        if name==level:active,selected=policy,plans
        all_levels[name]=dict(html=len(policy['mixed'])+len(policy['regular']),native=len(policy['native']))
    return selected,active,all_levels

def recolor(parts,regions,style):
    from source_tone import adapt
    paths,_=order(parts)
    for r in regions:
        path=paths[r['slide']-1]
        r['tone']=adapt(parts,path,slide_objects(parts,path)[2],r,style)
        r['source_palette']=True

def compile_plan(parts,detected,plans,policy,style):
    staged,regions=layout.prepare(parts,plans,style)
    for r in detected['regions']:
        if r['key'] in policy['regular']:
            regions.append(dict(r,opt_in=False))
    regions.sort(key=lambda r:r['slide'])
    require(len({r['key'] for r in regions})==len(regions),'Repeated target')
    recolor(parts,regions,style)
    return staged,regions

def execute(args,parts,detected,proposals,sha,convert):
    pages=sorted({int(n) for n in args.layout.split(',')}) if getattr(args,'layout',None) else None
    scope='pages' if pages else 'fixed' if args.action=='apply' or getattr(args,'no_layout',False) else 'auto'
    plans,policy=select(parts,detected,proposals,args.active,scope,pages)
    if not plans and not policy['regular']:
        if detected.get('recovery_candidates') and not detected['regions'] and scope=='auto':
            raise ValueError('Unstructured content. Use scan, review source tokens and pass --plan. No deck written.')
        return dict(file=None,mode='held',activation=policy,reason='No eligible region at this level. Original left untouched.')
    staged,regions=compile_plan(parts,detected,plans,policy,args.style)
    return layout.build(args,parts,plans,sha,convert,prepared=(staged,regions),policy=policy)

def replay(parts,report,inspect_deck):
    require('recovery' not in report and report['style'] in ('auto','paper','ink') and
            report['template_version']==layout.VERSION,'Unexpected policy version')
    policy=report['activation']
    detected=inspect_deck(parts,report['style'])
    proposals=layout.catalog(parts) if policy['scope']!='fixed' else []
    plans,expected=select(parts,detected,proposals,policy['level'],policy['scope'],policy['pages'])
    require(policy==expected and plans==report['layout'] and (plans or expected['regular']),'Unexpected active-content selection')
    staged,regions=compile_plan(parts,detected,plans,policy,report['style'])
    require(len(regions)==len(report['regions']),'Missing inserted region')
    for r,c in zip(regions,report['regions']):
        require(all(c.get(k)==v for k,v in json.loads(json.dumps(r)).items()),'Incorrect active-content mapping')
    return staged,regions
