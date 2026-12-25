#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MINI APPS 합본 패키지(MINIApps.xml + 그림 묶음)로 화면 사진을 만듦. 값은 예시(프로그램이 보내는 모델 값을 흉내).
iDrive 가 그리는 제목줄·글자·바탕은 비슷하게만 흉내(글꼴 Noto Sans CJK).

  python3 tools/gauge/preview_apps.py dist/MINI-iDrive-Gauges-KO.zip out_dir [teal|black]
"""
import io
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
OY = 48


def font(size):
    return ImageFont.truetype(FONT, size, index=1)


def props(el):
    pr = el.find("properties")
    return {} if pr is None else {p.get("id"): p.get("value") for p in pr.findall("property")}


class Pkg:
    def __init__(self, path):
        z = ZipFile(path)
        self.xml = ET.fromstring(z.read("MINIApps/MINIApps.xml"))
        iz = ZipFile(io.BytesIO(z.read("MINIApps/MINIApps_ALL_Images.zip")))
        self.img = {}
        for n in iz.namelist():
            if n.endswith(".png"):
                self.img[int(Path(n).stem)] = Image.open(io.BytesIO(iz.read(n))).convert("RGBA")
        self.app = self.xml.find("pluginApp")
        self.models = {}
        for m in self.app.find("models"):
            self.models[m.get("id")] = m

    def entry_states(self):
        out = []
        for st in self.app.iter("hmiState"):
            comps = st.find("components")
            if comps is None:
                continue
            if sum(1 for b in comps if b.tag == "button" and b.get("imageModel") and props(b).get("20") == "52") >= 4:
                out.append(st)
        return out

    def model_image(self, mid, over):
        if mid in over:
            return over[mid]
        m = self.models.get(mid)
        return int(m.get("imageId")) if m is not None and m.get("imageId") else None

    def render(self, st, over, bg="teal", title="MINI APPS"):
        im = Image.new("RGBA", (1280, 480), (51, 137, 156, 255) if bg == "teal" else (38, 38, 42, 255))
        d = ImageDraw.Draw(im)
        d.text((57, 8), title, font=font(28), fill=(230, 230, 232))
        d.text((1100, 8), "18:49", font=font(28), fill=(230, 230, 232))
        d.rectangle((0, 46, 1259, 47), fill=(90, 209, 209))
        for c in st.find("components"):
            p = props(c)
            if "20" not in p:
                continue
            x, y, w, h = int(p["20"]), int(p["21"]) + OY, int(p.get("9", 0)), int(p.get("10", 0))
            mid = c.get("model") or c.get("imageModel")
            if c.tag in ("image", "button") and mid:
                iid = self.model_image(mid, over)
                pic = self.img.get(iid) if iid is not None else None
                if pic is not None and w and h:
                    k = min(w / pic.width, h / pic.height)   # iDrive: 비율 유지, 왼쪽 위 기준
                    if abs(k - 1) > 1e-3:
                        pic = pic.resize((max(1, round(pic.width * k)), max(1, round(pic.height * k))), Image.LANCZOS)
                    im.alpha_composite(pic, (x, y))
            elif c.tag == "label":
                t = over.get(c.get("model"))
                if t:
                    d.text((x, y + h / 2), t, font=font(26), fill=(255, 255, 255), anchor="lm")
        return im


def glyphs(text):
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch.isdigit():
            if i + 1 < len(text) and text[i + 1] == ".":
                out.append(10 + int(ch)); i += 1
            else:
                out.append(int(ch))
        elif ch == "-":
            out.append(20)
        i += 1
    return out


UNITS = ["", "bar", "psi", "kPa", "deg", "°C", "°F", "%", "V", "rpm", "km/h", "mph", "g/s", "L/h"]


def boost_over(names, slots):
    import gp2
    """slots: [(신호번호, '숫자', 단위, 막대 0~1)] × 9 (0~3 왼쪽, 4~7 오른쪽, 8 가운데)."""
    o = {}
    for i, (sig, num, unit, f) in enumerate(slots):
        o[str(390 + i)] = 59000 + sig * 2 + 1 if i == 8 else (61140 + sig if i >= 4 else 59000 + sig * 2)
        g = glyphs(num)
        if i < 4:
            o[str(320 + i)] = 55000 + round(f * 32)
            for k in range(6):
                o[str(1400 + i * 10 + k)] = 61000 + g[k] if k < len(g) else (61060 + UNITS.index(unit) if k == len(g) else 57000)
        elif i < 8:
            o[str(320 + i)] = 61100 + round(f * 32)
            at = 5 - len(g)
            ui = UNITS.index(unit)
            for c in range(4):   # 단위 폭 묶음(gp2.UNIT_CLASS): 맞는 벌만 채움
                for k in range(6):
                    mid = 1400 + i * 10 + k if c == 0 else gp2.RIGHT_CLASS_MODEL + (i - 4) * 18 + (c - 1) * 6 + k
                    v = 57000
                    if c == gp2.UNIT_CLASS[ui]:
                        v = 61060 + ui if k == 5 else (57000 if k < at else 61000 + g[k - at])
                    o[str(mid)] = v
        else:
            o[str(328)] = 58000 + round(f * 20)
            odd = len(g) % 2 == 1
            cells = 5 if odd else 4
            at = (cells - len(g)) // 2
            for k in range(9):
                five = k < 5
                kk = k if five else k - 5
                o[str(1480 + k)] = 61030 + g[kk - at] if (five == odd and at <= kk < at + len(g)) else 57000
            o["1489"] = 61080 + UNITS.index(unit)
    o["68"] = 61190
    o["119"] = ""   # 12/26: 상태 글자는 그림(61190 정상 / 61191 꺼짐 / 61191+mask 경고)
    return o


def id_maps(header):
    import re
    maps = {}
    for name, body in re.findall(r"kIds_(\w+)\[\d+\]\[2\] = \{(.*?)\};", Path(header).read_text(), re.S):
        maps[name] = {int(a): int(b) for a, b in re.findall(r"\{(\d+), (\d+)\}", body)}
    return maps


def deck_over(deck_index, deck, vals, maps):
    """덱 자기 모델 번호·그림 번호 → 합본 번호."""
    sys.path.insert(0, str(Path(__file__).parent))
    import merge_apps as M
    m = maps.get(deck, {})
    out = {}
    for k, v in vals.items():
        key = str(m.get(int(k), int(k)))
        out[key] = M.remap_image(deck_index, v) if isinstance(v, int) else v
    return out


def shift_vals(A, rpm=5230, kph=105, target=3):
    v = {}
    bars = min(A.SH_SWEEP_STEPS, (rpm * A.SH_SWEEP_STEPS + 4000) // 8000)
    shift = rpm >= A.SH_TARGETS[target]
    v[54] = (A.SH_ALERT if shift else A.SH_SWEEP) + bars
    t = str(rpm); off = (4 - len(t)) // 2
    for i in range(4):
        c = t[i - off] if 0 <= i - off < len(t) else " "
        v[60 + i] = (A.SH_DIGIT_WARN if shift else A.SH_DIGIT) + (11 if c == " " else int(c))
    t = str(kph); off = (3 - len(t)) // 2
    for i in range(3):
        c = t[i - off] if 0 <= i - off < len(t) else " "
        v[70 + i] = A.SH_DIGIT + (11 if c == " " else int(c))
    v[56] = A.SH_TARGET + target
    v[68] = A.SH_MARK + target
    v[57] = A.SH_ON if shift else A.SH_OFF
    v[76] = 61500 + 4 + 3   # 4단
    ap = rpm - (A.SH_TARGETS[target] - 2000)
    v[55] = A.SH_LIGHT + (13 if shift else (ap * 12 // 2000 if ap > 0 else 0))
    v[64] = A.SH_SPEED_KMH
    return v


def lcodes(text):
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        if c.isdigit() and i + 1 < len(text) and text[i + 1] == ".":
            out.append(12 + int(c)); i += 2; continue
        out.append(int(c) if c.isdigit() else 10 if c == "." else 11)
        i += 1
    return out


def lrow(base, width, text, center=False, left=False, sec=False):
    g = lcodes(text)
    if sec: g.append(22)
    pad = (width - len(g)) // 2 if center else 0 if left else width - len(g)
    return [base + (g[i - pad] if 0 <= i - pad < len(g) else 11) for i in range(width)]


def launch_vals(A):
    import gp2
    v = {50: A.L_BG + 2, 51: A.L_STATUS + 4, 52: A.L_BAR + A.L_BAR_STEPS}
    for i, im in enumerate(lrow(gp2.L2_GOLD, 5, "6.21", left=True, sec=True)): v[60 + i] = im
    for i, im in enumerate(lrow(gp2.L2_SPEED, 3, "101", True)): v[70 + i] = im
    for first, base, t in ((75, gp2.L2_SMALL, "6.21"), (80, gp2.L2_SMALL, "6.35"), (85, gp2.L2_SMALL, "6.48"), (110, gp2.L2_GOLD_SMALL, "6.21")):
        for i, im in enumerate(lrow(base, 5, t, left=True)): v[first + i] = im
    return v


def codes_vals():
    return {98: 61403, 80: "DME · 고장 코드 3개", 81: "P0301", 91: "1번 실린더 실화 감지 · 현재",
            82: "P0171", 92: "연료 혼합기 너무 희박 (뱅크 1) · 대기", 83: "P0420", 93: "촉매 효율 기준 미달 (뱅크 1)"}


def main():
    pkg = Pkg(sys.argv[1])
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    bg = sys.argv[3] if len(sys.argv) > 3 else "teal"
    sts = pkg.entry_states()
    # 신호 번호(boost_signals.def): 0 부스트 1 공연비 2 점화 3 흡기 4 변속기 5 레일 6 유압 7 냉각수 9 오일온도
    boost = boost_over(None, [(9, "102.0", "°C", .68), (7, "94.0", "°C", .6), (4, "88.0", "°C", .52), (3, "34.0", "°C", .24),
                              (2, "25.0", "deg", .65), (10, "14.14", "V", .7), (9, "102.4", "°C", .6), (13, "100.0", "%", 1.0),
                              (0, "1.24", "bar", .7)])
    names = ["boost", "shift", "launch", "codes"]
    sys.path.insert(0, str(Path(__file__).parent))
    import gp_art as A
    maps = id_maps(Path(__file__).resolve().parents[2] / "native/src/plugins/miniapps_ids.h")
    overs = [boost, deck_over(1, "ShiftDeck", shift_vals(A), maps), deck_over(2, "LaunchDeck", launch_vals(A), maps),
             deck_over(3, "EngineCodes", codes_vals(), maps)]
    for k, st in enumerate(sts):
        over = overs[k] if k < 4 else {}
        pkg.render(st, over, bg).convert("RGB").save(out / f"{names[k] if k < 4 else k}_{bg}.png")
        print(out / f"{names[k] if k < 4 else k}_{bg}.png")


if __name__ == "__main__":
    main()
