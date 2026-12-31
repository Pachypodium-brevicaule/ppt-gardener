# Fill a rectangle with interactive HTML

These two Korean teaching slides illustrate the new `fill` workflow. [Try the space station example](https://pachypodium-brevicaule.github.io/ppt-gardener/#request) in your browser or [download the examples](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-examples.zip). For the commands below, install the requirements and Playwright Chromium from the full beta.2 source package, then run from the repository root. The command creates new files and refuses to overwrite old ones.

## A built-in motion experiment

The [editable slide](lesson-before.pptx) asks what happens when an astronaut pushes off a space station wall. Its title, closing question and speaker notes remain editable. Push with different strengths and observe the distance traveled every half second. This simplified example ignores drag and approximates the station as stationary relative to the cabin. The opposite wall brings the astronaut to rest. [NASA classroom material on inertia](https://www.nasa.gov/wp-content/uploads/2023/03/newtons-first-law-of-motion-stemonstration-508.pdf).

```sh
python ppt-gardener/scripts/upgrade.py inspect examples/requests/lesson-before.pptx
python ppt-gardener/scripts/upgrade.py fill examples/requests/lesson-before.pptx -o motion.pptx
python ppt-gardener/scripts/audit.py examples/requests/lesson-before.pptx motion.pptx
```

## A new activity written by an agent

The [math slide](pricing-before.pptx) asks for a way to vary unit price and quantity. The agent used the surrounding question to choose 1,200 won per notebook and four notebooks. Review [the standalone calculator](pricing.html) and [the mapping](plan.json) first. The mapping is tied to this exact PPTX. Pass `--reviewed-html` only with code you trust.

```sh
python ppt-gardener/scripts/upgrade.py fill examples/requests/pricing-before.pptx --spec examples/requests/plan.json --reviewed-html -o pricing.pptx
python ppt-gardener/scripts/audit.py examples/requests/pricing-before.pptx pricing.pptx
```

For other subjects, direct the agent to [the skill](../../ppt-gardener/SKILL.md). It should inspect the request, author and test a suitable local activity, then place it using [this contract](../../ppt-gardener/references/prompt-boxes.md). The command alone only recognizes built-in activities. Do not put file paths, site credentials or executable code in request boxes.

## 한국어로 시작하기

PPT에서 사각형 하나를 그린 뒤 원하는 동작을 대괄호 안에 적으세요. 예를 들어 `[우주정거장에서 벽을 밀면 어떻게 앞으로 나아가는지 보여 줘]`라고 적고 에이전트에 아래처럼 요청합니다.

> $ppt-gardener 이 PPT의 대괄호 안에 적은 설명대로 직접 조작할 수 있는 HTML을 만들어 그 칸에 넣어 줘. 제목과 나머지 내용은 그대로 둬.

도형을 그룹으로 묶거나 다른 개체와 겹치지 않게 합니다. 너무 작은 칸이나 애니메이션이 연결된 개체는 보류됩니다. 위 과학 예시는 내장 양식으로 바로 실행할 수 있습니다. 단가 계산기처럼 새로운 주제는 AI 에이전트가 HTML을 작성하고 검사합니다. 원본 옆에 새 파일을 만들고 나중에 다시 검사할 때는 결과와 같은 이름의 `.assets` 폴더를 함께 보관하세요. Office 재생은 사용 환경에 따라 달라집니다.
