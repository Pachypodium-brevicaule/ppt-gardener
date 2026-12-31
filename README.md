# PPT Gardener · Beta

**From layout cleanup to interactive HTML in PowerPoint.**

Ask your AI agent, “Can you clean up this PowerPoint?” PPT Gardener helps the agent arrange crowded slides and embed interactive HTML in selected areas of an existing PPTX. The title, surrounding text and other untouched objects stay editable.

[Download the beta](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-v0.1.0-beta.1.zip) · [English demo · 32 s](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-demo-en.mp4) · [Release notes](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/tag/v0.1.0-beta.1) · [한국어](README.ko.md)

[![Nine overlapping photos move into a grid, then become a gallery within the original slide. Click to download the English video.](media/gallery.gif)](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-short-en.mp4)

**Public beta · v0.1.0-beta.1** — Try a copy of a deck first. Office playback depends on the version and organization policy. The demo uses an illustrated PowerPoint window with real HTML states captured in a browser.

## Try it before installing

- [Original PowerPoint](examples/before.pptx) → [Editable layout](examples/after.assets/structured.pptx) → [Interactive PowerPoint](examples/after.pptx)
- [Photo gallery](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/gallery.html) · [Comparison table](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/comparison.html) — Download either HTML file and open it in a browser. No Python or Office installation is needed for these two examples.

**Slide 1** starts with nine overlapping exhibition photos. After alignment, only the photo area becomes a gallery. Choose a thumbnail or use the arrows. The text beside it stays in place.

**Slide 2** starts with maintenance notes. The agent maps 28 values into an editable table. In the interactive copy, select **Mill** and **Vision system**. All seven rows remain visible. The table shows a **29-minute difference** between 86 and 115 minutes of downtime.

![All seven machines remain visible when the mill and vision system are selected.](media/compare.png)

## Install

PPT Gardener is a local Python tool and an agent skill. You can run the examples without an AI service. For a new, unstructured slide, an agent or a person must identify which source objects and values belong together.

1. Extract the [beta ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-v0.1.0-beta.1.zip) or clone this repository. Open a terminal in the folder containing this README.
2. Use Python 3.10 or newer, preferably in a virtual environment.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
```

For an agent, open this folder and point it to [SKILL.md](ppt-gardener/SKILL.md). For a standalone installation, unpack the [skill ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-skill-v0.1.0-beta.1.zip) in your agent's skills directory so it contains `ppt-gardener/SKILL.md`. That archive includes the HTML converter. Install the dependencies in the Python environment your agent uses.

> $ppt-gardener Clean up this PPT. Keep the original colors. Arrange the photos, keep the report text editable, and let me compare the downtime of any two machines.

## Reproduce the English demo

Run from the repository root. Choose a new output name if you run this again.

```sh
python ppt-gardener/scripts/upgrade.py clean examples/before.pptx --plan examples/plan.json --active high --compare-column 3 -o demo-result.pptx
python ppt-gardener/scripts/audit.py examples/before.pptx demo-result.pptx
```

The [example plan](examples/plan.json) belongs to that exact input file. Column 3 counts the equipment name as column 1. The output includes `demo-result.assets/structured.pptx` for native editing, a source map and a report. Keep the adjacent assets folder for audits.

## Clean up your own PPTX

```sh
python ppt-gardener/scripts/upgrade.py inspect input.pptx --summary
python ppt-gardener/scripts/upgrade.py clean input.pptx --active medium -o cleaned.pptx
python ppt-gardener/scripts/audit.py input.pptx cleaned.pptx
```

Inspect the proposed slides first. If the tool reports `held`, it leaves the original alone and writes no deck to audit. For **scattered photos or numbers in prose**, use the [scan and recovery workflow](ppt-gardener/references/recovery.md) to make a new plan. The CLI alone cannot infer every label, qualifier or unit.

| Active content level | Selection policy |
| --- | --- |
| `low` | Favor native layout edits. Dense regions may still become interactive. |
| `medium` · default | Prioritize layout fixes and supported regions that benefit from interaction. |
| `high` | Also consider additional independent text sections. Preserve linked diagrams and comparisons. |

Use `--style auto` to follow the deck's palette. Supported structures include photo grids, year charts with matching notes, grouped tables, records, long sections and focus lists. To compare two rows, choose a simple recovered records table and explicitly pass `--plan`, `--active high` and `--compare-column N`. [Options and limits](ppt-gardener/references/run.md)

## What the beta checks

The English example preserves nine source photos and 28 mapped numeric cells. Its [report](examples/after.assets/report.json) records 76 browser checks at two sizes. The audit verifies the PPTX package, source links, previews and embedded HTML. Browser checks do not establish that a specific Office installation will run the objects.

- Keep the original and editable layout for later data changes, printing or environments where interactive objects cannot run. HTML regions are separate objects. A static preview shows only the first state.
- Review the source map for semantic errors. Some detectors target Korean-language reports. Ambiguous mappings and unsupported layouts can be held.
- Input files, extracted data, previews and output decks may contain sensitive material. Keep them private. The examples use fictional data and AI-generated photos.
- The embedded HTML writer comes from [Office Interactive HTML](https://github.com/Pachypodium-brevicaule/office-interactive-html). Its [source record](vendor/office-interactive-html/SOURCE.md) and [MIT license](vendor/office-interactive-html/LICENSE) are included.

[Report a beta issue](https://github.com/Pachypodium-brevicaule/ppt-gardener/issues/new) with the command, OS, Office version and a redacted example. Please omit private files and internal reports.
