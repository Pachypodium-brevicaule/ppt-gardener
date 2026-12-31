# PPT Gardener · 공개 베타

**레이아웃 정리부터 HTML 도입까지**

“이 PPT 좀 깔끔하게 정리해 줘.” 기존 파워포인트의 색상과 구조를 살리면서 흩어진 사진과 숫자 메모를 정리합니다. 제목과 본문은 편집할 수 있게 두고, 사진을 넘기거나 표에서 행을 비교할 때 유용한 부분만 HTML 개체로 바꿉니다.

[English](README.md) · [베타 다운로드](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-v0.1.0-beta.1.zip) · [한국어 18초 영상](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-short-ko.mp4) · [한국어 32초 영상](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-demo-ko.mp4)

**v0.1.0-beta.1**은 공개 테스트 버전입니다. 사본에서 먼저 확인하세요. 영상은 PowerPoint 편집 화면을 재구성하고 실제 HTML을 브라우저에서 조작한 결과를 연결했습니다. Office 버전과 조직 정책에 따라 실행이 제한될 수 있습니다.

## 먼저 체험하기

[영문 원본](examples/before.pptx) → [편집 가능한 정렬본](examples/after.assets/structured.pptx) → [HTML 적용본](examples/after.pptx)

[사진 갤러리](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/gallery.html)와 [비교표](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/comparison.html)를 내려받아 브라우저에서 직접 눌러볼 수 있습니다. 비교표에서 **Mill**과 **Vision system**을 선택하면 설비 7대를 한 화면에 유지한 채 정지 시간 차이 29분을 보여 줍니다.

![두 행을 고른 상태의 비교표](media/compare.png)

## 설치와 실행

압축을 푼 폴더에서 Python 3.10 이상을 사용하세요. 별도 가상 환경을 권장합니다. 예시 실행에는 AI 서비스가 필요하지 않습니다.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python ppt-gardener/scripts/upgrade.py clean examples/before.pptx --plan examples/plan.json --active high --compare-column 3 -o demo-result.pptx
python ppt-gardener/scripts/audit.py examples/before.pptx demo-result.pptx
```

에이전트에는 [SKILL.md](ppt-gardener/SKILL.md)를 지정하거나 [스킬 전용 ZIP](https://github.com/Pachypodium-brevicaule/ppt-gardener/releases/download/v0.1.0-beta.1/ppt-gardener-skill-v0.1.0-beta.1.zip)의 `ppt-gardener` 폴더를 스킬 경로에 설치합니다. 에이전트가 사용하는 Python 환경에도 위 의존성을 설치하세요.

> $ppt-gardener 이 PPT 좀 깔끔하게 정리해 줘. 원래 색과 설명은 살리고, 겹친 사진은 넘겨 보게 해 줘. 설비별 정지 시간은 표에서 두 행을 골라 비교하고 싶어.

본인 파일은 아래 순서로 검사합니다. `held` 결과라면 새 PPTX가 없으므로 마지막 검사를 생략하세요.

```sh
python ppt-gardener/scripts/upgrade.py inspect input.pptx --summary
python ppt-gardener/scripts/upgrade.py clean input.pptx --active medium -o cleaned.pptx
python ppt-gardener/scripts/audit.py input.pptx cleaned.pptx
```

- **Low**는 편집 가능한 배치를 우선합니다. **Medium**이 기본값입니다. **High**는 독립된 장문도 추가로 검토합니다. HTML 개수는 자료에 따라 같을 수 있습니다.
- 흩어진 사진과 줄글은 [복원 절차](ppt-gardener/references/recovery.ko.md)에 따라 에이전트나 사람이 원본별 계획을 작성해야 합니다. 예시의 계획은 예시 파일에서만 동작합니다.
- 두 행 비교는 단순한 복원 표 한 개에 `--plan`, `--active high`, `--compare-column N`을 함께 지정합니다. 이름 열이 1번입니다. 정렬본은 `demo-result.assets/structured.pptx`에 남습니다.
- 변환본의 HTML 내부 값을 수정하려면 원본을 고쳐 다시 변환합니다. 자료와 검사 폴더에 원본 데이터가 남을 수 있습니다. 예시는 가상 보고서와 AI 생성 사진을 사용합니다.

[사용 가이드](ppt-gardener/references/guide.ko.md) · [실행 옵션](ppt-gardener/references/run.ko.md) · [오류 신고](https://github.com/Pachypodium-brevicaule/ppt-gardener/issues/new) · [HTML 변환기 출처](vendor/office-interactive-html/SOURCE.md)
