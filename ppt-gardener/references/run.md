# Local setup and selection

Use Python 3.10 or newer. Run from the folder containing this skill's `SKILL.md`. Install dependencies inside a virtual environment if possible.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python scripts/upgrade.py inspect "input.pptx" --summary
python scripts/upgrade.py clean "input.pptx" --style auto --active medium -o "result.pptx"
python scripts/audit.py "input.pptx" "result.pptx"
```

The release ZIP includes the runtime from [Office Interactive HTML](https://github.com/Pachypodium-brevicaule/office-interactive-html). In a repository checkout the runtime is at the repository root under `vendor`. The program searches for it automatically. A trusted alternative can be selected with `--converter PATH`. The path supplies Python modules that will run locally.

## Route selection

| Situation | Action |
| --- | --- |
| Surrounding pictures, captions or notes should move together | Read `layouts`, then use `clean`. Restrict proposed pages with `--layout 4,8`. |
| Objects already fit their footprint | Use `clean --no-layout` for the fixed-region path. |
| A specific candidate was requested | Use `apply --only 1.1,2.1` with actual keys. If approval was for a specific file version, also pass `--expect SHA256` from inspection. |
| The user wants presenter emphasis | Choose the appropriate focus key or use `--include-focus`. To open an eligible chart at a particular year, use `--focus-year 2024`. |
| Raw pictures or numbers are scattered | Follow the [recovery guide](recovery.md). A plan fixes the source objects for this pass. |
| Only a preview is needed | `--mode static` places a PNG showing each initial state. Use the original or editable intermediate for full printing. |

Specify `--active` for automatic selection. Omit it for explicit keys, focus lists or focus years. Use separate fresh outputs for separate passes. The tool can withhold changes. Review the command output and any adjacent `.assets/report.json` before describing the result.

## What fits

- The gallery works with independent photos. Keep related diagrams, maps and process illustrations together.
- A supported year chart has one series and a matching note for each year. Ambiguous units, links, formulas or complex axes can cause a hold.
- Grouped tables can keep reference columns in view and switch groups. Simple records can show one row's fields. A mapped records table can also compare two rows while keeping all rows visible.
- Section readers and presenter focus lists preserve the underlying text. A repeated heading pattern matters. The beta does not cover every language or slide design.

Use ordinary unsigned PPTX input. The tool has internal size and layout limits. Browser checks run at the original size and 70% scale. They exercise supported states, values, geometry and selected contrast rules. Inspect the actual target Office environment before presenting. Do not override an organization's add-in settings.

[한국어](run.ko.md)
