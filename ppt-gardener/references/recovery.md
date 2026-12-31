# Turn scattered material into editable PowerPoint objects

Use this workflow when the slide needs a new grid or table. The agent identifies which objects belong together and writes the plan. The program reads the pictures and numbers from the original PPTX and creates an editable copy.

## Inspect and scan

Run these commands from the **repository root** (the folder containing `README.md`). From the **skill folder** containing `SKILL.md`, replace `ppt-gardener/scripts/` with `scripts/` and use absolute paths for the input, manifest, plan and output. Choose fresh output names.

```sh
python ppt-gardener/scripts/upgrade.py inspect "input.pptx" --summary
python ppt-gardener/scripts/upgrade.py scan "input.pptx" -o "manifest.json"
```

If `inspect` shows only `recovery_candidates` and both `layouts` and `regions` are empty, go straight to `scan`. Automatic `clean` can exit without writing a deck in this case. On mixed slides or decks it may clean other areas and skip the scattered material. Check the slide numbers even when an output exists.

Review the text, photo labels, coordinates and numbered tokens in `manifest.json` against the original slide. Exclude protected content, diagrams, logos, hidden material and cropped images. Preserve every qualifier, unit and exception. Leave a region out if a table would discard meaning.

## Write plan.json

Translate each candidate from `inspect` or `scan` into a supported plan type. Each region requires `slide` (starting at 1), `kind` and `ids` (distinct positive shape IDs on that slide), plus exactly the fields in the last column.

| Candidate or hint | Plan `kind` | Use when | Additional required fields |
| --- | --- | --- | --- |
| `photos` | `gallery` | 4, 6, 8, 9, 10 or 12 independent pictures form a grid | None |
| `numeric_notes` | `records` | Each named item has one set of numbers | `headers`, `rows` |
| `numeric_notes` | `matrix` | Each group repeats the same metrics and row labels | `stub`, `groups`, `metrics`, `rows` |

The only top-level keys are `source_sha256` and `regions`. Replace the placeholder with the exact hash from the current scan. Keep only the regions you verified, with at most one per slide. Replace all slide numbers, IDs, labels and token references with values for this input. If the PPTX changes, scan it again and rebuild the plan.

```json
{
  "source_sha256": "<source_sha256 from manifest.json>",
  "regions": [
    {"slide": 1, "kind": "gallery", "ids": [4, 5, 6, 7, 8, 9]},
    {"slide": 2, "kind": "records", "ids": [8],
     "headers": ["Site", "Visits", "Duration (min)"],
     "rows": [["East", "8:1", "8:2"], ["West", "8:3", "8:4"],
              ["North", "8:5", "8:6"], ["South", "8:7", "8:8"],
              ["Central", "8:9", "8:10"]]},
    {"slide": 3, "kind": "matrix", "ids": [9],
     "stub": "Stage", "groups": ["London", "Paris"], "metrics": ["Day", "Evening", "Night"],
     "rows": [["Intake", "9:1", "9:2", "9:3", "9:10", "9:11", "9:12"],
              ["Review", "9:4", "9:5", "9:6", "9:13", "9:14", "9:15"],
              ["Dispatch", "9:7", "9:8", "9:9", "9:16", "9:17", "9:18"]]}
  ]
}
```

- For `gallery`, list independent pictures in reading order. If the order is unclear, disclose the choice. A photo hint may include an unsupported count.
- For `records`, use 5–11 distinct names and 2–4 numeric columns. Each row starts with a literal name present in the source. Put units in parentheses at the end of the column header when the source uses them. Check especially for several fields with the same unit.
- For `matrix`, use 2–6 named groups and 2–10 repeated metrics, with 6–31 numeric columns overall. Keep source order. The same 3–14 row labels must occur once in each group.
- Fill numeric cells with token references such as `"8:4"`, the fourth numeric token of shape 8. Map each token exactly once except tokens consumed by labels. Never round or convert values.

The [worked example](https://github.com/Pachypodium-brevicaule/ppt-gardener/blob/main/examples/plan.json) maps nine photos and 28 values for the demo deck.

## Build and verify

Run `clean` after saving the plan. This pass processes only the planned regions. Run `audit` only if the command wrote the output deck.

```sh
python ppt-gardener/scripts/upgrade.py clean "input.pptx" --plan "plan.json" --active medium -o "recovered.pptx"
python ppt-gardener/scripts/audit.py "input.pptx" "recovered.pptx"
```

Compare `recovered.assets/source-map.json` with the source. Check labels, total versus maximum, precision and missing values. The code cannot verify every semantic choice. Deliver `recovered.assets/structured.pptx` for further PowerPoint editing and `recovered.pptx` for interaction. For other layout work, inspect a copy of the editable intermediate and use a new output name. The original, manifest, plan and assets can contain confidential data.

## Add an interactive comparison

For exactly one eligible records table, replace `--active medium` in the build command with `--active high --compare-column 3` to compare the third column. Count from 1 including the label. In the skeleton above, column 3 is duration in minutes. Choose a single unambiguous metric. The table needs a single label column, unmarked cells and plain nonnegative numbers in the comparison column. Select two rows to show their absolute difference. A further selection replaces the oldest one. Click a selected row again to remove it.
