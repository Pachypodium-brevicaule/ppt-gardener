"""Coverage warnings must survive a successful package audit."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'ppt-gardener' / 'scripts'
SOURCE = ROOT / 'examples' / 'before.pptx'
COPY = ROOT / 'examples' / 'after.pptx'


class Coverage(unittest.TestCase):
    def check_report(self, *args, code=0):
        p = subprocess.run([sys.executable, str(SCRIPTS / 'evaluate.py'), str(SOURCE), *args, '--json'],
                           capture_output=True, encoding='utf8')
        self.assertEqual(p.returncode, code, p.stderr or p.stdout)
        self.assertNotIn('Vision system', p.stdout)
        return json.loads(p.stdout)

    def test_source_only_and_invalid_inputs(self):
        report = self.check_report('--expect-slides', '1,2')
        self.assertIsNone(report['audit'])
        self.assertIsNone(report['changed_count'])
        self.assertEqual(report['review_for_plan'], [1])
        self.assertEqual(report['unchanged_targets'], [])
        self.assertIn('error', self.check_report('--expect-slides', '3', code=1))
        self.assertIn('error', self.check_report(str(SOURCE), code=1))

    def test_recovered_copy(self):
        report = self.check_report(str(COPY), '--expect-slides', '1,2')
        self.assertEqual(report['audit']['result'], 'pass')
        self.assertEqual(report['changed_count'], 2)
        self.assertEqual(report['unchanged_targets'], [])
        self.assertEqual(report['review_for_plan'], [])
        self.assertEqual(report['office_runtime'], 'not_checked')

    def test_successful_audit_can_miss_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'medium.pptx'
            subprocess.run([sys.executable, str(SCRIPTS / 'upgrade.py'), 'clean', str(SOURCE),
                            '--active', 'medium', '-o', str(output)], check=True, stdout=subprocess.PIPE)
            report = self.check_report(str(output), '--expect-slides', '1,2', code=2)
            self.assertEqual(report['audit']['result'], 'pass')
            self.assertEqual(report['changed_count'], 1)
            self.assertEqual(report['unchanged_targets'], [1])
            self.assertEqual(report['review_for_plan'], [1])
            self.assertEqual(report['slides'][0]['recovery_hints'], ['photos'])
            self.assertTrue(report['slides'][1]['changed'])
