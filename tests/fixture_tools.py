"""Exercise the real CLI on local, generated test files in a fresh directory."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def convert(folder, output, *options, source="before.pptx"):
    target = Path(folder) / output
    run = subprocess.run(
        [sys.executable, str(ROOT / "ppt-gardener/scripts/upgrade.py"),
         "apply", str(FIXTURES / source), "--converter",
         str(ROOT / "vendor/office-interactive-html"), *options, "-o", str(target)],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=120)
    if run.returncode:
        raise AssertionError(run.stdout + run.stderr)
    return target
