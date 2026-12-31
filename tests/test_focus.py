"""Regression cases for the opt-in presentation list."""
from pathlib import Path
import sys
import unittest

from lxml import etree as ET, html

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ppt-gardener" / "scripts"))
from focus_list import A, P, detect_focus, render_focus

TONE = dict(ink="#000000", paper="#ffffff", accent="#32639B", font="Malgun Gothic")


def sample(count=3):
    node = ET.Element(P + "sp")
    body = ET.SubElement(node, P + "txBody")
    lines = []
    for i in range(count):
        p = ET.SubElement(body, A + "p")
        ET.SubElement(ET.SubElement(p, A + "pPr"), A + "buChar", char="•")
        part = ET.SubElement(p, A + "r")
        prop = ET.SubElement(part, A + "rPr")
        ET.SubElement(ET.SubElement(prop, A + "solidFill"), A + "srgbClr", val="B00000")
        ET.SubElement(part, A + "t").text = f"제{i+1}차 현장 조사"
        ET.SubElement(ET.SubElement(p, A + "r"), A + "t").text = " 결과를 반영하여 100여개 지자체에 자료 공개"
        lines.append("".join(p.itertext()))
    return dict(kind="sp", id=38, node=node, box=[0, 0, 840, 310], text="\n".join(lines))


class Focus(unittest.TestCase):
    def test_all_labels_and_emphasis(self):
        s = sample()
        before = ET.tostring(s["node"])
        region, = detect_focus([s])
        self.assertEqual(region["ids"], [38])
        doc = html.fromstring(render_focus(dict(region, initial=1), TONE))
        self.assertEqual([x.text_content() for x in doc.xpath('//button/span[@class="label"]')],
                         s["text"].splitlines())
        self.assertEqual(len(doc.xpath('//strong[@style="color:#B00000"]')), 3)
        self.assertEqual(doc.xpath('//button[@aria-pressed="true"]/@data-index'), ["1"])
        self.assertEqual(before, ET.tostring(s["node"]))

    def test_defaults_require_explicit_run_properties(self):
        s = sample()
        node = s["node"]
        ET.SubElement(node.find(".//" + A + "pPr"), A + "defRPr", sz="1650", b="0")
        self.assertFalse(detect_focus([s]))
        for run in node.iter(A + "r"):
            style = run.find(A + "rPr")
            if style is None:
                style = ET.Element(A + "rPr")
                run.insert(0, style)
                ET.SubElement(ET.SubElement(style, A + "solidFill"), A + "srgbClr", val="000000")
            style.set("sz", "1650")
            style.set("b", "0")
        self.assertTrue(detect_focus([s]))
        del node.find(".//" + A + "rPr").attrib["b"]
        self.assertFalse(detect_focus([s]))

    def test_skip_unsafe_and_complex(self):
        for count in (2, 7):
            self.assertFalse(detect_focus([sample(count)]))
        for tag in ("buBlip", "buAutoNum", "fld", "br", "highlight", "hlinkClick"):
            s = sample()
            ET.SubElement(s["node"].find(".//" + A + "p"), A + tag)
            self.assertFalse(detect_focus([s]), tag)
        s = sample()
        s["node"].find(".//" + A + "pPr").set("lvl", "1")
        self.assertFalse(detect_focus([s]))
        s = sample()
        s["node"].find(".//" + A + "buChar").set("char", "☑")
        self.assertFalse(detect_focus([s]))

    def test_plain_text_only(self):
        region, = detect_focus([sample()])
        text = '<img src=x onerror="alert(1)"></button><script>bad()</script>'
        region["items"][0] = dict(label=text)
        markup = render_focus(region, dict(TONE, font=text))
        self.assertNotIn(text, markup)
        self.assertNotIn("innerHTML", markup)
        self.assertEqual(html.fromstring(markup).xpath('//span[@class="label"]')[0].text_content(), text)
        with self.assertRaises(ValueError):
            render_focus(region, dict(TONE, accent="red;}</style>"))
