"""Geometry and readability checks for one rendered state of an HTML object."""
import math


def check_frame(page, *, scale=1.0) -> list[str]:
    """Inspect the current selection after layout. Scale is viewport / design size."""
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Expected a positive finite viewport scale")
    return page.evaluate(_CHECK, scale)


_CHECK = r"""
scale => {
    const issues = new Set();
    const viewport = {left:0, top:0, right:innerWidth, bottom:innerHeight};
    const tolerance = 2; // CSS pixels, including fractional grid and font rounding
    const label = el => el.id ? '#' + el.id : el.hasAttribute('data-index')
        ? el.localName + '[data-index="' + el.dataset.index + '"]'
        : el.localName + (el.classList.length ? '.' + el.classList[0] : '');
    const outside = (r, box, x=true, y=true) =>
        (x && (r.left < box.left-tolerance || r.right > box.right+tolerance)) ||
        (y && (r.top < box.top-tolerance || r.bottom > box.bottom+tolerance));

    function bounds(el, r, type) {
        if (outside(r, viewport)) issues.add(type + ' outside viewport: ' + label(el));
        for (let ancestor = type === 'text' ? el : el.parentElement;
             ancestor && ancestor !== document.body; ancestor = ancestor.parentElement) {
            const s = getComputedStyle(ancestor);
            if (s.display === 'inline' || s.display === 'contents') continue;
            const x = s.overflowX !== 'visible', y = s.overflowY !== 'visible';
            if ((x || y) && outside(r, ancestor.getBoundingClientRect(), x, y))
                issues.add(type + ' clipped: ' + label(el) + ' in ' + label(ancestor));
        }
    }

    // Let Chromium convert both rgb() and color(srgb ...) from CSS color-mix.
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const ctx = canvas.getContext('2d', {willReadFrequently:true});
    const colors = new Map();
    function rgba(css) {
        if (!colors.has(css)) {
            ctx.clearRect(0, 0, 1, 1);
            ctx.fillStyle = css;
            ctx.fillRect(0, 0, 1, 1);
            colors.set(css, Array.from(ctx.getImageData(0, 0, 1, 1).data));
        }
        return colors.get(css);
    }
    function luminance(rgb) {
        return [0.2126, 0.7152, 0.0722].reduce((sum, weight, i) => {
            const c = rgb[i] / 255;
            return sum + weight * (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
        }, 0);
    }
    const photos = [...document.querySelectorAll('img,video,canvas')].map(e => e.getBoundingClientRect());
    function contrast(el, rect) {
        const x = rect.left + rect.width/2, y = rect.top + rect.height/2;
        let opacity = 1;
        for (let p = el; p; p = p.parentElement) {
            const s = getComputedStyle(p);
            // A photograph, gradient or translucent surface has no single known color.
            if (s.backgroundImage !== 'none' || s.mixBlendMode !== 'normal') return;
            const bg = rgba(s.backgroundColor);
            if (!bg[3]) {
                opacity *= Number(s.opacity);
                continue;
            }
            if (bg[3] < 255 || photos.some(r => x >= r.left && x < r.right && y >= r.top && y < r.bottom)) return;
            const fg = rgba(getComputedStyle(el).color);
            const alpha = opacity * fg[3] / 255;
            const a = luminance(fg.map((c,i) => alpha*c + (1-alpha)*bg[i]));
            const b = luminance(bg);
            const ratio = (Math.max(a,b) + 0.05) / (Math.min(a,b) + 0.05);
            if (ratio < 3) issues.add('low contrast: ' + label(el) + ' (' + ratio.toFixed(2) + ':1)');
            return;
        }
    }

    const visible = el => el.checkVisibility({checkOpacity:true, checkVisibilityCSS:true});
    const controls = 'button,[role="button"],[role="tab"],a[href],input,select,textarea';
    const boxes = new Set(document.querySelectorAll('main,section,article,header,nav,h1,h2,h3,h4,h5,h6,p,' + controls));
    for (const el of document.querySelectorAll(controls)) {
        if (!visible(el)) continue;
        const r = el.getBoundingClientRect();
        bounds(el, r, 'control');
        if (Math.min(r.width,r.height) + 0.5 < 24*scale)
            issues.add('small control: ' + label(el));
    }

    const runs = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    while (walker.nextNode()) {
        const node = walker.currentNode, el = node.parentElement;
        if (!node.data.trim() || !visible(el)) continue;
        range.setStart(node, node.data.length - node.data.trimStart().length);
        range.setEnd(node, node.data.trimEnd().length);
        // CSS transforms also scale the range, but leave computed font-size unchanged.
        const rects = range.getClientRects();
        const size = Math.min(parseFloat(getComputedStyle(el).fontSize),
                              ...Array.from(rects, r => r.height).filter(h => h > 0));
        if (size + 0.1 < 12*scale)
            issues.add('small text: ' + label(el) + ' (' + (size/scale).toFixed(1) + 'px)');
        boxes.add(el);
        for (const r of rects) {
            if (!r.width || !r.height) continue;
            bounds(el, r, 'text');
            contrast(el, r);
            // Range includes ascender/descender padding. Compare line cores, not
            // element boxes, especially for a large metric above a small label.
            const pad = Math.max(0, (r.height - size) / 2);
            runs.push({el, left:r.left, right:r.right, top:r.top+pad, bottom:r.bottom-pad});
        }
    }

    for (const el of boxes) {
        const s = getComputedStyle(el);
        if (!visible(el) || s.display === 'inline' || s.display === 'contents') continue;
        const allowance = s.overflowY === 'visible'
            ? Math.max(tolerance, parseFloat(s.fontSize) * 0.14) : tolerance;
        if (el.scrollWidth > el.clientWidth + tolerance || el.scrollHeight > el.clientHeight + allowance)
            issues.add('content overflow: ' + label(el));
    }
    const root = document.documentElement;
    if (root.scrollWidth > innerWidth + tolerance || root.scrollHeight > innerHeight + tolerance)
        issues.add('document overflow');

    runs.sort((a,b) => a.top - b.top);
    for (let i = 0; i < runs.length; i++) {
        const a = runs[i];
        for (let j = i+1; j < runs.length && runs[j].top < a.bottom-tolerance; j++) {
            const b = runs[j];
            if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
            if (Math.min(a.right,b.right) - Math.max(a.left,b.left) > tolerance)
                issues.add('text overlap: ' + label(a.el) + ' and ' + label(b.el));
        }
    }
    return [...issues];
}
"""
