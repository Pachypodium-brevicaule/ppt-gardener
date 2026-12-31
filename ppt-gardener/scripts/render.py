"""Self-contained HTML views for picture groups and annotated time series."""
import base64
import json
import re
from decimal import Decimal


def _image(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    else:
        raise ValueError("Gallery pictures must be PNG or JPEG")
    return "data:" + mime + ";base64," + base64.b64encode(data).decode("ascii")


def _comparison(current, prior, unit):
    """Absolute change is useful even when a growth rate would be misleading."""
    if prior is None:
        return ""
    delta = current - prior
    if not delta:
        return "전년 대비 변동 없음"
    points = {"%": "%p", "％": "%p", "퍼센트": "퍼센트포인트"}
    suffix = points.get(unit, unit)
    if suffix and suffix[0].isalpha() and suffix[0].isascii():
        suffix = " " + suffix
    change = f"{delta:+,f}"
    if "." in change:
        change = change.rstrip("0").rstrip(".")
    label = f"전년 대비 {change}{suffix}"
    if prior > 0 and unit not in points:
        rate = delta * 100 / prior
        # Avoid a spurious +0% or -0% when the change is very small.
        if abs(rate) >= Decimal("0.05"):
            label += " (" + f"{rate:+,.1f}".removesuffix(".0") + "%)"
    return label


def render(region, parts, tone):
    """Render only the selected content. Never copy markup or code from a slide."""
    if not region["items"]:
        raise ValueError("Empty region")
    language = "ko"
    if region["kind"] == "gallery":
        style, body, script = GALLERY_STYLE, GALLERY_BODY, GALLERY_JS
        if region.get('variant')=='captioned':
            from strip_photos import STYLE,BODY,JS
            style,body,script=STYLE,BODY,JS
        data = {"items": [{"label": item["label"], "src": _image(parts[item["part"]])}
                          for item in region["items"]]}
        labels = "".join(item["label"] for item in data["items"])
        if re.search(r"[A-Za-z]", labels) and not re.search(r"[가-힣]", labels):
            language = "en"
            for source, target in (("사진 모음", "Photo gallery"), ("다음 사진 보기", "Show next photo"),
                                   ("이전 사진", "Previous photo"), ("다음 사진", "Next photo"),
                                   ("사진 선택", "Select photo")):
                body = body.replace(source, target)
        initial = 0
    elif region["kind"] == "years":
        style, body, script = YEARS_STYLE, YEARS_BODY, YEARS_JS
        data = {key: region[key] for key in ("items", "title", "unit")}
        values = {int(i["year"]): Decimal(str(i["value"])) for i in data["items"]}
        data["changes"] = [_comparison(values[y], values.get(y - 1), data["unit"])
                           for y in values]
        initial = list(values).index(max(values))
    else:
        raise ValueError("Unknown region kind")
    for key in ("paper", "ink", "accent"):
        if not re.fullmatch(r"#[\da-fA-F]{6}", tone[key]):
            raise ValueError("Expected a six-digit RGB color")
    data["font"] = tone["font"]
    data["initial"] = region.get("initial", initial)
    if not isinstance(data["initial"], int) or not 0 <= data["initial"] < len(data["items"]):
        raise ValueError("Invalid opening item")
    # Script elements are raw text, including those of type application/json.
    seed = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    seed = seed.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root {{--ink:{tone['ink']}; --paper:{tone['paper']}; --accent:{tone['accent']}}}
{COMMON_STYLE}
{style}
</style></head>
<body>
{body}
<div hidden><script type="application/json" id="seed">{seed}</script></div>
<script>
(() => {{
  function start() {{
    const root = document.querySelector('main');
    if (!root || root.dataset.started) return;
    root.dataset.started = '1';
    const get = id => document.getElementById(id);
    const data = JSON.parse(get('seed').textContent);
    const items = data.items;
    document.body.style.fontFamily = '"' + data.font.replace(/["\\\\]/g, '') + '", "Malgun Gothic", sans-serif';
    let active = 0;
    const buttons = items.map((item, index) => {{
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.index = index;
      button.onclick = () => select(index);
      return button;
    }});
    {script}
    function select(index) {{
      active = (index + buttons.length) % buttons.length;
      buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === active)));
      update(items[active], active);
      document.body.dataset.active = active;
    }}
    document.addEventListener('keydown', event => {{
      if (event.altKey || event.metaKey || event.ctrlKey) return;
      const target = {{ArrowLeft: active-1, ArrowUp: active-1, ArrowRight: active+1,
                      ArrowDown: active+1, Home: 0, End: buttons.length-1}}[event.key];
      if (typeof target !== 'number') return;
      event.preventDefault();
      select(target);
      buttons[active].focus({{preventScroll:true}});
    }});
    select(data.initial);
  }}
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, {{once:true}});
  else start();
}})();
</script></body></html>"""


COMMON_STYLE = """
* {box-sizing:border-box; margin:0; min-width:0; min-height:0}
body {background:var(--paper); color:var(--ink); overflow:hidden; word-break:keep-all;
      overflow-wrap:anywhere; font-variant-numeric:tabular-nums}
main {display:grid; position:fixed; inset:0}
button {border:0; padding:0; cursor:pointer; background:transparent; color:inherit;
        font:inherit; touch-action:manipulation}
button:focus-visible {outline:2px solid var(--ink); outline-offset:-2px}
img {display:block; height:100%; width:100%; pointer-events:none}
"""


GALLERY_BODY = """
<main aria-label="사진 모음">
  <button id="stage" type="button" aria-label="다음 사진 보기"><img id="photo" alt=""></button>
  <section>
    <b id="number"></b>
    <h2 id="caption" aria-live="polite"></h2>
    <button id="prev" aria-label="이전 사진"></button>
    <button id="next" aria-label="다음 사진"></button>
  </section>
  <nav aria-label="사진 선택" id="rail"></nav>
</main>
"""

GALLERY_STYLE = """
html {font-size:min(1vw,1.53vh)}
main {grid-template-columns:1fr 10.8%; grid-template-rows:1fr 11.5%; column-gap:1.35rem}
#stage {display:block; background:var(--ink); touch-action:pan-y}
#photo {object-fit:contain}
section {display:flex; align-items:center; gap:1.2rem; padding-top:1rem}
#number {color:var(--accent); white-space:nowrap; font-size:2.62rem; margin-right:1rem}
h2 {font-size:2.85rem; flex:1; line-height:1.25; letter-spacing:-.025em; max-height:100%}
section button {height:5.7rem; width:6.5rem; flex:none; display:grid; place-items:center}
#next {border-left:1px solid color-mix(in srgb,var(--ink) 30%,var(--paper))}
section button::before {content:""; width:1.35rem; height:1.35rem; border:solid currentColor;
                        border-width:0 .34rem .34rem 0; transform:translateX(15%) rotate(135deg)}
#next::before {transform:translateX(-15%) rotate(-45deg)}
section button:hover {color:var(--paper); background:var(--ink)}
nav {grid-area:1/2/3/3; display:grid; gap:.72rem; grid-auto-rows:minmax(0,1fr)}
nav img {object-fit:cover}
nav button {position:relative}
nav button:hover::after,nav button[aria-pressed=true]::after {content:""; position:absolute; inset:0;
       border:.4rem solid var(--ink); outline:.2rem solid var(--paper); outline-offset:-.6rem}
nav button[aria-pressed=true]::before {content:""; position:absolute; left:-.8rem; width:.44rem;
       top:0; bottom:0; background:var(--accent)}
nav button:focus-visible {outline-offset:0}
@media (max-aspect-ratio: 13/10) {
  main {grid-template-columns:1fr; grid-template-rows:1fr 10% 12%; row-gap:1rem}
  nav {grid-area:3/1; grid-auto-flow:column; grid-auto-columns:minmax(0,1fr)}
  nav button[aria-pressed=true]::before {top:-.75rem; height:.4rem; width:100%; left:0}
  h2 {font-size:3.5rem}
  section button {height:8rem; width:9rem}
}
"""

GALLERY_JS = """
    const number = n => String(n).padStart(2, '0');
    items.forEach((item, index) => {
      const thumb = document.createElement('img');
      thumb.src = item.src;
      thumb.alt = '';
      const button = buttons[index];
      button.setAttribute('aria-label', (index + 1) + '. ' + item.label);
      button.append(thumb);
      get('rail').append(button);
    });
    get('prev').onclick = () => select(active - 1);
    get('next').onclick = () => select(active + 1);
    const stage = get('stage');
    let startX, swiped;
    stage.onpointerdown = event => {
      if (!event.isPrimary) return;
      startX = event.clientX;
      swiped = false;
      stage.setPointerCapture(event.pointerId);
    };
    stage.onpointerup = event => {
      if (!event.isPrimary || startX == null) return;
      const dx = event.clientX - startX;
      if (Math.abs(dx) > stage.clientWidth * .08) {
        swiped = true;
        select(active - Math.sign(dx));
      }
      startX = null;
    };
    stage.onpointercancel = () => { startX = null; };
    stage.onclick = event => {
      if (!swiped || !event.detail) select(active + 1);
    };
    const caption = get('caption');
    function fit() {
      caption.style.fontSize = '';
      for (let size = 2.7; size >= 1 && caption.scrollHeight > caption.clientHeight + 1; size -= .1)
        caption.style.fontSize = size + 'rem';
    }
    window.addEventListener('resize', fit);
    function update(item, index) {
      get('photo').src = item.src;
      get('photo').alt = item.label;
      get('number').textContent = number(index + 1) + ' / ' + number(items.length);
      caption.textContent = item.label;
      fit();
    }
"""


YEARS_BODY = """
<main>
  <section>
    <header><h2 id="title"></h2><span>막대를 눌러 연도별 설명을 보세요</span></header>
    <div id="chart" role="group" aria-labelledby="title"></div>
  </section>
  <article aria-live="polite" aria-atomic="true">
    <strong id="year"></strong>
    <div id="metric"><b id="value"></b><b id="unit"></b></div>
    <div id="change"></div>
    <h2 id="heading"></h2>
    <p id="detail"></p>
  </article>
</main>
"""

YEARS_STYLE = """
html {font-size:min(1vw,2.4vh)}
main {grid-template-columns:55% 1fr; gap:3.6rem}
section {display:grid; grid-template-rows:14% 1fr}
header {display:flex; justify-content:space-between; align-items:center; gap:1rem}
#title {font-size:2.05rem; letter-spacing:-.04em}
header span {font-size:1.44rem; color:color-mix(in srgb,var(--ink) 78%,var(--paper))}
#chart {display:flex; padding:3.8rem 0 .6rem}
#chart button {flex:1; display:grid; grid-template-rows:1fr 4.3rem; align-items:stretch;
               font-size:min(1.95rem,calc(14rem / var(--n))); font-weight:700}
#chart button:focus-visible {outline-offset:.16rem}
.plot {position:relative; width:100%}
.plot::after {content:""; position:absolute; left:0; right:0; bottom:var(--zero);
              height:1px; background:color-mix(in srgb,var(--ink) 30%,transparent)}
.bar {position:absolute; width:62%; left:19%; bottom:var(--bottom); height:var(--height);
      background:color-mix(in srgb,var(--ink) 45%,var(--paper))}
.amount {position:absolute; left:0; width:100%; bottom:var(--point); padding-bottom:.37rem}
.negative .amount {top:calc(100% - var(--point)); bottom:auto; padding-top:.37rem}
.tick {align-self:center; justify-self:center; font-size:.9em; font-weight:400; padding:.28em .5em}
button[aria-pressed=true] .bar {background:var(--accent)}
button[aria-pressed=true] .amount {color:var(--accent)}
button[aria-pressed=true] .tick {color:var(--accent); font-weight:700;
     text-decoration:underline; text-decoration-thickness:.12em; text-underline-offset:.27em}
button[aria-pressed=false]:hover .bar {background:color-mix(in srgb,var(--ink) 72%,var(--paper))}
article {padding:1.45rem 1.4rem 1rem 3.2rem; border-left:1px solid color-mix(in srgb,var(--ink) 30%,var(--paper));
         font-size:1rem; letter-spacing:-.02em}
#year {font-size:2em; font-weight:700; color:var(--ink)}
#metric {display:flex; align-items:baseline; gap:.72em; margin:.15em 0 .42em; line-height:1.12}
#value {font-size:5.8em; letter-spacing:-.035em; color:var(--accent)}
#unit {font-size:2.28em}
#change {color:var(--accent); font-size:1.7em; font-weight:700; margin-top:.35em}
#change:empty {display:none}
#heading {font-size:2.45em; letter-spacing:-.05em; margin:.78em 0 .52em; padding-top:.75em;
          border-top:1px solid color-mix(in srgb,var(--ink) 18%,transparent)}
#detail {font-size:1.84em; line-height:1.58; text-wrap:pretty}
@media (max-aspect-ratio: 13/10) {
  html {font-size:min(1.7vw,1.3vh)}
  main {grid-template-columns:1fr; grid-template-rows:47% 1fr; gap:1.5rem}
  article {padding:1.4em 1.5em; border-left:0; border-top:1px solid var(--ink)}
  #metric {display:inline-flex; margin:0 0 0 2em}
  #value {font-size:3.6em}
  #heading {margin-top:.5em}
  #detail {font-size:2.2em}
}
"""

YEARS_JS = """
    const chart = get('chart');
    const amount = n => n.toLocaleString('ko-KR', {maximumSignificantDigits:17});
    get('title').textContent = data.title + (data.unit ? ' (' + data.unit + ')' : '');
    get('unit').textContent = data.unit;
    const values = items.map(item => item.value);
    const low = Math.min(0, ...values);
    const high = Math.max(0, ...values);
    const pct = v => (v / (high - low || 1) * 100) + '%';
    chart.style.setProperty('--zero', pct(-low));
    chart.style.setProperty('--n', items.length);
    if (low < 0) chart.style.paddingBottom = '3.8rem';
    items.forEach(({year, value}, i) => {
      const button = buttons[i];
      button.setAttribute('aria-label', year + '년 ' + amount(value) + ' ' + data.unit);
      if (value < 0) button.className = 'negative';
      button.style.setProperty('--height', pct(Math.abs(value)));
      button.style.setProperty('--bottom', pct(Math.min(0, value) - low));
      button.style.setProperty('--point', pct(value - low));
      const plot = document.createElement('span');
      plot.className = 'plot';
      for (const name of ['bar', 'amount', 'tick']) {
        const node = document.createElement('span');
        node.className = name;
        if (name === 'amount') node.textContent = amount(value);
        if (name === 'tick') node.textContent = year;
        (name === 'tick' ? button : plot).append(node);
      }
      button.prepend(plot);
      chart.append(button);
    });
    const article = document.querySelector('article');
    function fit() {
      article.style.fontSize = '';
      for (let size = .96; size > .44 && article.scrollHeight > article.clientHeight; size -= .04)
        article.style.fontSize = size + 'rem';
    }
    function update(item, index) {
      get('year').textContent = item.year + '년';
      get('value').textContent = amount(item.value);
      get('change').textContent = data.changes[index];
      get('heading').textContent = item.heading;
      get('detail').textContent = item.detail;
      fit();
    }
    window.addEventListener('resize', fit);
"""
