"""Structural recognizers for locally reflowing a small, semantically linked region."""
import re
from copy import deepcopy
from package_io import ns,require,intersect
from matrix import detect_matrices
from reader import chunks

def move(s,x,y,w,h,**options):
    return dict(id=s['id'],box=[x,y,w,h],**options)

def paragraphs(s):
    return [p for p in s['node'].findall('p:txBody/a:p',ns) if ''.join(p.itertext()).strip()]

def usable(s):
    return s['kind']=='sp' and s['box'] and s['unsafe'] in ('','layout placeholder') and not s['node'].xpath(
        './/a:fld|.//a:buAutoNum|.//a:buBlip|.//a:hlinkClick|.//a:hlinkMouseOver|.//a:highlight|'
        './/a:rPr[@strike and @strike!="noStrike"]',namespaces=ns)

def splits(ss,size):
    W,H=size
    if len(ss)>7 or min(W,H)<470:return
    bodies=[s for s in ss if usable(s) and len(s['text'])>=780 and s['box'][2]>.77*W and s['box'][3]>.53*H]
    if len(bodies)!=1:return
    b=bodies[0];ps=paragraphs(b);x,y,w,h=b['box']
    heads=[s for s in ss if usable(s) and 3<=len(s['text'])<=95 and s['box'][1]<y and s['box'][2]>.45*W]
    photos=[s for s in ss if s['kind']=='pic' and not s['unsafe'] and min(s['box'][2:])>.19*H]
    if len(heads)!=1 or len(ps)<4 or len(ps)>14:return
    head=heads[0]
    levels=[int(next(iter(p.xpath('./a:pPr/@lvl',namespaces=ns)),0)) for p in ps]
    lens=[len(''.join(p.itertext())) for p in ps]
    if len(photos)==1 and photos[0]['box'][0]<W*.12 and intersect(photos[0]['box'],b['box']):
        pic=photos[0];a,c,pw,ph=pic['box']
        cut=next((j for j,v in enumerate(levels) if v>=4),0)
        if not (2<=cut<=4 and all(q==0 for q in levels[:cut]) and
                len(set(levels[cut:]))==1 and 3<=len(ps)-cut<=9 and max(lens[:cut])<116
                and sum(lens[cut:])>560 and pw<=W*.43 and ph<=H*.72 and c>y+H*.1):return
        top=max(head['box'][1]+head['box'][3]+10,y)
        start=top+H*.155
        bottom=.915*H
        width=min(.333*W,(bottom-start-16)*pw/ph)
        height=width*ph/pw
        if start>.415*H or width<.21*W:return
        return dict(role='map_notes',focus=[b['id']],keep=cut,
            rect=[.391*W,start,.584*W,bottom-start],moves=[
                move(b,.022*W,top,.954*W,H*.148,compact=True,font_size=13),
                move(pic,.027*W,start+(bottom-start-height)/2,width,height)],
            reason='지도와 핵심 문단은 PowerPoint에 남기고, 지도 옆으로 들여쓴 세부 설명만 나눠 표시합니다.')
    if photos or not intersect(head['box'],b['box']) or head['unsafe']:return
    if not (3<len(ps)<=7 and 160<=lens[0]<=440 and min(lens[1:])>=68 and
        len(set(levels))==1 and all(p.find('a:pPr/a:buChar',ns) is not None for p in ps) and
        w>W*.85 and y<.24*H and head['box'][3]>.16*H and len(head['text'])<=48):return
    if len(ss)>4 or any('\t' in p for p in b['text'].splitlines()):return
    top=.142*H
    return dict(role='lead_notes',focus=[b['id']],keep=1,rect=[x,H*.445,w,.462*H],
        moves=[move(head,x,.026*H,w,H*.097,font_size=round(min(33,H*.044),1)),
               move(b,x,top,w,H*.293,font_size=round(min(16,W*.0162),1),compact=True)],
        reason='제목의 빈 여백을 줄여 핵심 판단은 편집 가능한 첫 문단으로 남기고, 나머지 분석만 넘겨 읽게 합니다.')

def quotes(ss,size):
    W,H=size
    bubbles=[s for s in ss if s['kind']=='sp' and s['box'] and
             s['node'].xpath('./p:spPr/a:prstGeom[starts-with(@prst,"wedge")]',namespaces=ns)]
    if not 3<=len(bubbles)<=6 or not all(60<=len(s['text'])<=300 and
        s['text'].strip().startswith(('“','‘','"','「')) and s['unsafe']=='crop, mask, transform or effect'
        and not s['node'].xpath('.//a:blip|.//a:fld|.//a:hlinkClick|.//a:buAutoNum|.//a:highlight|'
        './/a:rPr[@strike and @strike!="noStrike"]',namespaces=ns) for s in bubbles):return
    x=min(s['box'][0] for s in bubbles);y=min(s['box'][1] for s in bubbles)
    right=max(s['box'][0]+s['box'][2] for s in bubbles);bottom=max(s['box'][1]+s['box'][3] for s in bubbles)
    w=right-x;h=bottom-y
    if w<490 or h<270:return
    pics=[s for s in ss if s['kind']=='pic' and not s['unsafe'] and s['box'] and
        x<=s['box'][0] and s['box'][0]+s['box'][2]<=right and y<s['box'][1]<bottom]
    if len(pics)!=1:return
    pic=pics[0];pw,ph=pic['box'][2:]
    if not .75<=pw/ph<=1.25:return
    d=min(w*.205,h*.35)
    bubbles.sort(key=lambda s:(round((s['box'][1]-y)/45),s['box'][0]))
    # Preserve the portrait and both surrounding sides as a simultaneous comparison.
    return dict(role='interview',focus=[s['id'] for s in bubbles],
        rect=[x+d+8,y+3,w-d-10,h-6],
        moves=[move(pic,x+1,y+(h-d*ph/pw)/2,d,d*ph/pw)],
        reason='인물 그림은 독립 사진으로 왼쪽에 두고 주변 비교 문구를 유지합니다. 같은 사람의 말풍선만 전환합니다.')

def periods(ss,size):
    W,H=size
    charts=[s for s in ss if s['kind']=='grpSp' and s['box'] and len(s['node'].findall('.//{*}chart'))>=2]
    if len(charts)!=1 or W<1200 or len(ss)>13:return
    for r in detect_matrices(ss):
        t=next(s for s in ss if s['id']==r['ids'][0]);x,y,w,h=t['box']
        if w<.82*W or w<4.5*h or not 4<=len(r['items'])<=5 or len(r['grid'])>6 or r['fixed']!=1:continue
        if not all(re.fullmatch(r'(?:19|20)\d\d년?',g['label']) and
          re.fullmatch('합계|누계|Total|YTD',r['headings'][g['columns'][-1]],re.I) and
          all(re.fullmatch(r'(?:[1-4]Q|Q[1-4])',r['headings'][c]) for c in g['columns'][:-1])
          for g in r['items']):continue
        if [int(re.search(r'[1-4]',r['headings'][c])[0]) for g in r['items'] for c in g['columns'][:-1]]!=[i for g in r['items'] for i in range(1,len(g['columns']))]:continue
        if any(len(g['columns']) not in (4,5) for g in r['items']):continue
        if any(not cell or cell['rows']!=1 or cell.get('cols',1)!=1 for row in r['grid'] for cell in row):continue
        headings=[s for s in ss if s['kind']=='grpSp' and s['box'] and s['box'][0]<.09*W and
                  s['box'][3]<.074*H and s['box'][2]<.4*W and s['node'].find('.//a:t',ns) is not None]
        up=[s for s in headings if .07*H<=s['box'][1]<y];down=[s for s in headings if y+h<=s['box'][1]<.61*H]
        if len(up)!=1 or len(down)!=1:continue
        top=up[0];low=down[0]
        a=top['box'][1]-min(18,.012*H);end=charts[0]['box'][1]-low['box'][3]-13
        start=a+top['box'][3]+9
        if end-start<h+15:continue
        return dict(role='period_detail',focus=[t['id']],rect=[x,start,w,end-start],
          moves=[move(top,x,a,*top['box'][2:]),move(low,x,end+7,*low['box'][2:])],
          reason='연도별 합계와 집계 기간은 편집 가능한 표로 남기고, 오른쪽 분기별 내역만 전환합니다. 하단 차트는 그대로 둡니다.')

def reader_data(s,cut,box):
    # The first paragraphs remain in their existing shape. Build HTML only from the tail.
    clone=deepcopy(s['node'])
    body=clone.find('p:txBody',ns)
    pick=paragraphs(dict(node=clone))[cut:]
    for p in list(body.findall('a:p',ns)):
        if p not in pick:body.remove(p)
    for p in pick:
        a=p.find('a:pPr',ns)
        if a is not None and int(a.get('lvl','0'))>3:a.set('lvl','0')
        for style in p.xpath('./a:r/a:rPr[@baseline and @baseline!="0"]',namespaces=ns):
            value=style.getparent().findtext('a:t','',ns)
            require(value in ('st','nd','rd','th') and int(style.get('baseline'))>0,'Unsupported superscript')
            style.set('ordinal','1');style.attrib.pop('baseline')
    raw=[''.join(p.itertext()).strip() for p in pick]
    tmp=dict(s,node=clone,text='\n'.join(raw),box=box,unsafe='')
    data=chunks(tmp,ordinals=True)
    require(data,'Cannot paginate detail safely')
    pieces=[p for item in data['items'] for p in item['parts']]
    require([p['text'] for p in pieces]==raw,'Narrative lost or reordered')
    for p in pieces:
        if not p['bullet']:p['bullet']='•'
    for item in data['items']:
        item['label']='–'.join(str(int(n)+cut) for n in item['label'].split('–'))
    data['variant']='continuation'
    return data

def content(ss,plan):
    find={s['id']:s for s in ss}
    ids=plan['focus'];s=find[ids[0]]
    if plan['role']=='period_detail':
        r=detect_matrices([s])[0]
        r.update(kind='periods',initial=len(r['items'])-1)
        return r
    if plan['role']=='interview':
        return dict(kind='reader',variant='quotations',ids=ids,items=[
            dict(label=str(i+1),parts=[dict(text=find[ident]['text'],runs=[[find[ident]['text'],'i']],level=0,bullet='')])
            for i,ident in enumerate(ids)])
    return reader_data(s,plan['keep'],plan['rect'])
