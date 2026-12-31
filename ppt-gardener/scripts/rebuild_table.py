"""Create a native DrawingML table from approved, source-backed cell strings."""
from math import isfinite

from lxml import etree as E

from matrix import detect_matrices, unit_width
from package_io import A, P, EMU, require
from records import detect_records


def _labels(values):
    require(isinstance(values, (list, tuple)) and values, 'Expected table labels')
    require(all(isinstance(v, str) and v and v == ' '.join(v.split()) for v in values),
            'Expected nonempty, single-line strings without ambiguous whitespace')
    return list(values)


def _layout(data):
    """Return labels per grid position, preserving the source strings exactly."""
    kind = data.get('kind')
    if kind == 'records':
        header = _labels(data.get('headers'))
        require(3 <= len(header) <= 6, 'Unsupported record width')
        return [header], 1
    require(kind == 'matrix', 'Unknown table kind')
    groups = _labels(data.get('groups'))
    metrics = _labels(data.get('metrics'))
    require(2 <= len(groups) <= 6 and 2 <= len(metrics) <= 10 and
            6 <= len(groups)*len(metrics) <= 31, 'Unsupported matrix dimensions')
    for labels in (groups, metrics):
        require(len(set(v.casefold() for v in labels)) == len(labels), 'Ambiguous heading')
    primary = _labels([data.get('stub')])
    for label in groups:
        primary.extend([label] + ['']*(len(metrics)-1))
    return [primary, [''] + metrics*len(groups)], len(metrics)


def _split(total, count):
    # Adjacent rounded edges ensure every last EMU is accounted for.
    edges = [round(total*i/count) for i in range(count+1)]
    return [right-left for left, right in zip(edges, edges[1:])]


def _child(parent, tag, **attrs):
    return E.SubElement(parent, '{%s}%s' % (A, tag), **attrs)


def _fill(parent, color):
    _child(_child(parent, 'solidFill'), 'srgbClr', val=color)


def _cell(row, value, r, c, span, matrix, size, group_start):
    first = r == 0
    stub = c == 0
    secondary = matrix and r == 1
    attrs = {}
    if matrix and first:
        if stub:
            attrs['rowSpan'] = '2'
        elif (c-1) % span:
            attrs['hMerge'] = '1'
        else:
            attrs['gridSpan'] = str(span)
    elif secondary and stub:
        attrs['vMerge'] = '1'

    dark = first or secondary and stub
    align = 'l' if stub else 'ctr' if matrix else 'r'
    cell = _child(row, 'tc', **attrs)
    body = _child(cell, 'txBody')
    _child(body, 'bodyPr')
    _child(body, 'lstStyle')
    p = _child(body, 'p')
    _child(_child(p, 'pPr', algn=align), 'buNone')
    if value:
        run = _child(p, 'r')
        style = _child(run, 'rPr', lang='ko-KR', altLang='en-US',
                       sz=str(size), b='1' if first or secondary or stub else '0')
        _fill(style, 'FFFFFF' if dark else '222628')
        _child(style, 'latin', typeface='Arial')
        _child(style, 'ea', typeface='맑은 고딕')
        _child(run, 't').text = value
    _child(p, 'endParaRPr', lang='ko-KR', sz=str(size))

    props = _child(cell, 'tcPr', anchor='ctr', marT='0', marB='0',
                   marL=str(EMU*(12 if stub else 4)), marR=str(EMU*(4 if matrix else 14)))
    for side in ('lnL', 'lnR', 'lnT', 'lnB'):
        divider = side == 'lnL' and group_start
        rule = side == 'lnB' and not dark
        edge = _child(props, side, w='7620' if divider or rule else '0')
        if divider or rule:
            _fill(edge, '62696A' if dark else 'D2D5D5')
        else:
            _child(edge, 'noFill')
    _fill(props, '262B2D' if dark else 'F0F1F0' if secondary else 'FFFFFF')


def build_table(shape_id, box, data):
    """Return a p:graphicFrame at [x, y, width, height] in 96-dpi pixels.

    The caller owns placement and the slide-unique ID. Rows contain a label
    followed by the original value strings, in header order. Matrix columns
    iterate groups first, then the metrics within each group.
    """
    require(type(shape_id) is int and 0 < shape_id < 2**32, 'Invalid shape ID')
    require(isinstance(box, (list, tuple)) and len(box) == 4 and
            all(type(v) in (float, int) and isfinite(v) and 0 <= v <= 100000 for v in box)
            and box[2] > 0 and box[3] > 0, 'Invalid table rectangle')
    require(isinstance(data, dict), 'Expected table data')
    headers, span = _layout(data)
    matrix = len(headers) == 2
    cols = len(headers[0])
    raw = data.get('rows')
    require(isinstance(raw, (list, tuple)) and 3 <= len(raw) <= 14, 'Unsupported row count')
    rows = [_labels(row) for row in raw]
    require(all(len(row) == cols for row in rows), 'Columns do not match heading order')
    if matrix:
        require(len({row[0].casefold() for row in rows}) == len(rows), 'Ambiguous row labels')
    grid = headers + rows
    x, y, width, height = (round(v*EMU) for v in box)
    left_label = max(unit_width(row[0]) for row in grid)
    left = round(max((.115 if matrix else .215)*width, (left_label*18 + 28)*EMU))
    require(left <= width*.40, 'Row label too long for table')
    widths = [left] + _split(width-left, cols-1)
    heights = _split(height, len(grid))
    # Bound text in both directions using a conservative width estimate.
    limit = min(18 if matrix else 23, min(heights)/EMU*.54)
    for i, row in enumerate(grid):
        for j, value in enumerate(row):
            if value:
                count = span if matrix and i == 0 and j > 0 else 1
                pad = 8 if matrix and j else 18
                room = sum(widths[j:j+count])/EMU - pad
                limit = min(limit, room / (unit_width(value)*1.12))
    require(limit >= 13.33, 'Table would require text smaller than 10 pt')
    size = round(limit*75)

    frame = E.Element('{%s}graphicFrame' % P, nsmap={'p': P, 'a': A})
    meta = E.SubElement(frame, '{%s}nvGraphicFramePr' % P)
    E.SubElement(meta, '{%s}cNvPr' % P, id=str(shape_id), name='비교표' if matrix else '항목별 표')
    E.SubElement(meta, '{%s}cNvGraphicFramePr' % P)
    E.SubElement(meta, '{%s}nvPr' % P)
    xfrm = E.SubElement(frame, '{%s}xfrm' % P)
    _child(xfrm, 'off', x=str(x), y=str(y))
    _child(xfrm, 'ext', cx=str(width), cy=str(height))
    graphic = _child(frame, 'graphic')
    table = _child(_child(graphic, 'graphicData', uri='http://schemas.openxmlformats.org/drawingml/2006/table'), 'tbl')
    _child(table, 'tblPr', firstRow='1', bandRow='0')
    grid_node = _child(table, 'tblGrid')
    for w in widths:
        _child(grid_node, 'gridCol', w=str(w))
    for i, values in enumerate(grid):
        row = _child(table, 'tr', h=str(heights[i]))
        for j, value in enumerate(values):
            group_start = matrix and j > 1 and (j-1) % span == 0
            _cell(row, value, i, j, span, matrix, size, group_start)

    # Reject reconstructions that would silently fall out of the next stage.
    shape = dict(id=shape_id, kind='graphicFrame', box=box, node=frame, unsafe='')
    detector = detect_matrices if matrix else detect_records
    require(len(detector([shape])) == 1, 'Reconstructed table is outside the supported HTML schema')
    return frame
