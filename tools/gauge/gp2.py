#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GP2 화면(사용자 12/26 시안 'MINI APPS GP 게이지 시안' — MINI 테마, 바탕 투명) — 그림과 배치.

gp_art.py / gp_xml.py 가 원작 구조를 MINI 용으로 바꾼 뒤, 여기서 진입 화면의 배치·그림을 시안대로 바꾼다.
좌표는 MINI APPS 화면 좌표 그대로(제목줄 아래 기준, 게이지 상자 = merge_apps.BOX 168..1156 × 45..395) → 합칠 때 늘이지 않음(배율 1).
숫자 그림 번호(G2_*)는 네이티브 boost_deck.cpp(kGlyphSmall 등)와 같아야 함.
"""
import math
import xml.etree.ElementTree as ET

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:            # pragma: no cover — CI 의 build.py 는 배치 상수만 씀
    Image = ImageDraw = ImageFont = ImageFilter = None

BOX = (168, 45, 1156, 395)           # 게이지 상자(합본 화면 좌표)
FONTS = "/tmp/ci/wv/fonts"
NUM = FONTS + "/chakra-petch-latin-700-normal.woff"     # 숫자(Chakra Petch, OFL)
KB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
KBK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
SS = 3

RED = (225, 15, 35, 255)
RED_TXT = (255, 59, 74, 255)
INK = (255, 255, 255, 255)
SUB = (184, 188, 194, 255)       # 팔각 칸 안(어두운 바탕) 보조 글자
TRACK = (58, 62, 70, 255)
SEG_OFF = (58, 61, 68, 255)
FILL_IN = (20, 21, 24, 242)      # 팔각 칸 안
CLEAR = (0, 0, 0, 0)

# ---- 숫자 그림(네이티브와 짝) ----
G2_GLYPH_SMALL, G2_GLYPH_BIG = 61000, 61030
G2_UNIT_SMALL, G2_UNIT_BIG = 61060, 61080
G2_BAR_RIGHT, G2_NAME_RIGHT, G2_STATUS_OK = 61100, 61140, 61190
UNITS = ["", "bar", "psi", "kPa", "°", "°C", "°F", "%", "V", "rpm", "km/h", "mph", "g/s", "L/h"]
# 오른쪽 칸 숫자+단위를 칸 끝에 붙이기(사용자 12/26): 단위 글자 폭이 달라 빈틈이 생겨, 단위 폭 묶음마다 칸 한 벌(숫자 5 + 단위)을
# 따로 두고 프로그램이 맞는 벌만 채움. 묶음 = 단위 폭(16px 굵게): 0 ~10 · 1 ~23 · 2 ~30 · 3 ~42 px. boost_deck.cpp kUnitClass 와 같아야 함
UNIT_CLASS = [0, 2, 1, 2, 0, 1, 1, 1, 0, 3, 3, 3, 2, 2]
UNIT_CLASS_W = [10, 23, 30, 42]
RIGHT_CLASS_MODEL = 1500   # 묶음 1~3: 1500 + (칸-4)*18 + (묶음-1)*6 + k (묶음 0 은 원래 1400+칸*10+k)


def _check_unit_class():
    """프로그램(boost_deck.cpp)의 kUnitClass 표와 같은지 — 다르면 빌드 멈춤"""
    import re
    from pathlib import Path
    src = Path(__file__).resolve().parents[2] / "native/src/plugins/boost_deck.cpp"
    if not src.exists():
        return
    m = re.search(r"kUnitClass\[\]\s*=\s*\{([^}]*)\}", src.read_text(encoding="utf-8"))
    assert m and [int(x) for x in m.group(1).split(",")] == UNIT_CLASS, "gp2.UNIT_CLASS 와 boost_deck.cpp kUnitClass 가 다름"


_check_unit_class()
CELL_MODEL = 1400
SMALL = dict(p=23, w=27, h=36, size=30)          # 칸 숫자: 칸 간격 22, 그림 폭 26(점이 다음 칸 앞 여백에 걸침)
BIG = dict(p=70, w=84, h=96, size=92)           # 가운데 큰 숫자(점은 다음 칸 앞 여백에 걸침)


def _font(path, size):
    return ImageFont.truetype(path, int(size * SS), index=0) if path.endswith("ttc") else ImageFont.truetype(path, int(size * SS))


def _canvas(w, h):
    im = Image.new("RGBA", (w * SS, h * SS), CLEAR)
    return im, ImageDraw.Draw(im)


def _down(im):
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


def octagon(w, h, c):
    """시안 팔각: (c% 0)(100-c% 0)(100% c+4%)(100% 96-c%)… 1배 좌표 점."""
    pts = [(c, 0), (100 - c, 0), (100, c + 4), (100, 96 - c), (100 - c, 100), (c, 100), (0, 96 - c), (0, c + 4)]
    return [(x * w / 100, y * h / 100) for x, y in pts]


def draw_octagon(d, x, y, w, h, c, edge=5):
    S = SS
    outer = [(x * S + px * S, y * S + py * S) for px, py in octagon(w, h, c)]
    d.polygon(outer, fill=RED)
    inner = [(x * S + edge * S + px * S, y * S + edge * S + py * S) for px, py in octagon(w - 2 * edge, h - 2 * edge, c)]
    d.polygon(inner, fill=FILL_IN)


def glyph(code, spec):
    """code 0~9 숫자, 10~19 '숫자.', 20 '-'. 칸(w×h) 왼쪽 맞춤, 아래쪽 기준선."""
    w, h, size = spec["w"], spec["h"], spec["size"]
    im, d = _canvas(w, h)
    f = _font(NUM, size)
    base = h * SS * 0.92
    if code == 20:
        t = "-"
        tw = d.textlength(t, font=f)
        d.text(((w * SS - tw) / 2, base), t, font=f, fill=INK, anchor="ls")
    else:
        dig = str(code % 10)
        bb = d.textbbox((0, 0), dig, font=f, anchor="ls")
        ink = bb[2] - bb[0]
        dot = code >= 10
        dw = size * SS * 0.13                       # 점(정사각) 크기
        gap = size * SS * 0.07
        p = spec["p"] * SS
        x0 = (p - ink) / 2 - bb[0] - ((gap + dw) * 0.5 if dot else 0)   # 점 붙은 숫자는 반만큼 왼쪽으로(점은 다음 칸 앞 여백에 걸침)
        d.text((x0, base), dig, font=f, fill=INK, anchor="ls")
        if dot:
            dx = x0 + bb[2] + gap
            d.rectangle((dx, base - dw, dx + dw, base), fill=INK)
    return _down(im)


def unit_small(u):
    im, d = _canvas(46, 36)
    if u:
        d.text((3 * SS, 36 * SS * 0.92), u, font=_font(KB, 16), fill=INK, anchor="ls")
    return _down(im)


def unit_big(u):
    im, d = _canvas(352, 26)
    if u:
        d.text((176 * SS, 13 * SS), u, font=_font(KB, 20), fill=SUB, anchor="mm")
    return _down(im)


def name_img(text, w, h, size, align, color, spacing=0, bold=KB):
    im, d = _canvas(w, h)
    f = _font(bold, size)
    sz = size
    def width(t):
        return d.textlength(t, font=f) + spacing * SS * max(0, len(t) - 1)
    while sz > 11 and width(text) > (w - 4) * SS:
        sz -= 1; f = _font(bold, sz)
    tw = width(text)
    x = {"l": 1 * SS, "r": w * SS - 1 * SS - tw, "c": (w * SS - tw) / 2}[align]
    for ch in text:
        d.text((x, h * SS / 2), ch, font=f, fill=color, anchor="lm")
        x += d.textlength(ch, font=f) + spacing * SS
    return _down(im)


def bar(step, steps, w, h, right):
    """사선 막대(시안: skewX(±30°)). right=True 면 오른쪽에서 왼쪽으로 차오름."""
    im, d = _canvas(w, h)
    S = SS; sk = h * S * 0.577   # tan 30°
    W, H = w * S, h * S
    def para(x0, x1):
        if right:   # 오른쪽 칸: 반대로 기울임
            return [(x0, 0), (x1 - sk, 0), (x1, H), (x0 + sk, H)]
        return [(x0 + sk, 0), (x1, 0), (x1 - sk, H), (x0, H)]
    d.polygon(para(0, W), fill=TRACK)
    f = step / steps
    if f > 0:
        fw = max(sk + 2 * S, W * f)
        d.polygon(para(W - fw, W) if right else para(0, fw), fill=RED)
    return _down(im)


def seg_bar(step, steps, w=212, h=14, n=8):
    im, d = _canvas(w, h)
    S = SS; gap = 5 * S; sk = h * S * 0.577
    sw = (w * S - gap * (n - 1)) / n
    lit = round(step * n / steps)
    for k in range(n):
        x0 = k * (sw + gap)
        d.polygon([(x0 + sk, 0), (x0 + sw, 0), (x0 + sw - sk, h * S), (x0, h * S)], fill=RED if k < lit else SEG_OFF)
    return _down(im)


def status_mark(color):
    im, d = _canvas(16, 16)
    S = SS
    d.polygon([(6 * S, 3 * S), (15 * S, 3 * S), (10 * S, 13 * S), (1 * S, 13 * S)], fill=color)
    return _down(im)


# 상태 줄(사용자 12/26 "정상 > 중앙에 위치"): iDrive 글자는 왼쪽 맞춤만 돼서, 표시+글자를 한 그림으로 그려 가운데 맞춤.
# 그림 번호: 61190 정상, 61191 경고 꺼짐, 61191+mask(1~7) 경고(비트 0 냉각수·1 오일 온도·2 유압, 글 순서 유압·냉각수·오일 — boost_deck.cpp 와 같음)
STATUS_W, STATUS_H = 404, 34
STATUS_ALERTS = ["냉각수 온도 높음", "엔진 오일 온도 높음", "유압 낮음"]
STATUS_PRIORITY = [2, 0, 1]
KR_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"


def status_text(mask):
    return " | ".join(STATUS_ALERTS[i] for i in STATUS_PRIORITY if mask & (1 << i))


def status_line(text, mark):
    """표시(평행사변형) + 글자를 가운데로. 넘치면 글자 크기를 줄임."""
    import os
    fp = KR_REG if os.path.exists(KR_REG) else KB
    size = 24
    while True:
        f = _font(fp, size)
        tw = f.getlength(text) / SS
        if 16 + 8 + tw <= STATUS_W - 4 or size <= 14:
            break
        size -= 1
    im, d = _canvas(STATUS_W, STATUS_H)
    total = 16 + 8 + tw
    x0 = (STATUS_W - total) / 2
    my = (STATUS_H - 16) / 2 + 1
    S = SS
    d.polygon([((x0 + 6) * S, (my + 3) * S), ((x0 + 15) * S, (my + 3) * S), ((x0 + 10) * S, (my + 13) * S), ((x0 + 1) * S, (my + 13) * S)], fill=mark)
    d.text(((x0 + 24) * S, STATUS_H / 2 * S), text, font=f, fill=INK, anchor="lm")
    return _down(im)


# ------------------------------------------------------------------------------- 실시간 게이지(BoostDeck)
B_LEFT_X, B_RIGHT_R = 180, 1150       # 왼쪽 칸 시작 x, 오른쪽 칸 끝 x
B_COL_W = 280
B_ROW_TOP = (49, 136, 223, 310)       # 칸 4줄 위(이름 위)
B_HERO = (486, 45, 352, 300, 18)      # 가운데 팔각(x, y, w, h, 모서리%)


def boost_art(names, png):
    """names = gp_art.KO_NAMES, png = gp_art.png. 돌려줌: {imageId: png bytes} — 기존 묶음 위에 덮어씀/더함."""
    out = {}
    W, H = BOX[2] - BOX[0], BOX[3] - BOX[1]
    im, d = _canvas(W, H)
    x, y, w, h, c = B_HERO
    draw_octagon(d, x - BOX[0], y - BOX[1], w, h, c)
    out[56300] = png(_down(im))
    for g in range(21):
        out[G2_GLYPH_SMALL + g] = png(glyph(g, SMALL), 16)
        out[G2_GLYPH_BIG + g] = png(glyph(g, BIG), 16)
    for k, u in enumerate(UNITS):
        out[G2_UNIT_SMALL + k] = png(unit_small(u), 16)
        out[G2_UNIT_BIG + k] = png(unit_big(u), 16)
    for s in range(33):
        out[55000 + s] = png(bar(s, 32, B_COL_W, 8, False))
        out[G2_BAR_RIGHT + s] = png(bar(s, 32, B_COL_W, 8, True))
    for s in range(21):
        out[58000 + s] = png(seg_bar(s, 20))
    for sig, (wide, narrow) in enumerate(names):
        out[59000 + sig * 2] = png(name_img(wide, B_COL_W, 24, 16, "l", INK), 8)
        out[G2_NAME_RIGHT + sig] = png(name_img(wide, B_COL_W, 24, 16, "r", INK), 8)
        out[59000 + sig * 2 + 1] = png(name_img(wide, 352, 26, 18, "c", RED, spacing=2, bold=KBK), 8)
    out[56999] = png(status_mark(RED))
    out[G2_STATUS_OK] = png(status_line("정상 — 모든 값이 범위 안", (57, 208, 122, 255)))
    out[G2_STATUS_OK + 1] = png(status_line("경고 꺼짐", (140, 146, 156, 255)))
    for mask in range(1, 8):
        out[G2_STATUS_OK + 1 + mask] = png(status_line(status_text(mask), RED))
    return out


DROP_IMAGES = [56301, 56302] + list(range(57001, 57001 + 14))   # 막대/원형 선택 표시·원형 칸(GP2 에 없음)


def _props(el, **kv):
    props = el.find("properties")
    if props is None:
        props = ET.SubElement(el, "properties")
    have = {p.get("id"): p for p in props.findall("property")}
    for k, v in kv.items():
        pid = {"x": "20", "y": "21", "w": "9", "h": "10"}[k]
        if pid in have:
            have[pid].set("value", str(v))
        else:
            ET.SubElement(props, "property", id=pid, value=str(v))
    return el


def _img(parent, ident, model, x, y, w, h):
    e = ET.SubElement(parent, "image", id=str(ident), model=str(model))
    _props(e, x=x, y=y, w=w, h=h)
    pr = e.find("properties")
    ET.SubElement(pr, "property", id="2", value="false")
    ET.SubElement(pr, "property", id="3", value="true")
    return e


def _find(parent, ident):
    for e in parent.iter():
        if e.get("id") == str(ident) and e is not parent:
            return e
    raise KeyError(ident)


def _drop(parent, ids):
    ids = {str(i) for i in ids}
    for p in list(parent.iter()):
        for ch in list(p):
            if ch.get("id") in ids:
                p.remove(ch)


def boost_layout(app, main, settings_action):
    """진입 화면(state 100)을 GP2 배치로. settings_action = 설정 여는 묶음 동작 번호."""
    comps = main.find("components")
    models = app.find("models")
    have = {m.get("id") for m in models}
    # 원형 칸·값 글자·화면 버튼·모양 표시는 GP2 에 없음(숫자는 그림, 게이지 구성·설정은 옵션 메뉴)
    _drop(comps, list(range(290, 299)) + list(range(310, 319)) + [600, 601, 602, 603, 690, 691])
    _props(_find(comps, 209), x=BOX[0], y=BOX[1], w=BOX[2] - BOX[0], h=BOX[3] - BOX[1])
    # 칸: 0~3 왼쪽, 4~7 오른쪽, 8 가운데
    rx = B_RIGHT_R - B_COL_W
    for i in range(8):
        top = B_ROW_TOP[i % 4]
        x = B_LEFT_X if i < 4 else rx
        _props(_find(comps, 260 + i), x=x, y=top, w=B_COL_W, h=24)
        _props(_find(comps, 280 + i), x=x, y=top + 68, w=B_COL_W, h=8)
    hx, hy, hw, hh, _ = B_HERO
    _props(_find(comps, 268), x=hx, y=hy + 30, w=hw, h=26)
    _props(_find(comps, 288), x=hx + 70, y=hy + 206, w=212, h=14)
    for m in models:              # 없앤 그림(원형 칸·모양 표시)을 가리키던 모델은 투명으로
        if m.get("imageId") and int(m.get("imageId")) in DROP_IMAGES:
            m.set("imageId", "57000")
    # 숫자 칸(그림): 칸 i → 1400+i*10+k(글자 0~4) / +5 단위. 오른쪽 맞춤(빈 앞칸은 투명)
    nid = 1700
    def model(mid):
        assert str(mid) not in have, "model id 충돌: %s" % mid
        ET.SubElement(models, "imageIdModel", id=str(mid), imageId="57000")
        have.add(str(mid))
    block = SMALL["p"] * 5 + 2 + 46
    for i in range(8):
        top = B_ROW_TOP[i % 4] + 26
        x0 = B_LEFT_X if i < 4 else B_RIGHT_R - block
        if i < 4:   # 왼쪽 칸: 왼쪽부터 숫자, 바로 뒤 칸에 단위(칸 6개, 그림 폭 46 — 겹치는 곳은 투명)
            for k in range(6):
                model(CELL_MODEL + i * 10 + k)
                _img(comps, nid, CELL_MODEL + i * 10 + k, x0 + k * SMALL["p"], top, 46, SMALL["h"]); nid += 1
            continue
        for c, cw in enumerate(UNIT_CLASS_W):
            xc = B_RIGHT_R - 5 - 5 * SMALL["p"] - cw     # 숫자 5칸 + 2 + 단위(글자 3px 들여) 끝 = 칸 끝
            for k in range(6):
                mid = CELL_MODEL + i * 10 + k if c == 0 else RIGHT_CLASS_MODEL + (i - 4) * 18 + (c - 1) * 6 + k
                model(mid)
                if k < 5:
                    _img(comps, nid, mid, xc + k * SMALL["p"], top, SMALL["w"], SMALL["h"])
                else:
                    _img(comps, nid, mid, xc + 5 * SMALL["p"] + 2, top, 46, 36)
                nid += 1
    cx = hx + hw // 2
    for k in range(9):
        five = k < 5
        kk = k if five else k - 5
        x = cx - (5 if five else 4) * BIG["p"] // 2 + kk * BIG["p"]
        model(CELL_MODEL + 80 + k)
        _img(comps, nid, CELL_MODEL + 80 + k, x, hy + 66, BIG["w"], BIG["h"]); nid += 1
    model(CELL_MODEL + 89)
    _img(comps, nid, CELL_MODEL + 89, hx, hy + 170, hw, 26); nid += 1
    # 상태 줄(가운데 칸 아래): 표시 그림(208, 모델 68) + 글자(218, 모델 119)
    # 글자가 길어(정상 — 모든 값이 범위 안) 왼쪽·오른쪽 칸 사이 전체(460~870)를 씀
    # 12/26: 표시+글자 한 그림(가운데 맞춤) — 팔각 가운데(662) 기준. 글자 칸(218)은 비워 둠(프로그램이 빈 글자)
    _props(_find(comps, 208), x=B_HERO[0] + B_HERO[2] // 2 - STATUS_W // 2, y=hy + 306, w=STATUS_W, h=STATUS_H)
    _props(_find(comps, 218), x=490, y=hy + 306, w=0, h=0)
    # 옵션 메뉴: 게이지 구성 · 설정 (화면 버튼 대신 — 사용자 12/26)
    opts = main.find("optionComponents")
    if opts is None:
        opts = ET.Element("optionComponents")
        main.insert(0, opts)
    for ch in list(opts):
        opts.remove(ch)
    ET.SubElement(opts, "button", id="1690", action="500", text="게이지 구성")
    ET.SubElement(opts, "button", id="1691", action=str(settings_action), text="설정")


# ------------------------------------------------------------------------------- 왼쪽 탭(시안: 아이콘 + 이름, 선택 = 빨강)
TAB_FILL = (27, 29, 33, 255)
TAB_INK = (184, 188, 194, 255)


def _icon(d, kind, cx, cy, col, S):
    w = int(round(2 * S))
    def P(x, y):
        return (cx + (x - 12) * S, cy + (y - 12) * S)
    if kind == 0:     # 게이지(반원 + 바늘)
        r = 8 * S
        d.arc((cx - r, cy - r + 4 * S, cx + r, cy + r + 4 * S), 180, 360, fill=col, width=w)
        d.line([P(12, 16), P(16, 11)], fill=col, width=w)
    elif kind == 1:   # 변속 패턴
        for a, b in (((6, 4), (6, 20)), ((12, 4), (12, 20)), ((18, 4), (18, 12)), ((6, 12), (18, 12))):
            d.line([P(*a), P(*b)], fill=col, width=w)
    elif kind == 2:   # 스톱워치
        r = 7 * S
        d.ellipse((cx - r, cy - r + 1 * S, cx + r, cy + r + 1 * S), outline=col, width=w)
        d.line([P(12, 13), P(12, 9)], fill=col, width=w)
        d.line([P(10, 3), P(14, 3)], fill=col, width=w)
    else:             # 경고 삼각형
        d.line([P(12, 3), P(21, 19), P(3, 19), P(12, 3)], fill=col, width=w, joint="curve")
        d.line([P(12, 10), P(12, 14)], fill=col, width=w)
        d.rectangle((cx - 1 * S, cy + 4.5 * S, cx + 1 * S, cy + 6.5 * S), fill=col)


def tab_image(label, kind, on, W, H):
    im, d = _canvas(W, H)
    S = SS
    d.polygon([(0, 0), (W * S, 0), (W * S, H * S * 0.78), (W * S * 0.84, H * S), (0, H * S)], fill=RED if on else TAB_FILL)
    col = INK if on else TAB_INK
    _icon(d, kind, W * S / 2, H * S / 2 - 11 * S, col, S * 1.35)
    d.text((W * S / 2, H * S / 2 + 17 * S), label, font=_font(KB, 15), fill=col, anchor="mm")
    return _down(im)


# ------------------------------------------------------------------------------- 변속 게이지(ShiftDeck)
S_BAR = (182, 49, 962, 28)            # 21칸 회전 막대
S_TICK = (182, 83, 962, 22)
S_SPEED_C, S_RPM_C = 356, 968         # 속도·RPM 가운데 x
S_DIG = dict(p=70, w=70, h=100, size=100)
S_DIG_Y = 166
S_OCT = (552, 118, 220, 212, 20)      # 가운데 팔각
S_PRESET = (176, 348, 974, 46)        # 아래 프리셋 줄(이름 + 5칸)
S_PRESET_LABEL_W = 96


def s_preset_boxes(n=5):
    x0, y0, w, h = S_PRESET
    gap = 10; bx = x0 + S_PRESET_LABEL_W
    bw = (x0 + w - bx - gap * (n - 1)) / n
    return [(round(bx + k * (bw + gap)), round(bx + k * (bw + gap) + bw)) for k in range(n)]


def _mcol(top):
    if top <= 2700: return (127, 211, 255, 255), (28, 52, 64, 255)
    if top <= 5000: return (61, 139, 255, 255), (20, 38, 72, 255)
    if top <= 5700: return (255, 154, 31, 255), (90, 58, 20, 255)
    return (225, 15, 35, 255), (74, 20, 24, 255)


def shift_sweep(lit, n=21):
    x, y, w, h = S_BAR
    im = Image.new("RGBA", (w, h), CLEAR); d = ImageDraw.Draw(im)
    gap = 6; sk = h * 0.577; sw = (w - gap * (n - 1)) / n
    for i in range(n):
        on, off = _mcol((i + 1) * 7000 / n)
        a = i * (sw + gap)
        d.polygon([(a + sk, 0), (a + sw, 0), (a + sw - sk, h), (a, h)], fill=on if i < lit else off)
    return im


def shift_ticks():
    x, y, w, h = S_TICK
    im, d = _canvas(w, h)
    f = _font(NUM, 16)
    for k in range(7):
        d.text((w * SS * k / 7, h * SS * 0.85), str(k), font=f, fill=INK, anchor="ls")
    fk = _font(KB, 13)
    tail = " ×1000"
    tw = d.textlength(tail, font=fk)
    d.text((w * SS, h * SS * 0.85), tail, font=fk, fill=RED_TXT, anchor="rs")
    d.text((w * SS - tw, h * SS * 0.85), "7", font=f, fill=RED_TXT, anchor="rs")
    return _down(im)


def shift_digit(ch, color):
    w, h, size = S_DIG["w"], S_DIG["h"], S_DIG["size"]
    im, d = _canvas(w, h)
    if ch != " ":
        d.text((w * SS / 2, h * SS * 0.92), ch, font=_font(NUM, size), fill=color, anchor="ms")
    return _down(im)


def shift_bg():
    W, H = BOX[2] - BOX[0], BOX[3] - BOX[1]
    im, d = _canvas(W, H)
    x, y, w, h, c = S_OCT
    draw_octagon(d, x - BOX[0], y - BOX[1], w, h, c)
    f = _font(KBK, 18)
    for cx, t in ((S_SPEED_C, "속도"), (S_RPM_C, "RPM")):
        d.text(((cx - BOX[0]) * SS, (142 - BOX[1]) * SS), t, font=f, fill=INK, anchor="mm")
    return _down(im)


S2_GEAR = 61500           # 0 '-', 1 N, 2 R, 3 P, 4~13 1~10단, 14~23 S1~10, 24~33 M1~10 (shift_assets.h kGearImage)


def gear_img(k):
    """가운데 팔각 칸 안: 위 작은 글자(기어 / S / M) + 큰 기어."""
    x, y, w, h, c = S_OCT
    im, d = _canvas(w, h)
    if k == 0: top, big = "기어", "-"
    elif k <= 3: top, big = "기어", "NRP"[k - 1]
    else:
        n = (k - 4) % 10 + 1
        top = ("기어", "S", "M")[(k - 4) // 10]
        big = str(n)
    d.text((w * SS / 2, h * SS * 0.2), top, font=_font(KBK if top == "기어" else NUM, 16 if top == "기어" else 22), fill=RED_TXT, anchor="mm")
    col = INK if k == 0 or k > 3 else (255, 197, 61, 255) if k == 2 else INK
    d.text((w * SS / 2, h * SS * 0.86), big, font=_font(NUM, 140 if len(big) == 1 else 112), fill=col, anchor="ms")
    return _down(im)


def shift_shift_img(on):
    """변속 알림 넘으면 팔각 테두리를 밝게(기어는 그대로 보임)."""
    x, y, w, h, c = S_OCT
    im, d = _canvas(w, h)
    if on:
        pts = [(px * SS, py * SS) for px, py in octagon(w, h, c)]
        d.line(pts + [pts[0]], fill=(255, 70, 80, 255), width=12 * SS, joint="curve")
        d.line(pts + [pts[0]], fill=(255, 220, 220, 255), width=3 * SS, joint="curve")
    return _down(im)


S_GLOW_PAD = 12          # 시프트 라이트(팔각 둘레 빛) 칸: 팔각보다 사방 12 px 크게


def _outline(w, h, c, grow):
    """팔각 테두리를 바깥으로 grow 만큼 키운 점들(아래 가운데에서 시작해 시계 반대 = 왼쪽 위로)."""
    pts = [(px, py) for px, py in octagon(w, h, c)]
    cx, cy = w / 2, h / 2
    out = []
    for px, py in pts:
        dx, dy = px - cx, py - cy
        n = math.hypot(dx, dy) or 1
        out.append((px + dx / n * grow, py + dy / n * grow))
    return out


def _walk(poly, t0, t1, steps=24):
    """닫힌 다각형 둘레의 비율 t0~t1 구간 점들."""
    segs = list(zip(poly, poly[1:] + poly[:1]))
    lens = [math.dist(a, b) for a, b in segs]
    total = sum(lens)
    def at(t):
        d = (t % 1.0) * total
        for (a, b), L in zip(segs, lens):
            if d <= L:
                f = d / L if L else 0
                return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            d -= L
        return poly[0]
    return [at(t0 + (t1 - t0) * k / steps) for k in range(steps + 1)]


def shift_light(step):
    """변속 타이밍 빛(사용자 12/26): 알림 2,000 RPM 전부터 팔각 둘레가 아래에서 위로 양쪽 12칸씩 차오름 —
    흰 6 → 주황 3 → 빨강 3, 13 = 둘레 전체 빨강으로 빛남(변속!). 프로그램 lights 0~13(모델 55)."""
    x, y, w, h, c = S_OCT
    P = S_GLOW_PAD
    W, H = w + 2 * P, h + 2 * P
    big = Image.new("RGBA", (W * SS, H * SS), CLEAR)
    d = ImageDraw.Draw(big)
    poly = [((px + P) * SS, (py + P) * SS) for px, py in _outline(w, h, c, 6)]
    # 시작점: 아래 변 가운데. 다각형 점 순서는 위 왼쪽부터 시계방향 → 아래 가운데 = 둘레의 어느 비율인지 찾기
    segs = list(zip(poly, poly[1:] + poly[:1])); lens = [math.dist(a, b) for a, b in segs]; total = sum(lens)
    acc = 0; t_bottom = 0
    for (a, b), L in zip(segs, lens):
        if abs(a[1] - b[1]) < 1 and a[1] > H * SS / 2:      # 아래 변
            t_bottom = (acc + L / 2) / total
        acc += L
    n = 12
    def col(i):
        return (255, 255, 255, 255) if i < 6 else (255, 176, 40, 255) if i < 9 else (255, 40, 52, 255)
    lw = 7 * SS
    if step >= 13:
        d.line(poly + [poly[0]], fill=(255, 40, 52, 255), width=lw, joint="curve")
    else:
        gap = 0.006
        for i in range(n):
            lit = i < step
            for sgn in (1, -1):        # 오른쪽(+)·왼쪽(-) 둘레, 아래 가운데에서 위 가운데까지 반 바퀴
                t0 = t_bottom + sgn * (0.5 * i / n + gap)
                t1 = t_bottom + sgn * (0.5 * (i + 1) / n - gap)
                pts = _walk(poly, min(t0, t1), max(t0, t1), 8)
                d.line(pts, fill=col(i) if lit else (60, 64, 72, 150), width=lw if lit else 3 * SS, joint="curve")
    glow = big.filter(ImageFilter.GaussianBlur(5 * SS))
    out = Image.alpha_composite(glow, big)
    return out.resize((W, H), Image.LANCZOS)


def shift_target_img(rpm):
    im, d = _canvas(360, 30)
    d.text((180 * SS, 15 * SS), f"변속 알림 {rpm:,}", font=_font(KB, 20), fill=INK, anchor="mm")
    return _down(im)


def shift_legend(unit):
    im, d = _canvas(360, 30)
    d.text((180 * SS, 15 * SS), unit, font=_font(KB, 20), fill=INK, anchor="mm")
    return _down(im)


def shift_presets(targets, cur):
    x0, y0, w, h = S_PRESET
    im, d = _canvas(w, h)
    d.text((2 * SS, h * SS / 2), "변속 알림", font=_font(KB, 16), fill=INK, anchor="lm")
    for k, (bx0, bx1) in enumerate(s_preset_boxes(len(targets))):
        a, b = (bx0 - x0) * SS, (bx1 - x0) * SS
        on = k == cur
        d.polygon([(a + 10 * SS, 0), (b, 0), (b - 10 * SS, h * SS), (a, h * SS)], fill=RED if on else TAB_FILL)
        d.text(((a + b) / 2, h * SS / 2), f"{targets[k]:,}", font=_font(NUM, 19), fill=INK if on else (207, 210, 214, 255), anchor="mm")
    return _down(im)


def shift_art(A, png):
    out = {}
    out[A.SH_BG] = png(shift_bg())
    for alert in (False, True):
        for step in range(A.SH_SWEEP_STEPS + 1):
            rpm = step * 8000 / A.SH_SWEEP_STEPS
            lit = min(21, int(rpm * 21 / 7000 + 0.5))
            out[(A.SH_ALERT if alert else A.SH_SWEEP) + step] = png(shift_sweep(lit), 16)
    out[A.SH_SCALE] = png(shift_ticks())
    for color, base in ((INK, A.SH_DIGIT), (RED_TXT, A.SH_DIGIT_WARN)):
        for i, ch in enumerate("0123456789- "):
            out[base + i] = png(shift_digit(ch, color), 16)
    for k in range(34):
        out[S2_GEAR + k] = png(gear_img(k), 16)
    for k in range(14):
        out[A.SH_LIGHT + k] = png(shift_light(k))
    out[A.SH_OFF] = png(shift_shift_img(False))
    out[A.SH_ON] = png(shift_shift_img(True))
    for i, rpm in enumerate(A.SH_TARGETS):
        out[A.SH_TARGET + i] = png(shift_target_img(rpm), 8)
        out[A.SH_MARK + i] = png(shift_presets(A.SH_TARGETS, i), 32)
    out[A.SH_SPEED_MPH] = png(shift_legend("mph"), 8)
    out[A.SH_SPEED_KMH] = png(shift_legend("km/h"), 8)
    out.pop(A.SH_RPM_LEGEND, None)
    return out


def shift_layout(comps):
    _drop(comps, [211])                              # 'RPM' 글자 그림(시안에 없음)
    _props(_find(comps, 199), x=BOX[0], y=BOX[1], w=BOX[2] - BOX[0], h=BOX[3] - BOX[1])
    _props(_find(comps, 200), x=S_BAR[0], y=S_BAR[1], w=S_BAR[2], h=S_BAR[3])
    _props(_find(comps, 212), x=S_TICK[0], y=S_TICK[1], w=S_TICK[2], h=S_TICK[3])
    p = S_DIG["p"]
    for k, cid in enumerate((216, 217, 218)):
        _props(_find(comps, cid), x=S_SPEED_C - 3 * p // 2 + k * p, y=S_DIG_Y, w=S_DIG["w"], h=S_DIG["h"])
    for k, cid in enumerate((206, 207, 208, 209)):
        _props(_find(comps, cid), x=S_RPM_C - 2 * p + k * p, y=S_DIG_Y, w=S_DIG["w"], h=S_DIG["h"])
    _props(_find(comps, 210), x=S_SPEED_C - 180, y=272, w=360, h=30)
    _props(_find(comps, 202), x=S_RPM_C - 180, y=272, w=360, h=30)
    x, y, w, h, _ = S_OCT
    _props(_find(comps, 203), x=x, y=y, w=w, h=h)
    # 기어(모델 76, 그림 S2_GEAR+) — 변속 알림 테두리(203) 아래에 그리도록 그 앞에
    g = ET.Element("image", id="219", model="76")
    _props(g, x=x, y=y, w=w, h=h)
    pr = g.find("properties"); ET.SubElement(pr, "property", id="2", value="false"); ET.SubElement(pr, "property", id="3", value="true")
    kids = list(comps); comps.insert(kids.index(_find(comps, 203)), g)
    # 변속 타이밍 빛(모델 55, 시프트 라이트 14장) — 팔각 둘레, 기어 뒤에
    P = S_GLOW_PAD
    _props(_find(comps, 201), x=x - P, y=y - P, w=w + 2 * P, h=h + 2 * P)
    lt = _find(comps, 201); comps.remove(lt); kids = list(comps); comps.insert(kids.index(g), lt)
    _props(_find(comps, 214), x=S_PRESET[0], y=S_PRESET[1], w=S_PRESET[2], h=S_PRESET[3])
    for k, (bx0, bx1) in enumerate(s_preset_boxes()):
        _props(_find(comps, 230 + k), x=bx0, y=S_PRESET[1], w=bx1 - bx0, h=S_PRESET[3])


def SHIFT_DROP(k):
    return False


# ------------------------------------------------------------------------------- 런치/가속 타이머(LaunchDeck)
L2_BIG, L2_GOLD, L2_SMALL, L2_GOLD_SMALL, L2_SPEED = 61200, 61230, 61260, 61290, 61320   # launch_deck.cpp 와 같음
L_TIME = dict(p=70, w=86, h=104, size=100)
L_REC = dict(p=20, w=24, h=32, size=28)
L_SPD = dict(p=74, w=74, h=110, size=110)
L_STATUS2 = (176, 45, 548, 44)
L_TIME_X, L_TIME_Y = 176, 130
L_REC_Y = 272
L_REC_X = (176, 316, 456, 596)
L_OCT = (752, 45, 398, 286, 14)
L_BTN = (176, 347, 974, 48)
L_TABS = ("대기", "준비", "측정 중", "완료", "중단")
# 프로그램 상태(idle ready running done best aborted nodata waiting) → 탭
L_TAB_OF = (0, 1, 2, 3, 3, 4, 0, 0)
GOLD = (255, 197, 61, 255)


def l_glyph(code, spec, color):
    """0~9 숫자, 10 '.', 11 빈칸, 12~21 '숫자.'(boost glyph 와 같은 방식)."""
    if code == 11:
        return Image.new("RGBA", (spec["w"], spec["h"]), CLEAR)
    if code == 22:      # '초'(시간 뒤)
        im, d = _canvas(spec["w"], spec["h"])
        d.text((6 * SS, spec["h"] * SS * 0.92), "초", font=_font(KB, round(spec["size"] * 0.26)), fill=color, anchor="ls")
        return _down(im)
    if code == 10:
        im, d = _canvas(spec["w"], spec["h"])
        dw = spec["size"] * SS * 0.13; base = spec["h"] * SS * 0.92
        d.rectangle((spec["p"] * SS / 2 - dw / 2, base - dw, spec["p"] * SS / 2 + dw / 2, base), fill=color)
        return _down(im)
    g = code if code < 10 else code - 2       # 12~21 → 10~19 ('숫자.')
    img = glyph(g, spec)
    if color != INK:
        r, gg, b, a = img.split()
        solid = Image.new("RGBA", img.size, color)
        solid.putalpha(a)
        img = solid
    return img


def l_buttons(d, mode, x0, y0):
    x, y, w, h = L_BTN
    bw = (w - 2 * 12) / 3
    labels = (("0–100 km/h", 2), ("100–200 km/h", 3), ("↺ 기록 초기화", None))
    boxes = []
    for k, (t, m) in enumerate(labels):
        a = (x - x0 + k * (bw + 12)) * SS; b = a + bw * SS
        top, bot = (y - y0) * SS, (y - y0 + h) * SS
        on = m is not None and m == mode
        d.polygon([(a, top), (b, top), (b, top + h * SS * 0.7), (b - 14 * SS, bot), (a, bot)], fill=RED if on else TAB_FILL)
        f = _font(NUM, 18) if k < 2 else _font(KB, 17)
        d.text(((a + b) / 2, (top + bot) / 2), t if k < 2 else "기록 초기화", font=f, fill=INK if on else (207, 210, 214, 255), anchor="mm")
        boxes.append((round(x + k * (bw + 12)), round(x + k * (bw + 12) + bw)))
    return boxes


def launch_bg(mode, modes):
    W, H = BOX[2] - BOX[0], BOX[3] - BOX[1]
    im, d = _canvas(W, H)
    X, Y = BOX[0], BOX[1]
    x, y, w, h, c = L_OCT
    draw_octagon(d, x - X, y - Y, w, h, c)
    cx = (x + w / 2 - X) * SS
    d.text((cx, (y + 30 - Y) * SS), "지금 속도", font=_font(KBK, 17), fill=RED_TXT, anchor="mm")
    d.text((cx, (y + 196 - Y) * SS), modes[mode][1], font=_font(KB, 20), fill=SUB, anchor="mm")
    lim, unit = modes[mode]
    d.text(((L_TIME_X - X) * SS, (101 - Y) * SS), f"{lim} {unit}", font=_font(KB, 18), fill=INK, anchor="lm")
    for gx, t in zip(L_REC_X, ("최고", "기록 1", "기록 2", "기록 3")):
        d.text(((gx - X) * SS, (L_REC_Y - 10 - Y) * SS), t, font=_font(KB, 13), fill=INK, anchor="lm")
    l_buttons(d, mode, X, Y)
    return _down(im)


def launch_status(k):
    x, y, w, h = L_STATUS2
    im, d = _canvas(w, h)
    n = len(L_TABS); gap = 8; tw = (w - gap * (n - 1)) / n
    on = L_TAB_OF[k]
    for i, t in enumerate(L_TABS):
        a = i * (tw + gap) * SS; b = a + tw * SS
        sel = i == on
        col = (GOLD if k == 4 else RED) if sel else TAB_FILL
        d.polygon([(a + 10 * SS, 0), (b, 0), (b - 10 * SS, h * SS), (a, h * SS)], fill=col)
        label = "★ 신기록" if (sel and k == 4) else t
        d.text(((a + b) / 2, h * SS / 2), label, font=_font(KB, 15),
               fill=((20, 21, 24, 255) if k == 4 else INK) if sel else (184, 188, 194, 255), anchor="mm")
    return _down(im)


def launch_bar(step, steps):
    return bar(step, steps, 258, 10, False)


def launch_art(A, png):
    out = {}
    for m in range(4):
        out[A.L_BG + m] = png(launch_bg(m, A.L_MODES))
    for k in range(8):
        out[A.L_STATUS + k] = png(launch_status(k), 16)
    for step in range(A.L_BAR_STEPS + 1):
        out[A.L_BAR + step] = png(launch_bar(step, A.L_BAR_STEPS))
    for code in range(23):
        out[L2_BIG + code] = png(l_glyph(code, L_TIME, INK), 16)
        out[L2_GOLD + code] = png(l_glyph(code, L_TIME, GOLD), 16)
        out[L2_SMALL + code] = png(l_glyph(code, L_REC, INK), 16)
        out[L2_GOLD_SMALL + code] = png(l_glyph(code, L_REC, GOLD), 16)
    for code in range(12):
        out[L2_SPEED + code] = png(l_glyph(code, L_SPD, INK), 16)
    for k in list(out):
        pass
    # 옛 글자 그림(57810~57869, 57913~57924)은 안 씀
    for k in list(range(57810, 57870)) + list(range(57913, 57925)):
        out[k] = None
    return out


def launch_layout(app, comps, models):
    _props(_find(comps, 200), x=BOX[0], y=BOX[1], w=BOX[2] - BOX[0], h=BOX[3] - BOX[1])
    _props(_find(comps, 201), x=L_STATUS2[0], y=L_STATUS2[1], w=L_STATUS2[2], h=L_STATUS2[3])
    x, y, w, h, _ = L_OCT
    _props(_find(comps, 202), x=x + (w - 258) // 2, y=y + 232, w=258, h=10)
    p = L_TIME["p"]
    for k, cid in enumerate(range(203, 208)):      # 시간 5칸: 왼쪽부터 숫자 + '초'(사용자 12/26)
        _props(_find(comps, cid), x=L_TIME_X + k * p, y=L_TIME_Y, w=L_TIME["w"], h=L_TIME["h"])
    sp = L_SPD["p"]; cx = x + w // 2
    for k, cid in enumerate((208, 209, 210)):
        _props(_find(comps, cid), x=cx - 3 * sp // 2 + k * sp, y=y + 70, w=L_SPD["w"], h=L_SPD["h"])
    groups = ((250, L_REC_X[0]), (211, L_REC_X[1]), (216, L_REC_X[2]), (221, L_REC_X[3]))
    rp = L_REC["p"]
    for first, gx in groups:
        for k in range(5):
            _props(_find(comps, first + k), x=gx + k * rp, y=L_REC_Y, w=L_REC["w"], h=L_REC["h"])
    bx, by, bw, bh = L_BTN
    w3 = (bw - 24) / 3
    for k, cid in enumerate((240, 241, 245)):
        _props(_find(comps, cid), x=round(bx + k * (w3 + 12)), y=by, w=round(w3), h=bh)
    blank = {"big": L2_BIG + 11, "small": L2_SMALL + 11, "gold": L2_GOLD_SMALL + 11, "speed": L2_SPEED + 11}
    for m in models:
        mid = int(m.get("id"))
        if 60 <= mid <= 64: m.set("imageId", str(blank["big"]))
        elif 70 <= mid <= 72: m.set("imageId", str(blank["speed"]))
        elif 75 <= mid <= 89: m.set("imageId", str(blank["small"]))
        elif 110 <= mid <= 114: m.set("imageId", str(blank["gold"]))


# ------------------------------------------------------------------------------- 엔진 고장 코드(EngineCodes)
E2_COUNT = 61400          # 0~9, 10 '9+', 11 '-'  (engine_codes.cpp 와 같음)
E_OCT = (176, 45, 250, 290, 20)
E_LIST_X, E_LIST_R = 450, 1150
E_ROW_Y0, E_ROW_H, E_ROW_GAP = 79, 56, 8
E_BTN = (176, 347, 974, 48)
E_BTN_LABELS = ("엔진 코드 읽기", "다음 쪽 ›", "코드 지우기")


def e_btn_boxes():
    x, y, w, h = E_BTN
    bw = (w - 24) / 3
    return [(round(x + k * (bw + 12)), round(x + k * (bw + 12) + bw)) for k in range(3)]


def codes_bg():
    W, H = BOX[2] - BOX[0], BOX[3] - BOX[1]
    im, d = _canvas(W, H)
    X, Y = BOX[0], BOX[1]
    x, y, w, h, c = E_OCT
    draw_octagon(d, x - X, y - Y, w, h, c)
    cx = (x + w / 2 - X) * SS
    # 엔진 아이콘(주황 선)
    S = SS; ox, oy = cx - 28 * S, (y + 30 - Y) * S
    pts = [(8, 12), (16, 12), (20, 7), (34, 7), (34, 12), (40, 12), (44, 16), (50, 16), (50, 28), (44, 28), (40, 33), (16, 33), (12, 28), (8, 28), (8, 12)]
    d.line([(ox + px * S, oy + py * S) for px, py in pts], fill=(255, 176, 0, 255), width=3 * S, joint="curve")
    d.line([(ox + 2 * S, oy + 16 * S), (ox + 2 * S, oy + 26 * S)], fill=(255, 176, 0, 255), width=3 * S)
    d.text((cx, (y + 88 - Y) * SS), "고장 코드", font=_font(KBK, 16), fill=RED_TXT, anchor="mm")
    d.text((cx, (y + 252 - Y) * SS), "개", font=_font(KB, 16), fill=SUB, anchor="mm")
    for i in range(4):
        ty = (E_ROW_Y0 + i * (E_ROW_H + E_ROW_GAP) - Y) * SS
        a, b = (E_LIST_X - X) * SS, (E_LIST_R - X) * SS
        d.polygon([(a, ty), (b, ty), (b, ty + E_ROW_H * SS * 0.72), (b - 16 * SS, ty + E_ROW_H * SS), (a, ty + E_ROW_H * SS)], fill=TAB_FILL)
        d.rectangle((a, ty, a + 8 * SS, ty + E_ROW_H * SS), fill=RED if i == 0 else (107, 112, 120, 255))
    for k, (bx0, bx1) in enumerate(e_btn_boxes()):
        a, b = (bx0 - X) * SS, (bx1 - X) * SS
        top, bot = (E_BTN[1] - Y) * SS, (E_BTN[1] + E_BTN[3] - Y) * SS
        d.polygon([(a, top), (b, top), (b, top + E_BTN[3] * SS * 0.7), (b - 14 * SS, bot), (a, bot)], fill=RED if k == 0 else TAB_FILL)
        d.text(((a + b) / 2, (top + bot) / 2), E_BTN_LABELS[k], font=_font(KB, 17), fill=INK if k == 0 else (207, 210, 214, 255), anchor="mm")
    return _down(im)


def count_img(k):
    spec = dict(p=110, w=200, h=112, size=104)
    im, d = _canvas(spec["w"], spec["h"])
    t = "9+" if k == 10 else "-" if k == 11 else str(k)
    d.text((spec["w"] * SS / 2, spec["h"] * SS * 0.92), t, font=_font(NUM, spec["size"]), fill=INK, anchor="ms")
    return _down(im)


def codes_art(A, png):
    out = {A.E_BG: png(codes_bg())}
    for k in range(12):
        out[E2_COUNT + k] = png(count_img(k), 16)
    return out


def codes_layout(app, comps):
    _props(_find(comps, 400), x=BOX[0], y=BOX[1], w=BOX[2] - BOX[0], h=BOX[3] - BOX[1])
    _props(_find(comps, 320), x=E_LIST_X, y=45, w=E_LIST_R - E_LIST_X, h=30)
    for i in range(4):
        y = E_ROW_Y0 + i * (E_ROW_H + E_ROW_GAP)
        _props(_find(comps, 321 + i), x=E_LIST_X + 22, y=y, w=150, h=E_ROW_H)
        _props(_find(comps, 330 + i), x=E_LIST_X + 180, y=y, w=E_LIST_R - E_LIST_X - 200, h=E_ROW_H)
    for k, (bx0, bx1) in enumerate(e_btn_boxes()):
        _props(_find(comps, 410 + k), x=bx0, y=E_BTN[1], w=bx1 - bx0, h=E_BTN[3])
    models = app.find("models")
    assert all(m.get("id") != "98" for m in models), "model 98 충돌"
    ET.SubElement(models, "imageIdModel", id="98", imageId=str(E2_COUNT + 11))
    x, y, w, h, _ = E_OCT
    _img(comps, 401, 98, x + (w - 200) // 2, y + 106, 200, 112)
