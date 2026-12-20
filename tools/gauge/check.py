#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
만든 한글판 패키지(zip) 점검 — CI 에서 릴리스 전에 돌림. 표준 라이브러리만.

  python3 tools/gauge/check.py dist/MINI-iDrive-Gauges-KO.zip

- 화면 XML 의 모든 action / model / imageModel / previewModel / textModel 이 정의돼 있는지
- imageIdModel 이 가리키는 그림이 이미지 묶음에 있는지
- 한 화면(state) 안에서 부품 번호가 겹치지 않는지
- 이미지 묶음 크기(실시간 게이지는 원작이 지킨 850 kB 아래)
- 한글판 프로그램(.so)이 들어 있는지(한글 입구 문자열로 확인), _defaults 4개
"""
import collections
import io
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

APPS = ("BoostDeck", "ShiftDeck", "LaunchDeck", "EngineCodes", "MINIAmbient")
LIMIT = {"BoostDeck": 850_000}
# 게이지 화면(state 100, 고장 코드는 101)에 꼭 있어야 하는 화면 버튼 동작
SCREEN_BUTTONS = {"BoostDeck": {"520", "500", "2060", "2061"}, "ShiftDeck": {"400", "402", "404", "405", "407", "410", "40"},
                  "LaunchDeck": {"43", "44", "46"}, "EngineCodes": {"23", "29", "25"},
                  "MINIAmbient": {"30", "31", "40", "41", "45", "50", "55", "60", "61"}}
DEFAULTS = ("BoostDeck.prefs", "BoostDeck.signals", "ShiftDeck.v2.prefs", "LaunchDeck.prefs")



def image_db_name(z, app):
    """매니페스트의 ImageDBFile(없으면 <앱>_ALL_Images.zip). 엠비언트는 v40 부터 이름이 다름."""
    import re as _re
    try:
        m = _re.search(r"<ImageDBFile>\{pluginDir\}/([^<]+)</ImageDBFile>", z.read(f"{app}/{app}.manifest").decode("utf-8"))
        if m:
            return m.group(1)
    except KeyError:
        pass
    return f"{app}_ALL_Images.zip"

def check_app(z, app):
    bad = []
    root = ET.fromstring(z.read(f"{app}/{app}.xml"))
    a = root.find("pluginApp")
    acts = {e.get("id") for e in a.find("actions").iter() if e.get("id")}
    models = {m.get("id"): m for m in a.find("models")}
    images_zip = z.read(f"{app}/{image_db_name(z, app)}")
    # 실차 12/20: 엠비언트 그림 묶음(zip)이 1045 kB 일 때 그림이 하나도 안 나왔고, 373 kB(+파일 이름 바꿈)로 줄이자 나옴.
    # 한글 ShiftDeck 은 621 kB 로 잘 나옴 → 한계는 그 사이 어딘가. 넉넉히 800 kB 에서 멈춤.
    if len(images_zip) > 800 * 1024:
        bad.append(f"그림 묶음이 {len(images_zip) // 1024} kB — 800 kB 넘으면 실차에서 그림이 하나도 안 나올 수 있음(1045 kB 실패 확인)")
    with ZipFile(io.BytesIO(images_zip)) as iz:
        imgs = {n[:-4] for n in iz.namelist()}
        # 실차 12/20: 그림이 나오는 앱은 모두 55000~65535. 70000 대·20000 대는 그림이 하나도 안 나옴(글자만)
        out = sorted(n for n in imgs if n.isdigit() and not (55000 <= int(n) <= 65535))
        if out:
            bad.append(f"그림 번호 {out[0]} 등 {len(out)}개가 55000~65535 밖(실차에서 그림이 안 나옴)")
    for e in a.iter():
        if e.get("action") and e.get("action") not in acts:
            bad.append(f"{e.tag} {e.get('id')}: 없는 동작 {e.get('action')}")
        for k in ("model", "imageModel", "previewModel", "textModel"):
            if e.get(k) and e.get(k) not in models:
                bad.append(f"{e.tag} {e.get('id')}: 없는 모델 {k}={e.get(k)}")
    for m in models.values():
        if m.tag == "imageIdModel" and not (55000 <= int(m.get("imageId")) <= 65535):
            bad.append(f"모델 {m.get('id')}: 그림 번호 {m.get('imageId')} 가 55000~65535 밖(실차에서 그림이 안 나옴)")
        if m.tag == "imageIdModel" and m.get("imageId") not in imgs:
            bad.append(f"모델 {m.get('id')}: 그림 {m.get('imageId')} 없음")
    for st in a.iter("hmiState"):
        ids = [e.get("id") for e in st.iter() if e is not st and e.tag != "property" and e.get("id")]
        dup = [k for k, v in collections.Counter(ids).items() if v > 1]
        if dup:
            bad.append(f"화면 {st.get('id')}: 부품 번호 겹침 {dup}")
    main = next(st for st in a.iter("hmiState") if st.get("id") == ("101" if app == "EngineCodes" else "100"))
    comps = main.find("components")
    have = {b.get("action") for b in comps.findall("button")} if comps is not None else set()
    # 묶음 동작(combinedAction)은 안의 hmiAction 목적지로도 센다 — '설정' 버튼은 묶음으로 520 을 연다(미리 보기 없애기, 12/20)
    for comb in a.find("actions").iter("combinedAction"):
        if comb.get("id") in have:
            have |= {h.get("target") for h in comb.iter("hmiAction")}
    if SCREEN_BUTTONS[app] - have:
        bad.append(f"화면 버튼 없음: 동작 {sorted(SCREEN_BUTTONS[app] - have)}")
    if len(images_zip) > LIMIT.get(app, 2_000_000):
        bad.append(f"이미지 묶음 {len(images_zip)} 바이트 — 한도 {LIMIT.get(app, 2_000_000)}")
    if b"MINI_iDrive_Deck native build" not in z.read(f"{app}/lib{app}.so"):
        bad.append(f"lib{app}.so 가 한글판 프로그램이 아님")
    return bad


def main(paths):
    failed = False
    for p in paths:
        with ZipFile(p) as z:
            names = set(z.namelist())
            problems = [f"_defaults/{d} 없음" for d in DEFAULTS if f"_defaults/{d}" not in names]
            for app in APPS:
                problems += [f"{app}: {m}" for m in check_app(z, app)]
        print(("문제 %d개" % len(problems)) if problems else "OK", p)
        for m in problems:
            print("  -", m)
        failed |= bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
