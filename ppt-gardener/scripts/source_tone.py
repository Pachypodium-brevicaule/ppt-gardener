"""Read one slide's local colours for an interactive region without editing its theme."""
from collections import Counter
from colorsys import hls_to_rgb, rgb_to_hls
import re

from detect import A, P, _color, _family, _rels, _xml, tone
from native import relative
from package_io import ns, require
from palette import PALETTES
from quality import readable


def _font(value):
    if value and re.fullmatch(r'[\w .-]{1,80}', value) and not re.match(
            r'(?i)(?:wingdings|webdings|symbol|marlett)(?:\s|$)', value):
        return value
    return 'Malgun Gothic'


def _contrast(a, b):
    x, y = sorted(relative(bytes.fromhex(v[1:])) for v in (a, b))
    return (y + .05) / (x + .05)


def _hls(code):
    return rgb_to_hls(*(c / 255 for c in bytes.fromhex(code[1:])))


def _rgb(hue, lightness, saturation):
    return '#' + bytes(round(c * 255) for c in hls_to_rgb(hue, lightness, saturation)).hex().upper()


def _spread(code):
    rgb = bytes.fromhex(code[1:])
    return max(rgb) - min(rgb)


def _solid(parent, palette):
    """Use explicit solid colours only. Skip uncertain transparent or transformed fills."""
    code = _color(parent, palette)
    if not code:
        return
    h, l, s = _hls(code)
    for transform in parent[0]:
        val = transform.get('val', '')
        if not re.fullmatch('[0-9]{1,7}', val):
            return
        ratio = int(val) / 100000
        if transform.tag == A + 'lumMod':
            l *= ratio
        elif transform.tag == A + 'lumOff':
            l += ratio
        elif transform.tag == A + 'satMod':
            s *= ratio
        elif transform.tag != A + 'alpha' or ratio != 1:
            return
        l, s = min(l, 1), min(s, 1)
    return _rgb(h, l, s)


def _context(parts, path, shapes):
    # Reuse the parsed slide when available. Resolve only its own relationship chain.
    root = shapes[0]['node'].getroottree().getroot() if shapes else None
    pages = [root if root is not None and root.tag == P+'sld' else _xml(parts, path)]
    for kind in ('slideLayout', 'slideMaster', 'theme'):
        path = next((p for k, p in _rels(parts, path).values() if k == kind), '')
        if not path:
            break
        if kind != 'theme':
            pages.append(_xml(parts, path))
    theme = _xml(parts, path or 'ppt/theme/theme1.xml')
    palette = dict(dk1='#222628', lt1='#FFFFFF', accent1='#415967')
    scheme = theme.find('.//' + A + 'clrScheme')
    if scheme is not None:
        for slot in scheme:
            code = _solid(slot, palette)
            if code:
                palette[slot.tag.split('}')[-1]] = code
    aliases = dict(tx1='dk1', bg1='lt1', tx2='dk2', bg2='lt2')
    for page in reversed(pages):
        for node in page.iter(P+'clrMap', A+'overrideClrMapping'):
            aliases.update(node.attrib)
    palette.update({k: palette[v] for k, v in aliases.items() if v in palette})
    base = palette['bg1']
    for page in pages:
        bg = page.find('p:cSld/p:bg', ns)
        if bg is not None:
            base = (_solid(bg.find('p:bgPr/a:solidFill', ns), palette)
                    or _solid(bg.find('p:bgRef', ns), palette) or base)
            break
    minor = theme.find('.//' + A + 'minorFont')
    return palette, base, _family(minor) if minor is not None else None


def _surface(code):
    h, l, s = _hls(code)
    if _spread(code) <= 18 and (l >= .925 or l <= .20):
        return code
    # Keep the hue and light/dark direction without a saturated block of colour.
    return _rgb(h, .155 if relative(bytes.fromhex(code[1:])) < .18 else .974, min(s, .18))


def _bounds(sources):
    boxes = [s['box'] for s in sources if s.get('box')]
    if boxes:
        x, y = [min(b[i] for b in boxes) for i in (0, 1)]
        return [x, y, max(b[0]+b[2] for b in boxes)-x, max(b[1]+b[3] for b in boxes)-y]


def _near(box, target):
    if not box or not target:
        return False
    overlap = [min(box[i]+box[i+2], target[i]+target[i+2])-max(box[i], target[i]) for i in (0, 1)]
    return (all(overlap[i] >= -.14*target[i+2] for i in (0, 1)) and
            any(overlap[i] >= .35*target[i+2] for i in (0, 1)))


def adapt(parts, path, shapes, region, style):
    """Produce paper, ink, accent, font and style for a source-bound region."""
    require(style in ('auto', 'paper', 'ink'), 'Unknown source style')
    if style in PALETTES:
        fixed = tone(parts, path, shapes)
        fixed.update(style=style, font=_font(fixed['font']))
        return readable(fixed, region)

    palette, base, default_font = _context(parts, path, shapes)
    ids = set(region.get('source_ids') or region.get('focus') or region.get('ids') or [])
    visible = [s for s in shapes if s.get('unsafe') != 'hidden' and not s['node'].xpath(
        './*/p:cNvPr[@hidden="1" or @hidden="true"]', namespaces=ns)]
    sources = [s for s in visible if s.get('id') in ids]
    rect = region.get('box') or region.get('rect') or _bounds(sources)
    fonts, inks, candidates = Counter(), Counter(), {}

    def cue(code, weight):
        if code and _spread(code) >= 24:
            best, hits = candidates.get(code, (0, 0))
            candidates[code] = (weight, 1) if weight > best else (best, hits + int(weight == best))

    raw = region.get('header_color')
    if isinstance(raw, str) and re.fullmatch('#[0-9a-fA-F]{6}', raw):
        cue(raw.upper(), 10)
    behind = True
    for shape in visible:
        node = shape['node']
        local = shape.get('id') in ids
        near = _near(shape.get('box'), rect)
        title = bool(node.xpath('./p:nvSpPr/p:nvPr/p:ph[@type="title" or @type="ctrTitle"]', namespaces=ns))
        short = 0 < len(shape.get('text', '')) < 110
        fill = _solid(node.find('p:spPr/a:solidFill', ns), palette)
        if (behind and rect and fill and shape.get('box') and
                (not shape.get('text') or local) and
                all(shape['box'][j] <= rect[j] + 1 and
                    shape['box'][j] + shape['box'][j+2] >= rect[j] + rect[j+2] - 1 for j in (0,1))):
            base = fill
        if local:
            behind = False
            for header in node.findall('.//a:tbl/a:tr[1]/a:tc/a:tcPr/a:solidFill', ns):
                cue(_solid(header, palette), 10)
        cue(fill, 8 if title else 7 if local else 6 if near else 4 if short else 2)
        for run in node.iter(A+'rPr', A+'defRPr'):
            family = _family(run)
            if family and family == _font(family):
                fonts[family] += (6 if local else 1) * (3 if run.tag == A+'rPr' else 1)
            code = _solid(run.find(A+'solidFill'), palette)
            if code:
                if _spread(code) <= 32:
                    inks[code] += 5 if local else 1
                elif local or short or title:
                    cue(code, 9 if title else 8 if short and near else 7 if short else 3)

    paper = _surface(base)
    ink = next((c for c, _ in inks.most_common() if _contrast(c, paper) >= 7), None)
    if not ink:
        ink = '#F3F2EF' if _contrast('#F3F2EF', paper) >= 7 else '#222628'
    accent = max(candidates, key=candidates.get) if candidates else palette['accent1']
    font = fonts.most_common(1)[0][0] if fonts else _font(default_font)
    colors = readable(dict(ink=ink, paper=paper, accent=accent, font=font, style=style), {})
    # Keep an already muted source swatch exact if it remains legible on the new panel.
    colors.update(paper=paper, ink=ink)
    if _hls(accent)[2] <= .225 and _contrast(accent, paper) >= 4.5:
        colors['accent'] = accent
    if _contrast(colors['accent'], paper) < 4.5:
        from matrix import accent_for
        colors['accent'] = accent_for(colors['accent'], paper).upper()
    return colors
