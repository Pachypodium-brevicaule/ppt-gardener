"""Regenerate conservative, source-bound local edits. No caller-supplied XML or coordinates."""
import json,re
from io import BytesIO
from package_io import (E,ns,A,P,EMU,require,order,geometry,slide_objects,dump,box_for,save,digest)
from detect import tone
from quality import contract,readable,VERSION
import selective,evidence_layout,aligned_layout,diagram_layout

def catalog(parts):
    paths,size=order(parts)
    result=[]
    for i,path in enumerate(paths,1):
        root,tree,ss=slide_objects(parts,path)
        if root.get('show') in ('0','false') or len({s['id'] for s in ss})!=len(ss):continue
        for role,fn in [('text',selective.splits),('quotes',selective.quotes),('period',selective.periods),
                        ('evidence',evidence_layout.propose),('illustration',aligned_layout.propose),
                        ('diagram',diagram_layout.propose)]:
            try:
                q=fn(ss,size)
                if not q:continue
                if role=='evidence' and q.get('focus'):role='documents'
                q.setdefault('role',role)
                q.setdefault('focus',[])
                q['slide']=i
                q['native_ids']=[m['id'] for m in q['moves'] if m['id'] not in q['focus'] or q.get('keep')]
                if q['role']=='period_detail':q['native_ids'].extend(q['focus'])
                q['action']='mixed' if q['focus'] else 'native'
                # Skip potential selections if the safe rectangle or source cannot be reproduced.
                prepare(parts,[q],'auto')
                result.append(q)
                break
            except (ValueError,IndexError,TypeError,KeyError,ZeroDivisionError):
                continue
    return json.loads(json.dumps(result))

def move(s,m,size):
    node=s['node']
    x,y,w,h=m['box']
    require(min(x,y,w,h)>=0 and x+w<=size[0]+.1 and y+h<=size[1]+.1
            and (min(w,h)>0 or s['kind']=='cxnSp'),'Unsupported destination')
    xf=node.xpath('./p:xfrm|./p:spPr/a:xfrm|./p:grpSpPr/a:xfrm',namespaces=ns)
    require(len(xf)==1 and geometry(node),'Unknown transform')
    for a,b,u,v in [('off',('x','y'),x,y),('ext',('cx','cy'),w,h)]:
        child=xf[0].find('a:'+a,ns)
        for k,z in zip(b,(u,v)):child.set(k,str(round(z*EMU)))
    if not set(m).intersection(('compact','font_scale','font_size','font_color')):return
    require(s['kind']=='sp','Cannot restyle grouped content')
    for run in node.findall('p:txBody/a:p/a:r',ns):
        r=run.find('a:rPr',ns)
        if r is None:
            r=E.Element('{%s}rPr'%A)
            run.insert(0,r)
        if 'font_size' in m:r.set('sz',str(round(100*m['font_size'])))
        if 'font_scale' in m and r.get('sz'):
            r.set('sz',str(round(int(r.get('sz'))*m['font_scale'])))
        if 'font_color' in m:
            for old in r.xpath('./a:solidFill|./a:noFill|./a:gradFill|./a:pattFill',namespaces=ns):r.remove(old)
            fill=E.Element('{%s}solidFill'%A)
            E.SubElement(fill,'{%s}srgbClr'%A,val=m['font_color'])
            r.insert(int(r.find('a:ln',ns) is not None),fill)
    if m.get('compact'):
        for p in node.findall('p:txBody/a:p',ns):
            prop=p.find('a:pPr',ns)
            if prop is None:
                prop=E.Element('{%s}pPr'%A)
                p.insert(0,prop)
            prop.set('algn','l')
            for j,name in enumerate(('lnSpc','spcBef','spcAft')):
                old=prop.find('a:'+name,ns)
                if old is not None:prop.remove(old)
                elem=E.Element('{%s}%s'%(A,name))
                E.SubElement(elem,'{%s}%s'%(A,'spcPts' if j else 'spcPct'),val='0' if j else '110000')
                prop.insert(j,elem)

def slot(tree,ident,rect):
    # This marker is only present in memory. The converter must replace it.
    node=E.Element('{%s}sp'%P)
    meta=E.SubElement(node,'{%s}nvSpPr'%P)
    E.SubElement(meta,'{%s}cNvPr'%P,id=str(ident),name='Layout slot')
    for t in ['cNvSpPr','nvPr']:E.SubElement(meta,'{%s}%s'%(P,t))
    xf=E.SubElement(E.SubElement(node,'{%s}spPr'%P),'{%s}xfrm'%A)
    x,y,w,h=[str(round(t*EMU)) for t in rect]
    E.SubElement(xf,'{%s}off'%A,x=x,y=y)
    E.SubElement(xf,'{%s}ext'%A,cx=w,cy=h)
    tail=tree.find('p:extLst',ns)
    tree.insert(tree.index(tail) if tail is not None else len(tree),node)

def prepare(parts,plans,style):
    paths,size=order(parts)
    out=parts.copy()
    regions=[]
    require(len(set(q['slide'] for q in plans))==len(plans),'Repeated layout')
    for q in plans:
        i=q['slide'];path=paths[i-1]
        root,tree,ss=slide_objects(parts,path)
        index={s['id']:s for s in ss}
        focus=q['focus'];docs=q['role']=='documents'
        target={m['id'] for m in q['moves']} | set(focus)
        require(all(n>0 and len(tree.xpath('.//p:cNvPr[@id=$id]',namespaces=ns,id=str(n)))==1
                    for n in target),'Ambiguous IDs')
        for n in target:
            node=index[n]['node']
            require(not node.xpath('.//a:hlinkClick|.//a:hlinkHover|.//a:hlinkMouseOver|.//p:oleObj|.//a:videoFile|.//@r:link|.//p:cNvPr[@hidden="1" or @hidden="true"]',namespaces=ns),'Linked or hidden item')
            if n in focus:
                require(not root.xpath('//*[@spid=$id]|//a:stCxn[@id=$id]|//a:endCxn[@id=$id]',namespaces=ns,id=str(n)),'Referenced shape')
        if focus:
            ident=max(map(int,tree.xpath('.//p:cNvPr/@id',namespaces=ns)))+1
            colors=tone(parts,path,ss)
            colors['style']=style
            if not re.fullmatch(r'[\w .-]{1,80}',colors['font']):colors['font']='Malgun Gothic'
            if not docs:r=selective.content(ss,q)
        if q.get('keep'):
            body=index[focus[0]]['node'].find('p:txBody',ns)
            keep=selective.paragraphs(index[focus[0]])[:q['keep']]
            for p in list(body.findall('a:p',ns)):
                if p not in keep:body.remove(p)
        for m in q['moves']:move(index[m['id']],m,size)
        if focus:
            if docs:
                out[path]=dump(root)
                shifted=slide_objects(out,path)[2]
                rect=evidence_layout.document_box(shifted,focus,size)
                r=evidence_layout.region(parts,path,shifted,focus)
            else:rect=q['rect']
            if q['role']=='period_detail':
                from period_split import split
                kept,rect=split(index[focus[0]],r,rect)
                move(index[focus[0]],dict(box=kept),size)
            elif not q.get('keep'):
                for n in focus:tree.remove(index[n]['node'])
            slot(tree,ident,rect)
        out[path]=dump(root)
        if focus:
            shapes=slide_objects(out,path)[2]
            box=next(t['box'] for t in shapes if t['id']==ident) if docs else box_for(shapes,[ident],size)
            r.update(slide=i,key=f'{i}.1',box=box,tone=readable(colors,r),ids=[ident],source_ids=focus,
                     reason=q['reason'],opt_in=False)
            contract(r,out)
            regions.append(r)
    return out,regions

def build(args,parts,plans,sha,convert,prepared=None,policy=None):
    out=args.output.resolve()
    assets=out.with_suffix('.assets')
    paths,size=order(parts)
    staged,regions=prepared if prepared is not None else prepare(parts,plans,args.style)
    report=dict(source_sha256=sha,size=size,slides=len(paths),layout=plans,regions=regions,skipped=[],
                style=args.style,template_version=VERSION)
    if policy is not None:report['activation']=policy
    if regions:
        args.only=','.join(r['key'] for r in regions)
        info=convert(args,staged,report)
    else:
        require(out.suffix.lower()=='.pptx' and not out.exists() and not assets.exists(),'Need fresh output and assets')
        buf=BytesIO()
        save(staged,buf)
        raw=buf.getvalue()
        report.update(mode='reflow',file_sha256=digest(raw),office_runtime='not_checked')
        assets.mkdir(parents=True)
        with out.open('xb') as f:f.write(raw)
        (assets/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
        info=dict(file=str(out),report=str(assets/'report.json'),regions=[])
    if policy is not None:info['activation']=policy
    info['layout']=[summary(q) for q in plans]
    return info

def summary(q):
    return {k:q[k] for k in ('slide','action','role','reason','native_ids','focus','keep') if k in q}

def replay(parts,report):
    require('recovery' not in report and report['style'] in ('auto','paper','ink') and
            report['template_version']==VERSION,'Unexpected layout version')
    pages=[q['slide'] for q in report['layout']]
    chosen=[q for q in catalog(parts) if q['slide'] in pages]
    require(chosen and chosen==report['layout'],'Layout cannot be regenerated from source')
    staged,regions=prepare(parts,chosen,report['style'])
    require(len(regions)==len(report['regions']),'Missing inserted region')
    for r,c in zip(regions,report['regions']):
        require(all(c.get(k)==v for k,v in json.loads(json.dumps(r)).items()),'Incorrect source or layout mapping')
    return staged,regions
