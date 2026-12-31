"""Layout-only refinements for native text, numbered illustrations and paired figures."""

from re import fullmatch
from package_io import ns, intersect


def _geom(s, kind):
    p = s['node'].find('p:spPr/a:prstGeom', ns)
    return p is not None and p.get('prst') == kind


def _safe(s):
    if s['unsafe'] not in ('', 'crop, mask, transform or effect'):
        return False
    return not s['node'].xpath(
        './/p:cNvPr[@hidden="true" or @hidden="1"]|.//a:xfrm[@rot and @rot!="0" or @flipH="1" or @flipV="1" or @flipH="true" or @flipV="true"]'
        '|.//a:effectLst/*|.//a:effectDag|.//a:custGeom|.//a:fld',
        namespaces=ns,
    )


def _move(s, box, **props):
    return dict(id=s['id'], box=[round(x, 4) for x in box], **props)


def _fit(s, x, y, w, h):
    a, b = s['box'][2:]
    scale = min(w / a, h / b)
    return _move(s, [x + (w - a * scale) / 2, y + (h - b * scale) / 2, a * scale, b * scale])


def _numbered(shapes, W, H):
    # First associate each badge with its filled text area and its own inset image.
    badges = [
        s
        for s in shapes
        if s['kind'] == 'sp'
        and s['text'].isascii()
        and s['text'].isdigit()
        and len(s['text']) < 3
        and _geom(s, 'rect')
        and 0.75 < s['box'][2] / s['box'][3] < 1.3
        and _safe(s)
    ]
    badges.sort(key=lambda s: int(s['text']))
    if len(badges) not in (4, 6) or [int(s['text']) for s in badges] != list(range(1, len(badges) + 1)):
        return
    triples = []
    for badge in badges:
        x, y, w, h = badge['box']
        candidates = [
            s
            for s in shapes
            if s['kind'] == 'sp'
            and _safe(s)
            and _geom(s, 'rect')
            and 10 <= len(s['text']) <= 135
            and '\n' not in s['text']
            and 0 <= s['box'][0] - x < w * 0.65
            and 0 <= s['box'][1] - y < h * 0.65
            and s['node'].find('p:spPr/a:solidFill', ns) is not None
        ]
        if len(candidates) != 1:
            return
        body = candidates[0]
        x, y, w, h = body['box']
        pics = [
            s
            for s in shapes
            if s['kind'] == 'pic'
            and _safe(s)
            and x <= s['box'][0]
            and s['box'][0] + s['box'][2] <= x + w + 2
            and y <= s['box'][1]
            and s['box'][1] + s['box'][3] <= y + h + 2
        ]
        if len(pics) != 1:
            return
        triples.append((badge, body, pics[0]))
    items = sum(triples, ())
    if len(set(s['id'] for s in items)) != len(items):
        return
    left = min(s['box'][0] for s in items)
    top = min(s['box'][1] for s in items)
    width = max(s['box'][0] + s['box'][2] for s in items) - left
    height = max(s['box'][1] + s['box'][3] for s in items) - top
    gap = width * 0.022
    col = (width - gap) / 2
    rows = len(triples) // 2
    row = (height - (rows - 1) * gap * 0.8) / rows
    if col < 375 or row < 138:
        return
    side = col * 0.16
    moves = []
    for i, (badge, body, pic) in enumerate(triples):
        x, y = left + (i % 2) * (col + gap), top + (i // 2) * (row + gap * 0.8)
        moves.append(
            _move(body, [x + side, y, col - side, row], font_size=16 if len(body['text']) < 98 else 14)
        )
        moves.append(_fit(badge, x + side * 0.11, y + 6, side * 0.65, side * 0.65))
        moves.append(_fit(pic, x, y + row - side, side * 0.90, side * 0.90))
    return dict(
        reason='단계별 번호와 삽화를 같은 열에 두고 설명을 두 열로 정렬해 한 화면에서 순서대로 읽게 했습니다.',
        moves=moves,
    )


def _paired(shapes, W, H):
    # Two repeated heading strips, each covered by a row of picture tiles.
    heads = [
        s
        for s in shapes
        if s['kind'] == 'sp'
        and not s['text']
        and _safe(s)
        and _geom(s, 'roundRect')
        and 0.13 * W < s['box'][2] < 0.38 * W
        and s['box'][0] > 0.5 * W
    ]
    if len(heads) != 2:
        return
    heads.sort(key=lambda s: s['box'][1])
    rows = []
    for head in heads:
        x, y, w, h = head['box']
        titles = [
            s
            for s in shapes
            if s['kind'] == 'sp'
            and 3 <= len(s['text']) <= 20
            and not s['unsafe']
            and _safe(s)
            and x <= s['box'][0] < x + w
            and abs(s['box'][1] - y) < h * 0.2
            and s['box'][2] < w
            and s['box'][3] > h
        ]
        pics = sorted(
            (
                s
                for s in shapes
                if s['kind'] == 'pic'
                and _safe(s)
                and s['box'][0] >= 0.47 * W
                and y < s['box'][1] < y + h
                and s['box'][3] >= 0.2 * H
            ),
            key=lambda s: s['box'][0],
        )
        if len(titles) != 1 or not 1 <= len(pics) <= 2:
            return
        rows.append((head, titles[0], pics))
    if rows[0][1]['text'] != rows[1][1]['text']:
        return
    if not any('%' in s['text'] and s['text'].count('%') >= 3 for s in shapes):
        return
    left = (
        max(
            (
                s['box'][0] + s['box'][2]
                for s in shapes
                if s['box'][0] < W * 0.45 and s['box'][2] < W * 0.6 and s['box'][1] > 0.25 * H
            ),
            default=0,
        )
        + 0.01 * W
    )
    right = W * 0.96
    if not 0.31 * W < right - left < 0.43 * W:
        return
    moves = []
    bottom = 0
    for head, title, pics in rows:
        x, y, w, h = head['box']
        if y - 12 < bottom:
            return
        mid = (left + right) / 2
        text_width = max(w * 0.83, len(title['text']) * 10.4)
        if text_width >= w:
            return
        moves.extend(
            [
                _move(head, [mid - w / 2, y - 7, w, 46]),
                _move(title, [mid - text_width * 0.45, y - 4, text_width, 26]),
            ]
        )
        cw = (right - left) / len(pics)
        for i, p in enumerate(pics):
            ph = cw * p['box'][3] / p['box'][2]
            if ph > H * 0.31:
                return
            bottom = max(bottom, y + 25 + ph)
            moves.append(_fit(p, left + i * cw, y + 25, cw, ph))
    return dict(
        reason='겹쳐 가려지던 두 그림 머리글을 한 줄로 펼치고 비교 그림의 양쪽 끝을 맞췄습니다. 원래의 비율과 설명, QR 링크는 유지했습니다.',
        moves=moves,
    )


def _summary(shapes, W, H):
    panels = sorted(
        (
            s
            for s in shapes
            if s['kind'] == 'sp'
            and _safe(s)
            and not s['text']
            and _geom(s, 'roundRect')
            and 0.19 * W < s['box'][2] < 0.36 * W
            and 0.48 * H < s['box'][1] < 0.78 * H
        ),
        key=lambda s: s['box'][0],
    )
    if len(panels) != 3:
        return
    y = panels[0]['box'][1]
    if not all(abs(s['box'][1] - y) < 6 for s in panels):
        return
    labels = []
    for panel in panels:
        x, _, w, h = panel['box']
        near = [
            s
            for s in shapes
            if s['text']
            and _safe(s)
            and abs(s['box'][0] - x) < 6
            and abs(s['box'][2] - w) < 6
            and y - H * 0.18 < s['box'][1] < y - H * 0.06
            and s['box'][3] < H * 0.055
            and s['node'].xpath('.//a:pPr[@algn="ctr"]', namespaces=ns)
        ]
        if len(near) != 1:
            return
        labels.append(near[0])
    ty = labels[0]['box'][1]
    if not all(abs(b['box'][1] - ty) < 3 and len(b['text']) <= b['box'][2] / 16 for b in labels):
        return
    headings = [
        s
        for s in shapes
        if s['text']
        and s['box'][2] > 0.8 * W
        and _safe(s)
        and ty < s['box'][1] < ty + labels[0]['box'][3]
        and all(intersect(s['box'], b['box']) for b in labels)
    ]
    if len(headings) != 1:
        return
    heading = headings[0]
    # Restrict high-contrast adjustment to dark designs with existing light text.
    bands = [
        s
        for s in shapes
        if s['box'][2] > 0.8 * W
        and _geom(s, 'roundRect')
        and not s['text']
        and ty - 50 < s['box'][1] + s['box'][3] < ty
        and _safe(s)
    ]
    if len(bands) != 1:
        return
    color = bands[0]['node'].find('p:spPr/a:solidFill/a:srgbClr', ns)
    if (
        color is None
        or not fullmatch('[0-9A-Fa-f]{6}', color.get('val', ''))
        or max(bytes.fromhex(color.get('val'))) > 110
    ):
        return
    if not all(s['node'].xpath('.//a:rPr/a:solidFill/a:srgbClr', namespaces=ns) for s in labels):
        return
    if not any(
        s['node'].xpath('.//a:rPr/a:solidFill/a:srgbClr[@val="FFFFFF"]', namespaces=ns)
        for s in shapes
        if s['box'][2] > 0.7 * W
    ):
        return
    moves = []
    for label in labels:
        x, v, w, h = label['box']
        moves.append(_move(label, [x, v, w, h], font_color='E9F0E9', font_size=12))
    x, _, w, h = heading['box']
    if y - h - 7 <= max(s['box'][1] + s['box'][3] for s in labels):
        return
    moves.append(_move(heading, [x, y - h - 7, w, h]))
    return dict(
        reason='인용문 아래에 이미 보이던 저대비 요약 라벨 세 개를 밝게 하고 겹친 소제목을 아래로 옮겼습니다. 덮여 있는 개체와 원문 수치는 유지했습니다. 항목별 집계와 본문 합계는 대조가 필요합니다.',
        moves=moves,
    )


def propose(shapes, size):
    """Return a native, reversible plan. Never ungroup or break linked pictures."""
    if not shapes or any(not s['box'] or min(s['box'][2:]) <= 0 for s in shapes):
        return
    W, H = size
    for detector in (_numbered, _paired, _summary):
        result = detector(shapes, W, H)
        if not result:
            continue
        ids = [m['id'] for m in result['moves']]
        if len(ids) != len(set(ids)):
            continue
        fixed = [s['box'] for s in shapes if s['id'] not in ids]
        # Never uncover something that was previously hidden behind a moved object.
        if any(
            intersect(s['box'], b['box'])
            for i, s in enumerate(shapes)
            if s['id'] in ids
            for b in shapes[:i]
            if b['id'] not in ids
        ):
            continue
        if any(intersect(m['box'], b) for m in result['moves'] for b in fixed):
            continue
        if any(
            x < 0 or y < 0 or x + w > W + 0.1 or y + h > H + 0.1
            for x, y, w, h in (m['box'] for m in result['moves'])
        ):
            continue
        return result
