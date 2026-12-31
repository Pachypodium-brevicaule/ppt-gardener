"""Opt-in, all-rows-visible comparisons for a recovered record table."""
import json
import re
from decimal import Decimal
from itertools import combinations

from package_io import require
from quality import SCALES, measure

TEMPLATE = 'compare@1'


def configure(regions, keys, column):
    """Only a single, explicitly mapped table can supply a comparison metric."""
    candidates = [r for r in regions if r['kind'] == 'records' and r['key'] in keys]
    require(len(candidates) == 1, 'Comparison needs exactly one recovered records table')
    r = candidates[0]
    require(r['label_count'] == 1 and not r['paired'] and not r['title']
            and all(not any(item['underlined']) for item in r['items']),
            'Comparison needs simple records with one label column and no marked cells')
    require(type(column) is int and 2 <= column <= len(r['headers']),
            'Choose a numeric column by its 1-based table position, including the label column')
    metrics = [item['values'][column - 1] for item in r['items']]
    require(all(re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?', value)
                and len(value) <= 11 for value in metrics),
            'Comparison requires nonnegative numbers. Keep the unit in the header.')
    r.update(compare_column=column, template=TEMPLATE, initial=-1,
             reason='Keep all records visible and compare two rows on the selected metric.')


def _data(r):
    j = r['compare_column'] - 1
    header = r['headers'][j]
    ko = bool(re.search(r'[가-힣]', ''.join(r['headers'])))
    unit = re.search(r'[(（]([^()（）]+)[)）]$', header)
    suffix = ('' if ko else ' ') + unit[1] if unit else ''
    rows = [item['values'] for item in r['items']]
    values = [Decimal(row[j].replace(',', '')) for row in rows]
    maximum = max(values)
    ratios = [float(value / maximum) if maximum else 0 for value in values]
    # Work in decimal, including the source precision. Never parse display strings as JS floats.
    def delta(a, b):
        amount = format(abs(a - b), ',f') + suffix
        return ('차이 ' + amount) if ko else (amount + ' difference')
    return dict(headers=r['headers'], rows=rows, metric=j, ratios=ratios,
                diff=[[delta(a, b) for b in values] for a in values], lang='ko' if ko else 'en',
                prompts=['두 행을 선택해 비교', '한 행 더 선택'] if ko else ['Select two rows', 'Select one more'])


def render_compare(r):
    data = _data(r)
    seed = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    seed = seed.replace('<', r'\u003c').replace('>', r'\u003e').replace('&', r'\u0026')
    tone = r['tone']
    require(all(re.fullmatch(r'#[\da-fA-F]{6}', tone[k]) for k in ('paper', 'ink', 'accent')),
            'Invalid comparison palette')
    # Size the bar rail for the widest figure; narrow cells fail the geometry check.
    widest = max(len(row[data['metric']]) for row in data['rows'])
    css = (f":root{{--ink:{tone['ink']};--paper:{tone['paper']};--accent:{tone['accent']};"
           f"--row:{100 / (len(data['rows'])+1):.8f}vh;--reserve:{max(88, 51+widest*12)}rem}}")
    return (_PAGE.replace('@LANG@', data['lang']).replace('@STYLE@', css)
            .replace('@DATA@', seed))


_PAGE = r'''<!doctype html>
<html lang="@LANG@"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
@STYLE@
* {box-sizing:border-box}
html {font-size:min(.08561644vw,calc(var(--row) / 60.625)); background:var(--paper)}
body {margin:0;color:var(--ink);font:20rem/1.25 Arial,"Malgun Gothic",sans-serif;font-variant-numeric:tabular-nums}
main {position:fixed;inset:0}
table {table-layout:fixed;border-spacing:0;height:100%;width:100%;white-space:nowrap}
th,td {padding:0 14rem 0 13rem;text-align:right;vertical-align:middle;position:relative;overflow:hidden}
th:first-child {text-align:left}
thead th {background:var(--ink);color:var(--paper);font-weight:700;height:var(--row)}
thead th:first-child {width:24.5%}
thead output {position:absolute;right:14rem;top:50%;transform:translateY(-50%);font-size:16rem;
 color:color-mix(in srgb,var(--paper) 80%,var(--ink));font-weight:400}
body:not([data-selected=""]) output {font-weight:700;color:color-mix(in srgb,var(--paper) 74%,#c06d30)}
tbody tr {cursor:pointer;height:var(--row);background:var(--paper)}
tbody :is(th,td) {box-shadow:inset 0 -1rem color-mix(in srgb,var(--ink) 20%,var(--paper))}
button {padding:0;text-align:inherit;border:0;background:none;font:inherit;color:inherit;cursor:pointer;width:100%;display:block;min-height:26rem}
button:focus-visible {outline:2rem solid var(--accent);outline-offset:3rem}
.bar {position:absolute;display:block;left:19rem;height:6rem;top:calc(50% - 3rem);
 background:color-mix(in srgb,var(--accent) 75%,var(--paper));width:calc(100% - var(--reserve));transform-origin:left}
tr[aria-selected=true] {background:color-mix(in srgb,#ce8e48 22%,var(--paper));font-weight:700}
tr[aria-selected=true] th::before {content:"";position:absolute;inset:0 auto 0 0;width:6rem;background:#ac5929}
tr[aria-selected=true] .bar {background:#ac5929;height:9rem;top:calc(50% - 4.5rem)}
</style></head>
<body data-active="-1" data-selected="">
<main><table><thead><tr></tr></thead><tbody></tbody></table></main>
<div hidden><script type="application/json" id="seed">@DATA@</script></div>
<script>
(() => {
  const data=JSON.parse(document.getElementById('seed').textContent), selected=[];
  function put(parent, tag, text='') {
    const el=document.createElement(tag); el.textContent=text; parent.append(el); return el;
  }
  const head=document.querySelector('thead tr'), body=document.querySelector('tbody');
  data.headers.forEach(h=>{const th=put(head,'th'); th.scope='col'; put(th,'span',h)});
  const delta=put(head.firstChild,'output');
  delta.id='delta'; delta.setAttribute('aria-live','polite');
  const rows=data.rows.map((values,i)=>{
    const row=put(body,'tr'); row.dataset.index=i;
    const label=put(row,'th'); label.scope='row';
    const button=put(label,'button',values[0]); button.type='button'; button.dataset.index=i;
    for(let j=1;j<values.length;j++) {
      const cell=put(row,'td',values[j]);
      if(j===data.metric) {
        const bar=put(cell,'i'); bar.className='bar'; bar.setAttribute('aria-hidden','true');
        bar.style.transform='scaleX('+data.ratios[i]+')';
      }
    }
    row.addEventListener('click',()=>{
      const at=selected.indexOf(i);
      if(at<0) { if(selected.length===2)selected.shift(); selected.push(i) }
      else selected.splice(at,1);
      update();
    });
    row.addEventListener('keydown',e=>{
      if(e.altKey || e.ctrlKey || e.metaKey)return;
      if(e.key==='Escape'){selected.length=0;update();return}
      const to={ArrowUp:i-1,ArrowDown:i+1,Home:0,End:data.rows.length-1}[e.key];
      if(typeof to!=='number')return;
      e.preventDefault();rows[(to+rows.length)%rows.length].querySelector('button').focus();
    });
    return row;
  });
  function update(){
    rows.forEach((row,i)=>{
      const active=String(selected.includes(i));
      row.setAttribute('aria-selected',active);
      row.querySelector('button').setAttribute('aria-pressed',active);
    });
    document.body.dataset.selected=selected.join(',');
    document.body.dataset.active=selected.length?selected[selected.length-1]:-1;
    delta.textContent=selected.length===2?data.diff[selected[0]][selected[1]]:data.prompts[selected.length];
  }
  update();
})();
</script></body></html>'''


def tested_states(n):
    return (1 + n + n * (n - 1) // 2) * len(SCALES)


def exercise(page, r):
    """Check the complete set of singles and pairs at both standard viewport sizes."""
    data = _data(r)
    n = len(data['rows'])
    w, h = map(round, r['box'][2:])
    require(page.locator('div[hidden] > script#seed[type="application/json"]').count() == 1,
            'Missing comparison seed')
    preview = page.screenshot(animations='disabled')

    def check(indices, scale):
        actual = page.evaluate("""() => {
            const rows=[...document.querySelectorAll('tbody tr')];
            return {
              rows:rows.map(row=>[...row.cells].map(c=>c.innerText)),
              headers:[...document.querySelectorAll('thead span')].map(e=>e.innerText),
              selection:rows.filter(r=>r.getAttribute('aria-selected')==='true').map(r=>+r.dataset.index),
              active:[...document.querySelectorAll('button[aria-pressed=true]')].map(b=>+b.dataset.index),
              note:document.getElementById('delta').textContent,
              bars:[...document.querySelectorAll('.bar')].map(e=>[e.parentElement.cellIndex,e.offsetWidth,
                    e.getBoundingClientRect().width])
            };
        }""")
        note = data['diff'][indices[0]][indices[1]] if len(indices) == 2 else data['prompts'][len(indices)]
        require(actual['rows'] == data['rows'] and actual['headers'] == data['headers'],
                'Table labels or values changed')
        require(actual['selection'] == actual['active'] == indices and actual['note'] == note,
                'Comparison selection or difference changed')
        require(len(actual['bars']) == n and all(j == data['metric'] and w > 0 and abs(pixels - w * ratio) < 1
                for (j, w, pixels), ratio in zip(actual['bars'], data['ratios'])), 'Invalid bar geometry')
        measure(page, r, scale, indices[-1] if indices else -1)

    for scale in SCALES:
        page.set_viewport_size(dict(width=round(w*scale), height=round(h*scale)))
        check([], scale)
        for i in range(n):
            button = page.locator(f'button[data-index="{i}"]')
            button.click()
            check([i], scale)
            button.click()
        for i, j in combinations(range(n), 2):
            page.evaluate("""pair => {
              const rows=document.querySelectorAll('tbody tr');
              for(const index of pair)rows[index].click();
            }""", [i, j])
            check([i, j], scale)
            page.evaluate("""() => {
              for(const r of document.querySelectorAll('tr[aria-selected=true]'))r.click();
            }""")
    return preview, dict(initial_index=-1, clicked=n, viewport=[w, h], scales=list(SCALES),
                         states_tested=tested_states(n), quality='pass')
