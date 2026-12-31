"""Exercise bracketed requests on the public fixture without opening PowerPoint."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from lxml import html
from playwright.sync_api import sync_playwright

from fixture_tools import FIXTURES, ROOT

SCRIPTS = ROOT / 'ppt-gardener' / 'scripts'
sys.path.insert(0, str(SCRIPTS))

from audit import audit
from package_io import EMU, digest, dump, ns, order, read, save, slide_objects
from prompt_boxes import filespec, prepare, render, scan
from upgrade import browser, capture

PUSH = '[우주에서는 어떻게 움직여야 앞으로 나아가는지]'
CUSTOM = '[Show a counter that increases by one]'


def deck(*texts, overlap=False):
    """Use the existing body rectangles on slides 2 and 3."""
    parts = read(FIXTURES / 'rough.pptx')
    for path, text in zip(order(parts)[0][1:], texts):
        root, _, shapes = slide_objects(parts, path)
        body = next(s['node'] for s in shapes if s['id'] == 4)
        runs = body.findall('p:txBody/a:p/a:r/a:t', ns)
        runs[0].text = text
        for run in runs[1:]:
            run.text = ''
        if overlap:
            body.find('p:spPr/a:xfrm/a:off', ns).set('y', str(100 * EMU))
        parts[path] = dump(root)
    return parts


def regions(parts, only=None):
    args = SimpleNamespace(only=only, spec=None, reviewed_html=False)
    return prepare(args, parts, 'a' * 64)['regions']


class PromptBoxes(unittest.TestCase):
    def test_builtins_keep_exact_bounds_and_language(self):
        for request, template, lang in (
            (PUSH, 'push', 'ko'),
            ('[How do you move forward in space?]', 'push', 'en'),
            ('[로켓 게임을 만들어 주세요]', 'game', 'ko'),
            ('[Make a rocket game]', 'game', 'en'),
            ('[우주선이 앞으로 움직이는 게임]', 'game', 'ko'),
            ('[A spaceship game where you move forward in space]', 'game', 'en'),
        ):
            with self.subTest(request=request):
                region, = regions(deck(request))
                self.assertEqual((region['key'], region['ids']), ('2.4', [4]))
                self.assertEqual(region['box'], [56, 155, 1168, 485])
                self.assertEqual((region['template'], region['language']), (template, lang))
                self.assertEqual(html.fromstring(render(region)).get('lang'), lang)

    def test_whole_box_required(self):
        parts = deck('How do you move forward in space?', 'See [rocket game] for details')
        self.assertEqual(scan(parts), [])
        with self.assertRaisesRegex(ValueError, 'Missing or unknown'):
            regions(parts)

    def test_overlap_cannot_be_forced(self):
        parts = deck(PUSH, overlap=True)
        self.assertIn('overlap', scan(parts)[0]['hold'])
        with self.assertRaisesRegex(ValueError, 'overlap'):
            regions(parts, '2.4')

    def test_unknown_and_ambiguous_requests_need_authoring(self):
        for text in (CUSTOM, '[우주선이 움직이는 원리]', '[우주에서 벽 밀기 퀴즈]', '[Compare two rocket games]'):
            with self.subTest(text=text):
                parts = deck(PUSH, text)
                with self.assertRaisesRegex(ValueError, '3.4 needs an agent'):
                    regions(parts)
                self.assertEqual([r['key'] for r in regions(parts, '2.4')], ['2.4'])
                with self.assertRaisesRegex(ValueError, 'unknown'):
                    regions(parts, '3.99')

    def test_plan_requires_matching_source_and_reviewed_local_file(self):
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / 'plan.json'
            plan.with_name('counter.html').write_text('<head></head>', encoding='utf8')
            block = dict(type='html', file='counter.html', click='#increment')
            sha = 'a' * 64
            for expected, reviewed, changes, reason in (
                ('b' * 64, True, {}, 'Source changed'),
                (sha, False, {}, 'reviewed-html'),
                (sha, True, dict(file='../counter.html'), 'filename'),
                (sha, True, dict(click='button'), 'control'),
            ):
                with self.subTest(reason=reason):
                    blocks = {'2.4': {**block, **changes}}
                    plan.write_text(json.dumps(dict(source_sha256=sha, blocks=blocks)), encoding='utf8')
                    with self.assertRaisesRegex(ValueError, reason):
                        filespec(plan, expected, reviewed)

    def test_hover_alone_does_not_count_as_a_click(self):
        # The mouse can end up over a button at (0, 0) after the test click.
        page = ('<!doctype html><html><head><style>body{margin:0}button:hover{background:red}</style>'
                '</head><body><button id="noop">No action</button></body></html>')
        region = dict(kind='prompt', template='html', box=[0, 0, 500, 200], click='#noop')
        with sync_playwright() as pw:
            app = browser(pw)
            try:
                with self.assertRaisesRegex(ValueError, 'click'):
                    capture(app, page, region)
            finally:
                app.close()

    def test_fill_only_mapped_box_and_audit_assets(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source.pptx'
            output = Path(folder) / 'filled.pptx'
            plan = Path(folder) / 'plan.json'
            parts = deck(CUSTOM, PUSH)
            save(parts, source)
            cli = [sys.executable, str(SCRIPTS / 'upgrade.py')]
            summary = json.loads(subprocess.check_output(cli + ['inspect', source, '--summary']))
            self.assertEqual([b['key'] for b in summary['prompt_boxes']], ['2.4', '3.4'])
            self.assertTrue(all('prompt' not in b for b in summary['prompt_boxes']))
            sha = summary['source_sha256']
            self.assertEqual(sha, digest(source.read_bytes()))
            blocks = {'2.4': dict(type='html', file='counter.html', click='#increment')}
            plan.write_text(json.dumps(dict(source_sha256=sha, blocks=blocks)), encoding='utf8')
            plan.with_name('counter.html').write_text(
                '<!doctype html><html><head><title>Counter</title></head><body>'
                '<button id="increment" onclick="this.textContent=Number(this.textContent)+1">0</button>'
                '</body></html>', encoding='utf8')
            fill = cli + ['fill', source, '-o', output, '--spec', plan, '--reviewed-html',
                          '--converter', ROOT / 'vendor/office-interactive-html', '--expect']
            stale = subprocess.run(fill + ['b' * 64], capture_output=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn(b'Source changed', stale.stderr)
            self.assertFalse(output.exists())
            subprocess.run(fill + [sha], check=True, stdout=subprocess.PIPE, timeout=120)
            result = audit(source, output)
            self.assertEqual(result['slides'], [2])
            self.assertEqual(result['recorded_browser_checks'], 4)
            third = order(parts)[0][2]
            self.assertEqual(read(output)[third], parts[third])
            page = output.with_suffix('.assets') / '2.4-prompt.html'
            self.assertIn(b'Content-Security-Policy', page.read_bytes())
            page.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Changed HTML'):
                audit(source, output)


if __name__ == '__main__':
    unittest.main()
