"""Conservative, read-only discovery of picture grids and annotated yearly series."""
from collections import Counter
from decimal import Decimal, InvalidOperation
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError
from math import isfinite
import posixpath
import re
from urllib.parse import unquote

from lxml import etree as ET


A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"


def _xml(parts, part):
    if part in parts:
        try:
            return ET.fromstring(parts[part], ET.XMLParser(resolve_entities=False, no_network=True))
        except ET.XMLSyntaxError:
            pass
    return ET.Element("missing")


def _rels(parts, path):
    folder, name = posixpath.split(path)
    root = _xml(parts, posixpath.join(folder, "_rels", name + ".rels"))
    result = {}
    for rel in root:
        if rel.get("TargetMode", "Internal") != "Internal":
            continue
        target = posixpath.normpath(posixpath.join(folder, rel.get("Target", ""))).lstrip("/")
        if target not in parts:
            target = unquote(target)
        if target in parts and rel.get("Id"):
            result[rel.get("Id")] = (rel.get("Type", "").split("/")[-1], target)
    return result


def _part(links, node, attribute, kind):
    if node is not None:
        rel_type, path = links.get(node.get(R + attribute), ("", ""))
        if rel_type == kind:
            return path


def _usable(s):
    return not s.get("unsafe") and s["box"] and min(s["box"][2:]) > 0


def _picture(s, links):
    node = s["node"]
    part = _part(links, node.find(P + "blipFill/" + A + "blip"), "embed", "image")
    if not part or not part.lower().endswith((".png", ".jpeg", ".jpg", ".webp")):
        return
    info = node.find(P + "nvPicPr/" + P + "cNvPr")
    if info is None:
        return
    candidates = [info.get("descr", ""), info.get("title", ""), s["name"]]
    if re.search(r"logo|로고|워터마크|watermark|아이콘|\bicon\b", " ".join(candidates + [part]), re.I):
        return
    label = ""
    for value in candidates:
        value = value.strip()
        if value and not re.fullmatch(r"(?:picture|image|photo|그림|사진|이미지)\s*[_ -]?\d*|.*\.(?:png|jpe?g|webp)", value, re.I):
            label = value
            break
    return {"id": s["id"], "label": label, "part": part}


def _adjacent(a, b):
    x, y, w, h = a
    X, Y, W, H = b
    if abs(w - W) > min(w, W) * .09 or abs(h - H) > min(h, H) * .09:
        return False
    dx, dy = abs(x - X) / ((w + W) / 2), abs(y - Y) / ((h + H) / 2)
    return (dx < .09 and .97 <= dy <= 1.50) or (dy < .09 and .97 <= dx <= 1.50)


def _grid_order(group, boxes):
    rows = []
    for ident in sorted(group, key=lambda i: boxes[i][1]):
        x, y, w, h = boxes[ident]
        if not rows or y - boxes[rows[-1][0]][1] > h * .09:
            rows.append([])
        rows[-1].append(ident)
    cols = len(rows[0])
    if len(rows) < 2 or cols < 2 or any(len(row) != cols for row in rows):
        return
    for row in rows:
        row.sort(key=lambda i: boxes[i][0])
    x, y, w, h = boxes[rows[0][0]]
    dx = (boxes[rows[0][-1]][0] - x) / (cols - 1)
    dy = (boxes[rows[-1][0]][1] - y) / (len(rows) - 1)
    for r, row in enumerate(rows):
        for c, ident in enumerate(row):
            X, Y, W, H = boxes[ident]
            if max(abs(X - x - c*dx)/w, abs(Y - y - r*dy)/h, abs(W/w-1), abs(H/h-1)) > .09:
                return
    return [i for row in rows for i in row], len(rows), cols


def _galleries(shapes, links):
    items, boxes = {}, {}
    for s in shapes:
        if s["kind"] == "pic" and _usable(s):
            item = _picture(s, links)
            if item:
                items[s["id"]], boxes[s["id"]] = item, s["box"]
    remaining = set(items)
    while remaining:
        group = [min(remaining)]
        remaining.remove(group[0])
        for ident in group:
            nearby = [i for i in remaining if _adjacent(boxes[i], boxes[ident])]
            remaining.difference_update(nearby)
            group.extend(nearby)
        ordered = _grid_order(group, boxes)
        if not ordered:
            continue
        ids, rows, cols = ordered
        if len({items[i]["part"] for i in ids}) < 2:
            continue
        yield {"kind": "gallery", "ids": ids, "items": [items[i] for i in ids],
               "reason": f"같은 크기의 그림 {len(ids)}개가 {rows}행 {cols}열로 정렬돼 있습니다."}


_YEAR = re.compile(r"((?:19|20)\d\d)(?:년)?")
_HEADER = re.compile(r"^((?:19|20)\d\d)(?:\s*년)?(?:\s+|[.:：|·—–-])[\s.:：|·—–-]*(\S.*)$")
_UNIT = r"(?:백만|십억|만|천|억|조|천만|천억)?\s*(?:원|달러|명|대|개|건|톤|곳|회|주|가구|시간|km|kg|kWh|MW|USD|KRW|%)"
_SUFFIX = re.compile(r"\s*[\[(（]\s*(?:단위\s*[:：]?\s*)?(" + _UNIT + r")\s*[\])）]\s*$", re.I)
_DECLARED = re.compile(r"(?:단위|units?)\s*[:：]?\s*(" + _UNIT + r")(?!\w)", re.I)


def _metric(chart, series, shapes):
    titles = []
    for node in chart.iter(C + "title"):
        titles.append("".join(t.text or "" for t in node.iter() if t.tag in (A + "t", C + "v")).strip())
    titles.extend(v.text.strip() for v in series.findall(C + "tx//" + C + "v") if v.text)
    name = next((title for title in titles if title and not re.fullmatch(_UNIT, title)), "")
    units = set()
    for title in titles:
        match = _SUFFIX.search(title) or _DECLARED.search(title)
        if match:
            units.add(match[1].strip())
        elif re.fullmatch(_UNIT, title):
            units.add(title)
    for s in shapes:
        units.update(m[1].strip() for m in _DECLARED.finditer(s["text"]))
    return _SUFFIX.sub("", name).strip(), next(iter(units)) if len(units) == 1 else ""


def _points(series, tag):
    node = series.find(C + tag)
    if node is None:
        return []
    data = {}
    for pt in node.iter(C + "pt"):
        index = int(pt.get("idx", "-1"))
        if index in data or index < 0:
            return []
        data[index] = (pt.findtext(C + "v") or "").strip()
    count = node.find(".//" + C + "ptCount")
    if count is not None and int(count.get("val", "-1")) != len(data):
        return []
    return [data[i] for i in range(len(data))] if sorted(data) == list(range(len(data))) else []


def _notes(text):
    entries = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        header = _HEADER.match(line)
        if header:
            entries.append([header[1], header[2], []])
        elif entries:
            entries[-1][2].append(line)
        else:
            return []
    if any(not lines for _, _, lines in entries):
        return []
    return [(year, heading, "\n".join(lines)) for year, heading, lines in entries]


X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RANGE = re.compile(r"(?:'((?:[^']|'')+)'|([^!'\[\]]+))!\$?([A-Z]{1,3})\$?(\d{1,7})(?::\$?([A-Z]{1,3})\$?(\d{1,7}))?")
_PLAIN = re.compile(r"General|(?:#,##)?[0#]+(?:\.[0#]+)?", re.I)


def _workbook(blob):
    """Read small internal XLSX files only. No formula evaluation or external access."""
    with ZipFile(BytesIO(blob)) as archive:
        entries = archive.infolist()
        if (len(entries) > 512 or len(set(archive.namelist())) != len(entries)
                or sum(e.file_size for e in entries) > 16 * 1024**2):
            return {}
        book = {e.filename: archive.read(e) for e in entries if e.filename.endswith((".xml", ".rels"))}
    if any(b"<!doctype" in b.lower() for b in book.values()):
        return {}
    for path in book:
        if path.endswith(".rels") and any(rel.get("TargetMode") == "External" for rel in _xml(book, path)):
            return {}
    return book


def _cell(cell, strings, styles):
    if cell is None or cell.find(X + "f") is not None:
        return
    kind = cell.get("t", "n")
    value = cell.findtext(X + "v", "")
    if kind == "s" and value.isdigit():
        return strings[int(value)]
    if kind == "inlineStr":
        return "".join(n.text or "" for n in cell.iter(X + "t"))
    if kind == "n":
        idx = int(cell.get("s", "0"))
        if idx >= 0 and styles[idx]:
            return Decimal(value)


def _matches_book(book, refs):
    """Compare every cached point, including the series name, to simple vertical ranges."""
    path = "xl/workbook.xml"
    links = _rels(book, path)
    sheets = {s.get("name"): _part(links, s, "id", "worksheet")
              for s in _xml(book, path).iter(X + "sheet") if s.get("state", "visible") == "visible"}
    def auxiliary(kind):
        return _xml(book, next((p for k, p in links.values() if k == kind), None))

    strings = ["".join(t.text or "" for t in s.iter(X + "t")) for s in auxiliary("sharedStrings").iter(X + "si")]
    style = auxiliary("styles")
    plain = {"0", "1", "2", "3", "4"}
    plain.update(n.get("numFmtId") for n in style.iter(X + "numFmt")
                 if _PLAIN.fullmatch(n.get("formatCode", "")))
    styles = [n.get("numFmtId", "0") in plain for n in style.findall(X + "cellXfs/" + X + "xf")] or [True]
    loaded = {}
    for ref in refs:
        match = _RANGE.fullmatch(ref.findtext(C + "f", "").strip())
        if not match:
            return False
        quoted, bare, col, start, last_col, stop = match.groups()
        sheet = sheets.get((quoted or bare).replace("''", "'"))
        if not sheet or last_col not in (None, col):
            return False
        if sheet not in loaded:
            rows = _xml(book, sheet).iter(X + "row")
            loaded[sheet] = {c.get("r"): c for row in rows if row.get("hidden") not in ("1", "true")
                             for c in row.findall(X + "c")}
        cached = _points(ref.getparent(), ET.QName(ref).localname)
        if not cached or len(cached) != int(stop or start) - int(start) + 1:
            return False
        for offset, expected in enumerate(cached):
            cell = loaded[sheet].get(col + str(int(start) + offset))
            actual = _cell(cell, strings, styles)
            if ref.tag == C + "numRef":
                if not isinstance(actual, Decimal) or actual != Decimal(expected):
                    return False
            elif str(actual) != expected or actual is None:
                return False
    return True


def _supported(parts, path, chart, series):
    """Avoid reinterpreting chart semantics or freezing an unverified cache."""
    if series.getparent().tag not in (C + "barChart", C + "lineChart"):
        return False
    if any(chart.find(".//" + C + tag) is not None for tag in
           ("dispUnits", "logBase", "trendline", "errBars", "pivotSource", "multiLvlStrRef")):
        return False
    if any(g.get("val") == "percentStacked" for g in chart.iter(C + "grouping")):
        return False
    for fmt in chart.iter(C + "formatCode", C + "numFmt"):
        if not _PLAIN.fullmatch(fmt.get("formatCode", fmt.text or "").strip()):
            return False
    folder, name = posixpath.split(path)
    rels = _xml(parts, posixpath.join(folder, "_rels", name + ".rels"))
    if any(r.get("TargetMode") == "External" for r in rels):
        return False
    refs = list(chart.iter(C + "numRef", C + "strRef"))
    source = chart.findall(C + "externalData")
    if not refs:
        return not source
    if len(source) != 1:
        return False
    target = _part(_rels(parts, path), source[0], "id", "package")
    if not target or not target.lower().endswith(".xlsx"):
        return False
    try:
        return _matches_book(_workbook(parts[target]), refs)
    except (BadZipFile, IndexError, ValueError, InvalidOperation, RuntimeError, OSError, ZlibError):
        return False


def _years(parts, shapes, links):
    charts = [(s, s["node"].find(".//" + C + "chart")) for s in shapes if s["kind"] == "graphicFrame"]
    charts = [(s, ref) for s, ref in charts if ref is not None]
    if len(charts) != 1 or not _usable(charts[0][0]):
        return
    shape, ref = charts[0]
    path = _part(links, ref, "id", "chart")
    chart = _xml(parts, path)
    series = chart.findall(".//" + C + "plotArea/*/" + C + "ser")
    if len(series) != 1 or not _supported(parts, path, chart, series[0]):
        return
    try:
        cats = _points(series[0], "cat")
        values = [float(v) for v in _points(series[0], "val")]
    except (ValueError, OverflowError):
        return
    if len(cats) < 2 or len(cats) != len(values) or not all(map(isfinite, values)):
        return
    if not all(_YEAR.fullmatch(c) for c in cats):
        return
    years = [c[:4] for c in cats]
    if len(set(years)) != len(years):
        return
    notes = {}
    for s in shapes:
        if s["kind"] != "sp":
            continue
        records = _notes(s["text"])
        if not records or not any(year in years for year, _, _ in records):
            continue
        if not _usable(s):
            return
        for year, heading, detail in records:
            if year not in years or year in notes:
                return
            notes[year] = (s["id"], heading, detail)
    if set(notes) != set(years):
        return
    title, unit = _metric(chart, series[0], shapes)
    if not unit or unit == "%":
        return
    items = [{"year": year, "value": int(value) if value.is_integer() else value,
              "heading": notes[year][1], "detail": notes[year][2]}
             for year, value in zip(years, values)]
    ids = [shape["id"], *dict.fromkeys(notes[y][0] for y in years)]
    return {"kind": "years", "ids": ids, "items": items, "title": title, "unit": unit,
            "reason": f"차트의 연도 {len(years)}개가 설명의 연도와 각각 일치합니다."}


def detect(parts, path, shapes):
    """Suggest only complete groups. Shape IDs are local to this slide."""
    links = _rels(parts, path)
    result = list(_galleries(shapes, links))
    annual = _years(parts, shapes, links)
    if annual:
        result.append(annual)
    return result


def _color(fill, palette):
    if fill is None:
        return
    for color in fill:
        if color.tag == A + "schemeClr":
            return palette.get(color.get("val"))
        if color.tag in (A + "srgbClr", A + "sysClr"):
            raw = color.get("lastClr" if color.tag == A + "sysClr" else "val", "")
            if re.fullmatch("[0-9A-Fa-f]{6}", raw):
                return "#" + raw.upper()


def _family(style):
    for slot in ("ea", "latin"):
        node = style.find(A + slot)
        if node is not None:
            face = node.get("typeface", "").strip()
            if face and not face.startswith("+"):
                return face


def _rank(counts, default):
    return counts.most_common(1)[0][0] if counts else default


def tone(parts, path, shapes):
    """Read the slide's own layout, master, theme and explicit text emphasis."""
    pages = [_xml(parts, path)]
    for kind in ("slideLayout", "slideMaster", "theme"):
        path = next((p for k, p in _rels(parts, path).values() if k == kind), "")
        if kind == "theme":
            theme = _xml(parts, path or "ppt/theme/theme1.xml")
        elif path:
            pages.append(_xml(parts, path))
    palette = {"dk1": "#142536", "lt1": "#FFFFFF", "accent1": "#2168A1"}
    scheme = theme.find(".//" + A + "clrScheme")
    if scheme is not None:
        for slot in scheme:
            code = _color(slot, palette)
            if code:
                palette[ET.QName(slot).localname] = code
    aliases = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}
    for page in reversed(pages):
        for node in page.iter(P + "clrMap", A + "overrideClrMapping"):
            aliases.update(node.attrib)
    palette.update({k: palette[v] for k, v in aliases.items() if v in palette})
    paper = palette["bg1"]
    for page in pages:
        bg = _color(page.find(".//" + P + "bg/" + P + "bgPr/" + A + "solidFill"), palette)
        if bg:
            paper = bg
            break
    minor = theme.find(".//" + A + "minorFont")
    fallback = (_family(minor) if minor is not None else None) or "Malgun Gothic"
    fonts, accents, inks = Counter(), Counter(), Counter()
    for s in shapes:
        for run in s["node"].iter(A + "rPr", A + "defRPr"):
            weight = 3 if run.tag == A + "rPr" else 1
            family = _family(run)
            if family:
                fonts[family] += weight
            code = _color(run.find(A + "solidFill"), palette)
            if not code or code == paper:
                continue
            rgb = bytes.fromhex(code[1:])
            if code == palette["accent1"] or (code not in (palette["tx1"], palette.get("tx2")) and max(rgb)-min(rgb) > 68):
                accents[code] += weight
            elif code == palette["tx1"] or run.get("b") in ("1", "true"):
                inks[code] += weight
    return {"accent": _rank(accents, palette["accent1"]), "ink": _rank(inks, palette["tx1"]),
            "paper": paper, "font": _rank(fonts, fallback)}
