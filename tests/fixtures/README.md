# Test inputs

These three miniature PowerPoint decks contain fictional Korean manufacturing
examples and solid-color JPEG swatches. They exercise non-Latin typography,
photo order, chart caches, grouped columns and numeric source positions without
requiring the historical report collection.

- `before.pptx` has a gallery and a six-year chart.
- `report-before.pptx` holds the independently structured reference tables.
- `rough.pptx` contains the equivalent numbers as prose and the same swatches in
  a different arrangement. `rough-plan.json` is bound to its exact file bytes.

Run `python -m unittest discover -s tests -v` from the repository root after
installing the dependencies and Chromium. The tests generate output decks and
HTML in temporary directories. One optional records test runs only when two
additional public-report files are present locally. The suite does not download
those reports or require a desktop PowerPoint session.
