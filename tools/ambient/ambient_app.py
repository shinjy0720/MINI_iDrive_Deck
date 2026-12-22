#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MINIAmbient 플러그인 폴더 만들기(CI, 표준 라이브러리만): manifest + 화면 XML + 그림 묶음(커밋된 zip) + 한글판 프로그램(.so).
  python3 tools/ambient/ambient_app.py <출력 폴더> <libMINIAmbient.so>"""
import shutil, sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ambient_layout as L  # noqa: E402

APP = "MINIAmbient"
MANIFEST = """<?xml version='1.0' encoding='utf-8'?>
<plugin>
  <name>MINIAmbient</name>
  <type>App</type>
  <file>{pluginDir}/MINIAmbient</file>
  <config>
    <autoStart>yes</autoStart>
    <dependencies>
      <pluginAppConnector>
        <type>Etch</type>
        <id>102</id>
        <asyncCallbacks>yes</asyncCallbacks>
      </pluginAppConnector>
    </dependencies>
    <parameters>
      <DescFile>{pluginDir}/MINIAmbient.xml</DescFile>
      <ImageDBFile>{pluginDir}/%s</ImageDBFile>
    </parameters>
  </config>
</plugin>
"""

# 모델 번호(native/src/plugins/ambient.cpp 와 같음)
M_BG, M_CLEAR = 200, 201
M_SET_FILL, M_SET_TEXT, M_APPLY_FILL, M_APPLY_TEXT, M_RING = 210, 212, 214, 215, 216
M_BAR, M_SWATCH, M_OUTLINE = 217, 220, 226
M_HEX, M_CAP_TOGGLE, M_VALUE = 240, 243, 244
# 동작 번호
A_SET, A_MINUS, A_PLUS, A_SLOT, A_RESET, A_APPLY = 30, 40, 41, 50, 60, 61
A_MINUS5, A_PLUS5 = 70, 71   # 12/22: ±5 (70 + 2*채널, 71 + 2*채널)


def props(e, box, selectable=None):
    p = ET.SubElement(e, "properties")
    x, y, w, h = box
    for k, v in ((20, x), (21, y), (9, w), (10, h)):
        ET.SubElement(p, "property", id=str(k), value=str(v))
    if selectable is not None:
        ET.SubElement(p, "property", id="2", value="false")
        ET.SubElement(p, "property", id="3", value="true")
    return e


def xml():
    root = ET.Element("pluginApps")
    app = ET.SubElement(root, "pluginApp", applicationType="VehicleInformation", applicationWeight="205", text="엠비언트 조명")
    ent = ET.SubElement(app, "entryButton", id="1", action="10", previewModel="64803")
    ET.SubElement(ET.SubElement(ent, "properties"), "property", id="23", value="2")
    acts = ET.SubElement(app, "actions")
    ET.SubElement(acts, "hmiAction", id="10", target="100")
    ids = [A_SET, A_SET + 1] + [A_MINUS + 2 * i for i in range(3)] + [A_PLUS + 2 * i for i in range(3)] + \
          [A_MINUS5 + 2 * i for i in range(3)] + [A_PLUS5 + 2 * i for i in range(3)] + \
          [A_SLOT + k for k in range(6)] + [A_RESET, A_APPLY]
    for a in sorted(ids):
        ET.SubElement(acts, "raAction", id=str(a))
    models = ET.SubElement(app, "models")

    def img(mid, image):
        ET.SubElement(models, "imageIdModel", id=str(mid), imageId=str(image))
    q = L.qindex(L.DEFAULTS[0][0])
    img(65300, L.IMG_LINE + q); img(64801, 64802)
    ET.SubElement(models, "raPreviewModel", id="64803", modelType="StatePreview", previewState="64800")
    img(M_BG, L.IMG_BG); img(M_CLEAR, L.IMG_CLEAR)
    for k in range(2):
        img(M_SET_FILL + k, L.IMG_SET_FILL + q if k == 0 else L.IMG_CLEAR)
        img(M_SET_TEXT + k, L.IMG_SET_TEXT + 2 * k)
    img(M_APPLY_FILL, L.IMG_APPLY_FILL + q); img(M_APPLY_TEXT, L.IMG_APPLY_TEXT); img(M_RING, L.IMG_RING + q)
    for i in range(3):
        img(M_BAR + i, L.IMG_BAR + i * 64 + (L.DEFAULTS[0][0][i] + 2) // 5)
    for k in range(6):
        img(M_SWATCH + k, L.IMG_SWATCH + k); img(M_OUTLINE + k, L.IMG_OUTLINE if k == 0 else L.IMG_CLEAR)
    for m in [M_HEX, M_CAP_TOGGLE] + [M_VALUE + i for i in range(3)]:
        ET.SubElement(models, "raDataModel", id=str(m), modelType="Richtext")

    states = ET.SubElement(app, "hmiStates")
    st = ET.SubElement(states, "hmiState", id="100", text="엠비언트 조명")
    c = ET.SubElement(st, "components")
    n = [400]

    def image(model, box):
        n[0] += 1; props(ET.SubElement(c, "image", id=str(n[0]), model=str(model)), box, selectable=False)

    def label(model, box):
        n[0] += 1; props(ET.SubElement(c, "label", id=str(n[0]), model=str(model)), box)

    def button(action, box):
        n[0] += 1; props(ET.SubElement(c, "button", id=str(n[0]), action=str(action), imageModel=str(M_CLEAR)), box)

    image(M_BG, (0, 0, L.BG_W, L.BG_H))
    props(ET.SubElement(c, "image", id="65301", model="65300"), (0, 2, 1260, 3))
    for k in range(2):
        image(M_SET_FILL + k, L.SET_BTN[k]); image(M_SET_TEXT + k, L.SET_BTN[k])
    image(M_RING, L.RING_BOX)
    for i in range(3):
        image(M_BAR + i, L.TRACK[i])
    for k in range(6):
        image(M_OUTLINE + k, L.OUTLINE[k]); image(M_SWATCH + k, L.SWATCH[k])
    image(M_APPLY_FILL, L.APPLY); image(M_APPLY_TEXT, L.APPLY)
    label(M_CAP_TOGGLE, L.CAP_TOGGLE)
    label(M_HEX, L.HEX_BOX)
    for i in range(3):
        label(M_VALUE + i, L.VALUE[i])
    # 버튼(컨트롤러 순서: 위 → 아래, 왼 → 오른)
    for k in range(2):
        button(A_SET + k, L.SET_BTN[k])
    # 12/22 실차: 막대 터치용 투명 버튼 156개(gauge-v34~)를 넣으면 그 뒤 버튼(−/+, 색 칸, 원래대로, 적용)이 전부 안 눌림 —
    # 한 화면 버튼 수 한도로 보임(다른 게이지 화면은 4~8개). 터치 칸은 뺌, 값은 −/+ 1씩.
    for i in range(3):
        button(A_MINUS5 + 2 * i, L.MINUS5[i]); button(A_MINUS + 2 * i, L.MINUS[i])
        button(A_PLUS + 2 * i, L.PLUS[i]); button(A_PLUS5 + 2 * i, L.PLUS5[i])
    for k in range(6):
        button(A_SLOT + k, L.SWATCH[k])
    button(A_RESET, L.RESET); button(A_APPLY, L.APPLY)

    pv = ET.SubElement(ET.SubElement(states, "hmiState", id="64800"), "components")
    e = ET.SubElement(pv, "image", id="64804", model="64801")
    p = ET.SubElement(e, "properties")
    for k, v in ((3, "true"), (9, 400), (10, 300), (20, 6), (21, 54)):
        ET.SubElement(p, "property", id=str(k), value=str(v))
    ET.indent(root)
    return "<?xml version='1.0' encoding='utf-8'?>\n" + ET.tostring(root, encoding="unicode") + "\n"


def build(out: Path, so: Path):
    d = out / APP
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / (APP + ".manifest")).write_text(MANIFEST % L.IMAGES_ZIP, encoding="utf-8")
    (d / (APP + ".xml")).write_text(xml(), encoding="utf-8")
    shutil.copyfile(HERE / L.IMAGES_ZIP, d / L.IMAGES_ZIP)
    if not so.is_file():
        raise SystemExit("엠비언트 프로그램이 없습니다: %s (먼저 bash native/build.sh)" % so)
    shutil.copyfile(so, d / ("lib" + APP + ".so"))
    # 12/20: 엠비언트 조사용 읽기 전용 도구(헤드유닛 MOST 진단 통로로 BDC 코딩 읽기) — 설치 앱의 'BDC·헤드유닛 읽기'가 SSH 로 돌림.
    # 이름이 -qnx 로 끝나 설치 앱이 실행 권한(755)으로 올린다.
    tool = so.parent / "ambient-bdc-qnx"
    if not tool.is_file():
        raise SystemExit("엠비언트 조사 도구가 없습니다: %s (먼저 bash native/build.sh)" % tool)
    shutil.copyfile(tool, d / "ambient-bdc-qnx")
    return d


if __name__ == "__main__":
    print(build(Path(sys.argv[1]), Path(sys.argv[2])))
