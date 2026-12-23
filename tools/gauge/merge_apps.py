# MINI APPS: 여러 덱의 RHMI 디스크립터(<pluginApp>)를 하나로 병합한다.
# 각 덱의 '구조 id'(요소 id, action/target/model/textModel/parentId 참조)와 '리소스 id'(imageId)에 덱별 base 를 더한다.
# base 는 네이티브(deck_base.h kBase)와 반드시 일치: Boost 0, Shift 0x10000, Launch 0x20000, Codes 0x30000, Ambient 0x40000.
#
# 오프셋 규칙(요소별):
#   - <property id=..> 의 id 는 '표준 속성 타입'(23=가시성 등) → 절대 오프셋하지 않음.
#   - 그 밖 요소의 id, 그리고 action/target/model/textModel/parentId/imageId 속성 → base 를 더함.
#   - value / applicationWeight / modelType / text 등은 건드리지 않음.
# 그림(imageId)도 같은 base 로 미는 이유: 덱들이 imageId 범위(55000~58000)를 겹쳐 써서(네이티브 ImageID 오프셋과 일치).
#
# 아직: 좌측 스트립 추가, gp_xml MINI 변환과의 결합, ambient 생성 XML, 이미지 팩 리네임은 호출부에서/다음 단계에서.

import copy
import xml.etree.ElementTree as ET

REF_ATTRS = ("action", "target", "model", "textModel", "parentId", "imageId")


def offset_app(app, base):
    """<pluginApp> 하위 모든 요소의 구조/리소스 id 에 base 를 더한다 (property.id 는 제외)."""
    if base == 0:
        return
    for el in app.iter():
        if el.tag not in ("property", "pluginApp") and "id" in el.attrib:
            el.set("id", str(int(el.get("id")) + base))
        for a in REF_ATTRS:
            if a in el.attrib:
                el.set(a, str(int(el.get(a)) + base))


def merge(deck_files, text="MINI APPS"):
    """deck_files: [(xml_path, base), ...] 첫 덱(base 0)을 바탕으로 나머지를 오프셋해 합친 <pluginApps> ElementTree 를 돌려준다."""
    root = ET.parse(deck_files[0][0]).getroot()           # <pluginApps>
    host = root.find("pluginApp")
    host.set("text", text)
    hA, hM, hS = host.find("actions"), host.find("models"), host.find("hmiStates")
    for path, base in deck_files[1:]:
        app = ET.parse(path).getroot().find("pluginApp")
        offset_app(app, base)
        for child in app.find("actions"):   hA.append(copy.deepcopy(child))
        for child in app.find("models"):    hM.append(copy.deepcopy(child))
        for child in app.find("hmiStates"): hS.append(copy.deepcopy(child))
        # 각 덱의 entryButton 은 버림(앱 타일은 하나, 진입은 호스트 기본 덱)
    return root


def _collect_struct_ids(app):
    """카테고리별 구조 id 집합(property 제외). 충돌 검사용."""
    cats = {"hmiState": [], "model": [], "action": []}
    model_tags = {"imageIdModel", "raDataModel", "raBoolModel"}
    action_tags = {"hmiAction", "raAction", "combinedAction"}
    for el in app.iter():
        if el.tag == "property" or "id" not in el.attrib:
            continue
        i = int(el.get("id"))
        if el.tag == "hmiState":
            cats["hmiState"].append(i)
        elif el.tag in model_tags:
            cats["model"].append(i)
        elif el.tag in action_tags:
            cats["action"].append(i)
    return cats


if __name__ == "__main__":
    import sys
    src = sys.argv[1]  # 원작 매니페스트 폴더
    decks = [
        (src + "/BoostDeck.xml", 0x00000),
        (src + "/ShiftDeck.xml", 0x10000),
        (src + "/LaunchDeck.xml", 0x20000),
        (src + "/EngineCodes.xml", 0x30000),
    ]
    root = merge(decks)
    host = root.find("pluginApp")
    # 검증
    cats = _collect_struct_ids(host)
    ok = True
    for name, ids in cats.items():
        dup = sorted({x for x in ids if ids.count(x) > 1})
        print(f"{name}: {len(ids)}개, 중복 {len(dup)}개 {dup[:8]}")
        if dup:
            ok = False
    imgs = sorted(int(e.get("imageId")) for e in host.iter("imageIdModel"))
    print(f"imageId: {len(imgs)}개, 범위 {imgs[0]}..{imgs[-1]}, 중복 {len(imgs)-len(set(imgs))}개")
    ET.ElementTree(root).write("/tmp/merged.xml", encoding="utf-8", xml_declaration=True)
    import os
    print("well-formed:", bool(ET.parse("/tmp/merged.xml")), "크기", os.path.getsize("/tmp/merged.xml"))
    print("RESULT:", "OK" if ok else "중복 있음")
