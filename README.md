# PPT Gardener · AI PowerPoint cleanup for existing slides

**From layout cleanup to interactive HTML in PowerPoint.** Public beta.

> “Can you clean up this PowerPoint without changing the design?”

PPT Gardener is a Python CLI and an AI agent skill for editing an existing PPTX. Fix overlapping photos, turn notes into an editable table, or embed a **clickable gallery** and compare two rows without leaving the slide. Surrounding titles and text stay editable. For scattered photos and numbers in prose, an agent or a person maps the source objects first.

**[Try the photo gallery](https://pachypodium-brevicaule.github.io/ppt-gardener/) · [Compare two rows](https://pachypodium-brevicaule.github.io/ppt-gardener/#compare)** · [한국어로 체험하기](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/)

No installation or file upload. Switch between **Original**, **Layout** and **Interactive** in either example.

[Download the beta](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-v0.1.0-beta.1.zip) · [English demo · 32 s](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-demo-en.mp4) · [Release notes](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/tag/v0.1.0-beta.1) · [한국어](README.ko.md)

[![Nine overlapping photos move into a grid, then become a gallery within the original slide. Click to download the English video.](media/gallery.gif)](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-short-en.mp4)

**Public beta · v0.1.0-beta.1** — Try a copy of a deck first. Office playback depends on the version and organization policy. The demo uses an illustrated PowerPoint window with real HTML states captured in a browser.

## How do I clean up a PowerPoint and keep the original design?

- [Original PowerPoint](examples/before.pptx) → [Editable layout](examples/after.assets/structured.pptx) → [Interactive PowerPoint](examples/after.pptx)
- [Photo gallery](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/gallery.html) · [Comparison table](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/comparison.html) — Download either HTML file and open it in a browser. No Python or Office installation is needed for these two examples.

**Slide 1** starts with nine overlapping exhibition photos. After alignment, only the photo area becomes a gallery. Choose a thumbnail or use the arrows. The text beside it stays in place.

**How do I compare rows in PowerPoint?** Slide 2 starts with maintenance notes. The agent maps 28 values into an editable table. In the interactive copy, select **Mill** and **Vision system**. All seven rows remain visible. The table shows a **29-minute difference** between 86 and 115 minutes of total downtime. Clicking any cell selects its row. The metric stays on **Downtime**, even when you click a cell in **Longest stop**. A third selection replaces the oldest one.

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

## How do I fix overlapping pictures and messy slides in my own PPTX?

Start with `inspect` and read `recovery_candidates`. Hints can be absent when another layout already matched. For overlapping pictures or unstructured numbers, follow the [plan guide](ppt-gardener/references/recovery.md) **before** relying on automatic cleanup. A `photos` hint maps to a `gallery` region. For `numeric_notes`, first determine whether each figure belongs to a `records` or `matrix` table.

For slides that already have a recognizable layout, run these commands from the repository root.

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

## Did it fix the slide I asked about?

A successful package audit can still leave a problem slide untouched. The [evaluator](ppt-gardener/scripts/evaluate.py) in the [main checkout](https://github.com/Pachypodium-brevicaule/ppt-gardener/archive/refs/heads/main.zip) reports changes by slide. The original beta.1 release ZIP predates this command.

```sh
python ppt-gardener/scripts/evaluate.py examples/before.pptx examples/after.pptx --expect-slides 1,2
```

For your own deck, substitute the original and generated PPTX and list the requested slide numbers. Keep the matching `.assets` directory. Exit code 2 flags an unchanged requested slide. Review any remaining recovery hints. An XML change alone does not prove a better layout. Inspect the actual slide and test Office playback separately.

## When should I embed HTML in PowerPoint?

Use a photo gallery when the audience needs to see one picture at a time, or an interactive table when people choose the comparison during a meeting. For a single fixed conclusion, keep a plain table with one clear sentence. To embed a local HTML file you have already built, see [Office Interactive HTML](https://github.com/Pachypodium-brevicaule/office-interactive-html).

**한국어** · [이 PPT 좀 깔끔하게 정리해 줘](README.ko.md) · [PPT 사진 정렬과 HTML 갤러리](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/) · [파워포인트 표 비교](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#compare)

## What the beta checks

The English example preserves nine source photos and 28 mapped numeric cells. Its [report](examples/after.assets/report.json) records 76 browser checks at two sizes. The audit verifies the PPTX package, source links, previews and embedded HTML. Browser checks do not establish that a specific Office installation will run the objects.

- Keep the original and editable layout for later data changes, printing or environments where interactive objects cannot run. HTML regions are separate objects. A static preview shows only the first state.
- Review the source map for semantic errors. Some detectors target Korean-language reports. Ambiguous mappings and unsupported layouts can be held.
- Input files, extracted data, previews and output decks may contain sensitive material. Keep them private. The examples use fictional data and AI-generated photos.
- The embedded HTML writer comes from [Office Interactive HTML](https://github.com/Pachypodium-brevicaule/office-interactive-html). Its [source record](vendor/office-interactive-html/SOURCE.md) and [MIT license](vendor/office-interactive-html/LICENSE) are included.

[Report a beta issue](https://github.com/Pachypodium-brevicaule/ppt-gardener/issues/new) with the command, OS, Office version and a redacted example. Please omit private files and internal reports.
