# MINI APPS: 게이지 4종(Boost·Shift·Launch·EngineCodes)의 RHMI 디스크립터를 한 앱으로 병합한다.
# (엠비언트는 이미지 DB 용량 때문에 합본에서 제외 — 별도 앱으로 둔다. 실차 제약: 앱당 이미지 DB ~800KB.)
#
# ■ 구조 id(hmiState/model/action/component id, action/target/model/textModel/parentId 참조)
#   → 16비트 안(≤ 65535)에서 덱마다 새 번호를 매긴다(12/24 실차: 0x10000 씩 더한 판은 앱이 메뉴에 아예 안 뜸 — RHMI id 는
#   16비트로 보임, 커버·미리보기 64800~65535 가 그 맨 위). Boost(호스트)는 그대로, 나머지 덱은 Boost 가 안 쓰는 1000~64799 를
#   차례로 받음(build_idmap). 네이티브는 같은 표(native/src/plugins/miniapps_ids.h, 빌드가 대조)로 덱 번호를 바꿔 호스트에 넘김.
#   리터럴 COVER(64800)는 예외 — 프레임워크 커버/타일 상태라 앱당 하나(호스트 것), 다른 덱의 커버 상태는 버림.
#
# ■ 이미지 id(imageId 값 = png 파일명) → 실차는 55000~65535 밖이면 안 뜸. 그래서 base 오프셋 금지.
#   대신 '충돌(같은 번호·다른 그림) id만' 빈 창(60000~)으로 재배치(REMAP). 나머지는 그대로(같은 그림은 공유).
#   65200~ 공유 프레임워크 그림은 고정. 이 REMAP 은 네이티브 shim(deck_base.h remap_image)과 반드시 일치.

import copy
import xml.etree.ElementTree as ET

COVER = 64800            # 프레임워크 커버/타일 상태 — 앱당 하나, 오프셋 금지
IMG_SHARED_MIN = 65200   # 이 값 이상 imageId 는 공유 프레임워크 그림(고정)
STRUCT_REFS = ("action", "target", "model", "textModel", "imageModel", "previewModel", "parentId")

# 덱 순서(네이티브 mini_apps.cpp 의 순서·miniapps_ids.h 의 kIdMaps 와 같음)와 진입 상태(덱 자기 번호)
DECKS = [
    ("BoostDeck",   100),   # 실시간 게이지 (호스트, 번호 그대로)
    ("ShiftDeck",   100),   # 변속 게이지
    ("LaunchDeck",  100),   # 런치/가속 타이머
    ("EngineCodes", 101),   # 엔진 고장 코드 (100 없음)
]
ID_MIN, ID_MAX = 1000, 64799   # 새 번호를 줄 범위(64800~65535 는 프레임워크 쪽이라 비움)
IDS_HEADER = "native/src/plugins/miniapps_ids.h"
STRIP_LABELS = ["실시간", "변속", "런치", "엔진코드"]

# 이미지 재배치 표: 덱 순서마다 {원래_imageId: 새_imageId}. 충돌(같은 번호·다른 그림)만. 새 창 60000~ (범위 내·전 덱 미사용).
# Shift: 숫자 57000~57014 + 64802(라벨) / Launch·Engine: 64802. Boost(호스트)는 그대로. deck_base.h remap_image 와 같아야 함.
REMAP = [
    {},
    dict([(57000 + k, 60000 + k) for k in range(15)] + [(64802, 60015)]),
    {64802: 60016},
    {64802: 60017},
]
STRIP_ICON_IMG = 60020          # 스트립 아이콘 off png id(범위 내) → 60020..60023
STRIP_ICON_IMG_ON = 60030       # 스트립 아이콘 on(선택) png id → 60030..60033


def remap_image(deck, v):
    """이미지 id 1개 → 최종 id. 충돌 id만 재배치, 공유(>=65200)·나머지는 그대로."""
    v = int(v)
    return REMAP[deck].get(v, v)


def _struct_attrs(el):
    """이 요소의 구조 번호 속성 이름들(id 는 property·pluginApp 빼고)."""
    keys = [a for a in STRUCT_REFS if a in el.attrib]
    if el.tag not in ("property", "pluginApp") and "id" in el.attrib:
        keys.append("id")
    return keys


def struct_ids(app):
    out = set()
    for el in app.iter():
        for a in _struct_attrs(el):
            if el.get(a).isdigit():
                out.add(int(el.get(a)))
    return out


def build_idmap(apps):
    """덱별 {옛 번호: 새 번호} + 스트립 번호. apps = DECKS 순서의 pluginApp 들(병합 전). 같은 입력이면 늘 같은 결과."""
    used = struct_ids(apps[0]) | {COVER}
    free = (i for i in range(ID_MIN, ID_MAX + 1) if i not in used)
    maps = [{}]
    for app in apps[1:]:
        maps.append({o: next(free) for o in sorted(struct_ids(app) - {COVER})})
    n = len(DECKS)
    strip = {"model_off": [next(free) for _ in range(n)], "model_on": [next(free) for _ in range(n)],
             "action": [next(free) for _ in range(n)], "button": [[next(free) for _ in range(n)] for _ in range(n)]}
    return maps, strip


def renumber_app(app, deck, idmap):
    """구조 번호는 이 덱의 표대로(없는 번호·COVER 는 그대로), imageId 는 REMAP."""
    m = idmap[deck]
    for el in app.iter():
        for a in _struct_attrs(el):
            v = el.get(a)
            if v.isdigit() and int(v) in m:
                el.set(a, str(m[int(v)]))
        if "imageId" in el.attrib:
            el.set("imageId", str(remap_image(deck, el.get("imageId"))))


def entry_of(deck, idmap):
    e = DECKS[deck][1]
    return idmap[deck].get(e, e)


def ids_header(idmap):
    """네이티브 표(miniapps_ids.h) 글자 — 덱마다 {옛, 새} 를 옛 번호 순서로(이분 검색)."""
    out = ["// 만든 곳: tools/gauge/merge_apps.py (python3 tools/gauge/merge_apps.py --ids <한글판 폴더>). 손으로 고치지 말 것.",
           "// MINI APPS 덱별 RHMI 번호표 {덱 자기 번호, 병합 앱 번호}. Boost(호스트)는 표 없음(그대로).",
           "#ifndef MINIAPPS_IDS_H", "#define MINIAPPS_IDS_H", ""]
    for d, (name, _) in enumerate(DECKS):
        if not idmap[d]:
            continue
        pairs = sorted(idmap[d].items())
        out.append("static const unsigned short kIds_%s[%d][2] = {" % (name, len(pairs)))
        for k in range(0, len(pairs), 8):
            out.append("    " + " ".join("{%d, %d}," % p for p in pairs[k:k + 8]))
        out.append("};")
    out.append("struct MiniAppsIdMap { const unsigned short (*t)[2]; unsigned n; };")
    out.append("static const MiniAppsIdMap kIdMaps[%d] = {" % len(DECKS))
    for d, (name, _) in enumerate(DECKS):
        out.append("    {kIds_%s, %d}," % (name, len(idmap[d])) if idmap[d] else "    {0, 0},")
    out += ["};", "", "#endif", ""]
    return "\n".join(out)


def _drop_cover(app):
    hs = app.find("hmiStates")
    for st in list(hs):
        if st.tag == "hmiState" and st.get("id") == str(COVER):
            hs.remove(st)


def _entry_state(host, sid):
    for st in host.find("hmiStates"):
        if st.tag == "hmiState" and st.get("id") == str(sid):
            return st
    return None


# 덱별 '보이는 테두리' bbox(원본 좌표, 배경 이미지 안쪽 실제 선 기준 — 렌더 측정값).
VISIBLE = {"BoostDeck": (168, 45, 1156, 395),   # GP2(12/26): 화면 좌표 그대로(배율 1)
           "ShiftDeck": (168, 45, 1156, 395),
           "LaunchDeck": (168, 45, 1156, 395), "EngineCodes": (168, 45, 1156, 395)}
# 전체(탭 + 게이지) = gauge-v53 변속 게이지 범위 52~1156 × 10~430 (사용자 12/23 — 단독 앱 때와 같은 크기).
OUTER = (52, 10, 1156, 430)
STRIP_X, STRIP_W, STRIP_GAP_X = 52, 92, 24          # 탭 줄 x·폭, 탭과 게이지 사이
# 12/24 실차: iDrive 는 그림을 칸에 맞출 때 가로세로 비율을 지킴(짧은 쪽에 맞춤, 왼쪽 위 기준). 가로·세로를 다르게 줄였더니
# 그림은 덜 늘고 버튼 칸(빨간 선택 표시)만 아래로 내려감 → 덱마다 가로세로 같은 배율로만 줄인다.
# 실시간 게이지 상자(BOX): 탭 오른쪽~1156 폭에 맞춘 배율로, 세로는 10~430 의 가운데. 다른 덱은 이 상자 안에 같은 배율로 맞춰 가운데.
_CL, _CR = STRIP_X + STRIP_W + STRIP_GAP_X, OUTER[2]


def _box():
    bl, bt, br, bb = VISIBLE["BoostDeck"]
    k = min((_CR - _CL) / (br - bl), (OUTER[3] - OUTER[1]) / (bb - bt))
    h = (bb - bt) * k
    top = OUTER[1] + ((OUTER[3] - OUTER[1]) - h) / 2
    return (_CL, round(top), _CR, round(top + h))


BOX = _box()                                          # 실시간 게이지가 보이는 상자 = 다른 덱·탭의 기준
STRIP_GAP = 12
STRIP_H = (BOX[3] - BOX[1] - 3 * STRIP_GAP) // 4      # 탭 4개를 상자 위아래에 맞춤(남는 1~3 px 는 간격에)
CONTENT = BOX


def fit_decks(host, idmap):
    """덱마다 진입 화면의 '보이는 테두리'(VISIBLE)를 BOX 안에 가로세로 같은 배율로 맞춰 가운데 둔다(x·y·w·h)."""
    L, T, R, B = BOX
    for d, (name, _) in enumerate(DECKS):
        st = _entry_state(host, entry_of(d, idmap))
        l, t, r, bm = VISIBLE[name]
        k = min((R - L) / (r - l), (B - T) / (bm - t))
        ox = L + ((R - L) - (r - l) * k) / 2
        oy = T + ((B - T) - (bm - t) * k) / 2
        for el in st.iter():
            pr = el.find("properties")
            if pr is None:
                continue
            for p in pr.findall("property"):
                pid, v = p.get("id"), p.get("value")
                if v is None or not v.lstrip("-").isdigit():
                    continue
                v = int(v)
                if pid == "20":
                    p.set("value", str(round(ox + (v - l) * k)))
                elif pid == "21":
                    p.set("value", str(round(oy + (v - t) * k)))
                elif pid in ("9", "10"):
                    p.set("value", str(round(v * k)))


def add_strip(host, idmap, strip):
    """각 덱 진입 화면 왼쪽에 탭 4개(STRIP_X, BOX 위아래). 지금 덱 탭만 선택(on) 그림. 탭 그림은 칸과 같은 크기(늘이지 않음)."""
    T = BOX[1]
    GAP, H, W = STRIP_GAP, STRIP_H, STRIP_W
    n = len(DECKS)
    extra = (BOX[3] - BOX[1]) - (n * H + (n - 1) * GAP)   # 0~3 px: 간격에 나눠 넣어 마지막 탭 아래 = 상자 아래
    models, actions = host.find("models"), host.find("actions")
    for i in range(n):
        ET.SubElement(models, "imageIdModel", id=str(strip["model_off"][i]), imageId=str(STRIP_ICON_IMG + i))
        ET.SubElement(models, "imageIdModel", id=str(strip["model_on"][i]), imageId=str(STRIP_ICON_IMG_ON + i))
        ET.SubElement(actions, "hmiAction", id=str(strip["action"][i]), target=str(entry_of(i, idmap)))
    for d in range(n):
        st = _entry_state(host, entry_of(d, idmap))
        if d:   # 덱 화면 = 실시간(호스트) 화면의 자식 → 탭끼리 오가도 화면이 층층이 쌓이지 않게(형제 이동·부모로 돌아가기)
            st.set("parentId", str(entry_of(0, idmap)))
        comps = st.find("components")
        for i in [d] + [j for j in range(n) if j != d]:
            # 지금 탭: 동작 없음(자기 화면을 또 쌓지 않음) + 맨 앞 → 화면에 들어오면 포커스가 지금 탭에(빨강 하나만)
            at = {"id": str(strip["button"][d][i]),
                  "imageModel": str((strip["model_on"] if i == d else strip["model_off"])[i])}
            if i != d:
                at["action"] = str(strip["action"][i])
            bt_ = ET.Element("button", at)
            comps.insert(0, bt_) if i == d else comps.append(bt_)
            pr = ET.SubElement(bt_, "properties")
            y = T + i * (H + GAP) + (extra * i) // (n - 1)
            for pid, val in (("20", STRIP_X), ("21", y), ("9", W), ("10", H), ("2", "true"), ("3", "true")):
                ET.SubElement(pr, "property", id=str(pid), value=str(val))


def load_apps(ko_root):
    from pathlib import Path
    roots = [ET.parse(str(Path(ko_root) / name / (name + ".xml"))).getroot() for (name, _) in DECKS]
    return roots, [r.find("pluginApp") for r in roots]


def merge(ko_root, text="MINI APPS"):
    roots, apps = load_apps(ko_root)
    idmap, strip = build_idmap(apps)
    root, host = roots[0], apps[0]                     # <pluginApps> (Boost, 호스트)
    host.set("text", text)
    renumber_app(host, 0, idmap)                       # 호스트: 번호 그대로(빈 표), imageId REMAP(빈 표)
    hA, hM, hS = host.find("actions"), host.find("models"), host.find("hmiStates")
    for d in range(1, len(DECKS)):
        app = apps[d]
        renumber_app(app, d, idmap)
        _drop_cover(app)
        for child in app.find("actions"):   hA.append(copy.deepcopy(child))
        for child in app.find("models"):    hM.append(copy.deepcopy(child))
        for child in app.find("hmiStates"): hS.append(copy.deepcopy(child))
    fit_decks(host, idmap)
    add_strip(host, idmap, strip)
    big = sorted(i for i in struct_ids(host) if i > 65535)
    if big:
        raise SystemExit("MINIApps: 65535 넘는 번호 %d개(예 %d) — 실차에서 앱이 안 뜸" % (len(big), big[0]))
    return root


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
             "LaunchDeck": "LaunchDeck_ALL_Images.zip", "EngineCodes": "EngineCodes_ALL_Images.zip"}
SIZE_LIMIT = 780 * 1024   # 실차 안전선(Shift 단독 624KB 는 됨, 1045KB 는 실패). 넘으면 빌드 실패.


def _optimize_png(data):
    """팩 용량 줄이기 — 알파 유지 256색 양자화 또는 무손실 최적화 중 작은 쪽."""
    import io
    try:
        from PIL import Image
    except ImportError:
        return data
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    b2 = io.BytesIO(); im.save(b2, "PNG", optimize=True); best = b2.getvalue()
    try:
        q = im.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        b = io.BytesIO(); q.save(b, "PNG", optimize=True)
        if len(b.getvalue()) < len(best):
            best = b.getvalue()
    except Exception:
        pass
    return best if len(best) < len(data) else data


def strip_icons():
    """스트립 탭 아이콘 → {imageId: png}. 커밋된 art/strip.zip 을 읽는다(생성 gp_art.strip_images)."""
    import zipfile
    from pathlib import Path
    z = Path(__file__).resolve().parent / "art" / "strip.zip"
    if not z.exists():
        raise SystemExit("art/strip.zip 없음 — gp_art.py 로 생성해 커밋하세요")
    zf = zipfile.ZipFile(z)
    return {int(n[:-4]): zf.read(n) for n in zf.namelist() if n.endswith(".png") and n[:-4].isdigit()}


def check_native_sync(ko_root):
    """파이썬 표(번호표·REMAP·변속 알림)와 네이티브 소스가 같은지 — 다르면 그림이 엉뚱하게 뜨거나 버튼이 안 먹음."""
    import re
    from pathlib import Path
    top = Path(__file__).resolve().parents[2]
    src = top / "native" / "src" / "plugins"
    errs = []
    want = ids_header(build_idmap(load_apps(ko_root)[1])[0])
    hdr = top / IDS_HEADER
    if not hdr.exists() or hdr.read_text(encoding="utf-8") != want:
        hdr.write_text(want, encoding="utf-8")   # 새 표를 써 두고 멈춤: 커밋하고 bash native/build.sh 다시
        errs.append("%s 가 지금 덱 XML 과 달라 새로 썼음 — 커밋하고 네이티브 다시 빌드(bash native/build.sh)" % IDS_HEADER)
    deck = (src / "deck_base.h").read_text(encoding="utf-8")
    for d, table in enumerate(REMAP):
        if not table:
            continue
        m = re.search(r"deck_ == %d\)\s*\{(.*?)\}" % d, deck)
        native = {}
        for a, b_, c in re.findall(r"id >= (\d+) && id <= (\d+)\) return (\d+)", m.group(1) if m else ""):
            native.update({k: int(c) + k - int(a) for k in range(int(a), int(b_) + 1)})
        native.update({int(a): int(b_) for a, b_ in re.findall(r"id == (\d+)\) return (\d+)", m.group(1) if m else "")})
        if native != table:
            errs.append("deck_base.h remap_image(덱 %d) ≠ REMAP" % d)
    import gp_art
    st = re.search(r"kShiftTargets\[\]\s*=\s*\{([^}]*)\}", (src / "shift_assets.h").read_text(encoding="utf-8"))
    if not st or tuple(int(v) for v in st.group(1).split(",")) != gp_art.SH_TARGETS:
        errs.append("shift_assets.h kShiftTargets ≠ gp_art.SH_TARGETS")
    if errs:
        raise SystemExit("MINIApps 네이티브 불일치: " + "; ".join(errs))


def build_miniapps(ko, native_out, optimize=True):
    """ko 아래 4덱 폴더(KO 변환 완료)를 MINIApps/ 하나로 병합. 각 덱 폴더는 워커(-qnx)만 남긴다. 엠비언트는 안 건드림."""
    import shutil, zipfile
    from pathlib import Path
    check_native_sync(ko)
    ko = Path(ko)
    app = ko / "MINIApps"
    app.mkdir(exist_ok=True)

    # 1) XML 병합
    root = merge(ko)
    ET.ElementTree(root).write(str(app / "MINIApps.xml"), encoding="utf-8", xml_declaration=True)

    # 2) 이미지 팩: 덱별 png → REMAP 적용, 같은 그림 공유, 최적화. 스트립 아이콘(범위 내) 추가.
    merged = {}
    for deck, (name, _) in enumerate(DECKS):
        z = ko / name / IMG_NAMES[name]
        if not z.exists():
            continue
        zf = zipfile.ZipFile(z)
        for n in zf.namelist():
            if not n.endswith(".png") or not n[:-4].isdigit():
                continue
            rid = int(n[:-4])
            nid = rid if rid >= IMG_SHARED_MIN else remap_image(deck, rid)
            data = zf.read(n)
            merged[nid] = _optimize_png(data) if optimize else data
    for k, v in strip_icons().items():
        merged[k] = _optimize_png(v) if optimize else v

    host = root.find("pluginApp")
    need = {int(e.get("imageId")) for e in host.iter("imageIdModel")}
    missing = sorted(i for i in need if i not in merged)
    if missing:
        raise SystemExit("MINIApps: 팩에 빠진 그림 %d개: %s" % (len(missing), missing[:10]))
    out_of_range = sorted(i for i in merged if not (55000 <= i <= 65535))
    if out_of_range:
        raise SystemExit("MINIApps: 55000~65535 밖 그림 %d개(실차 안 뜸): %s" % (len(out_of_range), out_of_range[:10]))

    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k in sorted(merged):
            z.writestr("%d.png" % k, merged[k])
    blob = buf.getvalue()
    if len(blob) > SIZE_LIMIT:
        raise SystemExit("MINIApps 이미지 묶음 %dKB > 안전선 %dKB(실차에서 그림 안 뜸)" % (len(blob) // 1024, SIZE_LIMIT // 1024))
    (app / "MINIApps_ALL_Images.zip").write_bytes(blob)

    # 3) 매니페스트 + .so
    (app / "MINIApps.manifest").write_text(MANIFEST, encoding="utf-8")
    shutil.copyfile(Path(native_out) / "libMINIApps.so", app / "libMINIApps.so")

    # 4) 작업 프로그램(-qnx)은 MINIApps 폴더로 옮기고 덱 폴더는 지움(12/24: 설치 앱은 매니페스트 있는 폴더만 설치 —
    #    덱 폴더에 남긴 작업 프로그램이 차에 안 깔려 값이 안 나옴). 네이티브 병합 빌드는 MINIApps/ 에서 띄움(deck_dir.h).
    for name, _ in DECKS:
        d = ko / name
        if not d.exists():
            continue
        for f in list(d.iterdir()):
            if f.name.endswith("-qnx"):
                dst = app / f.name
                if not dst.exists():
                    shutil.copyfile(f, dst)
                    dst.chmod(0o755)
        shutil.rmtree(d)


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
    import sys
    from pathlib import Path
    if len(sys.argv) == 3 and sys.argv[1] == "--ids":   # 번호표 헤더 다시 만들기(덱 XML 이 바뀌었을 때)
        out = Path(__file__).resolve().parents[2] / IDS_HEADER
        out.write_text(ids_header(build_idmap(load_apps(sys.argv[2])[1])[0]), encoding="utf-8")
        print("wrote", out)
        sys.exit(0)
    ko = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ko_keep"
    roots, apps = load_apps(ko)
    idmap, _ = build_idmap(apps)
    root = merge(ko)
    host = root.find("pluginApp")
    ok = True
    covers = [st for st in host.find("hmiStates") if st.get("id") == str(COVER)]
    print("COVER(64800):", len(covers), "(기대 1)"); ok &= len(covers) == 1
    for name, ids in _collect_struct_ids(host).items():
        dup = sorted({x for x in ids if ids.count(x) > 1})
        print(f"{name}: {len(ids)}개 중복 {len(dup)}, 최대 {max(ids)}"); ok &= not dup and max(ids) <= 65535
    states = {int(st.get("id")) for st in host.find("hmiStates") if st.get("id", "").isdigit()}
    for d, (name, _) in enumerate(DECKS):
        e = entry_of(d, idmap)
        print(f"진입 {name}: {e} {'OK' if e in states else '없음'}"); ok &= e in states
    print("RESULT:", "OK" if ok else "문제")
