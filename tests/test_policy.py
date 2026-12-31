"""Prevent a correct-looking screenshot from masking corrupted data or failing other states."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ppt-gardener/scripts'))
from report_fixture import demo_shape,demo_region
from matrix import detect_matrices
from quality import contract,check_state,readable
from upgrade import browser,build_html,capture
from package_io import ns

class Policy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw=sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.app=browser(pw)
        cls.addClassCleanup(cls.app.close)

    def test_unsupported_template(self):
        with self.assertRaises(ValueError):contract({'kind':'unreviewed'},{})

    def test_missing_column(self):
        r=demo_region('matrix')
        r['items'][-1]['columns'].pop()
        with self.assertRaises(ValueError):contract(r,{})

    def test_unsafe_merge(self):
        s=demo_shape('matrix')
        s['node'].findall('.//a:tr',ns)[3].findall('a:tc',ns)[4].set('hMerge','1')
        self.assertFalse(detect_matrices([s]))

    def test_changed_score_or_emphasis(self):
        r=demo_region('matrix')
        p=self.app.new_page(offline=True)
        self.addCleanup(p.close)
        p.set_content(build_html(r,{}))
        check_state(p,r,0)
        cell=p.locator('table:not([hidden]) td[data-ref="0.1"]')
        cell.evaluate("e=>e.style.fontStyle='italic'")
        with self.assertRaises(ValueError):check_state(p,r,0)
        cell.evaluate("e=>{e.style.fontStyle='normal';e.textContent='99.99%'}")
        with self.assertRaises(ValueError):check_state(p,r,0)

    def test_powerpoint_host_regression(self):
        r=demo_region('records')
        p=self.app.new_page(offline=True)
        self.addCleanup(p.close)
        p.set_viewport_size({'width':1168,'height':470})
        p.set_content(build_html(r,{}))
        # A centered host can shrink a child to its intrinsic width.
        p.add_style_tag(content="body{display:flex;justify-content:center}")
        check_state(p,r,0)
        p.locator('main').evaluate("e=>e.style.width='40vw'")
        with self.assertRaisesRegex(ValueError,'host frame'):check_state(p,r,0)
        p.locator('main').evaluate("e=>e.style.removeProperty('width')")
        p.evaluate("document.body.appendChild(document.getElementById('seed'))")
        with self.assertRaisesRegex(ValueError,'hidden element'):check_state(p,r,0)

    def test_source_injection(self):
        s=demo_shape('matrix')
        label=s['node'].findall('.//a:tr',ns)[2].find('.//a:t',ns)
        label.text='</td><script>alert(10)</script>'
        r=detect_matrices([s])[0];r.update(box=s['box'],tone=demo_region('matrix')['tone'])
        self.assertNotIn('<script>alert',build_html(r,{}))

    def test_click_corrupted_nondefault_state(self):
        r=demo_region('sections')
        html=build_html(r,{})
        r['items'][1]['detail']='The content is different.'
        with self.assertRaisesRegex(ValueError,'mismatch'):capture(self.app,html,r)

    def test_generated_examples(self):
        for kind in ('matrix','records','sections','focus'):
            with self.subTest(kind=kind):
                r=demo_region(kind)
                _,qa=capture(self.app,build_html(r,{}),r)
                self.assertEqual(qa['states_tested'],2*len(r['items']))
                self.assertEqual(qa['quality'],'pass')
