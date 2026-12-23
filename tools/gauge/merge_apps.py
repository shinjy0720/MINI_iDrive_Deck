# MINI APPS: 여러 덱의 RHMI 디스크립터(<pluginApp>)를 하나로 병합한다.
#
# 각 덱의 '구조 id'(요소 id, action/target/model/textModel/parentId 참조)와 '리소스 id'(imageId)에 덱별 base 를 더한다.
# base 는 네이티브(deck_base.h kBase)와 반드시 일치: Boost 0, Shift 0x10000, Launch 0x20000, Codes 0x30000, Ambient 0x40000.
#
# 오프셋 규칙(요소별):
#   - <property id=..> 의 id 는 '표준 속성 타입'(2/3/9/10/20/21/23 등) → 절대 오프셋하지 않음.
#   - 그 밖 요소의 id, 그리고 action/target/model/textModel/parentId 참조 → base 를 더함.
#     단 리터럴 COVER(64800) 는 예외: 프레임워크 커버/타일 상태라 앱 하나당 딱 하나, 항상 64800 으로 고정.
#   - imageId 는 리소스 id: IMG_SHARED_MIN(65200) 미만만 base 를 더한다. 이상(전 덱 바이트 동일한 공유 그림)은 고정.
#   - value / applicationWeight / modelType / text 등은 건드리지 않음.
#
# 병합 구조:
#   - 첫 덱(base 0, Boost)을 호스트로 삼고 text="MINI APPS".
#   - 나머지 덱은 오프셋 후 자기 COVER(64800) 상태를 버리고(앱 타일은 하나뿐) actions/models/hmiStates 를 호스트에 붙인다.
#   - 각 덱 entryButton 도 버림(진입은 호스트 커버 → 기본 덱).
#   - 좌측 스트립: 각 덱 진입 상태에 5버튼(다른 덱 진입 상태로 hmiAction). 진입 상태 id 는 덱마다 다름(엔진코드=base+101).

import copy
import xml.etree.ElementTree as ET

COVER = 64800            # 프레임워크 커버/타일 상태 — 앱당 하나, 오프셋 금지
IMG_SHARED_MIN = 65200   # 이 값 이상 imageId 는 전 덱 공유 그림(오프셋 금지, 1벌만)
STRUCT_REFS = ("action", "target", "model", "textModel", "parentId")

# 덱 순서/진입 상태(네이티브 kBase 와 일치). entry 는 오프셋 전 로컬 진입 상태 id.
DECKS = [
    ("BoostDeck",   0x00000, 100),   # 실시간 게이지 (호스트)
    ("ShiftDeck",   0x10000, 100),   # 변속 게이지
    ("LaunchDeck",  0x20000, 100),   # 런치/가속 타이머
    ("EngineCodes", 0x30000, 101),   # 엔진 고장 코드 (100 없음)
    ("MINIAmbient", 0x40000, 100),   # 엠비언트 조명
]
STRIP_LABELS = ["실시간", "변속", "런치", "엔진코드", "엠비언트"]
STRIP_ACTION_BASE = 0x50000   # 스트립 내비 hmiAction id (모든 base 범위 밖)
STRIP_ICON_BASE = 0x50000     # 스트립 아이콘 imageId / model id (팩/네이티브와 무관한 신규 공유)


def _off(v, base):
    """구조 id 1개 오프셋 — 리터럴 COVER 는 그대로."""
    i = int(v)
    return str(i) if i == COVER else str(i + base)


def offset_app(app, base):
    """<pluginApp> 하위 모든 요소의 구조/리소스 id 에 base 를 더한다 (property.id·COVER 제외, imageId 는 임계 아래만)."""
    if base == 0:
        return
    for el in app.iter():
        if el.tag not in ("property", "pluginApp") and "id" in el.attrib:
            el.set("id", _off(el.get("id"), base))
        for a in STRUCT_REFS:
            if a in el.attrib:
                el.set(a, _off(el.get(a), base))
        if "imageId" in el.attrib:
            v = int(el.get("imageId"))
            if v < IMG_SHARED_MIN:
                el.set("imageId", str(v + base))


def _drop_cover(app):
    """오프셋 뒤 이 덱의 COVER(64800) 상태를 제거(호스트 것만 남긴다)."""
    hs = app.find("hmiStates")
    for st in list(hs):
        if st.tag == "hmiState" and st.get("id") == str(COVER):
            hs.remove(st)


def _entry_state(host, sid):
    for st in host.find("hmiStates"):
        if st.tag == "hmiState" and st.get("id") == str(sid):
            return st
    return None


def add_strip(host):
    """각 덱 진입 상태에 좌측 스트립 5버튼(다른 덱 진입 상태로 이동)을 넣는다."""
    models = host.find("models")
    actions = host.find("actions")
    existing_models = {m.get("id") for m in models}
    # 스트립 아이콘 이미지 모델 5개(신규 imageId = STRIP_ICON_BASE + i)
    for i, _ in enumerate(DECKS):
        mid = str(STRIP_ICON_BASE + i)
        if mid not in existing_models:
            ET.SubElement(models, "imageIdModel", id=mid, imageId=str(STRIP_ICON_BASE + i))
    # 목적지 진입 상태 절대 id(오프셋 반영)
    targets = [base + entry for (_, base, entry) in DECKS]
    # 내비 hmiAction 5개(공유)
    existing_actions = {a.get("id") for a in actions}
    for i, tgt in enumerate(targets):
        aid = str(STRIP_ACTION_BASE + i)
        if aid not in existing_actions:
            ET.SubElement(actions, "hmiAction", id=aid, target=str(tgt))
    # 각 덱 진입 상태에 버튼 줄
    BTN_X, BTN_W, BTN_H, BTN_Y0, GAP = 0, 92, 78, 8, 6
    for di, (name, base, entry) in enumerate(DECKS):
        st = _entry_state(host, base + entry)
        if st is None:
            raise SystemExit("진입 상태 없음: %s %d" % (name, base + entry))
        comps = st.find("components")
        if comps is None:
            comps = ET.SubElement(st, "components")
        for i in range(len(DECKS)):
            y = BTN_Y0 + i * (BTN_H + GAP)
            bid = STRIP_ACTION_BASE + 0x1000 + di * 0x100 + i   # 버튼 요소 id(유니크, 범위 밖)
            b = ET.SubElement(comps, "button", id=str(bid),
                              action=str(STRIP_ACTION_BASE + i),
                              imageModel=str(STRIP_ICON_BASE + i))
            p = ET.SubElement(b, "properties")
            for pid, val in (("20", BTN_X), ("21", y), ("9", BTN_W), ("10", BTN_H),
                             ("2", "true"), ("3", "true")):
                ET.SubElement(p, "property", id=str(pid), value=str(val))
            # 현재 덱 버튼은 선택 강조용으로만 — 눌러도 자기 자신(무해)


def merge(ko_root, text="MINI APPS"):
    """ko_root: 덱 폴더들이 있는 경로(Path). 병합 <pluginApps> ElementTree 반환."""
    from pathlib import Path
    ko_root = Path(ko_root)
    files = [(ko_root / name / (name + ".xml"), base, entry) for (name, base, entry) in DECKS]
    root = ET.parse(str(files[0][0])).getroot()      # <pluginApps> (Boost, 호스트)
    host = root.find("pluginApp")
    host.set("text", text)
    hA, hM, hS = host.find("actions"), host.find("models"), host.find("hmiStates")
    for path, base, _ in files[1:]:
        app = ET.parse(str(path)).getroot().find("pluginApp")
        offset_app(app, base)
        _drop_cover(app)
        for child in app.find("actions"):   hA.append(copy.deepcopy(child))
        for child in app.find("models"):    hM.append(copy.deepcopy(child))
        for child in app.find("hmiStates"): hS.append(copy.deepcopy(child))
    add_strip(host)
    return root


def _collect_struct_ids(app):
    cats = {"hmiState": [], "model": [], "action": []}
    model_tags = {"imageIdModel", "raDataModel", "raBoolModel", "textIdModel"}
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
    import sys, os
    ko = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ko_keep"
    root = merge(ko)
    host = root.find("pluginApp")

    ok = True
    # 1) 커버 64800 은 딱 하나
    covers = [s for s in host.find("hmiStates") if s.get("id") == str(COVER)]
    print("COVER(64800) 상태 개수:", len(covers), "(기대 1)")
    if len(covers) != 1:
        ok = False
    # 2) 구조 id 중복 없음
    cats = _collect_struct_ids(host)
    for name, ids in cats.items():
        dup = sorted({x for x in ids if ids.count(x) > 1})
        print(f"{name}: {len(ids)}개, 중복 {len(dup)}개 {dup[:8]}")
        if dup:
            ok = False
    # 3) 진입 상태 5개 모두 존재
    state_ids = {int(s.get("id")) for s in host.find("hmiStates") if s.get("id", "").isdigit()}
    for name, base, entry in DECKS:
        present = (base + entry) in state_ids
        print(f"진입 {name}: {base+entry} {'OK' if present else '없음!'}")
        if not present:
            ok = False
    # 4) 스트립 내비 target 이 모두 유효한 상태
    for i, (name, base, entry) in enumerate(DECKS):
        tgt = base + entry
        if tgt not in state_ids:
            ok = False
    # 5) imageId 범위
    imgs = sorted(int(e.get("imageId")) for e in host.iter("imageIdModel"))
    print(f"imageId 모델: {len(imgs)}개, 범위 {imgs[0]}..{imgs[-1]}")

    ET.ElementTree(root).write("/tmp/merged.xml", encoding="utf-8", xml_declaration=True)
    print("well-formed:", bool(ET.parse("/tmp/merged.xml")), "크기", os.path.getsize("/tmp/merged.xml"))
    print("RESULT:", "OK" if ok else "문제 있음")


# ---------------------------------------------------------------- 패키징(build.py 에서 호출)
MANIFEST = """<?xml version='1.0' encoding='utf-8'?>
<plugin>
  <name>MINIApps</name>
  <type>App</type>
  <file>{pluginDir}/MINIApps</file>
  <config>
    <autoStart>yes</autoStart>
    <dependencies>
      <pluginAppConnector>
        <type>Etch</type>
        <id>100</id>
        <asyncCallbacks>yes</asyncCallbacks>
      </pluginAppConnector>
    </dependencies>
    <parameters>
      <DescFile>{pluginDir}/MINIApps.xml</DescFile>
      <ImageDBFile>{pluginDir}/MINIApps_ALL_Images.zip</ImageDBFile>
    </parameters>
  </config>
</plugin>
"""

IMG_NAMES = {"BoostDeck": "BoostDeck_ALL_Images.zip", "ShiftDeck": "ShiftDeck_ALL_Images.zip",
             "LaunchDeck": "LaunchDeck_ALL_Images.zip", "EngineCodes": "EngineCodes_ALL_Images.zip",
             "MINIAmbient": "MINIAmbient_Pics.zip"}
DECK_COLS = [(0.20, 0.55, 0.90), (0.90, 0.45, 0.20), (0.30, 0.75, 0.40), (0.80, 0.30, 0.35), (0.60, 0.45, 0.85)]


def strip_icons():
    """좌측 스트립 탭 5개(색 탭 + 한글 라벨) → {imageId: png bytes}. Noto CJK 로 한글 렌더."""
    from PIL import Image, ImageDraw, ImageFont
    import io, math
    KB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
    W, H, SS = 92, 78, 2
    out = {}
    for i, label in enumerate(STRIP_LABELS):
        im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r, g, b = [int(c * 255) for c in DECK_COLS[i]]
        x0, y0, x1, y1, rad = 5 * SS, 7 * SS, (W - 5) * SS, (H - 7) * SS, 9 * SS
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(r, g, b, 235))
        sz = 17 * SS
        f = ImageFont.truetype(KB, sz, index=1)
        while d.textlength(label, font=f) > (W - 10) * SS and sz > 10 * SS:
            sz -= SS
            f = ImageFont.truetype(KB, sz, index=1)
        d.text((W / 2 * SS, H / 2 * SS), label, font=f, fill=(255, 255, 255, 255), anchor="mm")
        im = im.resize((W, H), Image.LANCZOS)
        buf = io.BytesIO(); im.save(buf, "PNG")
        out[STRIP_ICON_BASE + i] = buf.getvalue()
    return out


def build_miniapps(ko, native_out):
    """ko 아래 5덱 폴더(KO 변환 완료)를 MINIApps/ 하나로 병합. 각 덱 폴더는 워커(-qnx)만 남긴다."""
    import shutil, zipfile
    from pathlib import Path
    ko = Path(ko)
    app = ko / "MINIApps"
    app.mkdir(exist_ok=True)

    # 1) XML 병합
    root = merge(ko)
    ET.ElementTree(root).write(str(app / "MINIApps.xml"), encoding="utf-8", xml_declaration=True)

    # 2) 이미지 팩 병합(+base / 공유 1벌 / 스트립 아이콘) — XML 참조 전부 해결되는지 확인
    merged = {}
    for name, base, _ in DECKS:
        z = ko / name / IMG_NAMES[name]
        if not z.exists():
            continue
        zf = zipfile.ZipFile(z)
        for n in zf.namelist():
            if not n.endswith(".png"):
                continue
            rid = int(n[:-4])
            nid = rid if rid >= IMG_SHARED_MIN else rid + base
            merged[nid] = zf.read(n)
    merged.update(strip_icons())
    host = root.find("pluginApp")
    need = {int(e.get("imageId")) for e in host.iter("imageIdModel")}
    missing = sorted(i for i in need if i not in merged)
    if missing:
        raise SystemExit("MINIApps: 팩에 빠진 그림 %d개: %s" % (len(missing), missing[:10]))
    with zipfile.ZipFile(app / "MINIApps_ALL_Images.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for k in sorted(merged):
            z.writestr("%d.png" % k, merged[k])

    # 3) 매니페스트 + .so
    (app / "MINIApps.manifest").write_text(MANIFEST, encoding="utf-8")
    so = Path(native_out) / "libMINIApps.so"
    shutil.copyfile(so, app / "libMINIApps.so")

    # 4) 각 덱 폴더는 워커(-qnx)만 남김(병합 앱이 원래 경로에서 띄움) — 매니페스트/so/xml/이미지 제거
    for name, _, _ in DECKS:
        d = ko / name
        if name == "MINIApps":
            continue
        for f in list(d.iterdir()) if d.exists() else []:
            if not f.name.endswith("-qnx"):
                f.unlink()
        # 워커도 없고 비면 폴더 제거(엠비언트는 ambient-bdc-qnx 남음)
        if d.exists() and not any(d.iterdir()):
            d.rmdir()
    return app
