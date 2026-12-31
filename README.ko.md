# PPT Gardener

**기존 PPT의 레이아웃을 정리하고, 필요한 부분에만 HTML로 기능을 더합니다.** 공개 베타

파워포인트 보고서를 다듬는 Python 도구이자 AI 에이전트 스킬입니다. 원래 색상과 구성을 살리고 주변 개체까지 옮겨 공간을 확보합니다. 배치만 고쳐도 읽기 좋은 곳은 그대로 편집할 수 있게 둡니다. 슬라이드에 없는 기능이 필요하다면 [사각형에 설명을 적어](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#request) 그 위치에 HTML을 넣을 수도 있습니다.

[브라우저에서 체험하기](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/) · [설치와 실행](#설치와-실행) · [베타 다운로드](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-v0.1.0-beta.2.zip) · [32초 카드뉴스](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-cards-ko.mp4) · [English](README.md)

[![기존 PPT의 원본, 배치 정리, HTML 적용 단계를 오가는 체험 화면. 연도별 설명과 표 비교, 사진 넘기기, 우주정거장 실험을 선택할 수 있습니다.](media/walkthrough-ko.png)](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/)

> “이 PPT 좀 깔끔하게 정리해 줘. 원래 디자인은 살리고, 차트에서 연도를 누르면 그해 설명을 볼 수 있으면 좋겠어.”

| 기존 슬라이드 | 배치 정리 | HTML로 더하는 기능 |
| --- | --- | --- |
| 연간 매출 보고서 | 단일 계열 차트와 설명을 연도별로 맞춥니다. | [막대를 누르면](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#years) 전체 추이는 그대로 두고 그해의 설명만 보여 줍니다. |
| 설비 정지 이력 | 줄글 속 수치를 편집 가능한 표로 정리합니다. | [두 행을 고르면](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#compare) 모든 행을 보여 주면서 정지 시간 차이를 계산합니다. |
| 과학 수업 | 원하는 위치에 사각형을 그리고 대괄호 안에 설명을 씁니다. | [설명을 누르면](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#request) 벽을 미는 힘을 바꿔 보며 우주정거장에서의 운동을 관찰할 수 있습니다. |
| 전시회 참관 보고서 | 겹친 사진을 정렬하고 메모를 읽을 공간을 확보합니다. | [사진만 한 장씩 넘깁니다.](https://pachypodium-brevicaule.github.io/ppt-gardener/ko/#gallery) 제목과 메모는 PPT에서 계속 편집할 수 있습니다. |

보고서에서는 **원본 → 배치 정리 → HTML 적용**을 비교하세요. 과학 수업에서는 요청 상자를 눌러 완성된 실험을 열어 보세요. 매출 차트는 웹 체험용 예시입니다. 내려받는 [예시 PPTX](examples/after.pptx)에는 설비 이력표와 전시회 사진이 들어 있습니다.

**[공개 베타 · v0.1.0-beta.2](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/tag/v0.1.0-beta.2)**에서는 사본으로 먼저 확인해 주세요. Office 버전과 조직 정책에 따라 HTML 재생이 제한될 수 있습니다. 영상은 PowerPoint 편집 화면을 재구성하고 브라우저에서 실제 HTML을 조작한 장면을 담았습니다.

## PPT 빈칸에 설명만 적으면 어떻게 되나요?

사각형에 `[우주정거장에서 벽을 밀면 어떻게 움직이는지 보여 줘]`라고 적고 에이전트에 “이 칸에 설명대로 HTML을 만들어 넣어 줘”라고 요청하세요. 발로 벽을 미는 세기를 선택해 실험할 수 있습니다. 상자 바깥의 제목과 설명은 그대로 남습니다.

`fill` 명령에는 우주정거장 실험과 우주선 게임이 내장돼 있습니다. 단가와 수량을 조절하는 계산기처럼 새로운 주제는 AI 에이전트가 그 요청에 맞는 HTML을 작성하고 검사합니다. [두 예시와 실행 방법](examples/requests/README.md#한국어로-시작하기)을 참고하세요. [실습 파일 ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-examples.zip)에는 수업용 PPTX 원본과 결과물, 우주선 게임, 오프라인 HTML 체험 파일이 들어 있습니다.

## PPT에 HTML을 넣으면 무엇이 달라지나요?

넓은 표는 기준 열을 남겨 두고 나머지 열을 묶어 바꿔 볼 수 있습니다. 긴 본문도 내용이 독립적이면 항목을 골라 읽을 수 있습니다. 연결선이 있는 도식이나 한 번에 비교해야 하는 내용은 함께 보이도록 유지합니다. 연도별 설명은 단일 계열 차트의 각 연도에 대응하는 메모가 있어야 합니다.

아래는 [보고서 정리 영상](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-demo-ko.mp4)과 [사진 갤러리 18초 영상](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-short-ko.mp4)에 사용한 예시 자료입니다.

[영문 원본](examples/before.pptx) → [편집 가능한 정렬본](examples/after.assets/structured.pptx) → [HTML 적용본](examples/after.pptx)

[사진 갤러리](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/gallery.html)와 [비교표](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/comparison.html)를 내려받아 브라우저에서 직접 눌러볼 수 있습니다. 비교표에서 **Mill**과 **Vision system**을 선택하면 설비 7대를 한 화면에 유지한 채 정지 시간 차이 29분을 보여 줍니다. 이 예시는 어느 칸을 눌러도 **총 정지 시간**을 기준으로 두 행을 비교합니다. 세 번째 행을 고르면 처음 고른 행이 빠집니다.

[두 행을 고른 상태의 비교표 보기](media/compare.png)

## 설치와 실행

압축을 푼 폴더에서 Python 3.10 이상을 사용하세요. 별도 가상 환경을 권장합니다. 예시 실행에는 AI 서비스가 필요하지 않습니다.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python ppt-gardener/scripts/upgrade.py clean examples/before.pptx --plan examples/plan.json --active high --compare-column 3 -o demo-result.pptx
python ppt-gardener/scripts/audit.py examples/before.pptx demo-result.pptx
```

에이전트에는 [SKILL.md](ppt-gardener/SKILL.md)를 지정하거나 [스킬 전용 ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.2/ppt-gardener-skill-v0.1.0-beta.2.zip)의 `ppt-gardener` 폴더를 스킬 경로에 설치합니다. 에이전트가 사용하는 Python 환경에도 위 의존성을 설치하세요.

> $ppt-gardener 이 PPT 좀 깔끔하게 정리해 줘. 원래 색과 설명은 살리고, 겹친 사진은 넘겨 보게 해 줘. 설비별 정지 시간은 표에서 두 행을 골라 비교하고 싶어.

## 내 PPT에서 배치와 HTML 적용 범위 정하기

먼저 `inspect` 결과에서 `recovery_candidates`를 확인하세요. 다른 구조가 먼저 감지되면 복원 후보가 나타나지 않을 수도 있습니다. 사진 후보 `photos`를 복원 계획에 쓸 때는 `gallery`로 지정합니다. 숫자 메모 `numeric_notes`는 원문을 보고 `records` 또는 `matrix`로 연결합니다. [원본별 계획 작성 예시](ppt-gardener/references/recovery.ko.md)를 참고하세요.

이미 구조가 있는 슬라이드는 아래 순서로 정리할 수 있습니다. `held` 결과라면 새 PPTX가 없으므로 마지막 검사를 생략하세요.

```sh
python ppt-gardener/scripts/upgrade.py inspect input.pptx --summary
python ppt-gardener/scripts/upgrade.py clean input.pptx --active medium -o cleaned.pptx
python ppt-gardener/scripts/audit.py input.pptx cleaned.pptx
```

- **Low**는 편집 가능한 배치를 우선합니다. **Medium**이 기본값입니다. **High**는 독립된 장문도 추가로 검토합니다. HTML 개수는 자료에 따라 같을 수 있습니다.
- 흩어진 사진과 줄글은 [복원 절차](ppt-gardener/references/recovery.ko.md)에 따라 에이전트나 사람이 원본별 계획을 작성해야 합니다. 예시의 계획은 예시 파일에서만 동작합니다.
- 두 행 비교는 단순한 복원 표 한 개에 `--plan`, `--active high`, `--compare-column N`을 함께 지정합니다. 이름 열이 1번입니다. 정렬본은 `demo-result.assets/structured.pptx`에 남습니다.
- 변환본의 HTML 내부 값을 수정하려면 원본을 고쳐 다시 변환합니다. 자료와 검사 폴더에 원본 데이터가 남을 수 있습니다. 예시는 가상 보고서와 AI 생성 사진을 사용합니다.

## 요청한 슬라이드가 바뀌었는지 확인하기

파일 검사에 통과해도 문제 슬라이드가 그대로 남을 수 있습니다. [최신 소스 ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/archive/refs/heads/main.zip)에 포함된 [평가자](ppt-gardener/scripts/evaluate.py)는 요청한 슬라이드의 변경 여부와 추가 복원 후보를 따로 표시합니다. 베타 2부터 설치 ZIP에도 포함됩니다.

```sh
python ppt-gardener/scripts/evaluate.py examples/before.pptx examples/after.pptx --expect-slides 1,2
```

원본과 결과물 경로, 확인할 슬라이드 번호를 바꿔 실행하세요. 요청한 쪽이 그대로면 종료 코드 2를 반환합니다. XML이 바뀐 사실만 확인하므로 디자인과 PowerPoint 재생은 따로 확인해 주세요.

[사용 가이드](ppt-gardener/references/guide.ko.md) · [실행 옵션](ppt-gardener/references/run.ko.md) · [오류 신고](https://github.com/Pachypodium-brevicaule/ppt-gardener/issues/new) · [HTML 변환기 출처](vendor/office-interactive-html/SOURCE.md)
