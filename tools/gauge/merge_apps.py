# MINI APPS: 게이지 4종(Boost·Shift·Launch·EngineCodes)의 RHMI 디스크립터를 한 앱으로 병합한다.
# (엠비언트는 이미지 DB 용량 때문에 합본에서 제외 — 별도 앱으로 둔다. 실차 제약: 앱당 이미지 DB ~800KB.)
#
# ■ 구조 id(hmiState/model/action/component id, action/target/model/textModel/parentId 참조)
#   → 덱별 base 를 더해 충돌 회피(범위 제한 없음). 네이티브(deck_base.h kBase)와 일치: Boost 0, Shift 0x10000, Launch 0x20000, Codes 0x30000.
#   단 리터럴 COVER(64800)는 예외 — 프레임워크 커버/타일 상태라 앱당 하나, 항상 64800 고정.
#
# ■ 이미지 id(imageId 값 = png 파일명) → 실차는 55000~65535 밖이면 안 뜸. 그래서 base 오프셋 금지.
#   대신 '충돌(같은 번호·다른 그림) id만' 빈 창(60000~)으로 재배치(REMAP). 나머지는 그대로(같은 그림은 공유).
#   65200~ 공유 프레임워크 그림은 고정. 이 REMAP 은 네이티브 shim(deck_base.h remap_image)과 반드시 일치.

import copy
import xml.etree.ElementTree as ET

COVER = 64800            # 프레임워크 커버/타일 상태 — 앱당 하나, 오프셋 금지
IMG_SHARED_MIN = 65200   # 이 값 이상 imageId 는 공유 프레임워크 그림(고정)
STRUCT_REFS = ("action", "target", "model", "textModel", "imageModel", "previewModel", "parentId")

# 덱 순서/진입 상태(네이티브 kBase 와 일치). entry 는 오프셋 전 로컬 진입 상태 id.
DECKS = [
    ("BoostDeck",   0x00000, 100),   # 실시간 게이지 (호스트)
    ("ShiftDeck",   0x10000, 100),   # 변속 게이지
    ("LaunchDeck",  0x20000, 100),   # 런치/가속 타이머
    ("EngineCodes", 0x30000, 101),   # 엔진 고장 코드 (100 없음)
]
STRIP_LABELS = ["실시간", "변속", "런치", "엔진코드"]

# 이미지 재배치 표: {base: {원래_imageId: 새_imageId}}. 충돌(같은 번호·다른 그림)만. 새 창 60000~ (범위 내·전 덱 미사용).
# Shift: dial/투명 57000~57014 + 64802(라벨) / Launch·Engine: 64802. Boost(호스트)는 그대로.
REMAP = {
    0x00000: {},
    0x10000: dict([(57000 + k, 60000 + k) for k in range(15)] + [(64802, 60015)]),
    0x20000: {64802: 60016},
    0x30000: {64802: 60017},
}
STRIP_ICON_IMG = 60020          # 스트립 아이콘 off png id(범위 내) → 60020..60023
STRIP_ICON_IMG_ON = 60030       # 스트립 아이콘 on(선택) png id → 60030..60033
STRIP_ICON_MODEL = 0x50000      # off 모델 id(구조 — 범위 밖 무방) 0x50000..3
STRIP_ICON_MODEL_ON = 0x50008   # on 모델 id 0x50008..B
STRIP_ACTION_BASE = 0x50010     # 스트립 내비 hmiAction id(구조)


def remap_image(base, v):
    """이미지 id 1개 → 최종 id. 충돌 id만 재배치, 공유(>=65200)·나머지는 그대로."""
    v = int(v)
    r = REMAP.get(base, {})
    if v in r:
        return r[v]
    return v


def _off_struct(v, base):
    i = int(v)
    return str(i) if i == COVER else str(i + base)


def offset_app(app, base):
    """구조 id 는 +base(COVER 제외), imageId 는 REMAP(base 오프셋 아님)."""
    for el in app.iter():
        if base and el.tag not in ("property", "pluginApp") and "id" in el.attrib:
            el.set("id", _off_struct(el.get("id"), base))
        if base:
            for a in STRUCT_REFS:
                if a in el.attrib:
                    el.set(a, _off_struct(el.get(a), base))
        if "imageId" in el.attrib:
            el.set("imageId", str(remap_image(base, el.get("imageId"))))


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
VISIBLE = {"BoostDeck": (29, 17, 1190, 429), "ShiftDeck": (52, 10, 1155, 429),
           "LaunchDeck": (52, 10, 1155, 429), "EngineCodes": (49, 16, 1140, 418)}
# 전체(탭 + 게이지) = gauge-v53 변속 게이지 범위 52~1156 × 10~430 (사용자 12/23 — 단독 앱 때와 같은 크기).
OUTER = (52, 10, 1156, 430)
STRIP_X, STRIP_W, STRIP_GAP_X = 52, 92, 24          # 탭 줄 x·폭, 탭과 게이지 사이
STRIP_GAP, STRIP_H = 12, 96                          # 탭 4개: 4×96 + 3×12 = 420 = 세로 범위
CONTENT = (STRIP_X + STRIP_W + STRIP_GAP_X, OUTER[1], OUTER[2], OUTER[3])   # 덱마다 보이는 테두리를 여기에 맞춤


def fit_decks(host):
    """덱마다 진입 화면의 '보이는 테두리'(VISIBLE)를 CONTENT 사각형에 늘이거나 줄여 맞춘다(x·y·w·h)."""
    L, T, R, B = CONTENT
    for (name, base, entry) in DECKS:
        st = _entry_state(host, base + entry)
        l, t, r, bm = VISIBLE[name]
        sx, sy = (R - L) / (r - l), (B - T) / (bm - t)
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
                    p.set("value", str(round(L + (v - l) * sx)))
                elif pid == "21":
                    p.set("value", str(round(T + (v - t) * sy)))
                elif pid == "9":
                    p.set("value", str(round(v * sx)))
                elif pid == "10":
                    p.set("value", str(round(v * sy)))


def add_strip(host):
    """각 덱 진입 화면 왼쪽에 탭 4개(STRIP_X, OUTER 세로 범위). 지금 덱 탭만 선택(on) 그림."""
    T = OUTER[1]
    GAP, H, W = STRIP_GAP, STRIP_H, STRIP_W
    assert len(DECKS) * H + (len(DECKS) - 1) * GAP == OUTER[3] - OUTER[1], "탭 높이·간격이 세로 범위와 안 맞음"
    models, actions = host.find("models"), host.find("actions")
    have_m = {m.get("id") for m in models}
    for i in range(len(DECKS)):
        for mid, iid in ((STRIP_ICON_MODEL + i, STRIP_ICON_IMG + i), (STRIP_ICON_MODEL_ON + i, STRIP_ICON_IMG_ON + i)):
            if str(mid) not in have_m:
                ET.SubElement(models, "imageIdModel", id=str(mid), imageId=str(iid))
    targets = [base + entry for (_, base, entry) in DECKS]
    have_a = {a.get("id") for a in actions}
    for i, tgt in enumerate(targets):
        aid = str(STRIP_ACTION_BASE + i)
        if aid not in have_a:
            ET.SubElement(actions, "hmiAction", id=aid, target=str(tgt))
    for di, (name, base, entry) in enumerate(DECKS):
        st = _entry_state(host, base + entry)
        comps = st.find("components")
        if comps is None:
            comps = ET.SubElement(st, "components")
        for i in range(len(DECKS)):
            y = T + i * (H + GAP)
            bid = STRIP_ACTION_BASE + 0x1000 + di * 0x100 + i
            model = (STRIP_ICON_MODEL_ON if i == di else STRIP_ICON_MODEL) + i
            bt_ = ET.SubElement(comps, "button", id=str(bid),
                                action=str(STRIP_ACTION_BASE + i), imageModel=str(model))
            pr = ET.SubElement(bt_, "properties")
            for pid, val in (("20", STRIP_X), ("21", y), ("9", W), ("10", H), ("2", "true"), ("3", "true")):
                ET.SubElement(pr, "property", id=str(pid), value=str(val))


def merge(ko_root, text="MINI APPS"):
    from pathlib import Path
    ko_root = Path(ko_root)
    files = [(ko_root / name / (name + ".xml"), base) for (name, base, _) in DECKS]
    root = ET.parse(str(files[0][0])).getroot()      # <pluginApps> (Boost, 호스트)
    host = root.find("pluginApp")
    host.set("text", text)
    offset_app(host, 0)                               # 호스트: imageId REMAP(0 은 빈 표)·구조 그대로
    hA, hM, hS = host.find("actions"), host.find("models"), host.find("hmiStates")
    for path, base in files[1:]:
        app = ET.parse(str(path)).getroot().find("pluginApp")
        offset_app(app, base)
        _drop_cover(app)
        for child in app.find("actions"):   hA.append(copy.deepcopy(child))
        for child in app.find("models"):    hM.append(copy.deepcopy(child))
        for child in app.find("hmiStates"): hS.append(copy.deepcopy(child))
    fit_decks(host)
    add_strip(host)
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


def check_native_sync():
    """파이썬 표(DECKS base·REMAP·변속 알림)와 네이티브 소스가 같은지 — 다르면 그림이 엉뚱하게 뜨거나 버튼이 안 먹음."""
    import re
    from pathlib import Path
    src = Path(__file__).resolve().parents[2] / "native" / "src" / "plugins"
    errs = []
    kb = re.search(r"kBase\[4\]\s*=\s*\{([^}]*)\}", (src / "mini_apps.cpp").read_text(encoding="utf-8"))
    if not kb or [int(v.strip().rstrip("u"), 0) for v in kb.group(1).split(",")] != [b for _, b, _ in DECKS]:
        errs.append("mini_apps.cpp kBase ≠ DECKS")
    deck = (src / "deck_base.h").read_text(encoding="utf-8")
    for base, table in REMAP.items():
        if not table:
            continue
        m = re.search(r"base_ == 0x%x\)\s*\{(.*?)\}" % base, deck)
        native = {}
        for a, b_, c in re.findall(r"id >= (\d+) && id <= (\d+)\) return (\d+)", m.group(1) if m else ""):
            native.update({k: int(c) + k - int(a) for k in range(int(a), int(b_) + 1)})
        native.update({int(a): int(b_) for a, b_ in re.findall(r"id == (\d+)\) return (\d+)", m.group(1) if m else "")})
        if native != table:
            errs.append("deck_base.h remap_image(0x%x) ≠ REMAP" % base)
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
    check_native_sync()
    ko = Path(ko)
    app = ko / "MINIApps"
    app.mkdir(exist_ok=True)

    # 1) XML 병합
    root = merge(ko)
    ET.ElementTree(root).write(str(app / "MINIApps.xml"), encoding="utf-8", xml_declaration=True)

    # 2) 이미지 팩: 덱별 png → REMAP 적용, 같은 그림 공유, 최적화. 스트립 아이콘(범위 내) 추가.
    merged = {}
    for name, base, _ in DECKS:
        z = ko / name / IMG_NAMES[name]
        if not z.exists():
            continue
        zf = zipfile.ZipFile(z)
        for n in zf.namelist():
            if not n.endswith(".png") or not n[:-4].isdigit():
                continue
            rid = int(n[:-4])
            nid = rid if rid >= IMG_SHARED_MIN else remap_image(base, rid)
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

    # 4) 병합된 4덱 폴더는 워커(-qnx)만 남김(병합 앱이 원래 경로에서 띄움). 엠비언트 폴더는 그대로.
    for name, _, _ in DECKS:
        d = ko / name
        if not d.exists():
            continue
        for f in list(d.iterdir()):
            if not f.name.endswith("-qnx"):
                f.unlink()
        if not any(d.iterdir()):
            d.rmdir()
    return app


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
    covers = [s for s in host.find("hmiStates") if s.get("id") == str(COVER)]
    print("COVER(64800):", len(covers), "(기대 1)"); ok &= len(covers) == 1
    for name, ids in _collect_struct_ids(host).items():
        dup = sorted({x for x in ids if ids.count(x) > 1})
        print(f"{name}: {len(ids)}개 중복 {len(dup)}"); ok &= not dup
    states = {int(s.get("id")) for s in host.find("hmiStates") if s.get("id", "").isdigit()}
    for name, base, entry in DECKS:
        p = (base + entry) in states
        print(f"진입 {name}: {base+entry} {'OK' if p else '없음'}"); ok &= p
    imgs = sorted(int(e.get("imageId")) for e in host.iter("imageIdModel"))
    bad = [i for i in imgs if not (55000 <= i <= 65535)]
    print(f"imageId {len(imgs)}개 범위 {imgs[0]}..{imgs[-1]} / 55000~65535 밖 {len(bad)}개 {bad[:6]}"); ok &= not bad
    ET.ElementTree(root).write("/tmp/merged4.xml", encoding="utf-8", xml_declaration=True)
    print("RESULT:", "OK" if ok else "문제")
