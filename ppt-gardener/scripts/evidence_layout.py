"""Keep annotated photos native, isolate independent scan crops and protect animation targets."""
from package_io import ns, require, intersect
from detect import _picture, _rels


def _crop(s):
    if s['kind']!='pic' or s['unsafe'] not in ('','crop, mask, transform or effect'):return
    node=s['node']
    rc=node.find('p:blipFill/a:srcRect',ns)
    if rc is None or node.xpath('.//a:effectLst/*|.//a:effectDag|.//a:prstGeom[@prst!="rect"]|'
        './/a:blip/*[local-name()!="extLst"]|.//a:custGeom|.//a:xfrm[@rot or @flipH or @flipV]|'
        './/a:hlinkClick|.//a:hlinkMouseOver|.//a:blip[@r:link]|.//p:cNvPr[@hidden="1" or @hidden="true"]|'
        './/a:tile|.//a:fillRect[@*]',namespaces=ns):return
    try:l,t,r,b=[int(rc.get(k,'0')) for k in ('l','t','r','b')]
    except ValueError:return
    if min(l,t,r,b)<0 or not 18000<=100000-l-r<=60000 or not 18000<=100000-t-b<=60000:return
    return [l,t,r,b]


def _frames(shapes):
    return sorted([s for s in shapes if s['kind']=='grpSp' and s['box'] and
        not s['node'].xpath('.//a:t|.//a:blip|.//a:hlinkClick|.//p:graphicFrame|.//a:fld|.//p:cxnSp',namespaces=ns)
        and len(s['node'].findall('p:sp',ns))>=3],key=lambda s:s['box'][0])


def _sheet(shapes,size):
    photos=[s for s in shapes if _crop(s)]
    if len(photos)!=4:return
    links=[p['node'].find('p:blipFill/a:blip',ns) for p in photos]
    if any(n is None for n in links):return
    ids={n.get('{%s}embed'%ns['r']) for n in links}
    if len(ids)!=1 or None in ids:return
    crops=[]
    for s in photos:
        l,t,r,b=_crop(s)
        box=[l,t,100000-l-r,100000-t-b]
        if any(intersect(box,v) for v in crops):return
        crops.append(box)
    frames=_frames(shapes)
    if len(frames)!=2:return
    for frame in frames:
        node=frame['node']
        references=node.getroottree().xpath('//@spid|//a:stCxn/@id|//a:endCxn/@id',namespaces=ns)
        if set(references).intersection(node.xpath('.//p:cNvPr/@id',namespaces=ns)):return
        if node.xpath('.//a:hlinkHover|.//p:oleObj|.//p:ph|.//p:cNvPr[@hidden="1" or @hidden="true"]|'
                      './/a:prstGeom[not(@prst="round2SameRect" or @prst="roundRect" or @prst="rect" or @prst="ellipse")]',
                      namespaces=ns):return
    a,b=frames
    x,y,w,h=a['box']; X,Y,W,H=b['box']
    sw,sh=size
    if (abs(w-W)>3 or abs(h-H)>3 or abs(y-Y)>3 or not 0<=X-x-w<=.1*sw
        or not .45*sh<h<.79*sh or not .17*sh<y<.36*sh):return
    cols=[]
    for frame in frames:
        l,t,u,v=frame['box']
        col=sorted([p for p in photos if l<=p['box'][0] and p['box'][0]+p['box'][2]<=l+u and
            p['box'][1]>=t+v*.17 and p['box'][1]+p['box'][3]<=t+v+1],key=lambda z:z['box'][1])
        if len(col)!=2 or col[0]['box'][1]+col[0]['box'][3]>col[1]['box'][1]+1:return
        cols.append(col)
    if any(abs(cols[0][j]['box'][1]-cols[1][j]['box'][1])>sh*.05 for j in range(2)):return
    order=[cols[i][j] for j in (0,1) for i in (0,1)]
    if max(shapes.index(f) for f in frames)>max(shapes.index(p) for p in photos):return
    return frames,order


def _documents(shapes,size):
    found=_sheet(shapes,size)
    if not found:return
    frames,photos=found
    sw,sh=size
    margin=round(sw*.085)
    y=round(frames[0]['box'][1]);h=int(frames[0]['box'][3])
    w=(sw-2*margin-8)/2
    if w<frames[0]['box'][2]*1.08:return
    if any(not s['box'] or intersect([margin,y,sw-2*margin,h],s['box']) for s in shapes if s not in photos+frames):return
    moves=[dict(id=f['id'],box=[margin+i*(w+8),y,w,h]) for i,f in enumerate(frames)]
    # Grow the native frame. Keep the visible aspect of each crop, including non-square pixels.
    top=y+round(h*.217);bottom=y+h-7
    for j,p in enumerate(photos):
        aspect=p['box'][2]/p['box'][3]
        height=min((bottom-top-4)/2,(w-12)/aspect)
        width=height*aspect
        x=margin+6 if j%2==0 else sw-margin-6-width
        moves.append(dict(id=p['id'],box=[x,top if j<2 else bottom-height,width,height]))
    return dict(reason='같은 스캔에서 잘라낸 네 지면만 확대하고, 원본 제목과 두 장식 틀은 슬라이드에 남깁니다.',
                moves=moves,focus=[p['id'] for p in photos])


def document_box(shapes,ids,size):
    """Only verified empty frames may be behind the four rectangular crops."""
    found=_sheet(shapes,size)
    require(found is not None,'Unverified scan layout')
    frames,photos=found
    require(list(ids)==[s['id'] for s in photos],'Unexpected scan selection')
    x,y=[min(p['box'][j] for p in photos) for j in (0,1)]
    w,h=[max(p['box'][j]+p['box'][j+2] for p in photos)-a for j,a in enumerate((x,y))]
    box=[x,y,w,h]
    require(min(x,y)>=0 and x+w<=size[0] and y+h<=size[1] and w>=500 and h>=250,'Unusable scan geometry')
    for s in shapes:
        if s in frames+photos:continue
        require(s['box'] is not None and not intersect(s['box'],box),'Scan would cover another object')
    return box


def region(parts,path,shapes,focus):
    items=[];rels=_rels(parts,path)
    for i,ident in enumerate(focus,1):
        s=next(s for s in shapes if s['id']==ident)
        item=_picture(s,rels)
        require(item is not None and _crop(s),'Need intact cropped pictures')
        item.update(crop=_crop(s),aspect=round(s['box'][2]/s['box'][3],6),label=f'지면 {i}')
        items.append(item)
    return dict(kind='gallery',variant='documents',ids=focus,items=items,
                reason='테두리와 제목은 유지하고, 같은 스캔의 네 지면을 원래 자른 범위 안에서 확대합니다.')


def _sequence(shapes,size):
    # Two stacked photographs, one shared caption over both edges and a separate process diagram.
    sw,sh=size
    pics=[s for s in shapes if s['kind']=='pic' and not s['unsafe']]
    if len(pics)!=3 or not any(s['node'].xpath('.//a:prstGeom[@prst="rightArrow"]',namespaces=ns)
                              for s in shapes):return
    left=sorted([s for s in pics if s['box'][0]+s['box'][2]<.45*sw],key=lambda s:s['box'][1])
    if len(left)!=2:return
    x,y,w,h=left[0]['box'];X,Y,W,H=left[1]['box']
    if abs(x-X)>4 or abs(w-W)>4 or not 0<=Y-y-h<.025*sh or min(h,H)<.13*sh:return
    captions=[s for s in shapes if s['kind']=='sp' and not s['unsafe'] and 1<len(s['text'])<=40 and
              all(intersect(s['box'],p['box']) for p in left)]
    if len(captions)!=1:return
    cap=captions[0]
    a,b,c,d=cap['box']
    if not (x<=a and a+c<=x+w and d<.10*sh):return
    scale=min(.935,(Y+H-y-d-24)/(h+H))
    if not .83<=scale<1:return
    mid=x+w/2
    boxes=[[mid-w*scale/2,y+4,w*scale,h*scale],
           [mid-W*scale/2,Y+H-H*scale-4,W*scale,H*scale]]
    boxes.append([mid-c/2,(boxes[0][1]+boxes[0][3]+boxes[1][1]-d)/2,c,d])
    targets=left+[cap]
    if any(not s['box'] or any(intersect(s['box'],rect) for rect in boxes)
           for s in shapes if s not in targets):return
    return dict(reason='단계별 사진과 화살표를 함께 볼 수 있도록 두 사진 사이에 설명 자리만 확보합니다.',
                moves=[dict(id=s['id'],box=rect) for s,rect in zip(targets,boxes)])


def _animated_lists(shapes,size):
    """Preserve origins, group structure and all timing attributes of entrance-only lists."""
    sw,sh=size
    lists=[]
    for s in shapes:
        if s['kind']!='sp' or s['unsafe']!='animation or connector' or not s['box']:continue
        n=s['node']
        if not 3<=len(n.findall('p:txBody/a:p',ns))<=5 or not n.findall('.//a:buBlip',ns):continue
        if n.xpath('.//a:hlinkClick|.//a:fld|.//a:buAutoNum',namespaces=ns):return
        x,y,w,h=s['box']
        if x>.35*sw or not .3*sw<w<.5*sw or y<sh*.33:return
        # Do not resize text following any motion path or connected to another shape.
        root=n.getroottree().getroot()
        ident=str(s['id'])
        if root.xpath('//p:animMotion//p:spTgt[@spid=$i]|//a:stCxn[@id=$i]|//a:endCxn[@id=$i]',
                      namespaces=ns,i=ident):return
        if not root.xpath('//p:animEffect//p:spTgt[@spid=$i]',namespaces=ns,i=ident):return
        sizes=n.xpath('.//a:rPr/@sz',namespaces=ns)
        if len(set(sizes))!=1 or not sizes[0].isdigit() or int(sizes[0])<1650:return
        groups=[z for z in shapes if z['kind']=='grpSp' and z['box'] and
                x+w*.60<z['box'][0]<x+w*.85 and z['box'][1]<y+h/2<z['box'][1]+z['box'][3]]
        if len(groups)!=1:return
        lists.append(s)
    if len(lists)!=2:return
    a,b=sorted(lists,key=lambda s:s['box'][1])
    if abs(a['box'][0]-b['box'][0])>4 or abs(a['box'][2]-b['box'][2])>4 or intersect(a['box'],b['box']):return
    return dict(reason='그림과 겹친 두 글머리표 목록의 글자만 줄이고 그림 위치와 애니메이션은 유지합니다.',
                moves=[dict(id=s['id'],box=list(s['box']),font_scale=.77) for s in lists])


def propose(shapes,size):
    return _documents(shapes,size) or _sequence(shapes,size) or _animated_lists(shapes,size)
