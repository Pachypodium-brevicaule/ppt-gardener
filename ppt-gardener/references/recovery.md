# Turn scattered material into editable PowerPoint objects

A plan connects the original slide to an editable intermediate. The agent reads intent and labels. The program pulls values from the file, checks the mapping and lays out each region. The source file must match the plan.

```sh
python scripts/upgrade.py scan "input.pptx" -o "manifest.json"
python scripts/upgrade.py clean "input.pptx" --plan "plan.json" --active high -o "recovered.pptx"
python scripts/audit.py "input.pptx" "recovered.pptx"
```

1. Read the scan's text, photo labels, coordinates and numbered tokens. Check original slides when available. Exclude protected content, diagrams, logos, hidden material and cropped images. Treat `hints` as leads.
2. Write a JSON object with `source_sha256` from the scan and a `regions` array. Each entry identifies one slide (starting at 1), one supported `kind` and the contributing shape `ids`. Use at most one recovery region per slide. Preserve every qualifier, unit and exception. If the table would discard meaning, leave that region out.
3. For a gallery, list the independent picture IDs in reading order. Supported counts for the layout are 4, 6, 8, 9, 10 and 12. Where order is unclear, disclose the choice.
4. For `records`, use 5–11 distinct names and 2–4 numeric columns. Each row starts with a literal name present in the source. All other cells are token references such as `"4:8"`, the eighth numeric token of shape 4. A unit belongs at the end of its column header in parentheses when the source uses that unit. Never round or convert values. Check especially for several fields with the same unit.
5. For `matrix`, specify a `stub`, 2–6 named `groups` and 2–10 repeated `metrics`, with 6–31 numeric columns overall. Keep source order. The same 3–14 row labels need to occur once in each group. Map all numeric tokens exactly once except tokens consumed by labels.

A [complete English example](https://github.com/Pachypodium-brevicaule/ppt-gardener/blob/main/examples/plan.json) maps nine photos and 28 values. Build a fresh plan for any other deck. See the [Korean reference](recovery.ko.md) for a matrix example.

## Add an interactive comparison

For exactly one eligible records table, add `--compare-column 3` to `clean --plan ... --active high` for an interactive result. This counts columns from 1 including the label. The example's third column contains downtime in minutes. Choose a single unambiguous metric. The table needs a single label column, unmarked cells and plain nonnegative numbers in the comparison column. Select two rows to show their absolute difference. A further selection replaces the oldest one. Click a selected row again to remove it.

After running, compare `recovered.assets/source-map.json` to the source. Check labels, total versus maximum, precision and missing values. The code cannot verify every semantic choice. Deliver `recovered.assets/structured.pptx` for further PowerPoint editing and `recovered.pptx` for interaction. The original, manifest, plan and assets can contain confidential data.
