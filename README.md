# PPT Gardener

**Clean up existing PowerPoint layouts and add interactive HTML only where it helps.** Public beta.

PPT Gardener is a Python CLI and an AI agent skill for editing existing PPTX files. It rearranges objects while preserving the original palette. Where people need to compare rows, explore a chart or browse photos, it can embed HTML in that part of the slide. Surrounding titles and text stay editable. To create something new, [describe it in a rectangle](https://pachypodium-brevicaule.github.io/ppt-gardener/#request) and ask the agent to fill that space.

[Try the browser demo](https://pachypodium-brevicaule.github.io/ppt-gardener/) · [Install](#install) · [Download the beta](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-v0.1.0-beta.2.zip) · [English video · 32 s](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-demo-en.mp4) · [한국어](README.ko.md)

[![Browser demo with a year chart, comparison table, gallery and a space station experiment.](media/walkthrough-en.png)](https://pachypodium-brevicaule.github.io/ppt-gardener/)

> “Can you clean up this PowerPoint without changing the design? I want to click a year and see what happened.”

| Existing slide | Layout cleanup | Interactive HTML |
| --- | --- | --- |
| Annual sales | Match each note to its year on a single-series chart. | [Select a year](https://pachypodium-brevicaule.github.io/ppt-gardener/#years) to read its note while the full trend stays visible. |
| Maintenance log | Turn numbers in prose into an editable table. | [Compare two rows](https://pachypodium-brevicaule.github.io/ppt-gardener/#compare) and see the difference without hiding the other rows. |
| Science lesson | Mark the available space with a rectangle containing a request in brackets. | [Open an experiment](https://pachypodium-brevicaule.github.io/ppt-gardener/#request) and change the strength of an astronaut’s push off a wall. |
| Trade show report | Align overlapping photos and leave room for the field notes. | [Browse a clickable gallery](https://pachypodium-brevicaule.github.io/ppt-gardener/#gallery) in the photo area. |

Switch between **Original**, **Layout** and **Interactive HTML** in the report examples. In the science lesson, click the request box to try the finished experiment. No installation or upload is required. The sales walkthrough illustrates the year-chart feature. The [example PPTX](examples/after.pptx) contains the table and gallery.

**[Public beta · v0.1.0-beta.2](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/tag/v0.1.0-beta.2)** — Start with a copy. HTML playback depends on your Office version and organization policy. The video uses a reconstructed PowerPoint window and browser captures of the actual HTML.

## Can an AI agent fill a blank part of my slide?

Draw a rectangle and put a request like `[Show how astronauts move forward in a space station]` inside it. Ask the agent to fill that box. PPT Gardener reads the actual position, embeds a working HTML activity and keeps the surrounding PowerPoint objects editable.

The `fill` command recognizes a wall-push experiment and a rocket game offline. For a different subject, the agent authors a new local component and tests it before placement. [Try the editable lessons and commands](examples/requests/README.md) or read the [agent workflow](ppt-gardener/references/prompt-boxes.md). [Download the Korean examples ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-examples.zip) for the input and output decks, rocket game and offline browser demo. [Watch the Korean walkthrough](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-cards-ko.mp4) (32 seconds).

## How do I clean up a PowerPoint and keep the original design?

[Original PowerPoint](examples/before.pptx) → [Editable layout](examples/after.assets/structured.pptx) → [Interactive PowerPoint](examples/after.pptx)

**How do I compare rows in PowerPoint?** Slide 2 starts with maintenance notes. An agent maps 28 values to the source. In the [interactive table](https://pachypodium-brevicaule.github.io/ppt-gardener/#compare), select **Mill** and **Vision system**. All seven rows remain visible. The difference in total downtime is **29 minutes** (115 − 86). Clicking any cell selects its row. A third selection replaces the oldest one.

[View the selected rows and the 29-minute difference](media/compare.png)

**How do I fix overlapping photos?** Slide 1 starts with nine exhibition photos. After alignment, only the photo area becomes a gallery. Choose a thumbnail or use the arrows. The text beside it stays in place. [Watch the 18-second preview](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-short-en.mp4).

Download the [comparison table](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/comparison.html) or [photo gallery](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/gallery.html) to try the standalone HTML files in your browser.

## Install

PPT Gardener is a local Python tool and an agent skill. You can run the examples without an AI service. For a new, unstructured slide, an agent or a person must identify which source objects and values belong together.

1. Extract the [beta ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-v0.1.0-beta.2.zip) or clone this repository. Open a terminal in the folder containing this README.
2. Use Python 3.10 or newer, preferably in a virtual environment.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
```

For an agent, open this folder and point it to [SKILL.md](ppt-gardener/SKILL.md). For a standalone installation, unpack the [skill ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-skill-v0.1.0-beta.2.zip) in your agent's skills directory so it contains `ppt-gardener/SKILL.md`. That archive includes the HTML converter. Install the dependencies in the Python environment your agent uses.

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

A successful package audit can still leave a problem slide untouched. The [evaluator](ppt-gardener/scripts/evaluate.py) in the [main checkout](https://github.com/Pachypodium-brevicaule/ppt-gardener/archive/refs/heads/main.zip) reports changes by slide. Beta 2 includes it in both the full and skill ZIPs.

```sh
python ppt-gardener/scripts/evaluate.py examples/before.pptx examples/after.pptx --expect-slides 1,2
```

For your own deck, substitute the original and generated PPTX and list the requested slide numbers. Keep the matching `.assets` directory. Exit code 2 flags an unchanged requested slide. Review any remaining recovery hints. An XML change alone does not prove a better layout. Inspect the actual slide and test Office playback separately.

## When should I embed HTML in PowerPoint?

Keep a fixed conclusion or a diagram with linked labels visible. Use a year chart when people ask what changed in a specific year. Use grouped columns to keep reference values in view while switching periods. For independent passages, readers can choose a section. A photo gallery works when people need one picture at a time. To embed a local HTML file you have already built, see [Office Interactive HTML](https://github.com/Pachypodium-brevicaule/office-interactive-html).

**한국어** · [이 PPT 좀 깔끔하게 정리해 줘](README.ko.md) · [연도별 차트 설명](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#years) · [PPT 사진 정렬과 HTML 갤러리](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#gallery) · [파워포인트 표 비교](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#compare)

## What the beta checks

The English example preserves nine source photos and 28 mapped numeric cells. Its [report](examples/after.assets/report.json) records 76 browser checks at two sizes. The audit verifies the PPTX package, source links, previews and embedded HTML. Browser checks do not establish that a specific Office installation will run the objects.

- Keep the original and editable layout for later data changes, printing or environments where interactive objects cannot run. HTML regions are separate objects. A static preview shows only the first state.
- Review the source map for semantic errors. Some detectors target Korean-language reports. Ambiguous mappings and unsupported layouts can be held.
- Input files, extracted data, previews and output decks may contain sensitive material. Keep them private. The examples use fictional data and AI-generated photos.
- The embedded HTML writer comes from [Office Interactive HTML](https://github.com/Pachypodium-brevicaule/office-interactive-html). Its [source record](vendor/office-interactive-html/SOURCE.md) and [MIT license](vendor/office-interactive-html/LICENSE) are included.

[Report a beta issue](https://github.com/Pachypodium-brevicaule/ppt-gardener/issues/new) with the command, OS, Office version and a redacted example. Please omit private files and internal reports.
