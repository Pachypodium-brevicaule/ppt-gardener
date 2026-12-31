"""Read authoring order and replace approved regions in a fresh PPTX only."""
import copy, hashlib, json, posixpath as pp
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E

A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
W = 'http://schemas.microsoft.com/office/webextensions/webextension/2010/11'
C = 'http://schemas.openxmlformats.org/package/2006/content-types'
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'
PK = 'http://schemas.openxmlformats.org/package/2006/relationships'
WR = 'http://schemas.microsoft.com/office/2011/relationships/webextension'
EMU = 9525
MAIN = 'ppt/presentation.xml'
TYPES = '[Content_Types].xml'
ns = dict(a=A,p=P,r=R,we=W,mc=MC)
def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def xml(b):
    require(b'<!doctype' not in b.lower(), 'Unexpected DTD')
    return E.fromstring(b, E.XMLParser(no_network=True, resolve_entities=False))

def dump(root):
    return E.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)

def read(path):
    with ZipFile(path) as z:
        names = z.namelist()
        require(len(set(names)) == len(names) and len(names) <= 20000 and
                sum(i.file_size for i in z.infolist()) < 512*1024**2, 'Invalid or oversized OOXML archive')
        require(all('..' not in k.split('/') and not k.startswith('/') and '\\' not in k for k in names),
                'Non-local part')
        require(MAIN in names and TYPES in names and not any('_xmlsignatures/' in k.lower()
                or k.lower().endswith('vbaproject.bin') for k in names), 'Need a regular unsigned .pptx')
        return {k:z.read(k) for k in names}

def relfile(part):
    return pp.join(pp.dirname(part), '_rels', pp.basename(part)+'.rels')

def links(parts, part):
    if relfile(part) not in parts:
        return {}
    return {r.get('Id'):(r.get('Type').split('/')[-1],pp.normpath(pp.join(pp.dirname(part),r.get('Target'))).lstrip('/'))
            for r in xml(parts[relfile(part)]) if r.get('TargetMode','Internal')=='Internal'}

def order(parts):
    main=xml(parts[MAIN])
    rel=links(parts,MAIN)
    paths=[rel[n.get('{%s}id'%R)][1] for n in main.findall('p:sldIdLst/p:sldId',ns)]
    size=main.find('p:sldSz',ns)
    return paths,[int(size.get(k))/EMU for k in ('cx','cy')]

def geometry(n):
    x=n.find('p:xfrm',ns)
    if x is None: x=n.find('p:spPr/a:xfrm',ns)
    if x is None: x=n.find('p:grpSpPr/a:xfrm',ns)
    if x is None: return None
    off,ext=x.find('a:off',ns),x.find('a:ext',ns)
    if off is None or ext is None: return None
    return [int(v)/EMU for v in [off.get('x'),off.get('y'),ext.get('cx'),ext.get('cy')]]

def slide_objects(parts,path):
    root=xml(parts[path])
    tree=root.find('p:cSld/p:spTree',ns)
    inherited={}
    layout=next((v for k,v in links(parts,path).values() if k=='slideLayout'),None)
    if layout in parts:
        master=next((v for k,v in links(parts,layout).values() if k=='slideMaster'),None)
        slots={}
        if master in parts:
            for s in xml(parts[master]).findall('p:cSld/p:spTree/p:sp',ns):
                ph=s.find('p:nvSpPr/p:nvPr/p:ph',ns)
                if ph is not None:
                    name=ph.get('type','obj')
                    slots[name]=geometry(s) if name not in slots else None
        for s in xml(parts[layout]).findall('p:cSld/p:spTree/p:sp',ns):
            ph=s.find('p:nvSpPr/p:nvPr/p:ph',ns)
            if ph is not None:
                idx=ph.get('idx','0')
                inherited[idx]=(geometry(s) or slots.get(ph.get('type','obj'))) if idx not in inherited else None
    out=[]
    references=set(root.xpath('//@spid|//a:stCxn/@id|//a:endCxn/@id',namespaces=ns))
    for n in tree:
        kind=E.QName(n).localname
        if kind in ('nvGrpSpPr','grpSpPr','extLst'): continue
        nv=n.find('.//p:cNvPr',ns)
        idx=int(nv.get('id')) if nv is not None else -1
        ph=n.find('.//p:ph',ns)
        box=geometry(n)
        if not box and ph is not None: box=inherited.get(ph.get('idx','0'))
        if not box and kind=='AlternateContent':
            child=n.find('mc:Choice/*',ns)
            if child is not None: box=geometry(child)
        unsafe=''
        if kind not in ('sp','pic','graphicFrame') or not box or idx<1: unsafe='group, unsupported or no position'
        elif ph is not None and not (kind=='sp' and ph.get('type','obj') in ('obj','body') and
            geometry(n) and ph.get('idx','0') in inherited and not n.xpath('.//a:fld|.//a:buAutoNum|.//a:buBlip',namespaces=ns)): unsafe='layout placeholder'
        elif str(idx) in references: unsafe='animation or connector'
        elif n.xpath('.//a:hlinkClick|.//a:hlinkHover|.//a:videoFile|.//a:audioFile|.//p:oleObj|.//mc:AlternateContent|.//@r:link',namespaces=ns): unsafe='linked object'
        elif n.xpath('.//*[@rot and number(@rot)!=0 or @flipH="1" or @flipV="1" or @flipH="true" or @flipV="true"]|.//a:effectLst/*|.//a:effectDag|.//a:custGeom|.//a:srcRect[@*[number(.)!=0]]|.//a:prstGeom[@prst!="rect"]|.//a:blip/*[local-name()!="extLst"]',namespaces=ns): unsafe='crop, mask, transform or effect'
        elif nv.get('hidden') in ('true','1'): unsafe='hidden'
        text='\n'.join(''.join(p.itertext()).strip() for p in n.findall('./p:txBody/a:p',ns)).strip()
        out.append(dict(id=idx,kind=kind,name=nv.get('name','') if nv is not None else '',
                        box=box,text=text,node=n,unsafe=unsafe))
    # Some themes deliberately overlap the *empty* title box and the top margin
    # of a body slot. Crop the target inward, never paint over that margin.
    for body in out:
        if body['unsafe'] or body['node'].find('p:nvSpPr/p:nvPr/p:ph',ns) is None: continue
        for neighbor in out:
            tag=neighbor['node'].find('p:nvSpPr/p:nvPr/p:ph',ns)
            if tag is None or tag.get('type')!='title' or not neighbor['box']:continue
            dy=neighbor['box'][1]+neighbor['box'][3]-body['box'][1]
            if 0<dy<=16 and dy<body['box'][3]*.06:
                x,y,w,h=body['box']
                body['box']=[x,y+dy+2,w,h-dy-2]
    return root,tree,out

def intersect(a,b):
    return all(min(a[i]+a[i+2],b[i]+b[i+2])-max(a[i],b[i])>.1 for i in range(2))

def empty_frame(s,box):
    """Only a pre-existing, unfilled enclosing outline can sit behind the content."""
    if s['kind']!='sp' or s['text'] or not s['box']:return False
    node=s['node']
    if (s['unsafe'] not in ('','crop, mask, transform or effect') or
        not node.xpath('./p:spPr/a:prstGeom[@prst="roundRect" or @prst="rect"]',namespaces=ns) or
        node.find('p:spPr/a:noFill',ns) is None or
        node.xpath('.//a:hlinkClick|.//a:hlinkHover|.//a:blip|.//a:effectLst/*|.//a:effectDag|.//a:fld|.//a:xfrm[@rot and number(@rot)!=0]',namespaces=ns)):
        return False
    x,y,w,h=s['box']; a,b,c,d=box
    return x+4<a and y+4<b and a+c<x+w-4 and b+d<y+h-4

def caption_above(s,box):
    """An inherited body-sized slot can contain just one short line above a table."""
    if s['kind']!='sp' or s['unsafe']!='layout placeholder' or not s['box']:return False
    n=s['node']
    if (geometry(n) or not n.xpath('./p:nvSpPr/p:nvPr/p:ph[not(@type) or @type="body"]',namespaces=ns)
        or n.xpath('.//a:br|.//a:fld|.//a:hlinkClick|.//a:blip|.//a:buAutoNum',namespaces=ns)):return False
    ps=n.findall('p:txBody/a:p',ns)
    if not 1<=len(s['text'])<=26 or not ps or not ''.join(ps[0].itertext()).strip() or any(''.join(p.itertext()).strip() for p in ps[1:]):return False
    if any(int(sz)>2400 for sz in n.xpath('.//@sz',namespaces=ns) if sz.isdigit()):return False
    x,y,w,h=s['box']
    return 42<=box[1]-y and w>=700 and w>=(len(s['text'])+2)*32 and w>=box[2]

def box_for(shapes,ids,size):
    group=[s for s in shapes if s['id'] in ids]
    require(len(group)==len(set(ids))==len(ids) and group,'Invalid selection')
    for s in group: require(not s['unsafe'], f"Shape {s['id']}: {s['unsafe']}")
    boxes=[s['box'] for s in group]
    origin=[min(b[i] for b in boxes) for i in range(2)]
    finish=[max(b[i]+b[i+2] for b in boxes) for i in range(2)]
    box=origin+[b-a for a,b in zip(origin,finish)]
    require(min(origin)>=0 and all(b<=d+.1 for b,d in zip(finish,size)), 'Outside slide')
    require(box[2]>=260 and box[3]>=145, 'Small region')
    first=next(i for i,s in enumerate(shapes) if s['id'] in ids)
    for i,s in enumerate(shapes):
        if s['id'] not in ids:
            if i<first and empty_frame(s,box):continue
            # An empty inherited content placeholder paints nothing in the slide show.
            # Keep its XML. For a single text body, reserve short overlapping edge bands.
            if len(group)==1 and group[0]['kind']=='sp' and group[0]['text'] and s['kind']=='sp' and s['box']:
                if (not s['text'] and s['unsafe']=='layout placeholder' and geometry(s['node']) is None
                    and s['node'].find('p:spPr/a:solidFill',ns) is None
                    and s['node'].find('.//a:fld',ns) is None):continue
                if s['node'].xpath('./p:nvSpPr/p:nvPr/p:ph[@type="title" or @type="sldNum" or @type="ftr"]',namespaces=ns):
                    a,b,c,d=s['box']
                    if intersect(box,s['box']):
                        top=b+d-box[1]
                        bottom=box[1]+box[3]-b
                        if 0<top<=min(30,box[3]*.055):
                            box[1]+=top+3
                            box[3]-=top+3
                        elif 0<bottom<=min(26,box[3]*.055):box[3]-=bottom+3
            if (i<first and len(group)==1 and group[0]['node'].find('.//a:tbl',ns) is not None
                and caption_above(s,box)):continue
            if len(group)==1 and group[0]['node'].find('.//a:tbl',ns) is not None and s['box'] and s['node'].xpath('./p:nvSpPr/p:nvPr/p:ph[@type="sldNum"]',namespaces=ns):
                if 0<box[1]+box[3]-s['box'][1]<=4:
                    box[3]=s['box'][1]-box[1]-3
            require(s['box'] and not intersect(box,s['box']),f"Possible overlap with {s['id']} {s['name']}")
    return box

def digest(b): return hashlib.sha256(b).hexdigest()

def insert(parts,path,region,donor,static):
    """Graft the existing converter's verified one-block package using new relationship IDs."""
    root,tree,shapes=slide_objects(parts,path)
    ids=region['ids']
    if region.get('variant')=='documents':
        # document_box has already verified the two retained, empty decorative frames.
        matches=[s for s in shapes if s['id'] in ids and s['name']=='Layout slot']
        require(len(matches)==1 and matches[0]['box']==region['box'],'Invalid scan slot')
        box=matches[0]['box']
    else:box=box_for(shapes,ids,order(parts)[1])
    selected=[s['node'] for s in shapes if s['id'] in ids]
    where=tree.index(selected[0])
    slide_rel=xml(parts[relfile(path)])
    types=xml(parts[TYPES])
    n=1
    while True:
        web=f'ppt/webextensions/webextension{n}.xml'
        pic=f'ppt/media/region-preview-{n}.png'
        if all(k not in parts for k in (web,relfile(web),pic)): break
        n+=1
    parts[pic]=donor['ppt/media/view1.png']
    def link(target,kind):
        i=1
        while slide_rel.find(f'{{{PK}}}Relationship[@Id="rId{i}"]') is not None: i+=1
        rid=f'rId{i}'
        E.SubElement(slide_rel,'{%s}Relationship'%PK,Id=rid,Type=kind,Target=pp.relpath(target,pp.dirname(path)))
        return rid
    def override(k,mime):
        E.SubElement(types,'{%s}Override'%C,PartName='/'+k,ContentType=mime)
    if not any(x.get('Extension','').lower()=='png' and x.get('ContentType')=='image/png' for x in types):
        override(pic,'image/png')
    donor_slide=xml(donor['ppt/slides/slide1.xml'])
    obj=copy.deepcopy(donor_slide.find('.//mc:AlternateContent',ns))
    if static:
        obj=copy.deepcopy(obj.find('mc:Fallback/p:pic',ns))
    else:
        parts[web]=donor['ppt/webextensions/webextension1.xml']
        wr=xml(donor[relfile('ppt/webextensions/webextension1.xml')])
        wr[0].set('Target',pp.relpath(pic,pp.dirname(web)))
        parts[relfile(web)]=dump(wr)
        override(web,'application/vnd.ms-office.webextension+xml')
        obj.find('.//we:webextensionref',ns).set('{%s}id'%R,link(web,WR))
    obj.find('.//a:blip',ns).set('{%s}embed'%R,link(pic,R+'/image'))
    ident=max(int(x) for x in tree.xpath('.//p:cNvPr/@id',namespaces=ns))+1
    label={'prompt':'PPT Gardener · HTML','periods':'연도별 합계와 분기 실적','bygroup':'분류별 비교표','reader':'문단별 보고서','gallery':'사진 갤러리','years':region.get('title','')+' 연도별 상세',
           'matrix':'열 그룹별 비교표','records':'항목별 상세표','sections':'주제별 본문','focus':'발표용 항목 강조'}[region['kind']]
    for meta in obj.findall('.//p:cNvPr',ns):
        meta.set('id',str(ident))
        meta.set('name',label)
        meta.set('descr',label+' | '+' / '.join(str(it.get('label') or it.get('year') or it.get('heading','')) for it in region['items']))
    for elem in obj.xpath('.//a:xfrm|.//p:xfrm',namespaces=ns):
        for i,k in enumerate(('x','y','cx','cy')): elem[i//2].set(k,str(round(box[i]*EMU)))
    for node in selected: tree.remove(node)
    tree.insert(where,obj)
    parts[path]=dump(root)
    parts[relfile(path)]=dump(slide_rel)
    parts[TYPES]=dump(types)
    return dict(shape=ident,poster=pic,web=None if static else web)

def validate(before,after,regions):
    paths,size=order(before)
    require(order(after)==(paths,size),'Slide order/size changed')
    changed={TYPES}
    def compare_entries(key):
        base,new=xml(before[key]),xml(after[key])
        require(base.tag==new.tag and len(base)<=len(new),'Missing manifest entries')
        require(all(x.tag==y.tag and x.attrib==y.attrib for x,y in zip(base,new)),'Changed manifest or links')
        if key.endswith('.rels'):
            require(len({x.get('Id') for x in new})==len(new),'Duplicate relationship ID')
        else:
            entries=[i.get('PartName') for i in new if i.get('PartName')]
            require(len(entries)==len(set(entries)), 'Duplicate content type')
    compare_entries(TYPES)
    for num in {r['slide'] for r in regions}:
        path=paths[num-1]
        changed.update([path,relfile(path)])
        compare_entries(relfile(path))
        subset=[r for r in regions if r['slide']==num]
        old_ids={i for r in subset for i in r['ids']}
        new_ids={r['shape'] for r in subset}
        def rest(parts,remove):
            root,tree,shapes=slide_objects(parts,path)
            require(sum(s['id'] in remove for s in shapes)==len(remove),'Wrong shape count')
            for s in shapes:
                if s['id'] in remove: tree.remove(s['node'])
            return E.tostring(root,method='c14n',exclusive=True)
        require(rest(before,old_ids)==rest(after,new_ids),'Non-target slide content changed')
        require(links(before,path).items()<=links(after,path).items(),'Original links changed')
        for r in subset:
            s=next(o for o in slide_objects(after,path)[2] if o['id']==r['shape'])
            require(all(abs(a-b)<0.001 for a,b in zip(s['box'],r['box'])),'Wrong position')
            img=s['node'].find('.//a:blip',ns).get('{%s}embed'%R)
            require(links(after,path)[img]==('image',r['poster']) and digest(after[r['poster']])==r['png_sha256'],'Preview mismatch')
            if r['web']:
                require(any(t.get('PartName')=='/'+r['web'] and t.get('ContentType')=='application/vnd.ms-office.webextension+xml' for t in xml(after[TYPES])),'Missing HTML type')
                ref=s['node'].find('.//we:webextensionref',ns)
                require('we' in ref.nsmap and 'pca' in ref.nsmap,'Missing Choice prefixes')
                require(links(after,path)[ref.get('{%s}id'%R)]==('webextension',r['web']),'Bad web reference')
                block=xml(after[r['web']])
                src=json.loads(block.find('.//we:property[@name="contentBlockHtml"]',ns).get('value'))
                require(digest(src.encode())==r['html_sha256'],'HTML mismatch')
                require(links(after,r['web'])[block.find('we:snapshot',ns).get('{%s}embed'%R)]==('image',r['poster']),'Bad snapshot')
    require(all(k in after and v==after[k] for k,v in before.items() if k not in changed),'Non-target part changed')
    return dict(original_parts=len(before),identical_parts=sum(v==after[k] for k,v in before.items()),changed=sorted(k for k in before if before[k]!=after[k]),added=sorted(set(after)-set(before)))

def save(parts,out):
    with ZipFile(out,'x',compression=ZIP_DEFLATED) as z:
        for k,v in parts.items(): z.writestr(k,v)
