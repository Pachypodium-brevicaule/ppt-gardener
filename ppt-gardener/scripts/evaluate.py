"""Check slide coverage separately from the package audit. Read-only, no Office required."""
import argparse
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from audit import audit
from package_io import order, read
from upgrade import inspect_deck


def evaluate(source, output=None, expected=()):
    """Report changed slide parts and source recovery hints without exposing source text."""
    checked = audit(source, output) if output is not None else None
    original = read(source)
    paths, _ = order(original)
    expected = set(expected)
    if any(i < 1 or i > len(paths) for i in expected):
        raise ValueError('Invalid slide number')
    hints = {}
    for hint in inspect_deck(original, 'auto')['recovery_candidates']:
        hints.setdefault(hint['slide'], []).append(hint['kind'])

    changed, recovered = set(), set()
    if checked:
        with ZipFile(output) as deck:
            changed = {i for i, path in enumerate(paths, 1) if original[path] != deck.read(path)}
        if checked.get('recovery') or checked['mode'] == 'structured':
            mapping = output.with_suffix('.assets') / 'source-map.json'
            recovered = {r['slide'] for r in json.loads(mapping.read_text('utf8'))['regions']}

    missing = sorted(expected - changed) if checked else []
    pending = sorted(hints.keys() - recovered)
    slides = []
    for i in sorted(expected | changed | hints.keys()):
        slides.append(dict(slide=i, requested=i in expected, changed=i in changed if checked else None,
                           recovery_hints=hints.get(i, []), plan_applied=i in recovered))
    return dict(audit=checked, slide_count=len(paths), changed_count=len(changed) if checked else None,
                unchanged_targets=missing, review_for_plan=pending, slides=slides,
                office_runtime='not_checked', visual_quality='not_checked')


def summary(report):
    checked = report['audit']
    if checked:
        print(f"Package audit passed. {report['changed_count']} of {report['slide_count']} slide parts changed.")
        print(f"Recorded browser checks: {checked.get('recorded_browser_checks', 0)}")
    else:
        print(f"Source inspection only. {report['slide_count']} slides. No output audited.")
    for row in report['slides']:
        state = 'changed' if row['changed'] else 'unchanged'
        labels = [state] if checked else []
        if row['requested']:
            labels.append('requested')
        labels.extend(row['recovery_hints'])
        if row['plan_applied']:
            labels.append('plan applied')
        print(f"Slide {row['slide']}: " + ', '.join(labels))
    if report['unchanged_targets']:
        print('WARNING: unchanged requested slides:', ', '.join(map(str, report['unchanged_targets'])))
    if report['review_for_plan']:
        print('Review recovery hints on slides:', ', '.join(map(str, report['review_for_plan'])))
        print('If appropriate, run upgrade.py scan and make a source-specific plan for clean --plan.')
    print('A changed slide may still need work. Visual quality and Office playback were not tested.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('output', type=Path, nargs='?', help='Audited copy with its .assets folder')
    parser.add_argument('--expect-slides', metavar='1,2', help='1-based targets. Exit 2 if any are unchanged.')
    parser.add_argument('--json', action='store_true', help='Print a machine-readable report')
    args = parser.parse_args()
    try:
        targets = [] if args.expect_slides is None else [int(i) for i in args.expect_slides.split(',')]
        report = evaluate(args.original, args.output, targets)
    except (OSError, ValueError, BadZipFile, KeyError, TypeError, IndexError, SyntaxError):
        # Never echo arbitrary material from a slide, parser error or path.
        error = 'Check slide numbers and source. For a copy, run audit.py with its original .assets folder.'
        print(json.dumps(dict(error=error)) if args.json else error)
        return 1
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        summary(report)
    return 2 if report['unchanged_targets'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
