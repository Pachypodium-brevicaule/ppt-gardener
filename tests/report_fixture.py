"""Synthetic report regions for the policy tests."""
from pathlib import Path
import sys

from lxml import etree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ppt-gardener" / "scripts"))
from matrix import detect_matrices, render_matrix
from records import detect_records, render_records
from sections import detect_sections, render_sections
from focus_list import A, P, detect_focus, render_focus
from quality import contract, readable


TONE = dict(ink="#202827", accent="#415C55", paper="#FFFFFF", font="Malgun Gothic")
# Columns are in line order and then shift order. Each number is a first-pass yield.
LINES = ["1호 라인", "2호 라인", "3호 라인", "4호 라인"]
SHIFTS = ["주간", "석간", "야간"]
YIELD = [
    ["절단", 99.6, 99.4, 99.1, 99.3, 99.7, 99.4, 99.1, 98.9, 99.2, 99.5, 99.2, 99.4],
    ["프레스", 98.8, 98.7, 98.9, 98.9, 98.5, 98.3, 98.1, 98.5, 98.0, 98.2, 98.6, 98.4],
    ["정밀 가공", 97.6, 97.4, 97.2, 97.5, 97.8, 97.6, 97.1, 96.8, 97.2, 97.8, 97.5, 97.3],
    ["세척", 99.8, 99.5, 99.5, 99.9, 99.6, 99.4, 99.3, 99.8, 99.4, 99.2, 99.6, 99.0],
    ["조립", 98.4, 98.0, 98.2, 98.7, 98.3, 97.9, 97.8, 97.9, 97.4, 98.2, 97.5, 97.8],
    ["비전 검사", 96.5, 96.0, 95.3, 97.6, 97.2, 96.5, 96.7, 95.2, 92.1, 97.5, 96.3, 96.8],
    ["포장", 99.9, 99.8, 99.9, 99.6, 99.7, 99.8, 99.9, 99.5, 99.8, 99.7, 99.9, 99.8],
]
DOWNTIME = [
    ["설비", "정지 시간(분)", "정지 횟수(건)", "최장 정지(분)", "부품 교체(건)"],
    ["절단기", 34, 4, 14, 1], ["프레스", 52, 3, 26, 2], ["가공기", 86, 5, 37, 1],
    ["세척기", 21, 3, 11, 0], ["조립 로봇", 63, 6, 20, 1], ["비전 검사기", 115, 9, 32, 0],
    ["포장기", 28, 4, 10, 1],
]
SECTIONS = [
    ("야간 재검사 증가", "3호 라인의 야간 비전 검사 초회 합격률은 92.1%였다. 주간보다 4.6%p 낮았다. "
     "야간에 불합격으로 분류된 제품 80개를 다시 검사한 결과, 52개는 표면에 결함이 없었다."),
    ("조명과 표면 반사", "정상 제품 52개의 검사 영상을 확인하니 41개에서 같은 위치에 밝은 띠가 보였다. "
     "작업등의 각도를 바꾸고 같은 제품을 다시 촬영하자 41개 중 36개에서 밝은 띠가 사라졌다."),
    ("교대조 검증 계획", "야간 작업등의 위치를 고정하고 기존 설정과 새 설정으로 같은 제품을 각각 검사한다. "
     "정상 제품을 불량으로 판정하는 비율과 실제 결함을 놓치는 비율을 모두 비교한다."),
]
TASKS = [
    ("검사기 담당자", "가 작업등의 각도와 높이를 기록한다."),
    ("품질팀", "이 정상 제품 100개와 결함 제품 20개를 준비한다."),
    ("야간 교대조", "가 두 가지 조명 설정에서 같은 표본을 촬영한다."),
    ("공정 엔지니어", "가 설정별 판정 결과를 대조한다."),
    ("생산팀장", "이 검사 기준 변경 여부를 검토한다."),
]
CASES = {
    "matrix": ("열 그룹 비교", "생산 라인별 초회 합격률", "라인을 바꿔 보세요. 공정명은 고정되고 교대조별 수치가 바뀝니다.",
               detect_matrices, render_matrix),
    "records": ("행별 상세", "3호 라인 설비 정지 이력", "설비를 고르면 정지 시간과 횟수, 부품 교체 건수가 함께 표시됩니다.",
                detect_records, render_records),
    "sections": ("문단 넘기기", "야간 비전 검사 결과 분석", "오른쪽 위 번호를 눌러 관찰 결과부터 검증 계획까지 읽어 보세요.",
                 detect_sections, render_sections),
    "focus": ("목록 강조", "조명 비교 시험 준비", "발표할 항목을 누르면 해당 줄만 강조되고 나머지 항목도 그대로 보입니다.",
              detect_focus, render_focus),
}


def run(p, text, bold=False):
    r = ET.SubElement(p, A + "r")
    ET.SubElement(r, A + "rPr", b=str(int(bold)))
    ET.SubElement(r, A + "t").text = str(text)


def table_rows(kind):
    if kind == "records":
        return DOWNTIME, {}
    first = ["공정"]
    merges = {(0, 0): {"rowSpan": "2"}, (1, 0): {"vMerge": "1"}}
    for label in LINES:
        merges[0, len(first)] = {"gridSpan": "3"}
        first.append(label)
        for _ in range(2):
            merges[0, len(first)] = {"hMerge": "1"}
            first.append("")
    rows = [[name] + [f"{v:.1f}%" for v in values] for name, *values in YIELD]
    return [first, [""] + SHIFTS * len(LINES)] + rows, merges


def demo_shape(kind):
    """Minimal object in the same format as package_io.slide_objects."""
    table = kind in ("records", "matrix")
    node = ET.Element(P + ("graphicFrame" if table else "sp"))
    if table:
        rows, merges = table_rows(kind)
        graphic = ET.SubElement(node, A + "graphic")
        tbl = ET.SubElement(ET.SubElement(graphic, A + "graphicData"), A + "tbl")
        grid = ET.SubElement(tbl, A + "tblGrid")
        for _ in rows[0]:
            ET.SubElement(grid, A + "gridCol")
        for i, row in enumerate(rows):
            tr = ET.SubElement(tbl, A + "tr")
            for j, text in enumerate(row):
                c = ET.SubElement(tr, A + "tc", merges.get((i, j), {}))
                run(ET.SubElement(ET.SubElement(c, A + "txBody"), A + "p"), text)
    else:
        body = ET.SubElement(node, P + "txBody")
        for title, detail in (SECTIONS if kind == "sections" else TASKS):
            p = ET.SubElement(body, A + "p")
            if kind == "focus":
                ET.SubElement(ET.SubElement(p, A + "pPr"), A + "buChar", char="•")
            run(p, title, True)
            if kind == "sections":
                p = ET.SubElement(body, A + "p")
            run(p, detail)
    return dict(kind="graphicFrame" if table else "sp", id=2, box=[0, 0, 900, 384],
                node=node, text="\n".join("".join(p.itertext()) for p in node.iter(A + "p")), unsafe="")


def demo_region(kind):
    shape = demo_shape(kind)
    region, = CASES[kind][3]([shape])
    region.update(box=shape["box"], tone=readable(TONE, region))
    contract(region, {})
    return region
