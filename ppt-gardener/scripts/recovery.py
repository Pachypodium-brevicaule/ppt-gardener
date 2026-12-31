"""Rebuild selected regions as editable Office objects before the usual HTML pass."""
from io import BytesIO
from copy import deepcopy
import json, re
from lxml import etree as E
from package_io import digest, dump, EMU, ns, order, slide_objects, require, box_for
from source_plan import bind_table, plain, NUMBER
from detect import _picture, _rels
from rebuild_table import build_table

SCHEMA={'gallery':set(),'records':{'headers','rows'},'matrix':{'stub','groups','metrics','rows'}}

def _grid(parts,path,selected,box):
    from PIL import Image
    links=_rels(parts,path)
    x,y,w,h=box
    n=len(selected)
    require(n in (4,6,8,9,10,12),'Need a complete rectangular grid of 4-12 photos')
    media=[]
    for s in selected:
        photo=_picture(s,links)
        require(s['kind']=='pic' and photo and min(s['box'][2:])>=45,'Ineligible photo')
        fill=s['node'].find('p:blipFill/a:stretch/a:fillRect',ns)
        require(s['node'].find('p:blipFill/a:stretch',ns) is not None and
                (fill is None or all(float(v)==0 for v in fill.attrib.values())),'Unsupported picture inset')
        blob=parts[photo['part']]
        with Image.open(BytesIO(blob),formats=('JPEG','PNG','WEBP')) as im:
            require(im.width*im.height<=50000000 and im.getexif().get(274,1)==1 and not getattr(im,'is_animated',False),
                    'Rotated, animated or oversized photo')
            media.append(dict(**photo,sha256=digest(blob),size=[im.width,im.height],before=s['box']))
    # Fit images without sampling or clipping. Fill insets preserve mixed aspect ratios.
    gap=10
    def cells(cols):
        rows=n//cols
        return (w-gap*(cols-1))/cols,(h-gap*(rows-1))/rows
    def area(cols):
        cw,ch=cells(cols)
        return sum(min(cw/a,ch/b)**2*a*b for a,b in (m['size'] for m in media))
    cols=max([i for i in range(2,6) if n%i==0 and 2<=n//i<=5],key=area)
    cw,ch=cells(cols)
    require(min(cw,ch)>=60,'Insufficient area for a readable grid')
    for i,(s,m) in enumerate(zip(selected,media)):
        a,b=m['size']
        k=min(cw/a,ch/b)
        require(min(k*a,k*b)>=42,'Unusually narrow photo')
        l,t=round(50000*(1-k*a/cw)),round(50000*(1-k*b/ch))
        fill=s['node'].find('p:blipFill/a:stretch/a:fillRect',ns)
        if fill is None:
            fill=E.SubElement(s['node'].find('p:blipFill/a:stretch',ns),'{%s}fillRect'%ns['a'])
        for attr,v in zip(('l','t','r','b'),(l,t,l,t)):
            if v:fill.set(attr,str(v))
        rect=[x+i%cols*(cw+gap),y+i//cols*(ch+gap),cw,ch]
        frame=s['node'].find('p:spPr/a:xfrm',ns)
        for j,key in enumerate(('x','y','cx','cy')):
            frame.find(('a:off','a:ext')[j//2],ns).set(key,str(round(rect[j]*EMU)))
        m['after']=rect
    return dict(photos=media,columns=cols,rows=n//cols)

def _rest(parts,path,remove):
    root,tree,shapes=slide_objects(parts,path)
    for s in shapes:
        if s['id'] in remove:tree.remove(s['node'])
    return E.tostring(root,method='c14n',exclusive=True)

def _opening(shapes,ids,box,values,kind):
    """A unique label AND a matching value above the table can choose its first view."""
    key='group' if kind=='matrix' else 'row'
    options=list(dict.fromkeys(v[key] for v in values))
    hits=set()
    for s in shapes:
        if (s['id'] in ids or not s['box'] or not s['text'] or s['kind']!='sp'
                or s['box'][1]+s['box'][3]>box[1] or s['unsafe'] not in ('','layout placeholder')):continue
        text=s['text']
        for i,name in enumerate(options):
            if name not in text:continue
            numbers=set(NUMBER.findall(text.replace(name,'')))
            if any(v[key]==name and v['value'] in numbers for v in values):hits.add(i)
    return hits.pop() if len(hits)==1 else 0

def restore(parts,sha,plan):
    require(type(plan)==dict and set(plan)=={'source_sha256','regions'} and plan['source_sha256']==sha,
            'Recovery plan does not match this source. Run scan again.')
    pages,size=order(parts)
    require(type(plan['regions'])==list and plan['regions'],'No planned regions')
    output=parts.copy()
    mapping=dict(source_sha256=sha,regions=[])
    seen=set()
    for r in plan['regions']:
        require(type(r)==dict and type(r.get('kind'))==str and r['kind'] in SCHEMA,'Unknown recovery type')
        kind=r['kind']
        require(set(r)=={'slide','ids','kind'}|SCHEMA[kind],'Unexpected or missing plan fields')
        num,ids=r['slide'],r['ids']
        require(type(num)==int and 1<=num<=len(pages) and num not in seen,'Expected one recovery region per slide')
        seen.add(num)
        require(type(ids)==list and 1<=len(ids)<=24 and all(type(i)==int and i>0 for i in ids)
                and len(set(ids))==len(ids),'Invalid source IDs')
        path=pages[num-1]
        root,tree,shapes=slide_objects(parts,path)
        require(root.get('show') not in ('0','false'),'Hidden slide')
        box=box_for(shapes,ids,size)
        by_id={s['id']:s for s in shapes}
        selected=[by_id[k] for k in ids]
        if kind=='gallery':
            detail=_grid(parts,path,selected,box)
            new_ids=ids
        else:
            data,values=bind_table(selected,r)
            detail=dict(sources=[dict(id=s['id'],text=plain(s)) for s in selected],cells=values,
                        initial=_opening(shapes,ids,box,values,kind))
            frame=build_table(ids[0],box,data)
            pos=min(tree.index(s['node']) for s in selected)
            for s in selected:tree.remove(s['node'])
            tree.insert(pos,frame)
            new_ids=ids[:1]
        output[path]=dump(root)
        require(_rest(parts,path,ids)==_rest(output,path,new_ids),'Unrelated objects changed')
        check=box_for(slide_objects(output,path)[2],new_ids,size)
        require(all(abs(a-b)<.001 for a,b in zip(check,box)),'Recovery region moved')
        mapping['regions'].append(dict(slide=num,kind=kind,ids=ids,output_ids=new_ids,box=box,**detail))
    return output,mapping

def explicit_units(plan,mapping):
    """For interchangeable count suffixes prefer a unit printed beside the full metric name."""
    result=deepcopy(plan)
    for r,entry in zip(result['regions'],mapping['regions']):
        if r['kind']!='records':continue
        headers=r['headers']
        for i,metric in enumerate(headers[1:],1):
            m=re.fullmatch(r'(.+?)\s*\(([건회번])\)',metric)
            if not m:continue
            name=r'\s*'.join(map(re.escape,m[1].split()))
            units=set()
            for cell in entry['cells']:
                if cell['metric']!=metric or cell['unit'] not in ('건','회','번'):continue
                text=next(s['text'] for s in entry['sources'] if s['id']==cell['shape'])
                if re.search(r'(?<!\w)'+name+r'(?:는|은|이|가)?\s*[:=]?\s*$',text[:cell['start']]):
                    units.add(cell['unit'])
            if len(units)==1:
                headers[i]=metric[:m.start(2)]+units.pop()+')'
    return result

def match(mapping,regions):
    keys=[]
    for entry in mapping['regions']:
        candidates=[c for c in regions if c['slide']==entry['slide'] and c['kind']==entry['kind']
                    and c['ids']==entry['output_ids']]
        require(len(candidates)==1,'Recovered region failed HTML checks on slide '+str(entry['slide']))
        if 'initial' in entry:
            candidates[0]['initial']=entry['initial']
        keys.append(candidates[0]['key'])
    return keys

def store(assets,parts,plan,mapping):
    from package_io import save
    save(parts,assets/'structured.pptx')
    for name,obj in [('plan',plan),('source-map',mapping)]:
        (assets/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    return dict(structured_sha256=digest((assets/'structured.pptx').read_bytes()),
                plan_sha256=digest((assets/'plan.json').read_bytes()),
                photos=sum(len(r.get('photos',[])) for r in mapping['regions']),
                cells=sum(len(r.get('cells',[])) for r in mapping['regions']))
