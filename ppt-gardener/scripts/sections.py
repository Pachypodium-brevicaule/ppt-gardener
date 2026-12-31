"""Paginate only complete, explicitly structured text boxes."""
import json
import re
from typing import NamedTuple


_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_NOTES = re.compile(r"^(?:[*†‡※]|(?:notes?|sources?|references?|contents|agenda|footnotes?|"
                    r"주석|각주|출처|목차|참고문헌|일러두기|자료원|주\s*\d*)\b)", re.I)


class _Paragraph(NamedTuple):
    text: str
    level: int
    bullet: str
    bold: bool


def _paragraphs(node):
    body = node.find(_P + "txBody")
    if body is None:
        return []
    # Inherited numbering or a picture marker cannot be recovered from the runs.
    if any(body.find(".//" + _A + t) is not None for t in ("buAutoNum", "buBlip", "fld")):
        return []
    if body.find(_A + "lstStyle//" + _A + "buChar") is not None:
        return []
    rows = []
    for p in body.findall(_A + "p"):
        prop = p.find(_A + "pPr")
        lvl = prop.get("lvl", "0") if prop is not None else "0"
        if lvl not in ("0", "1", "2"):
            return []
        marker = p.find(_A + "pPr/" + _A + "buChar")
        bullet = marker.get("char", "") if marker is not None else ""
        font = p.find(_A + "pPr/" + _A + "buFont")
        if font is not None and font.get("typeface", "").lower() in ("wingdings", "symbol"):
            # Wingdings 0xA7 is a square bullet, not a legal section sign.
            bullet = {("wingdings", "§"): "▪", ("symbol", "·"): "•"}.get(
                (font.get("typeface").lower(), bullet))
            if bullet is None and marker is not None:
                return []
            bullet = bullet or ""
        default = p.find(_A + "pPr/" + _A + "defRPr")
        fallback = default.get("b") if default is not None else None
        text, bold = [], True
        for run in p:
            if run.tag == _A + "br":
                text.append("\n")
            elif run.tag == _A + "r":
                chunk = run.findtext(_A + "t", "")
                text.append(chunk)
                style = run.find(_A + "rPr")
                weight = style.get("b", fallback) if style is not None else fallback
                if chunk.strip() and weight not in ("1", "true"):
                    bold = False
            elif run.tag not in (_A + "pPr", _A + "endParaRPr"):
                return []
        value = "".join(text).strip()
        if value:
            rows.append(_Paragraph(value, int(lvl), bullet, bold))
    return rows


def _split(rows):
    if not rows or rows[0].level or rows[0].bullet:
        return []
    # Accept either repeated bold subheads, or repeated prompts introducing
    # explicit lists. Never apportion an unlabelled introduction or trailing note.
    bold = rows[0].bold
    items = []
    for row in rows:
        if _NOTES.match(row.text):
            return []
        if not row.level and not row.bullet:
            if row.bold and not bold:
                return []
            if row.bold == bold:
                if not 2 <= len(row.text) <= 80 or "\n" in row.text:
                    return []
                if not bold and not row.text.endswith((":", "：", "?", "？")):
                    return []
                items.append(dict(heading=row.text, detail=[]))
                continue
        if not items or (not bold and not row.bullet):
            return []
        prefix = "  " * row.level + (row.bullet + " " if row.bullet else "")
        items[-1]["detail"].append(prefix + row.text)
    if not 2 <= len(items) <= 6 or len({i["heading"] for i in items}) != len(items):
        return []
    for item in items:
        lines = item["detail"]
        item["detail"] = "\n".join(lines)
        if len(item["detail"]) < 48 or (not bold and len(lines) < 2):
            return []
    return items


def detect_sections(shapes):
    """Select one entire shape per region. Shared checks handle neighbouring objects."""
    found = []
    for shape in shapes:
        if shape["kind"] != "sp" or shape.get("unsafe") or not shape.get("box"):
            continue
        width, height = shape["box"][2:]
        if width < 340 or height < 170 or len(shape["text"]) < 200:
            continue
        items = _split(_paragraphs(shape["node"]))
        if items:
            found.append(dict(kind="sections", ids=[shape["id"]], items=items,
                              reason=f"한 텍스트 상자에 소제목 {len(items)}개와 긴 설명이 이어집니다."))
    return found


def render_sections(region, tone):
    """Put slide strings in inert JSON, never in markup, selectors or executable code."""
    colors = [tone[key] for key in ("paper", "ink", "accent")]
    if not all(re.fullmatch("#[0-9a-fA-F]{6}", color) for color in colors):
        raise ValueError("Expected RGB colors")
    start = region.get("initial", 0)
    if not isinstance(start, int) or not 0 <= start < len(region["items"]):
        raise ValueError("Invalid opening section")
    data = json.dumps(dict(items=region["items"], initial=start, font=tone["font"],columns=region.get('variant')=='columns'),
                      ensure_ascii=False, allow_nan=False)
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    language = "ko" if re.search("[가-힣]", region["items"][0]["heading"]) else "en"
    return _HTML.replace("@lang", language).replace("@paper", colors[0]).replace(
        "@ink", colors[1]).replace("@accent", colors[2]).replace("@data", data)


_HTML = r"""<!doctype html>
<html lang="@lang"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
* {box-sizing:border-box;margin:0;min-width:0}
body {background:@paper;color:@ink;font-family:sans-serif;overflow-wrap:anywhere}
main {position:fixed;inset:0;padding:clamp(8px,3.4vh,26px) clamp(10px,2.2vw,36px)}
header {display:flex;align-items:center;justify-content:space-between;gap:.6em;
        border-bottom:2px solid @accent;padding-bottom:.44em;margin-bottom:.55em}
h1 {font-size:1.32em;line-height:1.18;letter-spacing:-.015em}
nav {display:flex;gap:4px;flex:none}
button {min-height:26px;min-width:26px;padding:.3em .6em;border:0;border-radius:0;
        cursor:pointer;background:transparent;color:inherit;font:inherit;font-weight:600;
        font-size:clamp(13px,.8em,20px);font-variant-numeric:tabular-nums}
button:hover {text-decoration:underline}
button:focus-visible {outline:2px solid @ink;outline-offset:1px}
button[aria-pressed=true] {background:@ink;color:@paper}
#detail {white-space:pre-wrap;line-height:1.39;word-break:keep-all}
#detail span {display:block;text-wrap:pretty}
#detail span+span {margin-top:.36em}
.columns h1 {display:none}
.columns nav {display:flex;width:100%;gap:.35em}
.columns button {flex:1 1 0;line-height:1.25;padding:.45em .55em;font-size:.92em}
.columns header {padding-bottom:0;margin-bottom:.8em}
#detail span.quote {border-left:2px solid @accent;padding-left:.85em;margin-top:.65em;font-size:.93em}
#detail span.list {padding-left:.65em;text-indent:-.65em}
</style></head>
<body><main>
<header><h1 id="heading"></h1><nav class="live-only"></nav></header>
<p id="detail" aria-live="polite"></p>
</main>
<div hidden><script id="seed" type="application/json">@data</script></div>
<script>
(() => {
  const data = JSON.parse(document.getElementById('seed').textContent);
  const main = document.querySelector('main'), nav = document.querySelector('nav');
  const heading = document.getElementById('heading'), detail = document.getElementById('detail');
  document.body.style.fontFamily = '"' + data.font.replace(/["\\]/g,'') + '", "Malgun Gothic", sans-serif';
  if(data.columns) main.classList.add('columns');
  let current = data.initial;
  const buttons = data.items.map((item,i) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = data.columns ? item.heading : String(i+1).padStart(2,'0');
    button.dataset.index = i;
    button.setAttribute('aria-label',item.heading);
    button.title = item.heading;
    button.onclick = () => show(i);
    nav.append(button);
    return button;
  });
  function show(i) {
    current = i;
    buttons.forEach((button,j) => button.setAttribute('aria-pressed', String(i === j)));
    heading.textContent = data.items[i].heading;
    detail.replaceChildren();
    for (const line of data.items[i].detail.split('\n')) {
      const row = document.createElement('span');
      row.textContent = line;
      if (/^\s*[•▪‣●○–-]\s/.test(line)) row.className = 'list';
      if (data.columns && /^[“‘「«『"]/.test(line)) row.className='quote';
      detail.append(row);
    }
    document.body.dataset.active = i;
    // Fit the source text, including explicit line breaks, without ellipsis or scrolling.
    const ceiling = Math.min(30, innerWidth / 23, innerHeight / 13);
    for (let size = Math.max(12,Math.floor(ceiling)); size >= 12; size--) {
      main.style.fontSize = size + 'px';
      if (main.scrollHeight <= main.clientHeight && main.scrollWidth <= main.clientWidth) break;
    }
  }
  document.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const index = {ArrowLeft:current-1,ArrowRight:current+1,Home:0,End:buttons.length-1}[e.key];
    if (typeof index !== 'number') return;
    e.preventDefault();
    show((index+buttons.length)%buttons.length);
    buttons[current].focus({preventScroll:true});
  });
  window.addEventListener('resize', () => show(current));
  show(current);
})();
</script></body></html>"""
