"""Optional presentation focus for a single, flat list of explicit bullets."""
from html import escape
from palette import muted
import re

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_RGB = re.compile("#[0-9a-fA-F]{6}")
_NOTE = re.compile(r"^(?:[*†※]|주석|출처|각주|참고문헌|주\s*\d*\s*[:：]|(?:sources?|notes?|references?)\b)", re.I)


def _items(body):
    rows = body.findall(A + "p")
    if not 3 <= len(rows) <= 6:
        return []
    if any(body.find(".//" + A + t) is not None for t in
           ("buBlip", "buAutoNum", "blip", "hlinkClick", "hlinkMouseOver", "gradFill",
            "pattFill", "highlight", "noFill", "effectLst", "ln")):
        return []
    # Ignore redundant defaults only when every run overrides the entire supported subset.
    defaults = body.findall(".//" + A + "defRPr")
    if defaults:
        allowed = {A + k for k in ("latin", "ea", "cs", "solidFill")}
        if any(set(default.attrib) - {"sz", "b", "lang", "altLang", "dirty"} or
               any(child.tag not in allowed for child in default) for default in defaults):
            return []
        for run in body.iter(A+"r"):
            props = run.find(A+"rPr")
            if (props is None or not props.get("sz") or props.get("b") is None
                    or props.find(A+"solidFill") is None):
                return []
    result, markers, sizes, colors = [], set(), set(), set()
    for row in rows:
        prop = row.find(A + "pPr")
        bullet = row.find(A + "pPr/" + A + "buChar")
        if bullet is None or prop.get("lvl", "0") != "0" or bullet.get("char") not in ("•", "●", "▪"):
            return []
        markers.add((bullet.get("char"), prop.get("marL"), prop.get("indent")))
        fragments = []
        for run in row:
            if run.tag in (A + "pPr", A + "endParaRPr"):
                continue
            if run.tag != A + "r":
                return []
            value = run.findtext(A + "t", "")
            style = run.find(A + "rPr")
            rgb, bold = "", False
            if style is not None:
                if any(style.get(k) not in (None, "0", "false", "none", "noStrike")
                       for k in ("strike", "u", "i", "baseline", "cap")):
                    return []
                if style.get("sz"):
                    sizes.add(style.get("sz"))
                bold = style.get("b") in ("1", "true")
                fill = style.find(A + "solidFill")
                if fill is not None:
                    if len(fill) != 1:
                        return []
                    c = fill[0]
                    if c.tag == A + "srgbClr" and not len(c):
                        code = "#" + c.get("val", "").upper()
                        if not _RGB.fullmatch(code):
                            return []
                        if code != "#000000":
                            rgb = code
                            colors.add(code)
                    elif c.tag != A + "schemeClr" or c.get("val") != "tx1":
                        return []
            if fragments and fragments[-1][1:] == [rgb, bold]:
                fragments[-1][0] += value
            else:
                fragments.append([value, rgb, bold])
        label = "".join(f[0] for f in fragments).strip()
        if not 12 <= len(label) <= 110 or _NOTE.match(label) or "\t" in label or "\n" in label:
            return []
        result.append(dict(label=label, fragments=fragments))
    if len(markers) != 1 or len(sizes) > 1 or len(colors) > 1:
        return []
    if colors and all(f[1] for item in result for f in item["fragments"]):
        # A single repeated body color is typography, not emphasis.
        for item in result:
            for f in item["fragments"]: f[1] = ""
    return result


def detect_focus(shapes):
    found = []
    for s in shapes:
        if s["kind"] != "sp" or s.get("unsafe") or not s.get("box"):
            continue
        body = s["node"].find(P + "txBody")
        if body is None or s["node"].find(".//" + A + "blip") is not None:
            continue
        items = _items(body)
        if not items or len(s["text"]) < 78 or len({i["label"] for i in items}) != len(items):
            continue
        w, h = s["box"][2:]
        if w >= 320 and h >= 40 * len(items):
            found.append(dict(kind="focus", ids=[s["id"]], items=items,
                              reason=f"같은 단계의 {len(items)}개 항목을 모두 표시하고 발표 중인 줄만 강조합니다."))
    return found


def _luminance(color):
    values = [x / 255 for x in bytes.fromhex(color[1:])]
    return sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4)
               for w, v in zip((.2126, .7152, .0722), values))


def _label(item, paper, soften=False):
    parts = item.get("fragments", [[item["label"], "", False]])
    if "".join(f[0] for f in parts).strip() != item["label"]:
        raise ValueError("Inconsistent list text")
    text = []
    for value, rgb, bold in parts:
        style = ""
        if rgb:
            if not _RGB.fullmatch(rgb):
                raise ValueError("Invalid text color")
            if soften: rgb = muted(rgb,_luminance(paper)<.3)
            light, dark = sorted((_luminance(rgb), _luminance(paper)), reverse=True)
            if (light + .05) / (dark + .05) >= 4.5:
                style = f' style="color:{rgb}"'
        chunk = escape(value)
        text.append(f"<strong{style}>{chunk}</strong>" if bold or rgb else chunk)
    return "".join(text)


def render_focus(region, tone):
    items, first = region["items"], region.get("initial", 0)
    ink, paper, accent = (tone[k] for k in ("ink", "paper", "accent"))
    if not all(_RGB.fullmatch(k) for k in (ink, paper, accent)):
        raise ValueError("Invalid theme colors")
    if type(first) is not int or not 0 <= first < len(items):
        raise ValueError("Invalid selected item")
    font = tone["font"] if re.fullmatch(r"[\w .-]{1,80}", tone["font"]) else "Malgun Gothic"
    lang = "ko" if any(re.search("[가-힣]", item["label"]) for item in items) else "en"
    buttons = "".join(
        f'<button type="button" data-index="{i}" aria-pressed="{str(i == first).lower()}">'
        f'<span class="index">{i+1:02}</span><span class="label">{_label(item, paper, "style" in tone)}</span></button>'
        for i, item in enumerate(items))
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body {{background:{paper};color:{ink};font-family:"{font}", "Malgun Gothic", sans-serif}}
main {{grid-template-rows:repeat({len(items)},1fr);--accent:{accent};--ink:{ink};--paper:{paper}}}
{_CSS}
</style></head><body data-active="{first}"><main>{buttons}</main><script>{_JS}</script></body></html>"""


_CSS = """
* {box-sizing:border-box;margin:0;min-width:0}
main {position:fixed;inset:0;display:grid}
button {display:grid;align-items:center;grid-template-columns:2em 1fr;gap:.45em;
  min-height:24px;padding:0 .5em;text-align:left;border:0;border-left:4px solid transparent;
  background:transparent;color:inherit;font:inherit;line-height:1.32;cursor:pointer}
button+button {border-top:1px solid color-mix(in srgb,var(--ink) 15%,var(--paper))}
button[aria-pressed=true] {border-left-color:var(--accent);
  background:color-mix(in srgb,var(--accent) 6%,var(--paper));font-weight:700}
button:hover {border-left-color:var(--accent)}
button:focus-visible {outline:2px solid var(--ink);outline-offset:-2px}
.index {font-size:max(12px,.8em);font-variant-numeric:tabular-nums;text-align:center}
.label {white-space:pre-wrap;word-break:keep-all;overflow-wrap:anywhere;letter-spacing:-.02em}
strong,.measure button {font-weight:700}
"""

_JS = """
(() => {
  const main = document.querySelector('main'), buttons = Array.from(main.querySelectorAll('button'));
  function select(i) {
    document.body.dataset.active = i;
    buttons.forEach((b,j) => b.setAttribute('aria-pressed', String(i === j)));
  }
  buttons.forEach((button,i) => button.onclick = () => select(i));
  document.addEventListener('keydown', e => {
    if (e.metaKey || e.altKey || e.ctrlKey) return;
    const i = Number(document.body.dataset.active);
    const target = {ArrowUp:i-1,ArrowLeft:i-1,ArrowDown:i+1,ArrowRight:i+1,Home:0,End:buttons.length-1}[e.key];
    if (typeof target !== 'number') return;
    e.preventDefault();
    const next = (target+buttons.length)%buttons.length;
    select(next);
    buttons[next].focus({preventScroll:true});
  });
  function fit() {
    main.classList.add('measure');
    const height = innerHeight / buttons.length;
    let best = 0;
    for (let size = Math.max(12,Math.min(32,Math.floor(height*.55))); size >= 12; --size) {
      main.style.fontSize = size+'px';
      if (buttons.every(b => b.lastChild.offsetHeight <= height-4 &&
          b.lastChild.scrollWidth <= b.lastChild.clientWidth)) {
        if (!best) best = size;
        if (size < .78*best) break;
        if (buttons.every(b => b.lastChild.offsetHeight < size*1.5)) {
          best = size;
          break;
        }
      }
    }
    main.style.fontSize = (best || 12)+'px';
    main.classList.remove('measure');
  }
  window.addEventListener('resize',fit);
  fit();
})();
"""
