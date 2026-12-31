"""Synthetic DrawingML only. No Office installation or network access required."""
import json
from pathlib import Path
import re
import sys
import unittest

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ppt-gardener" / "scripts"))
from sections import detect_sections, render_sections

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
TEXT = "In 2024, the measured total reached 1,260 units, including 21.3% in the final quarter."
TONE = dict(ink="#123456", paper="#ffffff", accent="#447799", font="Arial")


def shape(paragraphs):
    node = ET.Element(P + "sp")
    body = ET.SubElement(node, P + "txBody")
    for kind, text in paragraphs:
        p = ET.SubElement(body, A + "p")
        pr = ET.SubElement(p, A + "pPr", lvl="1" if kind == "sub" else "0")
        if kind in ("list", "sub"):
            ET.SubElement(pr, A + "buChar", char="•")
        if kind == "number":
            ET.SubElement(pr, A + "buAutoNum", type="arabicPeriod")
        r = ET.SubElement(p, A + "r")
        ET.SubElement(r, A + "rPr", b="1" if kind == "title" else "0")
        ET.SubElement(r, A + "t").text = text
    return dict(kind="sp", node=node, id=12, box=[0, 0, 900, 400],
                text="\n".join(t for k, t in paragraphs))


class Sections(unittest.TestCase):
    rows = [("title", "Measured growth"), ("text", TEXT), ("sub", "Across all locations"),
            ("title", "Customer retention"), ("text", TEXT)]

    def test_preserve_structure(self):
        s = shape(self.rows)
        before = ET.tostring(s["node"])
        region, = detect_sections([s])
        self.assertEqual(ET.tostring(s["node"]), before)
        self.assertEqual(region["ids"], [12])
        self.assertEqual(region["items"], [
            dict(heading="Measured growth", detail=TEXT + "\n  • Across all locations"),
            dict(heading="Customer retention", detail=TEXT)])

    def test_real_lists(self):
        rows = [("text", "What changed?"), ("list", TEXT), ("list", "More detail"),
                ("text", "Impact:"), ("list", TEXT), ("list", "Other effects")]
        region, = detect_sections([shape(rows)])
        self.assertEqual(region["items"][1]["detail"], "• " + TEXT + "\n• Other effects")
        self.assertEqual(detect_sections([shape([("text", t) for _, t in rows])]), [])

    def test_reject_ambiguous_shapes(self):
        for rows in ([("text", "Preface")] + self.rows, self.rows + [("title", "Pending")],
                     self.rows + [("text", "Source: original report")],
                     self.rows + [("number", TEXT)], [("list", TEXT)] * 5,
                     [("title", "Contents"), ("text", TEXT)] + self.rows,
                     [("title", "Overview"), ("text", "See table.")] + self.rows):
            with self.subTest(first=rows[0]):
                self.assertEqual(detect_sections([shape(rows)]), [])

    def test_untrusted_text(self):
        message = "</script><img src=x onerror=alert(1)>&"
        region, = detect_sections([shape(self.rows + [("text", message)])])
        html = render_sections(region, dict(TONE, font=message))
        self.assertNotIn(message, html)
        self.assertNotIn("innerHTML", html)
        seed = re.search(r'id="seed" type="application/json">(.*?)</script>', html)
        self.assertEqual(json.loads(seed[1])["items"], region["items"])
        with self.assertRaises(ValueError):
            render_sections(region, dict(TONE, ink="red}</style>"))
