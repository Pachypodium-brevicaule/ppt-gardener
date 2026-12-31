"""Low-chroma report surfaces. Preserve a cue's hue, even on very bright source decks."""
from colorsys import rgb_to_hls,hls_to_rgb

PALETTES={
    'paper':dict(paper='#FFFFFF', ink='#232627', accent='#515C61'),
    'ink':dict(paper='#212527', ink='#F3F2EF', accent='#C1B7A2')
}

def _hls(s):
    return rgb_to_hls(*(c/255 for c in bytes.fromhex(s.lstrip('#'))))

def muted(s,dark=False):
    h,l,sat=_hls(s)
    level=max(.70,min(.79,l)) if dark else min(.355,max(.30,l))
    return '#'+bytes(round(c*255) for c in hls_to_rgb(h,level,min(.225,sat))).hex().upper()

def report_colors(tone,header=None):
    style=tone.get('style','auto')
    if style in PALETTES:
        return dict(tone,**PALETTES[style])
    h,l,sat=_hls(tone['paper'])
    dark=l<.38
    paper=tone['paper'] if ((l>=.955 or l<=.18) and sat<.09) else ('#212527' if dark else '#FFFFFF')
    return dict(tone,paper=paper,ink='#F3F2EF' if dark else '#222628',
                accent=muted(header or tone['accent'],dark))
