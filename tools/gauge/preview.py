#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
한글판 패키지(zip)의 실제 화면 XML·그림으로 화면 사진을 만듦(README 용). 값·글자는 예시.
iDrive 가 그리는 제목줄·글자는 비슷하게 흉내만 냄(글꼴은 Noto Sans CJK).

  python3 tools/gauge/preview.py dist/MINI-iDrive-Gauges-KO.zip white docs/screenshots
"""
import io
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
OY = 48   # 플러그인 내용이 시작하는 화면 y(제목줄 아래)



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

def font(size):
    return ImageFont.truetype(FONT, size, index=1)


def idrive_backdrop():
    """앱 바탕이 투명이라 뒤에 iDrive 테마 바탕이 보임 — MINI 실차 사진의 청록 그라데이션을 흉내."""
    im = Image.new("RGBA", (1280, 480))
    px = im.load()
    for y in range(480):
        for x in range(1280):
            t = x / 1279
            px[x, y] = (int(40 + 70 * t), int(120 + 70 * t), int(150 + 40 * t), 255)
    return im


class Package:
    def __init__(self, path):
        self.z = ZipFile(path)

    def render(self, app, state="100", models=None, texts=None):
        root = ET.fromstring(self.z.read(f"{app}/{app}.xml"))
        a = root.find("pluginApp")
        image_of = {m.get("id"): m.get("imageId") for m in a.find("models") if m.tag == "imageIdModel"}
        image_of.update({str(k): str(v) for k, v in (models or {}).items()})
        texts = {str(k): v for k, v in (texts or {}).items()}
        imgs = ZipFile(io.BytesIO(self.z.read(f"{app}/{image_db_name(self.z, app)}")))
        screen = idrive_backdrop()
        d = ImageDraw.Draw(screen)
        st = next(s for s in a.iter("hmiState") if s.get("id") == state)
        d.text((57, 8), st.get("text"), font=font(28), fill=(230, 230, 232))
        d.text((1100, 8), "18:49", font=font(28), fill=(230, 230, 232))
        d.rectangle((0, 46, 1260, 47), fill=(90, 209, 209))
        for c in st.find("components"):
            pr = {p.get("id"): int(p.get("value")) for p in c.iter("property") if p.get("id") in ("20", "21", "9", "10")}
            if "20" not in pr:
                continue
            x, y, h = pr["20"], pr["21"] + OY, pr.get("10", 0)
            if c.tag == "image":
                name = f"{image_of.get(c.get('model'))}.png"
                if name in imgs.namelist():
                    screen.alpha_composite(Image.open(io.BytesIO(imgs.read(name))).convert("RGBA"), (x, y))
            elif c.tag == "label" and c.get("model") in texts:
                d.text((x, y + h / 2), texts[c.get("model")], font=font(26 if h < 50 else 28), fill=(255, 255, 255), anchor="lm")
        return screen.convert("RGB")


def digits(base, text, width, blank=11, extra=None):
    """오른쪽 맞춤 숫자 그림 번호들(0-9, extra 문자 → 번호)."""
    text = text.rjust(width)
    out = []
    for ch in text:
        if ch == " ": out.append(base + blank)
        elif extra and ch in extra: out.append(base + extra[ch])
        else: out.append(base + int(ch))
    return out


def shots(pkg):
    sig = [0, 3, 1, 7, 2, 10, 9, 13, 11]      # MINI 기본 배치(설치 기본값과 같음)
    vals = ["0.82 bar", "34 °C", "13.9", "92 °C", "14.5 °", "14.4 V", "98 °C", "62 %", "4350"]
    frac = [.42, .45, .49, .71, .5, .76, .53, .62, .54]
    names = {390 + i: 59000 + sig[i] * 2 + (1 if i == 8 else 0) for i in range(9)}
    texts = {300 + i: vals[i] for i in range(9)}
    bars = {320 + i: 55000 + round(frac[i] * 32) for i in range(8)}
    bars[328] = 58000 + round(frac[8] * 20)
    yield "boost-bars", pkg.render("BoostDeck", models={**names, **bars}, texts=texts)
    dials = {320 + i: 57000 for i in range(9)}
    dials.update({330 + i: 57002 + round(frac[i] * 12) for i in range(9)})
    yield "boost-dials", pkg.render("BoostDeck", models={**names, **dials}, texts=texts)
    for tag, rpm, kph in (("shift", 5600, 92), ("shift-alert", 6700, 118)):
        warn = rpm >= 6500
        m = {54: (56529 if warn else 56400) + round(rpm / 8000 * 128), 55: 55866 + (13 if warn else 10),
             56: 57005, 68: 57035, 57: 55915 if warn else 55914}
        m.update({60 + k: v for k, v in enumerate(digits(55902 if warn else 55890, str(rpm), 4))})
        m.update({70 + k: v for k, v in enumerate(digits(55890, str(kph), 3))})
        yield tag, pkg.render("ShiftDeck", models=m)
    dot = {".": 10}
    for tag, status, big, gold, bar, recs, best in (("launch-ready", 1, "0.00", False, 0, ("", "", ""), "7.12"),
                                                    ("launch-best", 4, "6.84", True, 31, ("6.84", "7.12", "7.30"), "6.84")):
        m = {50: 57802, 51: 57870 + status, 52: 57880 + bar}
        m.update({60 + k: v for k, v in enumerate(digits(57830 if gold else 57810, big, 5, extra=dot))})
        m.update({70 + k: v for k, v in enumerate(digits(57850, "0" if status == 1 else "100", 3))})
        for base, t in zip((75, 80, 85), recs):
            m.update({base + k: v for k, v in enumerate(digits(57850, t, 5, extra=dot))})
        m.update({110 + k: v for k, v in enumerate(digits(57913, best, 5, extra=dot))})
        yield tag, pkg.render("LaunchDeck", models=m)
    codes = {80: "엔진 고장 코드 2개", 81: "120308   저장됨", 82: "1B2201   현재",
             91: "실화, 1번 실린더: 감지됨", 92: "흡기 온도 센서: 온도 높음"}
    yield "codes", pkg.render("EngineCodes", state="101", texts=codes)


def main(zip_path, theme, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    for tag, im in shots(Package(zip_path)):
        im.save(out / f"{theme}-{tag}.png", optimize=True)
        print(out / f"{theme}-{tag}.png")


if __name__ == "__main__":
    main(*sys.argv[1:4])
