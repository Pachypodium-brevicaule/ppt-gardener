"""Measure decoded XML attribute values in UTF-16 code units. No Office needed."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from office_block import WE

REFERENCE_UNITS = 5_242_880  # Empirical comparison point. Not an Office specification.
MARKER = "<!--OFFICE1575-->"
STATS_MARKER = "<!--OFFICE1575-STATS-->"
START = '<div hidden id="office1575-data">'
END = "</div>"
JS = Path(__file__).with_name("codec1575.js")


def units(text):
    return len(text.encode("utf-16-le"))//2


def _add_metrics(page: str, raw_size: int, encoded_size: int) -> str:
    """Include the metrics script itself in both final length measurements."""
    # The marker is plain ASCII with no JSON escapes. Measure the large page
    # once, then iterate only over the short, self-referential ASCII script.
    base_bytes = len(page.encode("utf-8")) - len(STATS_MARKER)
    base_units = units(json.dumps(page, ensure_ascii=False)) - len(STATS_MARKER)
    sizes = (base_bytes, base_units)
    for _ in range(8):
        fields = {
            "raw_bytes": raw_size,
            "encoded_units": encoded_size,
            "base64_units": 4 * ((raw_size + 2) // 3),
            "html_utf8_bytes": sizes[0],
            "property_utf16_units": sizes[1],
        }
        data = json.dumps(fields, separators=(",", ":"))
        script = '<script type="application/json" id="office1575-metrics">' + data + '</script>'
        # Subtract the outer quotes of the JSON string for this fragment.
        updated = (base_bytes + len(script), base_units + len(json.dumps(script)) - 2)
        if updated == sizes:
            return page.replace(STATS_MARKER, script)
        sizes = updated
    raise RuntimeError("Embedded size metrics did not converge")


def attach(html: str, raw: bytes) -> str:
    from codec1575 import encode, decode
    if html.count(MARKER)!=1 or "office1575-data" in html:
        raise ValueError("Place exactly one <!--OFFICE1575--> in the body before your scripts")
    stats_count = html.count(STATS_MARKER)
    if stats_count > 1:
        raise ValueError("Place at most one <!--OFFICE1575-STATS--> in the page")
    encoded=encode(raw)
    if decode(encoded)!=raw:
        raise ValueError("Source comparison failed")
    library=JS.read_text("utf-8")
    if re.search(r"</script\b",library,re.I):
        raise ValueError("Unexpected script terminator in library")
    block=START+encoded+END+"\n<script>\n"+library+"\n</script>"
    page = html.replace(MARKER,block)
    # O1575 uses BMP characters exclusively, including its ASCII header.
    return _add_metrics(page, len(raw), len(encoded)) if stats_count else page


def measure(value: str, *, expected_raw=None, reference=REFERENCE_UNITS) -> dict:
    """Input is the XML-parsed contentBlockHtml JSON string before JSON decoding."""
    if type(reference) is not int or reference<0:
        raise ValueError("Expected a non-negative reference length")
    html=json.loads(value)
    if not isinstance(html,str):
        raise ValueError("Expected one HTML string")
    length=units(value)
    result={"html_utf8_bytes":len(html.encode("utf-8")), "html_utf16_units":units(html),
            "property_code_points":len(value),"property_utf16_units":length,
            "reference_units_only":reference, "reference_minus_actual":reference-length,
            "official_limit":False}
    if START in html:
        from codec1575 import decode, body_units, encoded_units
        if html.count(START)!=1:
            raise ValueError("Ambiguous binary block")
        text,separator,_=html.partition(START)[2].partition(END)
        if not separator:
            raise ValueError("Unclosed binary block")
        raw=decode(text)
        if expected_raw is not None and raw!=expected_raw:
            raise ValueError("Original binary mismatch")
        canonical=encoded_units(len(raw))
        result["binary"]={"format":"O1575:2","bytes":len(raw),"body_units":body_units(len(raw)),
            "encoded_units":units(text),"canonical_units":canonical,
            "base64_units":4*((len(raw)+2)//3),"crc32":"ok",
            "sha256":hashlib.sha256(raw).hexdigest(),
            "original_match":True if expected_raw is not None else None}
    elif expected_raw is not None:
        raise ValueError("Missing expected binary block")
    return result


def inspect(path: Path, *, reference=REFERENCE_UNITS, expected_raw=None):
    path=Path(path)
    if path.suffix.lower() in (".html",".htm"):
        value=json.dumps(path.read_bytes().decode("utf-8-sig"),ensure_ascii=False)
        return [{"part":"projected from standalone HTML",
                 **measure(value,reference=reference,expected_raw=expected_raw)}]
    rows=[]
    with ZipFile(path) as z:
        for part in sorted(z.namelist()):
            if not re.fullmatch(r"(ppt|xl|word)/webextensions/webextension\d+\.xml",part):
                continue
            xml=z.read(part)
            if b"<!doctype" in xml.lower():
                raise ValueError("Unexpected DOCTYPE")
            root=ET.fromstring(xml)
            for prop in root.iter(f"{{{WE}}}property"):
                if prop.get("name")=="contentBlockHtml":
                    rows.append({"part":part,**measure(prop.get("value",""),reference=reference,
                                                       expected_raw=expected_raw)})
    if not rows:
        raise ValueError("No contentBlockHtml found")
    return rows


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--reference",type=int,default=REFERENCE_UNITS,
                   help="Optional comparison point in UTF-16 code units, not an official limit")
    p.add_argument("--original",type=Path,help="Compare a single binary source with the embedded data")
    a=p.parse_args(argv)
    try:
        raw=a.original.read_bytes() if a.original else None
        print(json.dumps(inspect(a.file,reference=a.reference,expected_raw=raw),indent=2))
    except (OSError,ET.ParseError,ValueError,BadZipFile,RuntimeError,KeyError) as ex:
        print(f"Error: {ex}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())

