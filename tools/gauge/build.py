#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
iDrive 게이지 릴리스 빌더 (CI용).

원작(inotbarnacle/ID6_apps_prerelease) 릴리스 zip 들을 한 곳에 풀어둔 트리(--src)에서:
  - EN: 설치 가능한 모든 앱(매니페스트 있는 폴더) → MINI-iDrive-ID6Apps-EN.zip (무변경)
  - KO: translations.json 에 있는 앱 4종(실시간·변속·런치·고장 코드)을 MINI GP 스타일 한글판으로
        투명 테마 하나 → MINI-iDrive-Gauges-KO.zip (12/19 부터 화이트/블랙 구분 없음)
        · 화면 XML: gp_xml.py 로 구조 변경(화면 버튼·MINI 목록·설정 정리) 뒤 translations.json 으로 글자 한글화
        · 이미지: 원작 묶음 위에 art/<테마>/<앱>.zip(gp_art.py 로 만든 PNG)을 덮어씀
        · _defaults/: 설치 때 차에 설정 파일이 없을 때만 써 주는 MINI 기본값(bar·km/h·°C, MINI 게이지 배치, 6,500 RPM, 0–100)
를 만든다(--out). 바이너리(.so)·작업 프로그램은 원작 그대로.

표준 라이브러리만 사용.
"""
import argparse
import html
import sys
import json
import os
import re
import shutil
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gp_xml  # noqa: E402
import merge_apps  # noqa: E402
sys.path.insert(0, str(HERE.parent / "ambient"))
import ambient_app  # noqa: E402

NATIVE_OUT = HERE.parent.parent / "native" / "out"
LICENSE_FALLBACK = """MIT License

Copyright (c) 2026 ID6 Apps contributors (inotbarnacle/ID6_apps_prerelease)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def find_apps(src: Path):
    """src 안에서 <App>/<App>.manifest 를 가진 폴더들을 {이름: Path} 로. 같은 이름이 여럿이면 가장 얕은(그다음 이름순) 것."""
    found = sorted((len(Path(r).relative_to(src).parts), r) for r, _, files in os.walk(src)
                   if (Path(r).name + ".manifest") in files)
    apps = {}
    for _, r in found:
        apps.setdefault(Path(r).name, Path(r))
    return dict(sorted(apps.items()))


def localize_xml(text: str, mapping: dict):
    def repl(m):
        val = html.unescape(m.group(1))
        return 'text="%s"' % html.escape(mapping[val], quote=True) if val in mapping else m.group(0)
    return re.sub(r'text="([^"]*)"', repl, text)


def copy_app(appdir: Path, dest_app: Path, mapping=None, theme=None):
    shutil.copytree(appdir, dest_app)
    name = dest_app.name
    xml = dest_app / (name + ".xml")
    if theme and name in gp_xml.BUILDERS and xml.is_file():
        xml.write_text(gp_xml.BUILDERS[name](xml.read_text(encoding="utf-8")), encoding="utf-8")
    if mapping and xml.is_file():
        xml.write_text(localize_xml(xml.read_text(encoding="utf-8"), mapping), encoding="utf-8")
    if theme:
        art = HERE / "art" / theme / (name + ".zip")
        imgs = dest_app / (name + "_ALL_Images.zip")
        if art.is_file() and imgs.is_file():
            merge_images(imgs, art, name)
        # 한글판 화면(XML)은 한글판 프로그램(native/build.sh)과 짝 — 원작 .so 로 나가면 칸 이름·기록 초기화가 안 되므로 없으면 멈춤
        so = NATIVE_OUT / ("lib" + name + ".so")
        if not so.is_file():
            raise SystemExit("한글판 프로그램이 없습니다: %s (먼저 bash native/build.sh)" % so)
        shutil.copyfile(so, dest_app / ("lib" + name + ".so"))
        if name == "BoostDeck":   # 12/24: MINI(MOST) 전용 빠른 수집기(우리 빌드)
            fast = NATIVE_OUT / "mini-most-collector-qnx"
            if not fast.is_file():
                raise SystemExit("빠른 수집기가 없습니다: %s (먼저 bash native/build.sh)" % fast)
            shutil.copyfile(fast, dest_app / fast.name)
            os.chmod(dest_app / fast.name, 0o755)
        for w in dest_app.iterdir():
            if w.is_file() and w.name.endswith("-qnx"):
                aa_most(w)


# 원작 컬렉터(MIT)는 안드로이드 오토(NbtAad)가 깔려 있으면 --transport most 를 무시하고 HSFZ 로 고정한다(native_android_auto_installed).
# MINI 는 헤드유닛 쪽 HSFZ 로 DME 에 닿지 않아(실차 12/19: 6801 거절, MOST 로만 값) 안드오토 차에서 게이지가 '--'.
# → 그 세 경로 글자를 같은 길이의 없는 경로로 바꿔 MOST 를 쓰게 한다. 다시 HSFZ 로 고정하려면 차에 /var/opt/hmi/data/ID5/MINIDeck.aahsfz 를 만든다.
AA_PATHS = (b"/opt/aa/nbt-aad\0", b"/opt/hmi/ID5/data/ro/Plugins/NbtAad/NbtAad.manifest\0",
            b"/var/opt/hmi/data/ID5/Plugins/NbtAad/NbtAad.manifest\0")
AA_SWITCH = b"/var/opt/hmi/data/ID5/MINIDeck.aahsfz"


def aa_most(path: Path):
    data = path.read_bytes()
    if AA_PATHS[0] not in data:
        return
    for old in AA_PATHS:
        if data.count(old) != 1:
            raise SystemExit("컬렉터 안드오토 경로가 예상과 다름: %s %r" % (path, old))
        new = (AA_SWITCH if len(AA_SWITCH) < len(old) else b"/tmp/.mdk-aahs")[:len(old) - 1]
        data = data.replace(old, new + b"\0" * (len(old) - len(new)))
    path.write_bytes(data)
    print("  안드오토 고정 해제(MOST 허용):", path.name)


# 한글판 프로그램이 안 쓰는 원작 그림(차 강조색 팔레트 1~16 — 막대·세로·원형)은 빼서 이미지 묶음을 가볍게
DROP = {"BoostDeck": [(55033, 55600), (58021, 58400), (57015, 57300)]}


def merge_images(target: Path, overlay: Path, app: str = ""):
    """원작 이미지 묶음 + 우리 PNG(같은 번호는 우리 것)."""
    with ZipFile(overlay) as o:
        ours = {i.filename: o.read(i) for i in o.infolist()}

    def dropped(n):
        stem = n[:-4]
        return stem.isdigit() and any(a <= int(stem) < b for a, b in DROP.get(app, []))
    with ZipFile(target) as t:
        orig = [(i.filename, t.read(i)) for i in t.infolist() if i.filename not in ours and not dropped(i.filename)]
    with ZipFile(target, "w", ZIP_DEFLATED) as z:
        for n, d in sorted(orig + list(ours.items())):
            z.writestr(ZipInfo(n, date_time=(2026, 12, 19, 0, 0, 0)), d, ZIP_DEFLATED)


# 설치 때 차에 없을 때만 쓰는 기본값(형식은 원작 gauge_preferences.h / boost_preferences.h / boost_deck.cpp)
def mini_defaults():
    # BoostDeck.prefs: 'G',2,0, 압력 bar(1), 속도 km/h(1), 온도 °C(1), 막대(0), 화면+알림음(0),
    # 경고(사용자 12/26 '기본으로 켜 두기'): 냉각수 4 = 235°F ≈ 112.8°C, 엔진 오일 온도 9 = 260°F ≈ 126.7°C(목록의 가장 높은 값),
    # 유압 2 = 10 psi ≈ 0.69 bar (boost_preferences.h boostAlertThreshold: 온도 220°F+5°F×(n-1), 유압 n×5 psi)
    boost_prefs = bytes([ord("G"), 2, 0, 1, 1, 1, 0, 0, 4, 9, 2])
    # BoostDeck.signals: 'B',2,가솔린(0), 가솔린 9칸, 디젤 9칸(원작 기본).
    # 칸 순서: 0 위1, 1 아래1, 2 위2, 3 아래2, … 8 세로. 위: 터보 부스트·공기 연료 비율·점화시기·엔진 오일 온도,
    # 아래: 흡기 온도·냉각수 온도·배터리 전압·엔진 사용률, 세로: RPM
    gasoline = [0, 3, 1, 7, 2, 10, 9, 13, 11]
    diesel = [0, 13, 11, 3, 4, 5, 15, 7, 14]
    boost_signals = bytes([ord("B"), 2, 0] + gasoline + diesel)
    shift = bytes([ord("G"), 1, 3, 1])      # 6,500 RPM(5단계 중 3), km/h
    launch = bytes([ord("G"), 1, 2, 1])     # 0–100 km/h(LT_0_100 = 2)
    return {"BoostDeck.prefs": boost_prefs, "BoostDeck.signals": boost_signals,
            "ShiftDeck.v3.prefs": shift, "LaunchDeck.prefs": launch}


def write_sums(root: Path):
    lines = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS":
            rel = p.relative_to(root).as_posix()
            lines.append("%s  %s" % (sha256(p.read_bytes()).hexdigest(), rel))
    (root / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def zipdir(root: Path, zip_path: Path):
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as z:
        for p in sorted(root.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(root).as_posix())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="원작 zip 들을 풀어둔 트리")
    ap.add_argument("--out", required=True, help="출력 폴더")
    args = ap.parse_args()
    src, out = Path(args.src), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    trans = json.loads((HERE / "translations.json").read_text(encoding="utf-8"))
    ko_apps = [k for k in trans if not k.startswith("_")]

    apps = find_apps(src)
    if not apps:
        raise SystemExit("원작 트리에서 설치형 앱(매니페스트 폴더)을 찾지 못했습니다: " + str(src))
    print("발견한 앱 %d개: %s" % (len(apps), ", ".join(apps)))

    # LICENSE 원본 찾기
    lic = next((Path(r) / f for r, _, fs in os.walk(src) for f in fs if f == "LICENSE"), None)
    lic_text = Path(lic).read_text(encoding="utf-8") if lic else LICENSE_FALLBACK

    # ---- EN: 전체 ----
    en = out / "_en"
    if en.exists():
        shutil.rmtree(en)
    en.mkdir()
    for name, d in apps.items():
        copy_app(d, en / name)
    (en / "LICENSE").write_text(lic_text, encoding="utf-8")
    (en / "README-EN.md").write_text(
        "# MINI iDrive — ID6 Apps (original full set, unmodified)\n\n"
        "All installable ID6 apps for BMW/MINI NBT Evo, re-hosted unmodified.\n"
        "Included (%d): %s.\n\nSource/license: ID6 Apps (inotbarnacle/ID6_apps_prerelease), MIT.\n"
        % (len(apps), ", ".join(apps)), encoding="utf-8")
    write_sums(en)
    zipdir(en, out / "MINI-iDrive-ID6Apps-EN.zip")

    # ---- KO: 4종 MINI GP 한글판, 바탕·칸 투명 테마 하나 ----
    built = []
    for theme, zip_name, label in (("black", "MINI-iDrive-Gauges-KO.zip", "투명"),):
        ko = out / ("_ko_" + theme)
        if ko.exists():
            shutil.rmtree(ko)
        ko.mkdir()
        picked = []
        for name in ko_apps:
            if name in apps:
                copy_app(apps[name], ko / name, mapping=trans[name], theme=theme)
                picked.append(name)
        if not picked:
            raise SystemExit("KO 대상 앱을 원작에서 찾지 못했습니다: " + ", ".join(ko_apps))
        # 엠비언트는 게이지 패키지에서 제외(12/23 — 코딩으로 선회). 게이지 4종만 MINI APPS 한 앱으로 병합(좌측 스트립 전환).
        merge_apps.build_miniapps(ko, NATIVE_OUT)
        picked = ["MINIApps"]
        (ko / "_defaults").mkdir()
        for fname, data in mini_defaults().items():
            (ko / "_defaults" / fname).write_bytes(data)
        (ko / "LICENSE").write_text(lic_text, encoding="utf-8")
        (ko / "README-KO.md").write_text(
            "# MINI iDrive 게이지 — GP 스타일 한글판 (%s)\n\n"
            "실시간 게이지·변속 게이지·런치/가속 타이머·엔진 고장 코드 4종을 MINI APPS 한 앱으로(좌측 스트립 전환). 화면 XML 과 이미지를 MINI 용으로 바꿨고,\n"
            "프로그램(.so)·작업 프로그램은 원작 그대로입니다. _defaults/ 는 설치 앱이 차에 설정이 없을 때만 써 주는 기본값.\n"
            "포함(%d): %s.\n\n원작: inotbarnacle/ID6_apps_prerelease (MIT).\n"
            % (label, len(picked), ", ".join(picked)), encoding="utf-8")
        write_sums(ko)
        zipdir(ko, out / zip_name)
        built.append(ko)

    for sub in [en] + built:
        shutil.rmtree(sub)
    print("완료: EN %d앱, KO %d앱 (투명 테마) → %s" % (len(apps), len(picked), out))


if __name__ == "__main__":
    main()
