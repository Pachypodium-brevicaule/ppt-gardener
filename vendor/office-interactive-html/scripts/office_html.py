#!/usr/bin/env python3
"""Prepare and check experimental interactive Office documents. Python 3.10+."""
from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from office_block import ROOT, DEFAULT_PREVIEW, MS_REL, WE, REL, powerpoint, excel, word
from html_assets import prepare
from utf16_inspector import MARKER, attach, measure


ASSETS = ROOT / "assets"
HOSTS = {".pptx": powerpoint, ".ppsx": powerpoint, ".xlsx": excel, ".docx": word}
SUITES = ("counter","controls","features","patterns","lifecycle","watch","bridge","local","render","binary","racer","galaxy")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def resolve_parts(package):
    """Check all internal relationship targets. Do not follow external links."""
    paths = set(package.namelist())
    require(len(paths) == len(package.namelist()), "Duplicate ZIP member")
    require({"_rels/.rels","[Content_Types].xml"} <= paths, "Missing Office package manifest")
    xml, links = {}, {}
    for part in paths:
        require(not part.startswith(("/", "\\")) and ".." not in part.split("/"), "Unsafe part path")
        if not part.endswith((".xml",".rels")):
            continue
        data = package.read(part)
        require(b"<!doctype" not in data.lower(), "Doctype in package XML")
        xml[part] = ET.fromstring(data)
        if not part.endswith(".rels"):
            continue
        parent, name=posixpath.split(part)
        folder=posixpath.dirname(parent)
        src=posixpath.join(folder, name[:-5])
        require(not src or src in paths, "Missing relationship owner")
        links[src]={}
        for link in xml[part]:
            ident, target=link.get("Id"), link.get("Target")
            require(ident and target and ident not in links[src], "Invalid relationship")
            require(link.get("TargetMode","Internal")=="Internal", "External relationship in package")
            dest=posixpath.normpath(posixpath.join(folder,target)).lstrip("/")
            require(dest in paths, "Missing relationship target: "+dest)
            links[src][ident]=(link.get("Type"),dest)
    return xml,links


def verify(path, expected=None, *, original=None):
    """Consistency checks for this tool's own files. Never runs embedded HTML."""
    path=Path(path)
    roots={".pptx":"ppt/presentation.xml",".ppsx":"ppt/presentation.xml",
           ".xlsx":"xl/workbook.xml",".docx":"word/document.xml"}
    suffix=path.suffix.lower()
    require(suffix in roots,"Input must be a supported Office file")
    with ZipFile(path) as z:
        require(z.testzip() is None, "Corrupt ZIP data")
        xml, links = resolve_parts(z)
        require(any(e[1]==roots[suffix] for e in links[""].values()), "Wrong main document")
        reachable, pending = set(), [""]
        while pending:
            node = pending.pop()
            if node in reachable:
                continue
            reachable.add(node)
            pending.extend(target for kind,target in links.get(node,{}).values())
        refs=[]
        for src,doc in xml.items():
            if src not in reachable:
                continue
            for tag in doc.iter(f"{{{WE}}}webextensionref"):
                rid=tag.get(f"{{{REL}}}id")
                kind, target = links.get(src,{}).get(rid, (None,None))
                require(kind==MS_REL, "Broken HTML object in "+src)
                refs.append(target)
        blocks = [s for s in xml if re.search(r"/webextensions/webextension\d+\.xml$",s)]
        require(blocks and sorted(blocks)==sorted(refs), "Missing, shared or unreferenced HTML block")
        ordered=sorted(blocks,key=lambda x:int(re.search(r"(\d+)\.xml$",x)[1]))
        measurements=[]
        for i,part in enumerate(ordered):
            block=xml[part]
            catalog=block.find(f"{{{WE}}}reference")
            require(catalog is not None and catalog.get("id","").lower()=="fa000000210","Unexpected catalog reference")
            props=[p for p in block.iter(f"{{{WE}}}property") if p.get("name")=="contentBlockHtml"]
            require(len(props)==1,"Expected one HTML property")
            value=props[0].get("value","")
            html=json.loads(value)
            measurements.append({"part":part,**measure(value,expected_raw=original)})
            require(isinstance(html,str) and html.strip(),"Empty HTML property")
            if expected is not None:
                require(i<len(expected) and html==expected[i],f"HTML mismatch at block {i+1}")
            snap=block.find(f"{{{WE}}}snapshot")
            require(snap is not None, "Missing fallback image")
            image_id=snap.get(f"{{{REL}}}embed")
            image_type,img=links.get(part,{}).get(image_id,(None,None))
            require(image_type==REL+"/image" and z.read(img).startswith(b"\x89PNG\r\n\x1a\n"),"Invalid preview reference")
        if expected is not None:
            require(len(expected)==len(blocks),"Mismatch in the number of sources")
    return {"file":path.name, "html_blocks":len(ordered), "measurements":measurements,"package":"ok",
            "source_match":True if expected is not None else None, "runtime":"not_checked"}


def read_sources(files, bundle):
    sources=[]
    reports=[]
    for file in files:
        text,warnings,assets=prepare(file,bundle)
        sources.append(text)
        reports.append({"source":Path(file).name, "bundled":assets,"findings":warnings})
    return sources,reports


def build(files, output, *, bundle=False, poster=None, box=None, size=None, pair=False, advance=False, kiosk=False, payload=None):
    out=Path(output)
    host=HOSTS.get(out.suffix.lower())
    require(host, "Use .pptx, .ppsx, .xlsx or .docx")
    require(not out.exists(), "Choose a new output filename")
    require(files, "No HTML input")
    require(host is powerpoint or not (box or pair or advance or kiosk), "Only PowerPoint supports --box, --pair, --kiosk and --advance")
    require(host is not powerpoint or not size, "Use --box for PowerPoint")
    require(not pair or (len(files)==2 and not box),"--pair requires two sources and no --box")
    require(payload is None or len(files)==1,"--payload accepts one HTML source")
    sources,report=read_sources(files,bundle)
    raw=Path(payload).read_bytes() if payload is not None else None
    if raw is not None:
        sources[0]=attach(sources[0],raw)
    elif any(MARKER in html for html in sources):
        raise ValueError("This HTML template requires --payload FILE")
    pairs=[]
    for source,text in zip(files,sources):
        image=Path(poster) if poster else DEFAULT_PREVIEW
        if not poster and Path(source).resolve()==(ASSETS/"counter.html").resolve():
            image=ASSETS/"counter.png"
        data=image.read_bytes()
        require(data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16]==b"IHDR" and b"IEND" in data[-12:], "Expected a complete PNG poster")
        pairs.append((text,data))
    if host is powerpoint:
        if kiosk and not pair and len(files)>1:
            report[0]["findings"].append({"code":"KIOSK_NAV","message":"Kiosk mode restricts normal slide navigation. This tool adds no slide links."})
        powerpoint(pairs,out,tuple(box or (0,0,1280,720)),advance,pair,kiosk)
    else:
        host(pairs,out,*(size or ()))
    return dict(verify(out,sources,original=raw), sources=report)


def probe(suite,out):
    source=ASSETS/(suite+".html" if suite!="local" else "local/index.html")
    if suite=="racer":
        require(Path(out).suffix.lower() in (".pptx", ".ppsx"), "The racer demo is for PowerPoint")
        poster=ASSETS/"racer-poster.png"
        return build([source],out,bundle=True,payload=ASSETS/"racer.rgb",
                     poster=poster if poster.is_file() else None)
    if suite=="galaxy":
        from tempfile import TemporaryDirectory
        from starfield import generate

        require(Path(out).suffix.lower() in (".pptx", ".ppsx"), "The galaxy demo is for PowerPoint")
        require(not Path(out).exists(), "Choose a new output filename")
        with TemporaryDirectory() as folder:
            payload=Path(folder)/"stars.bin"
            payload.write_bytes(generate())
            return build([source],out,bundle=True,payload=payload)
    if suite=="binary":
        return build([source],out,payload=ASSETS/"test-pattern.png")
    multi=suite=="bridge"
    return build([source]*(2 if multi else 1),out,bundle=(suite=="local"),
                 pair=multi and Path(out).suffix.lower() in (".pptx",".ppsx"))


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    def output(sp):
        sp.add_argument("-o","--output",type=Path,required=True,help="New .pptx, .ppsx, .xlsx or .docx path")
    def bundle(sp):
        sp.add_argument("--bundle",action="store_true",help="Inline supported assets under each HTML folder")
    for command,description in [("audit","List compatibility hints without executing HTML"),("build","Build and verify a fresh document")]:
        s=sub.add_parser(command,help=description)
        s.add_argument("files",type=Path,nargs="+",metavar="SOURCE.html")
        bundle(s)
        if command=="build":
            output(s)
            s.add_argument("--payload",type=Path,help="Embed one binary at <!--OFFICE1575--> and verify exact bytes")
            s.add_argument("--poster",type=Path,help="Static fallback PNG for all objects")
            s.add_argument("--pair",action="store_true",help="Put exactly two objects on one PowerPoint slide")
            s.add_argument("--box",type=int,nargs=4,metavar=("X","Y","W","H"),help="PowerPoint rectangle on a 1280 x 720 grid")
            s.add_argument("--size",type=int,nargs=2,metavar=("W","H"),help="Excel or Word logical pixels (96 dpi)")
            s.add_argument("--kiosk",action="store_true",help="PowerPoint kiosk mode. Best for one slide. Esc may be needed twice.")
            s.add_argument("--advance",action="store_true",help="Enable slide click advance outside objects")
    s=sub.add_parser("verify",help="Check a generated file and optionally compare its source")
    s.add_argument("file",type=Path)
    s.add_argument("--source",type=Path,nargs="+")
    s.add_argument("--payload",type=Path,help="Verify against the original binary file")
    bundle(s)
    s=sub.add_parser("probe",help="Build a known synthetic test page")
    s.add_argument("suite",choices=SUITES)
    output(s)
    return p


def main(args=None):
    p=parser()
    ns=p.parse_args(args)
    try:
        if ns.command=="build":
            result=build(ns.files,ns.output,bundle=ns.bundle,poster=ns.poster,box=ns.box,
                         size=ns.size,pair=ns.pair,advance=ns.advance,kiosk=ns.kiosk,payload=ns.payload)
        elif ns.command=="verify":
            require(not ns.bundle or ns.source,"--bundle requires --source for comparison")
            expected=read_sources(ns.source,ns.bundle)[0] if ns.source else None
            raw=ns.payload.read_bytes() if ns.payload is not None else None
            if raw is not None and expected is not None:
                require(len(expected)==1,"--payload accepts one HTML source")
                expected[0]=attach(expected[0],raw)
            result=verify(ns.file,expected,original=raw)
        elif ns.command=="audit":
            result=read_sources(ns.files,ns.bundle)[1]
        elif ns.command=="probe":
            result=probe(ns.suite,ns.output)
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except (OSError,ValueError,ET.ParseError,BadZipFile,RuntimeError,KeyError) as e:
        print(f"Error: {e}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
