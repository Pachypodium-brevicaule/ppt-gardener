"""Write synthetic OOXML fixtures with an embedded interactive HTML content block.

One document per fresh output path. The content block catalog reference is an
observed PowerPoint convention, not an Office HTML authoring API.
"""
from __future__ import annotations

import json
import posixpath
import uuid
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
MS_REL = "http://schemas.microsoft.com/office/2011/relationships/webextension"
WE = "http://schemas.microsoft.com/office/webextensions/webextension/2010/11"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
D = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
DOC = "application/vnd.openxmlformats-officedocument."
PML = DOC + "presentationml."
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
DRAW_NS = f'xmlns:mc="{MC}" xmlns:a="{A}" xmlns:r="{REL}" xmlns:we="{WE}"'
LINK = f'<a:graphic><a:graphicData uri="{WE}"><we:webextensionref r:id="rBlock"/></a:graphicData></a:graphic>'
DEFAULT_PREVIEW = ROOT / "assets" / "preview.png"


def uid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def block(page: str) -> str:
    payload = quoteattr(json.dumps(page, ensure_ascii=False))
    return (f'<we:webextension xmlns:we="{WE}" xmlns:r="{REL}" id="{uid()}">'
            '<we:reference id="fa000000210" version="1.0.0.0" store="en-US" storeType="sdxcatalog"/>'
            '<we:alternateReferences/><we:properties>'
            f'<we:property name="contentBlockHtml" value={payload}/>'
            '</we:properties><we:bindings/><we:snapshot r:embed="rImage"/></we:webextension>')


class Package:
    def __init__(self):
        self.parts = {}
        self.types = {}

    def add(self, path, text, kind=None):
        if path in self.parts:
            raise ValueError(f"Duplicate part {path}")
        if isinstance(text, str):
            text = (XML + text).encode("utf-8")
            ET.fromstring(text)
        self.parts[path] = text
        if kind:
            self.types[path] = kind

    def rels(self, part, *links):
        folder, name = posixpath.split(part)
        relfile = posixpath.join(folder, "_rels", name + ".rels")
        rows = ""
        for relid, reltype, dest in links:
            kind = reltype if reltype.startswith("http:") else REL + "/" + reltype
            rows += f'<Relationship Id="{relid}" Type="{kind}" Target="{dest}"/>'
        self.add(relfile, f'<Relationships xmlns="{PKG}">{rows}</Relationships>')

    def add_html(self, root, idx, page, png):
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Preview must be a PNG")
        part = f"{root}/webextensions/webextension{idx}.xml"
        self.add(part, block(page), "application/vnd.ms-office.webextension+xml")
        self.add(f"{root}/media/view{idx}.png", png)
        self.rels(part, ("rImage", "image", f"../media/view{idx}.png"))
        return [("rBlock", MS_REL, f"../webextensions/webextension{idx}.xml"),
                ("rImage", "image", f"../media/view{idx}.png")]

    def save(self, out):
        rows = ''.join(f'<Override PartName="/{k}" ContentType="{v}"/>' for k, v in self.types.items())
        self.add("[Content_Types].xml",
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
                 + rows + '</Types>')
        for path, data in self.parts.items():
            if path.endswith(".rels"):
                folder = posixpath.dirname(posixpath.dirname(path))
                for rel in ET.fromstring(data):
                    target = posixpath.normpath(posixpath.join(folder, rel.attrib["Target"]))
                    if target not in self.parts:
                        raise ValueError("Broken package reference: " + target)
        with ZipFile(out, "x", compression=ZIP_DEFLATED) as z:
            for name, data in self.parts.items():
                z.writestr(name, data)


def theme():
    colors = {"dk1":"102E38","lt1":"FFFFFF","dk2":"123246","lt2":"FAF7F0",
              "accent1":"006558","accent2":"E98128","accent3":"674EC4","accent4":"3276BC",
              "accent5":"576966","accent6":"CF565F","hlink":"165B9F","folHlink":"5C4192"}
    palette = "".join(f'<a:{key}><a:srgbClr val="{val}"/></a:{key}>' for key,val in colors.items())
    families = "".join(f'<a:{kind}Font><a:latin typeface="Segoe UI"/><a:ea typeface="Malgun Gothic"/>'
                       f'<a:cs typeface="Arial"/></a:{kind}Font>' for kind in ("major", "minor"))
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line = f'<a:ln w="12700">{fill}<a:prstDash val="solid"/></a:ln>'
    effect = '<a:effectStyle><a:effectLst/></a:effectStyle>'
    return (f'<a:theme xmlns:a="{A}" name="Paper"><a:themeElements>'
            f'<a:clrScheme name="Paper">{palette}</a:clrScheme><a:fontScheme name="Text">{families}</a:fontScheme>'
            f'<a:fmtScheme name="Plain"><a:fillStyleLst>{fill*3}</a:fillStyleLst><a:lnStyleLst>{line*3}</a:lnStyleLst>'
            f'<a:effectStyleLst>{effect*3}</a:effectStyleLst><a:bgFillStyleLst>{fill*3}</a:bgFillStyleLst>'
            '</a:fmtScheme></a:themeElements></a:theme>')


GROUP = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
         '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
         '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')
EMPTY = f'<p:cSld><p:spTree>{GROUP}</p:spTree></p:cSld>'
COLORMAP = ('<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
            'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>')


def slide_shape(box, idx=2, rid="rBlock", pid="rImage"):
    x, y, w, h = box
    if min(x,y)<0 or min(w,h)<=0 or x+w>1280 or y+h>720:
        raise ValueError("Object must fit on a 1280 by 720 slide")
    transform = f'<a:off x="{x*9525}" y="{y*9525}"/><a:ext cx="{w*9525}" cy="{h*9525}"/>'
    lock = ' noMove="1" noResize="1"' if (w,h)==(1280,720) else ''
    info = (f'<p:cNvPr id="{idx}" name="Interactive HTML {idx-1}" descr="Interactive HTML with static preview">'
            '<a:extLst><a:ext uri="{FF2B5EF4-FFF2-40B4-BE49-F238E27FC236}">'
            f'<a16:creationId xmlns:a16="http://schemas.microsoft.com/office/drawing/2014/main" id="{uid()}"/>'
            '</a:ext></a:extLst></p:cNvPr>')
    link = LINK.replace('"rBlock"', '"'+rid+'"')
    return ('<mc:AlternateContent><mc:Choice xmlns:pca="http://schemas.microsoft.com/office/powerpoint/2013/contentapp" Requires="we pca">'
            f'<p:graphicFrame><p:nvGraphicFramePr>{info}<p:cNvGraphicFramePr>'
            f'<a:graphicFrameLocks noGrp="1" noChangeAspect="1"{lock}/></p:cNvGraphicFramePr><p:nvPr/>'
            f'</p:nvGraphicFramePr><p:xfrm>{transform}</p:xfrm>{link}</p:graphicFrame></mc:Choice>'
            f'<mc:Fallback><p:pic><p:nvPicPr>{info}<p:cNvPicPr/><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{pid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm>{transform}</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
            '</p:pic></mc:Fallback></mc:AlternateContent>')


def powerpoint(pages, out, box=(0,0,1280,720), allow_advance=False, paired=False, kiosk=False):
    """pages is a list of (html, preview_png_bytes)."""
    count = len(pages)
    if not count or (paired and count != 2):
        raise ValueError("Need source HTML for each object")
    p = Package()
    p.rels("", ("rDoc", "officeDocument", "ppt/presentation.xml"))
    ns = f'xmlns:p="{P}" {DRAW_NS}'
    master = "ppt/slideMasters/slideMaster1.xml"
    layout = "ppt/slideLayouts/slideLayout1.xml"
    p.add("ppt/theme/theme1.xml", theme(), DOC+"theme+xml")
    p.add(master,f'<p:sldMaster {ns}>{EMPTY}{COLORMAP}<p:sldLayoutIdLst>'
          '<p:sldLayoutId id="2147483649" r:id="rLayout"/></p:sldLayoutIdLst></p:sldMaster>',PML+"slideMaster+xml")
    p.rels(master,("rLayout","slideLayout","../slideLayouts/slideLayout1.xml"),("rTheme","theme","../theme/theme1.xml"))
    p.add(layout,f'<p:sldLayout {ns} type="blank" preserve="1">{EMPTY}<p:clrMapOvr>'
          '<a:masterClrMapping/></p:clrMapOvr></p:sldLayout>',PML+"slideLayout+xml")
    p.rels(layout,("rMaster","slideMaster","../slideMasters/slideMaster1.xml"))
    links = [("rMaster", "slideMaster","slideMasters/slideMaster1.xml")]
    if kiosk:
        if allow_advance:
            raise ValueError("Kiosk conflicts with click advance")
        links.append(("rShow","presProps","presProps.xml"))
        p.add("ppt/presProps.xml", f'<p:presentationPr xmlns:p="{P}">'
              '<p:showPr loop="1" useTimings="0"><p:kiosk/><p:sldAll/></p:showPr></p:presentationPr>',
              PML+"presProps+xml")
    slide_ids = ""
    click = int(allow_advance)
    for i in range(1, (1 if paired else count)+1):
        part = f"ppt/slides/slide{i}.xml"
        slide_ids += f'<p:sldId id="{255+i}" r:id="rS{i}"/>'
        links.append((f"rS{i}","slide",f"slides/slide{i}.xml"))
        rels = [("rLayout","slideLayout","../slideLayouts/slideLayout1.xml")]
        body = ""
        for j in ([1,2] if paired else [i]):
            rect = (16+(j-1)*632,186,616,348) if paired else box
            body += slide_shape(rect, j+1, f"rBlock{j}", f"rImage{j}")
            for rid,typ,dest in p.add_html("ppt", j, *pages[j-1]):
                rels.append((rid+str(j), typ, dest))
        p.add(part, f'<p:sld {ns}><p:cSld><p:spTree>{GROUP}{body}</p:spTree></p:cSld>'
              f'<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr><p:transition advClick="{click}"/></p:sld>', PML+"slide+xml")
        p.rels(part,*rels)
    subtype = "slideshow" if Path(out).suffix.lower()==".ppsx" else "presentation"
    p.add("ppt/presentation.xml", f'<p:presentation {ns}><p:sldMasterIdLst>'
          f'<p:sldMasterId id="2147483648" r:id="rMaster"/></p:sldMasterIdLst><p:sldIdLst>{slide_ids}</p:sldIdLst>'
          '<p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
          PML+subtype+".main+xml")
    p.rels("ppt/presentation.xml",*links)
    p.save(out)

def excel(pages, out, width=896, height=504):
    """Generate a new XLSX container. The HTML object does not bind to cells."""
    if not pages or not 1 <= width <= 10000 or not 1 <= height <= 10000:
        raise ValueError("Provide HTML and a positive object size in pixels (up to 10000)")
    pk = Package()
    pk.rels("", ("rDoc", "officeDocument", "xl/workbook.xml"))
    sheets, links = [], []
    for i, (page, png) in enumerate(pages,1):
        sheets.append(f'<sheet name="HTML {i}" sheetId="{i}" r:id="rS{i}"/>')
        links.append((f"rS{i}", "worksheet", f"worksheets/sheet{i}.xml"))
        ws = f"xl/worksheets/sheet{i}.xml"
        drawing = f"xl/drawings/drawing{i}.xml"
        pk.add(ws, f'<worksheet xmlns="{S}" xmlns:r="{REL}"><sheetViews>'
               '<sheetView showGridLines="0" workbookViewId="0"><selection activeCell="A1" sqref="A1"/>'
               '</sheetView></sheetViews><sheetData/><drawing r:id="rView"/></worksheet>',
               DOC+'spreadsheetml.worksheet+xml')
        pk.rels(ws, ("rView", "drawing", f"../drawings/drawing{i}.xml"))
        dims = f'cx="{width*9525}" cy="{height*9525}"'
        label = f'<xdr:cNvPr id="2" name="Interactive HTML {i}"/>'
        graphic = (f'<xdr:graphicFrame macro=""><xdr:nvGraphicFramePr>{label}<xdr:cNvGraphicFramePr>'
                   '<a:graphicFrameLocks noGrp="1"/></xdr:cNvGraphicFramePr></xdr:nvGraphicFramePr>'
                   f'<xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm>{LINK}</xdr:graphicFrame>')
        pic = (f'<xdr:pic><xdr:nvPicPr>{label}<xdr:cNvPicPr/></xdr:nvPicPr><xdr:blipFill>'
               '<a:blip r:embed="rImage"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill>'
               f'<xdr:spPr><a:xfrm><a:off x="152400" y="304800"/><a:ext {dims}/></a:xfrm>'
               '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic>')
        pk.add(drawing, f'<xdr:wsDr xmlns:xdr="{D}" {DRAW_NS}><xdr:oneCellAnchor>'
               '<xdr:from><xdr:col>0</xdr:col><xdr:colOff>152400</xdr:colOff><xdr:row>1</xdr:row>'
               f'<xdr:rowOff>76200</xdr:rowOff></xdr:from><xdr:ext {dims}/>'
               f'<mc:AlternateContent><mc:Choice Requires="we">{graphic}</mc:Choice>'
               f'<mc:Fallback>{pic}</mc:Fallback></mc:AlternateContent><xdr:clientData/>'
               '</xdr:oneCellAnchor></xdr:wsDr>', DOC+"drawing+xml")
        pk.rels(drawing, *pk.add_html("xl",i,page,png))
    pk.add("xl/workbook.xml", f'<workbook xmlns="{S}" xmlns:r="{REL}"><bookViews>'
           f'<workbookView activeTab="0"/></bookViews><sheets>{"".join(sheets)}</sheets></workbook>',
           DOC+"spreadsheetml.sheet.main+xml")
    pk.rels("xl/workbook.xml",*links)
    pk.save(out)


def word(pages, out, width=608, height=342):
    """Inline DrawingML. A Word HTML import (altChunk) has different behavior."""
    if not pages or not 1 <= width <= 624 or not 1 <= height <= 810:
        raise ValueError("Provide HTML and dimensions that fit the printable Word page")
    wns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    wp = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
    pic = "http://schemas.openxmlformats.org/drawingml/2006/picture"
    pk = Package()
    pk.rels("", ("rDoc","officeDocument","word/document.xml"))
    links = [("rSetup","settings","settings.xml")]
    pk.add("word/settings.xml", f'<w:settings xmlns:w="{wns}"><w:compat>'
           '<w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/>'
           '</w:compat></w:settings>',DOC+"wordprocessingml.settings+xml")
    body = ""
    for i,(page, png) in enumerate(pages,1):
        for rid,kind,dest in pk.add_html("word", i, page, png):
            links.append((rid+str(i), kind, dest.removeprefix("../")))
        dims = f'cx="{width*9525}" cy="{height*9525}"'
        def inline(graphic):
            return (f'<w:drawing><wp:inline><wp:extent {dims}/><wp:docPr id="{i}" name="Interactive HTML {i}"/>'
                    '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
                    f'{graphic}</wp:inline></w:drawing>')
        link = LINK.replace('"rBlock"', f'"rBlock{i}"')
        picture = (f'<a:graphic><a:graphicData uri="{pic}"><pic:pic><pic:nvPicPr>'
                   f'<pic:cNvPr id="0" name="Static preview {i}"/><pic:cNvPicPr/></pic:nvPicPr>'
                   f'<pic:blipFill><a:blip r:embed="rImage{i}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                   f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext {dims}/></a:xfrm>'
                   '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>')
        br = '<w:pageBreakBefore/>' if i>1 else ''
        body += (f'<w:p><w:pPr>{br}<w:jc w:val="center"/></w:pPr><w:r><mc:AlternateContent>'
                 f'<mc:Choice Requires="we">{inline(link)}</mc:Choice><mc:Fallback>{inline(picture)}'
                 '</mc:Fallback></mc:AlternateContent></w:r></w:p>')
    pk.add('word/document.xml',f'<w:document xmlns:w="{wns}" xmlns:wp="{wp}" xmlns:pic="{pic}" {DRAW_NS}>'
           f'<w:body>{body}<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
           '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
           '</w:sectPr></w:body></w:document>',DOC+"wordprocessingml.document.main+xml")
    pk.rels("word/document.xml",*links)
    pk.save(out)
