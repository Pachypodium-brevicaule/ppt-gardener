"""Spacing rules for diagrams where the physical position of a leader has meaning."""
from itertools import combinations

from package_io import intersect, ns

def _mid(s):
    x,y,w,h=s['box']
    return x+w/2,y+h/2

def _inside(box,point,margin=0):
    x,y,w,h=box
    return all(lo-margin<=p<=lo+length+margin for lo,length,p in zip((x,y),(w,h),point))

def _fit(s,cx,y,cap):
    w,h=s['box'][2:]
    f=min(1,cap/h)
    if f<.64:raise ValueError('Too much reduction')
    return [cx-w*f/2,y,w*f,h*f]

def _map(point,old,new):
    return [new[j]+(point[j]-old[j])*new[j+2]/old[j+2] for j in range(2)]

def _ends(line):
    x,y,w,h=line['box']
    xf=line['node'].find('p:spPr/a:xfrm',ns)
    a,b=[x,y],[x+w,y+h]
    for j,attr in enumerate(('flipH','flipV')):
        if xf.get(attr) in ('1','true'):a[j],b[j]=b[j],a[j]
    return [a,b]

def _line(line,points):
    # Never reverse an arrow by crossing the existing orientation.
    a,b=_ends(line)
    x,y=points
    if any(a[j]==b[j] and x[j]!=y[j] for j in range(2)):
        raise ValueError('A straight axis cannot be tilted')
    if any((a[j]-b[j])*(x[j]-y[j]) < -1e-5 for j in range(2)):
        raise ValueError('Leader would be reversed')
    return [min(x[0],y[0]),min(x[1],y[1]),abs(x[0]-y[0]),abs(x[1]-y[1])]

def _unique(matches):
    value,=matches
    return value

def _hub(pics,labels,lines,w,h):
    """Separate a chart overlaid on a central system illustration from its host."""
    if len(lines)<6 or len(pics)<6:return
    core=_unique([p for p in pics if p['box'][2]>.45*w and p['box'][3]>.48*h and
                  _inside(p['box'],(w/2,h/2))])
    x,y,cw,ch=core['box']
    # A plot is a distinct image, not a small annotation anchored on the device.
    plot=_unique([p for p in pics if p!=core and .24*w<p['box'][2]<.45*w and
                  p['box'][1]>y+.48*ch and p['box'][1]<y+.8*ch and
                  p['box'][1]+p['box'][3]>y+ch and abs(_mid(p)[0]-_mid(core)[0])<.1*w])
    top=_unique([p for p in pics if p['box'][1]<.1*h and p['box'][2]>.16*w and
                 p['box'][1]+p['box'][3]<h*.36 and .4*w<_mid(p)[0]<.65*w])
    header=_unique([s for s in labels if s['box'][1]<h*.2 and
                    _mid(s)[0]<_mid(top)[0] and _mid(s)[0]>.22*w])
    if any(_inside(plot['box'],pt,-.02*h) for l in lines for pt in _ends(l)):return
    center=_mid(core)[0]
    newplot=_fit(plot,center-.048*w,.655*h,.26*h)
    newcore=_fit(core,center,.215*h,.428*h)
    newtop=_fit(top,_mid(top)[0]+.036*w,.017*h,.185*h)
    updates=[(plot,newplot),(core,newcore),(top,newtop),
             (header,[newtop[0]-header['box'][2]-.004*w,newtop[1]+newtop[3]*.46,*header['box'][2:]])]
    for line in lines:
        pts=_ends(line)
        j=_unique([j for j,pt in enumerate(pts) if _inside(core['box'],pt) and not _inside(top['box'],pt)])
        pts[j]=_map(pts[j],core['box'],newcore)
        if _inside(top['box'],pts[1-j],.01*h):
            pts[1-j]=_map(pts[1-j],top['box'],newtop)
        elif pts[j][1]<pts[1-j][1]<_ends(line)[j][1] and pts[1-j][0]>x+cw:
            # The outer end can move along the same panel edge, never off it.
            panel=_unique([p for p in pics if p['box'][0]>x+cw and
                           _inside(p['box'],pts[1-j],.02*w)])
            pts[1-j][1]=pts[j][1]-.036*h
            if not _inside(panel['box'],pts[1-j],.02*w):return
        updates.append((line,_line(line,pts)))
    return '중앙 도해를 덮은 그래프를 아래로 분리하고 지시선 끝점을 장치의 원래 상대 위치에 맞췄습니다.',updates

def _sideplots(pics,labels,lines,groups,w,h):
    """Keep the central, labelled group fixed. Separate intersecting side panels."""
    if len(lines)<3 or len(pics)<5 or not groups:return
    group=_unique([s for s in groups if s['box'][3]>.65*h and abs(_mid(s)[0]-w/2)<.14*w])
    left,top,gw,gh=group['box'];right=left+gw
    lp=[s for s in pics if s['box'][0]+s['box'][2]<left]
    rp=[s for s in pics if s['box'][0]>right]
    if len(lp)!=3 or len(rp)!=2 or len(lp)+len(rp)!=len(pics):return
    upper,sketch,chart=sorted(lp,key=lambda s:s['box'][1])
    diagram,axis=sorted(rp,key=lambda s:s['box'][1])
    leader=[s for s in lines if min(t[0] for t in _ends(s))<left-.095*w and
            max(t[1] for t in _ends(s))>h*.55]
    if len(leader)!=2 or any(not any(_inside(group['box'],p) for p in _ends(l)) for l in lines):return
    caption=_unique([s for s in labels if _mid(s)[0]<left and s['box'][2]>.2*w and
                     upper['box'][1]<_mid(s)[1]<sketch['box'][1]])
    angled=_unique([s for s in labels if s['node'].xpath('.//a:xfrm[@rot]',namespaces=ns)])
    if sketch['box'][0]+sketch['box'][2]<=chart['box'][0] or diagram['box'][1]+diagram['box'][3]<=axis['box'][1]:return
    # Keep the two left plots side by side without losing the arrow-to-figure gap.
    edge=left-.028*w
    scale=(edge-.025*w-.012*w)/(sketch['box'][2]+chart['box'][2])
    if not .69<=scale<1:return
    # Keep axis labels large enough to read. Use more of the free space for
    # the chart than for the illustration, preserving both aspect ratios.
    chart_scale=min(.95,scale+.08)
    scale=(edge-.037*w-chart['box'][2]*chart_scale)/sketch['box'][2]
    if scale<.68:return
    sw=sketch['box'][2]*scale
    newsketch=[.025*w,sketch['box'][1],sw,sketch['box'][3]*scale]
    newchart=[.025*w+sw+.012*w,chart['box'][1],chart['box'][2]*chart_scale,chart['box'][3]*chart_scale]
    newupper=_fit(upper,_mid(upper)[0],top+.012*h,caption['box'][1]-top-.024*h)
    newdiagram=_fit(diagram,_mid(diagram)[0],top+.01*h,axis['box'][1]-top-.04*h)
    newaxis=_fit(axis,_mid(diagram)[0],axis['box'][1],axis['box'][3])
    dx=(newsketch[0]+sw)-(sketch['box'][0]+sketch['box'][2])
    updates=[(upper,newupper),(diagram,newdiagram),(axis,newaxis),(sketch,newsketch),(chart,newchart),
             (angled,[angled['box'][0]+dx/2,angled['box'][1]-.008*h,*angled['box'][2:]])]
    note=_unique([s for s in labels if _inside(sketch['box'],_mid(s)) and
                  _mid(s)[1]<sketch['box'][1]+.2*sketch['box'][3]])
    updates.append((note,[note['box'][0],note['box'][1]-.024*h,*note['box'][2:]]))
    for line in leader:
        pts=_ends(line)
        j=min(range(2),key=lambda j:pts[j][0])
        pts[j][0]+=dx
        updates.append((line,_line(line,pts)))
    return '중앙 그림은 고정하고 양쪽의 겹친 그래프와 범례를 분리했습니다. 화살표의 방향과 등장 순서는 유지했습니다.',updates

def _atlas(pics,labels,lines,others,w,h):
    """Two side-by-side image rows, with map overlays and a separate caption column."""
    if len(lines)!=2 or len(pics)<6:return
    right=[p for p in pics if _mid(p)[0]>w*.5 and p['box'][2]>.25*w and p['box'][3]>.23*h]
    if len(right)!=2:return
    txt=sorted([s for s in labels if s['box'][0]>.74*w],key=lambda s:s['box'][1])
    if len(txt)!=2 or max(s['box'][2] for s in txt)>.22*w:return
    if max(p['box'][0]+p['box'][2] for p in right)<min(t['box'][0] for t in txt):return
    updates=[]
    for base,caption in zip(sorted(right,key=lambda s:s['box'][1]),txt):
        x,y,bw,bh=base['box']
        if abs(caption['box'][1]-y)>h*.065:return
        line=_unique([s for s in lines if any(_inside(base['box'],p) for p in _ends(s))])
        pts=_ends(line)
        j=max(range(2),key=lambda j:pts[j][0])
        if not _inside(base['box'],pts[j]) or pts[1-j][0]>w/2:return
        # Preserve the inset, legend, and masking patches on top of each map.
        associated=[p for p in pics+others if p!=base and _inside(base['box'],_mid(p))]
        if not associated or any(p['box'][2]>1.15*bw for p in associated):return
        x2=w-max(s['box'][2] for s in txt)-.005*w
        fit=min(1,(x2-.015*w-.475*w)/bw) if bw<.38*w else min(1,(x2-.015*w-.43*w)/bw)
        if fit<.82:return
        rect=[x2-.015*w-fit*bw,y+(1-fit)*bh/2,fit*bw,fit*bh]
        updates.append((base,rect))
        for item in associated:
            a,b,c,d=item['box']
            updates.append((item,_map([a,b],base['box'],rect)+[fit*c,fit*d]))
        tag=_unique([s for s in labels if .38*w<_mid(s)[0]<.47*w and
                     abs(_mid(s)[1]-sum(p[1] for p in pts)/2)<.045*h])
        updates.append((tag,[tag['box'][0],tag['box'][1]-.015*h,*tag['box'][2:]]))
        dx=rect[0]-x
        if abs(dx)>.08*w:return
        pts[j]=_map(pts[j],base['box'],rect)
        updates.append((line,_line(line,pts)))
        updates.append((caption,[x2,y+(bh-caption['box'][3])/2,w-x2-.005*w,caption['box'][3]]))
    return '사진과 지도는 원본 그림으로 유지하고, 범례와 지시선을 지도에 맞춰 이동해 오른쪽 설명 열을 확보했습니다.',updates

def propose(shapes,size):
    """Return coordinates only. Never split an image, group or animation schedule."""
    w,h=size
    if w<700 or h<400 or not shapes or any(not s.get('box') for s in shapes):return
    if len({s['id'] for s in shapes})!=len(shapes):return
    if any(s['id']<1 or s['kind'] not in ('sp','pic','cxnSp','grpSp') or
           s['node'].xpath('.//p:cNvPr[@hidden="1" or @hidden="true"]|.//a:videoFile|.//a:audioFile',namespaces=ns)
           for s in shapes):return
    lines=[s for s in shapes if s['kind']=='cxnSp' and _inside((0,0,w,h),_mid(s))]
    pics=[s for s in shapes if s['kind']=='pic']
    if len(lines)<2 or len(pics)<5:return
    groups=[s for s in shapes if s['kind']=='grpSp']
    labels=[s for s in shapes if s['kind']=='sp' and s['text'] and
            s['node'].find('.//p:ph',ns) is None]
    others=[s for s in shapes if s['kind']=='sp' and not s['text']]
    root=lines[0]['node'].getroottree().getroot()
    if root.xpath('.//a:stCxn|.//a:endCxn|.//p:animMotion|.//p:animScale|.//p:animRot|.//p:anim|'
                  './/p:cTn[@presetClass and @presetClass!="entr"]|'
                  './/p:animEffect[@filter!="dissolve" and @filter!="fade"]|'
                  './/p:attrName[text()!="style.visibility"]|.//a:hlinkClick|.//a:hlinkHover|.//@r:link',namespaces=ns):return
    if any(s['node'].xpath('./p:spPr/a:xfrm[@rot and number(@rot)!=0]',namespaces=ns) for s in pics):return
    if any(l['node'].xpath('.//a:xfrm[@rot]|.//a:prstGeom[@prst!="line" and @prst!="straightConnector1"]',namespaces=ns) for l in lines):return
    for fn,extra in [(_hub,[]),(_sideplots,[groups]),(_atlas,[others])]:
        try:res=fn(pics,labels,lines,*extra,w,h)
        except (ValueError,ZeroDivisionError,AttributeError):continue
        if not res:continue
        reason,updates=res
        moves=[]
        for item,box in updates:
            x,y,b,c=box
            if item['node'].find('p:spPr/a:xfrm',ns) is None or min(box)<0 or x+b>w+.01 or y+c>h+.01:return
            if any(abs(a-v)>.01 for a,v in zip(item['box'],box)):
                moves.append(dict(id=item['id'],box=box))
        if moves and len({m['id'] for m in moves})==len(moves):
            # A deliberate map inset may overlap its host already. Don't create
            # a new overlap with any other object, including untouched labels.
            by_id={m['id']:m['box'] for m in moves}
            visible=[s for s in shapes if s['kind']!='cxnSp']
            for a,b in combinations(visible,2):
                if a['id'] not in by_id and b['id'] not in by_id:continue
                if intersect(a['box'],b['box']):continue
                if intersect(by_id.get(a['id'],a['box']),by_id.get(b['id'],b['box'])):return
            return dict(reason=reason,moves=moves)
