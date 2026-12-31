"""Turn explicitly selected [requests] into bounded, offline slide interactions.

Only a user's fill action opts in. The slide supplies data, never commands, files
or executable markup. New subjects can use reviewed, agent-authored HTML.
"""
import json
from pathlib import Path
import re

from package_io import box_for, digest, geometry, ns, order, require, slide_objects, validate

WIDGETS = Path(__file__).with_name('widgets')
MARKER = re.compile(r'^\[([^\[\]]{4,500})\]$')
SIZES = (1, .7)


def suggest(prompt):
    """Only handle close matches offline. Unknown requests need agent judgment."""
    p = prompt.lower()
    if re.search(r'(?:퀴즈|문제|비교|하지\s*마|대신|않|not\b|quiz|compare|without)', p):
        return None
    if re.search(r'우주선|로켓|rocket|spaceship', p):
        return 'game' if re.search(r'게임|game', p) else None
    if (re.search(r'우주|무중력|미세중력|space station|in space|microgravity', p)
            and re.search(r'벽|앞으로|나아가|이동|움직|밀면|wall|push off|move forward|glide', p)):
        return 'push'
    return None


def scan(parts):
    paths, size = order(parts)
    slots = []
    for num, path in enumerate(paths, 1):
        root, _, shapes = slide_objects(parts, path)
        if root.get('show') in ('0', 'false'):
            continue
        for shape in shapes:
            if shape['kind'] != 'sp':
                continue
            match = MARKER.fullmatch(' '.join(shape['text'].split()))
            if not match:
                continue
            prompt = match[1].strip()
            key = f"{num}.{shape['id']}"
            item = dict(key=key, slide=num, ids=[shape['id']], box=shape['box'],
                        prompt=prompt, suggested=suggest(prompt))
            try:
                node = shape['node']
                require(not node.xpath('.//p:ph|.//a:fld|.//a:blip|.//a:buAutoNum', namespaces=ns),
                        'Use a plain ungrouped rectangle')
                box = box_for(shapes, item['ids'], size)
                require(all(abs(x-y) < .001 for x, y in zip(box, geometry(node))),
                        'The exact rectangle is unavailable')
                require(len(prompt) >= 4 and not re.fullmatch(r'[\s\d\W_]+', prompt),
                        'Missing description')
                item['box'] = box
            except ValueError as error:
                item['hold'] = str(error)
            slots.append(item)
    return slots


def filespec(plan, sha, trusted):
    if not plan:
        return {}
    data = json.loads(plan.read_text(encoding='utf-8-sig'))
    require(isinstance(data, dict) and data.get('source_sha256') == sha,
            'Source changed. Reinspect before authoring HTML.')
    blocks = data.get('blocks')
    require(isinstance(blocks, dict) and blocks, 'Expected a nonempty blocks map')
    result = {}
    for key, spec in blocks.items():
        require(isinstance(spec, dict), 'Invalid box specification')
        kind = spec.get('type')
        if kind in ('push', 'game'):
            require(set(spec) == {'type'}, 'Unexpected widget settings')
            result[key] = spec
            continue
        require(kind == 'html' and trusted, 'Use --reviewed-html only for local code you reviewed')
        require(set(spec) == {'type', 'file', 'click'}, 'Provide file and click for reviewed HTML')
        filename = spec['file']
        require(isinstance(filename, str) and re.fullmatch(r'[a-zA-Z0-9_-]+\.html', filename),
                'Use a simple HTML filename in the spec folder')
        page = plan.parent / filename
        require(page.resolve().parent == plan.parent.resolve() and page.is_file()
                and page.stat().st_size <= 5_000_000, 'Expected local reviewed HTML')
        require(isinstance(spec['click'], str) and re.fullmatch(r'#[A-Za-z][a-zA-Z0-9_-]*', spec['click']),
                'The test control must have an id')
        result[key] = dict(type=kind, click=spec['click'], source=page.read_text(encoding='utf-8-sig'))
    return result


def prepare(args, parts, sha):
    slots = scan(parts)
    specs = filespec(args.spec, sha, args.reviewed_html)
    valid = {s['key'] for s in slots}
    requested = set(args.only.split(',')) if args.only else set(specs) or valid
    require(requested and set(specs) <= requested <= valid, 'Missing or unknown [request] boxes')
    regions = []
    for slot in slots:
        key = slot['key']
        if key not in requested:
            continue
        require('hold' not in slot, key + ': ' + slot.get('hold', ''))
        spec = specs.get(key, {'type': slot['suggested']})
        name = spec['type']
        require(name, f'{key} needs an agent-authored HTML block. See references/prompt-boxes.md')
        lang = 'ko' if re.search('[가-힣]', slot['prompt']) else 'en'
        r = dict(**slot, kind='prompt', template=name, language=lang,
                 items=[{'label': slot['prompt']}], opt_in=False)
        if name == 'html':
            r['click'] = spec['click']
            r['_source'] = spec['source']
        regions.append(r)
    # Require all selected boxes to pass. Never emit a partial result.
    args.only = ','.join(r['key'] for r in regions)
    return dict(source_sha256=sha, prompt_boxes=1, regions=regions, skipped=[])


def render(r):
    name = r['template']
    if name == 'html':
        html = r.pop('_source')
        require(re.search(r'<head[\s>]', html, re.I), 'Provide an explicit HTML head')
        # Defense in depth for reviewed files. This is not a sandbox.
        policy = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
                  'script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:; '
                  'font-src data:; form-action \'none\'; base-uri \'none\'">')
        return re.sub(r'(<head\b[^>]*>)', lambda m: m[0]+policy, html, count=1, flags=re.I)
    require(name in ('game', 'push'), 'Unrecognized built-in widget')
    page = (WIDGETS / (name + '.html')).read_text(encoding='utf-8')
    if r['language'] == 'en':
        page = page.replace('lang="ko"', 'lang="en"', 1)
        if name == 'game':
            for kr, en in (
                ('달빛 항로', 'Lunar Run'),
                ('화면이나 스페이스 키를 누르면 로켓이 상승하고 놓으면 하강합니다. 운석을 피하고 황금 결정을 모으세요.',
                 'Hold the screen or spacebar to rise. Release to fall. Dodge rocks and collect crystals.'),
                ('최고 점수', 'Best'), ('점수', 'Score'), ('다시 비행', 'Fly again'),
                ('비행 종료', 'Flight over'), ('누르면 상승  ·  놓으면 하강', 'Hold to rise  ·  Release to fall'),
            ):
                page = page.replace(kr, en)
    return page


def exercise(page, r, html):
    w, h = [round(x) for x in r['box'][2:]]
    checks = []
    for scale in SIZES:
        width, height = round(w*scale), round(h*scale)
        page.set_viewport_size(dict(width=width, height=height))
        if scale != 1:
            # Re-open the exact same source so even games start from rest.
            page.goto('about:blank')
            page.set_content(html, wait_until='load')
        page.evaluate('document.fonts.ready')
        page.wait_for_timeout(90)
        require(page.evaluate('''() => {
          const d = document.documentElement
          return d.scrollWidth <= innerWidth+1 && d.scrollHeight <= innerHeight+1 &&
            [...document.querySelectorAll('button, input, select')].every(el => {
              const b = el.getBoundingClientRect()
              return !b.width || (b.x>=-1 && b.y>=-1 && b.right<=innerWidth+1 && b.bottom<=innerHeight+1)
            })
        }'''), 'Controls or document exceed the requested rectangle')
        page.mouse.move(0, 0)
        page.evaluate('document.activeElement?.blur()')
        png = page.screenshot()
        if scale == 1:
            poster = png
        selector = {'game': 'canvas', 'push': '#push'}.get(r['template'], r.get('click'))
        control = page.locator(selector)
        require(control.count() == 1, 'Expected a single test control')
        control.click(timeout=2200)
        page.mouse.move(0, 0)
        page.evaluate('document.activeElement?.blur()')
        page.wait_for_timeout(340)
        require(page.screenshot() != png, 'Test click did not change the display')
        if r['template'] == 'html':
            page.wait_for_timeout(700)
            require(page.screenshot() != png, 'Test click did not leave a visible result')
        if r['template'] == 'push':
            page.locator('#reset').click()
        checks.append([width, height])
    return poster, dict(quality='pass', scales=list(SIZES), viewports=checks,
                        states_tested=2*len(SIZES), clicked=len(SIZES))


def audit(before, after, report, assets):
    """Verify package/placement and asset identity. Never execute code during audit."""
    require(report.get('prompt_boxes') == 1 and report['mode'] == 'interactive', 'Wrong fill version')
    slots = {s['key']:s for s in scan(before) if 'hold' not in s}
    cases = report['regions']
    require(cases and len({c['key'] for c in cases}) == len(cases), 'Empty or repeated request')
    for c in cases:
        key = c['key']
        require(key in slots and c['kind'] == 'prompt' and c['web'], 'Unknown request')
        require(all(c[k] == v for k, v in slots[key].items()), 'Request or position changed')
        page = (assets / (key+'-prompt.html')).read_bytes()
        image = (assets / (key+'-prompt.png')).read_bytes()
        require(c['html_sha256'] == digest(page) and c['png_sha256'] == digest(image), 'Changed HTML or poster')
        if c['template'] != 'html':
            require(page == render(c).encode(), 'Widget does not match installed renderer')
        b = c['browser_test']
        require(b['quality'] == 'pass' and b['scales'] == list(SIZES)
                and b['states_tested'] == 2*len(SIZES) and b['clicked'] == len(SIZES),
                'Incomplete interaction checks')
    require(validate(before, after, cases) == report['package'], 'Package mismatch')
    return dict(result='pass', mode='interactive', slides=sorted({c['slide'] for c in cases}),
                objects=len(cases), recorded_browser_checks=sum(c['browser_test']['states_tested'] for c in cases))
