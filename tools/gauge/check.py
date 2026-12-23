#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
만든 한글판 패키지(zip) 점검 — CI 에서 릴리스 전에 돌림. 표준 라이브러리만.

  python3 tools/gauge/check.py dist/MINI-iDrive-Gauges-KO.zip

KO 패키지 구조(12/23 이후): 게이지 4종은 **MINIApps** 한 앱으로 병합(좌측 스트립 전환), 엠비언트는 **MINIAmbient** 별도 앱.
- 화면 XML 의 모든 action / model / imageModel / previewModel / textModel 이 정의돼 있는지
- imageIdModel 이 가리키는 그림이 이미지 묶음에 있는지, 그림 id 가 55000~65535 안인지(실차 제약)
- 이미지 묶음 크기 ~800KB 아래인지(실차 제약 — 넘으면 그림이 하나도 안 뜸)
- 한 화면(state) 안에서 부품 번호 안 겹치는지
- 한글판 프로그램(.so)이 들어 있는지
- MINIApps: 커버(64800) 딱 하나, 스트립 내비 4개가 유효한 진입 상태를 가리키는지
- MINIAmbient: 메인 화면 버튼
"""
import collections
import io
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

APPS = ("MINIApps",)   # 엠비언트는 게이지 패키지에서 제외(12/23 — 코딩으로 선회)
DEFAULTS = ("BoostDeck.prefs", "BoostDeck.signals", "ShiftDeck.v3.prefs", "LaunchDeck.prefs")
AMBIENT_BUTTONS = {"30", "31", "40", "41", "45", "50", "55", "60", "61"}
STRIP_ACTION_BASE = 0x50010   # merge_apps 와 일치
MERGE_ENTRIES = (0x00000 + 100, 0x10000 + 100, 0x20000 + 100, 0x30000 + 101)  # 4덱 진입 상태


def image_db_name(z, app):
    try:
        m = re.search(r"<ImageDBFile>\{pluginDir\}/([^<]+)</ImageDBFile>", z.read(f"{app}/{app}.manifest").decode("utf-8"))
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
    if len(images_zip) > 800 * 1024:
        bad.append(f"그림 묶음 {len(images_zip)//1024}KB — 800KB 넘으면 실차에서 그림이 하나도 안 뜰 수 있음")
    with ZipFile(io.BytesIO(images_zip)) as iz:
        imgs = {n[:-4] for n in iz.namelist() if n.endswith(".png")}
        out = sorted(n for n in imgs if n.isdigit() and not (55000 <= int(n) <= 65535))
        if out:
            bad.append(f"그림 번호 {out[0]} 등 {len(out)}개가 55000~65535 밖(실차에서 안 뜸)")
    for e in a.iter():
        if e.get("action") and e.get("action") not in acts:
            bad.append(f"{e.tag} {e.get('id')}: 없는 동작 {e.get('action')}")
        for k in ("model", "imageModel", "previewModel", "textModel"):
            if e.get(k) and e.get(k) not in models:
                bad.append(f"{e.tag} {e.get('id')}: 없는 모델 {k}={e.get(k)}")
    for m in models.values():
        if m.tag == "imageIdModel":
            iid = m.get("imageId")
            if not (55000 <= int(iid) <= 65535):
                bad.append(f"모델 {m.get('id')}: 그림 번호 {iid} 가 55000~65535 밖")
            if iid not in imgs:
                bad.append(f"모델 {m.get('id')}: 그림 {iid} 없음")
    for st in a.iter("hmiState"):
        ids = [e.get("id") for e in st.iter() if e is not st and e.tag != "property" and e.get("id")]
        dup = [k for k, v in collections.Counter(ids).items() if v > 1]
        if dup:
            bad.append(f"화면 {st.get('id')}: 부품 번호 겹침 {dup}")
    if b"MINI_iDrive_Deck native build" not in z.read(f"{app}/lib{app}.so"):
        bad.append(f"lib{app}.so 가 한글판 프로그램이 아님")

    states = {st.get("id") for st in a.iter("hmiState")}
    if app == "MINIApps":
        covers = [st for st in a.iter("hmiState") if st.get("id") == "64800"]
        if len(covers) != 1:
            bad.append(f"커버(64800) 상태 {len(covers)}개 — 1개여야 함")
        for i, ent in enumerate(MERGE_ENTRIES):
            if str(ent) not in states:
                bad.append(f"진입 상태 {ent} 없음")
            if str(STRIP_ACTION_BASE + i) not in acts:
                bad.append(f"스트립 내비 동작 {STRIP_ACTION_BASE+i} 없음")
        # 스트립 내비 target 이 진입 상태를 가리키는지
        for h in a.find("actions").iter("hmiAction"):
            if h.get("id") and STRIP_ACTION_BASE <= int(h.get("id")) < STRIP_ACTION_BASE + len(MERGE_ENTRIES):
                if h.get("target") not in states:
                    bad.append(f"스트립 내비 {h.get('id')} → 없는 상태 {h.get('target')}")
    elif app == "MINIAmbient":
        main = next((st for st in a.iter("hmiState") if st.get("id") == "100"), None)
        comps = main.find("components") if main is not None else None
        have = {b.get("action") for b in comps.findall("button")} if comps is not None else set()
        for comb in a.find("actions").iter("combinedAction"):
            if comb.get("id") in have:
                have |= {h.get("target") for h in comb.iter("hmiAction")}
        if AMBIENT_BUTTONS - have:
            bad.append(f"엠비언트 화면 버튼 없음: {sorted(AMBIENT_BUTTONS - have)}")
    return bad


def main(paths):
    failed = False
    for p in paths:
        with ZipFile(p) as z:
            names = set(z.namelist())
            problems = [f"_defaults/{d} 없음" for d in DEFAULTS if f"_defaults/{d}" not in names]
            for app in APPS:
                if f"{app}/{app}.xml" not in names:
                    problems.append(f"{app} 앱 폴더 없음")
                    continue
                problems += [f"{app}: {m}" for m in check_app(z, app)]
        print(("문제 %d개" % len(problems)) if problems else "OK", p)
        for m in problems:
            print("  -", m)
        failed |= bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
