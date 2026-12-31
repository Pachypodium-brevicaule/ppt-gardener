"""Conservative native cleanup when no interactive template fits. No re-authoring."""
import json,re,tempfile,colorsys
from pathlib import Path
from package_io import xml,ns,dump,order,read,save,require,digest,E

def relative(rgb):
    return sum(k*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
               for k,v in zip((.2126,.7152,.0722),[c/255 for c in rgb]))

def soften(code):
    """Reduce chroma at constant relative luminance. Do not brighten dark labels."""
    if not re.fullmatch('[0-9a-fA-F]{6}',code):return code
    rgb=bytes.fromhex(code)
    if max(rgb)-min(rgb)<42:return code
    h,_,s=colorsys.rgb_to_hls(*(v/255 for v in rgb))
    lum=relative(rgb)
    if s<.26:return code
    # Keep warm warning colours and very bright/dark neutrals.
    if h<.045 or h>.94 or lum<.012 or lum>.91:return code
    lo,hi=0.,1.
    for _ in range(17):
        l=(lo+hi)/2
        out=bytes(round(255*c) for c in colorsys.hls_to_rgb(h,l,.16 if lum<.5 else .065))
        if relative(out)<lum:lo=l
        else:hi=l
    return out.hex().upper() if abs(relative(out)-lum)<.005 else code

def eligible(root):
    # Never edit charts, clip art, data bars, photos, diagrams, bullet list runs,
    # hidden slides or the shared theme. Select only explicit colours.
    if root.get('show') in ('0','false'):return []
    tree=root.find('p:cSld/p:spTree',ns)
    if tree is None:return []
    nodes=[]
    for s in tree:
        if s.xpath('.//a:hlinkClick|.//a:hlinkHover|.//p:oleObj|.//a:blip|.//a:fld|.//p:cNvPr[@hidden="1"]',namespaces=ns):continue
        if s.tag=='{%s}sp'%ns['p']:
            ph=s.find('p:nvSpPr/p:nvPr/p:ph',ns)
            if ph is not None and ph.get('type') in ('title','ctrTitle','subTitle'):
                nodes.extend(s.xpath('./p:txBody/a:p/a:r/a:rPr/a:solidFill/a:srgbClr',namespaces=ns))
            if s.xpath('./p:spPr/a:prstGeom[@prst="rect" or @prst="roundRect"]',namespaces=ns):
                text=''.join(s.xpath('./p:txBody//a:t/text()',namespaces=ns)).strip()
                if text and len(text)<=125 and not re.search(r'\d[.,%]|\d$',text):
                    nodes.extend(s.xpath('./p:spPr/a:solidFill/a:srgbClr',namespaces=ns))
        elif s.tag=='{%s}graphicFrame'%ns['p']:
            table=s.find('.//a:tbl',ns)
            if table is None or len(table.findall('a:tr',ns))<3:continue
            anchors=table.xpath('a:tr[1]/a:tc[not(@hMerge="1")]',namespaces=ns)
            fills=table.xpath('a:tr[1]/a:tc[not(@hMerge="1")]/a:tcPr/a:solidFill/a:srgbClr',namespaces=ns)
            if len(fills)==len(anchors)>=2 and len({c.get('val') for c in fills})==1:nodes.extend(fills)
    return [n for n in nodes if not len(n) and n.get('val')]

def normalize(parts):
    output=parts.copy()
    changed=[]
    for i,path in enumerate(order(parts)[0],1):
        root=xml(parts[path])
        changes=[]
        for n in eligible(root):
            code=n.get('val'); target=soften(code)
            if code!=target:
                n.set('val',target)
                changes.append((code,target))
        if changes:
            output[path]=dump(root)
            changed.append(dict(slide=i,part=path,edits=len(changes),colors=dict(changes)))
    return output,changed

def verify(before,after):
    require(set(before)==set(after),'Package parts changed')
    for path in before:
        if before[path]==after[path]:continue
        require(path in order(before)[0],'Unexpected part')
        a,b=xml(before[path]),xml(after[path])
        one,two=eligible(a),eligible(b)
        require(len(one)==len(two),'Structure changed')
        for x,y in zip(one,two):
            require(y.get('val')==soften(x.get('val')),'Unexpected colour')
            y.set('val',x.get('val'))
        require(E.tostring(a,method='c14n')==E.tostring(b,method='c14n'),'Native text, values or structure changed')

def native_copy(parts,report,out):
    out=out.resolve()
    folder=out.with_suffix('.assets')
    require(out.suffix.lower()=='.pptx' and not out.exists() and not folder.exists(),'Use a fresh output')
    result,edits=normalize(parts)
    require(edits,'No suitable interaction or eligible native colour. Keep the original and report the limitation.')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        target=Path(td)/'candidate.pptx'
        save(result,target)
        verify(parts,read(target))
        audit=dict(mode='native',regions=[],source_sha256=report['source_sha256'],file_sha256=digest(target.read_bytes()),
                   slides=report['slides'],changes=edits,office_runtime='not_checked',skipped=report['skipped'])
        assets=Path(td)/'assets'
        assets.mkdir()
        (assets/'report.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),'utf8')
        with out.open('xb') as f:f.write(target.read_bytes())
        assets.rename(folder)
    return dict(file=str(out),mode='native',edited_slides=[r['slide'] for r in edits],
                report=str(folder/'report.json'))
