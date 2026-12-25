#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MINI GP 스타일 iDrive 게이지 이미지 생성기 (화이트 / 블랙 두 테마).

원작 ID6 Apps(inotbarnacle/ID6_apps_prerelease, MIT)의 이미지 번호·크기 규칙(tools/make_bars.py,
make_boostdeck_extended.py, shift_art.py, launch_art.py)에 맞춰 우리 그림을 새로 그린다.
결과: art/<theme>/<App>.zip  (원작 이미지 묶음 위에 덮어쓸 PNG 들) — build.py 가 합친다.

로컬에서 한 번 돌려 결과 zip 을 커밋한다(CI 에 한글 글꼴이 없어도 되게).
  python3 tools/gauge/gp_art.py
필요: Pillow, Noto Sans CJK(한글), Pretendard ExtraBold(숫자, OFL) — 경로는 아래 FONT_* 환경변수로 바꿀 수 있음.
"""
import io, math, os, re, sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
try:                                       # build.py(CI)는 번호·배치 상수만 쓰므로 Pillow 없이도 읽히게
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:                        # pragma: no cover
    Image = ImageDraw = ImageFont = ImageFilter = None

HERE = Path(__file__).resolve().parent
OUT = HERE / "art"
SS = 2                                     # 슈퍼샘플 배율
KR = os.environ.get("FONT_KR", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
KB = os.environ.get("FONT_KB", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")
FONTS = os.environ.get("FONT_DIR", "/tmp/ci/wv/fonts")       # Pretendard(OFL) 폴더
NUM = os.environ.get("FONT_NUM", FONTS + "/Pretendard-ExtraBold.otf")
RED = (214, 30, 38, 255)
GOLD = (236, 182, 60, 255)
GREEN = (60, 200, 110, 255)
WHITE = (255, 255, 255, 255)
CLEAR = (0, 0, 0, 0)


def font(path, size):
    return ImageFont.truetype(path, int(size * SS), index=1) if path.endswith("ttc") else ImageFont.truetype(path, int(size * SS))


def pal(theme):
    # 칸·버튼 속도 투명(사용자 12/19 — MINI 테마 바탕과 상관없이 전부 비침). 테두리·글자 색만 테마별.
    if theme == "white":
        return dict(tile=(0, 0, 0, 0), edge=(150, 154, 162, 255), ink=(245, 245, 247, 255), sub=(200, 204, 210, 255),
                    seg=(96, 100, 108, 255), btn=(0, 0, 0, 0))
    return dict(tile=(0, 0, 0, 0), edge=(70, 72, 78, 255), ink=(240, 240, 242, 255), sub=(222, 226, 232, 255),
                seg=(60, 62, 68, 255), btn=(0, 0, 0, 0))


def canvas(w, h):
    im = Image.new("RGBA", (w * SS, h * SS), CLEAR)
    return im, ImageDraw.Draw(im)


def down(im):
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


def clear_edges(im, n=2):
    """가장자리 n px 투명 — 차가 그림을 늘려 그릴 때 반대쪽 끝 색이 번져 선이 생기는 것 막기."""
    im = im.copy(); w, h = im.size; blank = Image.new("RGBA", (w, n), CLEAR)
    im.paste(blank, (0, 0)); im.paste(blank, (0, h - n))
    side = Image.new("RGBA", (n, h), CLEAR); im.paste(side, (0, 0)); im.paste(side, (w - n, 0))
    return im


def backdrop(theme, w, h):
    """앱 바탕: 투명(사용자 12/19 — iDrive 테마 바탕이 그대로 보이게). 칸·버튼만 그림."""
    return Image.new("RGBA", (w, h), CLEAR)


def chamfer(d, box, c, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = box
    pts = [(x0 + c, y0), (x1, y0), (x1, y1 - c), (x1 - c, y1), (x0, y1), (x0, y0 + c)]
    d.polygon(pts, fill=fill)
    if outline: d.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def tile(d, box, p, tab=True, c=16):
    chamfer(d, box, c * SS, fill=p["tile"], outline=p["edge"], width=2 * SS)
    if tab:
        x, y = box[0], box[1]
        d.polygon([(x + 18 * SS, y), (x + 70 * SS, y), (x + 64 * SS, y + 5 * SS), (x + 12 * SS, y + 5 * SS)], fill=RED)


def gear(d, cx, cy, r):
    pts = []
    for k in range(16):
        a = k * math.pi / 8; rr = r if k % 2 == 0 else r * 0.72
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=WHITE); d.ellipse((cx - r * .35, cy - r * .35, cx + r * .35, cy + r * .35), fill=(40, 42, 47, 255))


def button_art(d, box, text, p, on=False, icon=None, size=24):
    """화면 버튼 그림(1배 좌표 box). 글자는 굵은 흰색."""
    x0, y0, x1, y1 = [v * SS for v in box]
    chamfer(d, (x0, y0, x1, y1), 10 * SS, fill=(RED[:3] + (235,)) if on else p["btn"], outline=p["edge"], width=2 * SS)
    f = font(KB, size); tw = d.textlength(text, font=f); iw = 30 * SS if icon else 0
    tx = (x0 + x1) / 2 - (tw + iw) / 2
    if icon == "gear": gear(d, tx + 11 * SS, (y0 + y1) / 2, 11 * SS)
    if icon == "reset":
        cx, cy, r = tx + 11 * SS, (y0 + y1) / 2, 10 * SS
        d.arc((cx - r, cy - r, cx + r, cy + r), 40, 330, fill=WHITE, width=3 * SS)
        d.polygon([(cx + r * .95, cy - r * .9), (cx + r * 1.05, cy - r * .05), (cx + r * .25, cy - r * .35)], fill=WHITE)
    d.text((tx + iw, (y0 + y1) / 2), text, font=f, fill=WHITE, anchor="lm")


def png(im, colors=None):
    b = io.BytesIO()
    if colors:
        im = im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    im.save(b, format="PNG", optimize=True)
    return b.getvalue()


# ----------------------------------------------------------------------------------------------- BoostDeck
# 원작 번호: 바탕 56300(우리는 1172x420), 막대 55000+팔레트*32+단계(240x12), 세로 58000+팔레트*20+단계(40x250),
# 원형 57001(빈판)+1+팔레트*13+단계(96x96), 경고줄 56999(1172x43), 투명 57000. 팔레트는 차 강조색 17개 → 모두 GP 빨강.
B_ROW = 182
B_TILE_H = 180


def boost_tile_xy(i):
    return (258 * (i // 2), B_ROW * (i % 2)) if i < 8 else (1032, 0)


BOOST_BUTTONS = (  # (x0, x1, 글자, 아이콘) — 바탕 기준 좌표, 높이 372..416
    # 실차 12/19: 화면을 열면 첫 버튼에 초점이 가고, 그 버튼이 목록 화면으로 가면 iDrive 가 오른쪽 칸에 그 목록을 미리 보여 줌
    # (설정을 안 눌러도 설정 목록이 게이지 위에 뜸) → 첫 버튼을 막대(같은 화면)로, 목록으로 가는 버튼은 뒤로
    # 실차 12/20: '설정'은 맨 오른쪽(RPM 칸 아래)으로 따로(사용자 요청). '설정'·'게이지 구성'은 터치로만(gp_xml).
    # 12/20: '게이지 구성'도 오른쪽 구석으로(사용자 요청) — 4번째 칸 열 아래. 순서(= component 602·603)는 그대로.
    # 12/20: 막대·원형도 칸 하나씩(사용자 요청) — 1·2번째 칸 열 아래, 게이지 구성은 4번째 칸 열, 설정은 RPM 칸 아래.
    (6, 246, "막대", None), (264, 504, "원형", None), (780, 1020, "게이지 구성", None), (1036, 1166, "설정", "gear"))
BOOST_BTN_Y = (372, 416)
BOOST_STYLE_ON = 56301   # 56301 막대 선택, 56302 원형 선택


def boost_background(theme):
    p = pal(theme); W, H = 1172, 420
    base = backdrop(theme, W, H)
    im, d = canvas(W, H)
    for i in range(9):
        x, y = boost_tile_xy(i)
        if i < 8: tile(d, ((x + 6) * SS, (y + 4) * SS, (x + 246) * SS, (y + B_TILE_H) * SS), p)
        else: tile(d, ((x + 4) * SS, 4 * SS, (x + 134) * SS, 362 * SS), p)
    for x0, x1, t, ic in BOOST_BUTTONS:
        button_art(d, (x0, BOOST_BTN_Y[0], x1, BOOST_BTN_Y[1]), t, p, icon=ic)
    base.alpha_composite(down(im))
    return base


def race_bar(d, x, y, w, h, frac, p, slant=None, edge=True):
    """GP 막대: 칸 없이 한 줄. 양 끝 비스듬, 어두운 바탕 + 빨강 채움 + 끝에 흰 줄."""
    sl = slant if slant is not None else h * 0.6
    d.polygon([(x + sl, y), (x + w, y), (x + w - sl, y + h), (x, y + h)], fill=p["seg"])
    fw = w * max(0.0, min(1.0, frac))
    if fw > 1:
        d.polygon([(x + sl, y), (x + max(sl, fw), y), (x + max(sl, fw) - sl, y + h), (x, y + h)], fill=RED)
        d.polygon([(x + sl, y), (x + max(sl, fw), y), (x + max(sl, fw) - sl * .5, y + h * .5), (x + sl * .5, y + h * .5)],
                  fill=(236, 52, 58, 255))   # 위쪽 반은 밝게 — 입체감
        if edge and fw < w - 1:
            ex = x + max(sl, fw)
            d.polygon([(ex - 2 * SS, y), (ex + 1 * SS, y), (ex + 1 * SS - sl, y + h), (ex - 2 * SS - sl, y + h)], fill=WHITE)


def boost_bar(step, steps, size, p, vertical=False):
    w, h = size
    im, d = canvas(w, h)
    f = step / steps
    if vertical:
        # 세로: 아래→위, 위 끝 비스듬
        W, H = w * SS, h * SS; sl = 10 * SS; x0, x1 = 4 * SS, W - 4 * SS
        d.polygon([(x0, sl), (x1, 0), (x1, H), (x0, H)], fill=p["seg"])
        top = H - H * f
        if f > 0:
            d.polygon([(x0, max(sl, top + sl)), (x1, max(0, top)), (x1, H), (x0, H)], fill=RED)
            d.polygon([(x0 + (x1 - x0) * .5, max(sl * .5, top + sl * .5)), (x1, max(0, top)), (x1, H), (x0 + (x1 - x0) * .5, H)],
                      fill=(236, 52, 58, 255))
    else:
        race_bar(d, 1 * SS, 1 * SS, (min(w, 210) - 2) * SS, (h - 2) * SS, f, p, edge=False)   # 화면 칸은 210 — 그 안에만, 가장자리 1px 투명
    return clear_edges(down(im), 1)


def boost_dial(step, steps, p, empty=False):
    """GP 원형: 칸 없는 270° 링(어두운 바탕 + 빨강), 눈금 몇 개, 흰 바늘, 빨간 중심."""
    S0 = 96; im, d = canvas(S0, S0); c = 48 * SS; r = 44 * SS
    d.ellipse((c - r, c - r, c + r, c + r), fill=(22, 23, 27, 255))
    a0, span = 135, 270
    f = 0 if empty else step / steps
    rr = r * .80; wid = int(r * .17)
    box = (c - rr, c - rr, c + rr, c + rr)
    d.arc(box, a0, a0 + span, fill=p["seg"], width=wid)
    if f > 0:
        d.arc(box, a0, a0 + span * f, fill=RED, width=wid)
    for k in range(7):   # 눈금(링 바깥쪽)
        ang = math.radians(a0 + span * k / 6)
        d.line((c + r * .93 * math.cos(ang), c + r * .93 * math.sin(ang), c + r * .99 * math.cos(ang), c + r * .99 * math.sin(ang)),
               fill=(150, 154, 162, 255), width=2 * SS)
    if not empty:
        ang = math.radians(a0 + span * f)
        # 바늘: 순백, 두껍게(뿌리 쪽이 굵은 쐐기) — 색 줄이기 뒤에도 회색으로 안 섞이게
        tip = (c + r * .82 * math.cos(ang), c + r * .82 * math.sin(ang))
        side = math.radians(90)
        d.polygon([tip, (c + 3.2 * SS * math.cos(ang + side), c + 3.2 * SS * math.sin(ang + side)),
                   (c - 6 * SS * math.cos(ang), c - 6 * SS * math.sin(ang)),
                   (c + 3.2 * SS * math.cos(ang - side), c + 3.2 * SS * math.sin(ang - side))], fill=WHITE)
        d.ellipse((c - 6 * SS, c - 6 * SS, c + 6 * SS, c + 6 * SS), fill=RED)
    return down(im)


def _ko_names():
    """칸 이름 표 — 프로그램(native/src/common/ko_names.h)과 같은 것을 읽음(둘이 어긋나지 않게)."""
    h = (HERE.parent.parent / "native" / "src" / "common" / "ko_names.h").read_text(encoding="utf-8")
    return tuple(re.findall(r'\{"([^"]*)", "([^"]*)"\}', h))


KO_NAMES = _ko_names()
NAME_FONT = os.environ.get("FONT_NAME", FONTS + "/Pretendard-Bold.otf")


def name_image(text, w, h, size):
    """칸 이름(GP 글씨체, 밝은 회색). 넓이에 맞게 글자 크기를 줄임."""
    im, d = canvas(w, h)
    sz = size
    while sz > 16 and d.textlength(text, font=font(NAME_FONT, sz)) > (w - 4) * SS: sz -= 1
    d.text((2 * SS, h / 2 * SS), text, font=font(NAME_FONT, sz), fill=(214, 218, 224, 255), anchor="lm")
    return down(im)


def boost_images(theme):
    p = pal(theme); out = {}
    out[56300] = png(boost_background(theme))
    # 지금 고른 모양(막대/원형) 버튼을 빨갛게 — 바탕의 버튼 위에 겹치는 그림. 프로그램이 모양에 따라 56301/56302 ↔ 투명(57000)
    for k, (x0, x1, t, ic) in enumerate(BOOST_BUTTONS[:2]):
        w, h = x1 - x0, BOOST_BTN_Y[1] - BOOST_BTN_Y[0]
        im, d = canvas(w, h); button_art(d, (0, 0, w, h), t, p, on=True, icon=ic)
        out[BOOST_STYLE_ON + k] = png(down(im))
    # 실차 12/20: 8색으로 줄이면 빨강이 든 칸은 막대 끝 부드러운 픽셀이 붉게 잡혀(빈 칸만 회색) 끝 색이 제각각 → 색 줄이지 않음
    bars = {s: png(boost_bar(s, 32, (240, 12), p)) for s in range(33)}
    vbars = {s: png(boost_bar(s, 20, (40, 250), p, vertical=True)) for s in range(21)}
    dials = {s: png(boost_dial(s, 12, p), 16) for s in range(13)}   # 8색 이상이어야 흰 바늘이 남음
    # 한글판 프로그램은 팔레트 0 만 씀(차 강조색 무시) → 한 벌만
    for s in range(33): out[55000 + s] = bars[s]
    for s in range(21): out[58000 + s] = vbars[s]
    for s in range(13): out[57001 + 1 + s] = dials[s]
    # 칸 이름 그림: 59000 + 신호*2 (+1 세로 칸). 프로그램(ko_names.h)과 같은 이름
    for sig, (wide, narrow) in enumerate(KO_NAMES):
        out[59000 + sig * 2] = png(name_image(wide, 216, 40, 26), 8)
        out[59000 + sig * 2 + 1] = png(name_image(narrow, 120, 46, 26), 8)
    out[57001] = png(boost_dial(0, 12, p, empty=True), 8)
    warn, d = canvas(1172, 43)
    chamfer(d, (0, 0, 1172 * SS - 1, 43 * SS - 1), 10 * SS, fill=(150, 20, 26, 255), outline=RED, width=2 * SS)
    out[56999] = png(down(warn))
    out[57000] = png(Image.new("RGBA", (1, 1), CLEAR))
    import gp2   # GP2 그림(사용자 12/26 시안)으로 덮어씀
    out.update(gp2.boost_art(KO_NAMES, png))
    for k in gp2.DROP_IMAGES:
        out.pop(k, None)
    return out


# ----------------------------------------------------------------------------------------------- ShiftDeck
SH_SWEEP_STEPS = 128
SH_SWEEP, SH_ALERT = 56400, 56400 + 129
SH_LIGHT, SH_TARGET, SH_MARK = 55866, 57000, 57030
SH_DIGIT, SH_DIGIT_WARN = 55890, 55902
SH_OFF, SH_ON = 55914, 55915
SH_SPEED_MPH, SH_RPM_LEGEND, SH_SCALE, SH_LOWER = 55916, 55917, 55918, 55919
SH_SPEED_KMH = 56660
SH_BG = 56661              # 우리가 더한 바탕(원작에는 없음)
SH_TARGETS = (5000, 5500, 6000, 6500, 7000)   # 사용자 12/23: 다섯 가지만(프로그램 kShiftTargets 와 같음)
SH_PRESETS = SH_TARGETS
SH_DEFAULT = 3   # 6,500
SH_MAX = 7000.0
SH_W = 1104
# 화면 배치(우리 XML 과 같게): 불빛 y10, 숫자 y108, SHIFT y215, 막대 y262(80), 눈금 y342(40), 프리셋 줄 y386..430
SH_MARK_Y, SH_MARK_H = 253, 177
SH_PRESET_Y = 133          # 표시 이미지 안에서 프리셋 줄 위치(= 386-253)
SH_PRESET_H = 44
SH_PRESET_X0, SH_PRESET_GAP = 120, 10   # 첫 버튼 x(패널 기준), 간격 — 폭은 다섯 칸 균등(shift_preset_boxes)


def shift_preset_boxes():
    n = len(SH_PRESETS); w = (SH_W - 2 - SH_PRESET_X0 - (n - 1) * SH_PRESET_GAP) / n
    return [(round(SH_PRESET_X0 + k * (w + SH_PRESET_GAP)), round(SH_PRESET_X0 + k * (w + SH_PRESET_GAP) + w)) for k in range(n)]


def shift_images(theme):
    p = pal(theme); out = {}
    # 변속 막대 — HUD Wide View 회전계와 같은 M 색: 21칸 비스듬, ~3,000 하늘 / ~5,000 파랑 / ~6,000 주황 / 그 위 빨강,
    # 꺼진 칸은 같은 색의 어두운 판. 변속 알림을 넘어도 색은 그대로(흰색으로 바뀌던 것 없앰, 사용자 12/23)
    def mcol(top):
        if top <= 3000: return (94, 200, 240, 255), (23, 54, 68, 255)
        if top <= 5000: return (47, 111, 214, 255), (19, 37, 74, 255)
        if top <= 6000: return (242, 106, 46, 255), (74, 34, 20, 255)
        return (235, 35, 35, 255), (74, 18, 18, 255)
    N = 21
    for alert in (False, True):
        for step in range(SH_SWEEP_STEPS + 1):
            rpm = step * 8000 / SH_SWEEP_STEPS
            lit = int(rpm * N / SH_MAX + 0.5)
            # 1배로 그림(가장자리 섞인 색이 없어 그림 묶음이 가벼움)
            im = Image.new("RGBA", (SH_W, 80), CLEAR); d = ImageDraw.Draw(im)
            x0, x1, y0, y1, sk = 20, SH_W - 20, 8, 72, 18
            for i in range(N):
                on, off = mcol((i + 1) * SH_MAX / N)
                a_ = x0 + (x1 - x0) * i / N; b_ = x0 + (x1 - x0) * (i + 1) / N - 6
                col = on if i < lit else off
                d.polygon([(a_ + sk, y0), (b_ + sk, y0), (b_, y1), (a_, y1)], fill=col)
            out[(SH_ALERT if alert else SH_SWEEP) + step] = png(im, 12)
    # 시프트 라이트 12칸: 흰 6 → 노랑 3 → 빨강 3, 13 = 전부 빨강(변속!)
    for step in range(14):
        im, d = canvas(SH_W, 76); n = 12
        for i in range(n):
            x = (292 + i * 64 - 52) * SS; y = 14 * SS
            col = WHITE if i < 6 else (255, 190, 40, 255) if i < 9 else RED
            fill = RED if step == 13 else (col if i < step else p["seg"])
            d.polygon([(x + 8 * SS, y), (x + 60 * SS, y), (x + 52 * SS, y + 26 * SS), (x, y + 26 * SS)], fill=fill)
        out[SH_LIGHT + step] = png(down(im), 16)
    # 변속 알림 큰 숫자(오른쪽 위) + 표시 이미지(막대 위 ▼ + 아래 프리셋 줄, 지금 값 빨강)
    boxes = shift_preset_boxes()
    for i, rpm in enumerate(SH_TARGETS):
        im, d = canvas(153, 135)
        d.text((150 * SS, 2 * SS), "변속 알림", font=font(KR, 22), fill=p["sub"] if theme == "black" else (226, 228, 232, 255), anchor="ra")
        d.text((150 * SS, 36 * SS), f"{rpm}", font=font(NUM, 52), fill=RED, anchor="ra")
        d.text((150 * SS, 104 * SS), "RPM", font=font(KR, 20), fill=p["sub"] if theme == "black" else (226, 228, 232, 255), anchor="ra")
        out[SH_TARGET + i] = png(down(im))
        im, d = canvas(SH_W, SH_MARK_H)
        x = (20 + (SH_W - 40) * min(rpm, SH_MAX) / SH_MAX) * SS
        d.polygon([(x - 8 * SS, 0), (x + 8 * SS, 0), (x, 10 * SS)], fill=RED)
        for k, (bx0, bx1) in enumerate(boxes):
            label = f"{SH_PRESETS[k]:,}"
            on = SH_PRESETS[k] == rpm
            button_art(d, (bx0, SH_PRESET_Y, bx1, SH_PRESET_Y + SH_PRESET_H), label, p, on=on, size=22)
        d.text((4 * SS, (SH_PRESET_Y + SH_PRESET_H / 2) * SS), "변속 알림", font=font(KB, 20), fill=WHITE if theme == "black" else (36, 36, 40, 255), anchor="lm")
        out[SH_MARK + i] = png(down(im), 64)
    # 숫자(흰/빨강): 0-9, '-', ' '
    for color, base in ((WHITE, SH_DIGIT), (RED, SH_DIGIT_WARN)):
        for i, ch in enumerate("0123456789- "):
            im, d = canvas(58, 92)
            if ch != " ":
                layer, ld = canvas(58, 92)
                ld.text((29 * SS, 46 * SS), ch, font=font(NUM, 84), fill=color, anchor="mm")
                layer = layer.transform(layer.size, Image.AFFINE, (1, 0.14, -0.14 * 46 * SS, 0, 1, 0), resample=Image.BICUBIC)
                im.alpha_composite(layer)
            out[base + i] = png(down(im))
    for ident, on in ((SH_OFF, False), (SH_ON, True)):
        im, d = canvas(350, 42)
        if on:
            chamfer(d, (3 * SS, 2 * SS, 346 * SS, 40 * SS), 10 * SS, fill=(150, 20, 26, 255), outline=RED, width=3 * SS)
            d.text((175 * SS, 21 * SS), "변속!", font=font(KB, 28), fill=WHITE, anchor="mm")
        out[ident] = png(down(im))
    sub = p["sub"] if theme == "black" else (226, 228, 232, 255)
    for ident, unit in ((SH_SPEED_MPH, "mph"), (SH_SPEED_KMH, "km/h")):
        im, d = canvas(200, 179)
        d.text((2 * SS, 2 * SS), "속도", font=font(KR, 22), fill=sub)
        d.text((2 * SS, 122 * SS), unit, font=font(KR, 22), fill=sub)
        out[ident] = png(down(im))
    im, d = canvas(68, 35); d.text((2 * SS, 2 * SS), "RPM", font=font(KR, 22), fill=sub); out[SH_RPM_LEGEND] = png(down(im))
    im, d = canvas(SH_W, 40)
    ink = WHITE if theme == "black" else (236, 238, 242, 255)
    for k in range(15):
        x = (20 + (SH_W - 40) * k / 14) * SS; major = k % 2 == 0; rpm = k * 500
        c = RED if rpm >= 6000 else ink
        d.rectangle((x - (1.5 if major else 1) * SS, 0, x + (1.5 if major else 1) * SS, (12 if major else 6) * SS), fill=c)
        if major:
            d.text((x, 13 * SS), str(k // 2), font=font(NUM, 22), fill=c, anchor="ma")
    out[SH_SCALE] = png(down(im))
    out[SH_LOWER] = png(Image.new("RGBA", (1, 1), CLEAR))
    out[SH_BG] = png(shift_background(theme))
    import gp2   # GP2 그림(사용자 12/26 시안)으로 덮어씀
    out.update(gp2.shift_art(sys.modules[__name__], png))
    for k in list(out):
        if gp2.SHIFT_DROP(k): out.pop(k)
    return out


def shift_background(theme):
    """패널 두 칸(위: 불빛·숫자, 아래: 막대·눈금) — 앱 바탕(우리 XML 에 추가, 번호 56661)."""
    p = pal(theme); W, H = 1104, 420
    base = backdrop(theme, W, H); im, d = canvas(W, H)
    tile(d, (0, 0, (W - 1) * SS, 236 * SS), p, c=18)
    tile(d, (0, 244 * SS, (W - 1) * SS, 376 * SS), p, c=18)
    base.alpha_composite(down(im)); return base


# ----------------------------------------------------------------------------------------------- LaunchDeck
L_BG, L_BIG, L_GOLD, L_SMALL, L_STATUS, L_BAR, L_BAR_STEPS = 57800, 57810, 57830, 57850, 57870, 57880, 31
L_W, L_H = 1104, 420
L_MODES = (("0–60", "mph"), ("60–130", "mph"), ("0–100", "km/h"), ("100–200", "km/h"))
L_MODE_BTNS = ((24, 194, 2), (202, 372, 3))       # (x0, x1, 모드 번호) 패널 기준, y 16..60
L_STATUS_RECT = (380, 16, 420, 44)                 # 패널 기준 x, y, w, h
L_RESET_BTN = (816, 1080)                          # 기록 초기화 버튼(패널 기준 x0, x1, y 16..60)
L_BEST = (850, 130)                                # 최고 기록 숫자(작은 금색 5칸) 패널 기준 x, y
L_CLEAR = 57912                                     # 투명(화면 버튼 위)
L_GOLD_SMALL = 57913                                # 최고 기록용 작은 금색 숫자 12개
L_CARDS = ("지금 속도", "기록 1", "기록 2", "기록 3")
L_CARD_Y, L_CARD_W, L_CARD_H, L_CARD_GAP = 300, 258, 104, 12
L_STATUSES = (("idle", "정차하면 준비됩니다", None), ("ready", "준비됨 — 출발하세요", GREEN), ("running", "측정 중", (255, 190, 40, 255)),
              ("done", "완료", RED), ("best", "★ 신기록!", GOLD), ("aborted", "측정 취소", RED),
              ("nodata", "속도 정보를 기다리는 중", None), ("waiting", "시작 속도 아래로 줄이세요", None))


def l_card_x(i):
    total = 4 * L_CARD_W + 3 * L_CARD_GAP
    return (L_W - total) // 2 + i * (L_CARD_W + L_CARD_GAP)


def launch_background(theme, mode):
    p = pal(theme); base = backdrop(theme, L_W, L_H); im, d = canvas(L_W, L_H)
    tile(d, (0, 0, (L_W - 1) * SS, (L_H - 1) * SS), p, c=20)
    for x0, x1, m in L_MODE_BTNS:
        button_art(d, (x0, 16, x1, 60), L_MODES[m][0], p, on=(m == mode))
    button_art(d, (L_RESET_BTN[0], 16, L_RESET_BTN[1], 60), "기록 초기화", p, icon="reset")
    d.text(((L_BEST[0] + 85) * SS, (L_BEST[1] - 16) * SS), "최고 기록", font=font(KB, 22), fill=p["sub"], anchor="mm")
    lim, unit = L_MODES[mode]
    sub = p["sub"]
    d.text((128 * SS, 120 * SS), lim, font=font(KB, 24), fill=sub, anchor="rm")
    d.text((128 * SS, 156 * SS), unit, font=font(KB, 24), fill=RED, anchor="rm")
    d.text((736 * SS, 214 * SS), "초", font=font(KB, 34), fill=sub, anchor="lm")
    for i, t in enumerate(L_CARDS):
        x = l_card_x(i)
        chamfer(d, (x * SS, L_CARD_Y * SS, (x + L_CARD_W) * SS, (L_CARD_Y + L_CARD_H) * SS), 12 * SS, fill=p["btn"], outline=p["edge"], width=2 * SS)
        d.text(((x + L_CARD_W / 2) * SS, (L_CARD_Y + 20) * SS), t, font=font(KB, 20), fill=sub, anchor="mm")
    base.alpha_composite(down(im)); return base


def launch_images(theme):
    p = pal(theme); out = {}
    for m in range(4): out[L_BG + m] = png(launch_background(theme, m))
    def glyphs(w, h, size, color, glow=False):
        res = []
        for ch in "0123456789. ":
            im, d = canvas(w, h)
            if ch != " ":
                layer, ld = canvas(w, h)
                ld.text((w / 2 * SS, h / 2 * SS), ch, font=font(NUM, size), fill=color, anchor="mm")
                layer = layer.transform(layer.size, Image.AFFINE, (1, 0.14, -0.14 * h / 2 * SS, 0, 1, 0), resample=Image.BICUBIC)
                if glow: im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(7 * SS)))
                im.alpha_composite(layer)
            res.append(png(down(im)))
        return res
    for base, g in ((L_BIG, glyphs(112, 168, 150, p["ink"])), (L_GOLD, glyphs(112, 168, 150, GOLD, True)),
                    (L_SMALL, glyphs(34, 50, 42, p["ink"])), (L_GOLD_SMALL, glyphs(34, 50, 42, GOLD))):
        for k, data in enumerate(g): out[base + k] = data
    x, y, w, h = L_STATUS_RECT
    for k, (_, text, col) in enumerate(L_STATUSES):
        im, d = canvas(w, h); col = col or p["sub"]
        d.text((w / 2 * SS, h / 2 * SS), text, font=font(KB, 26), fill=col, anchor="mm")
        out[L_STATUS + k] = png(down(im))
    for step in range(L_BAR_STEPS + 1):
        im, d = canvas(1008, 22)
        race_bar(d, 1 * SS, 1 * SS, 1006 * SS, 20 * SS, step / L_BAR_STEPS, p, slant=13 * SS, edge=False)   # 가장자리 1px 투명(차가 늘려 그릴 때 반대쪽 끝 색 번짐 방지)
        out[L_BAR + step] = png(clear_edges(down(im), 1), 16)
    out[L_CLEAR] = png(Image.new("RGBA", (1, 1), CLEAR))
    import gp2   # GP2 그림(사용자 12/26 시안)으로 덮어씀(None = 뺌)
    for k, v in gp2.launch_art(sys.modules[__name__], png).items():
        if v is None: out.pop(k, None)
        else: out[k] = v
    return out


# ----------------------------------------------------------------------------------------------- EngineCodes
E_BG = 56700
E_W, E_H = 1120, 420          # 우리 바탕(x 40, y 10)
E_BTNS = ((10, 300, "엔진 코드 읽기"), (316, 520, "다음 쪽"), (536, 770, "코드 지우기"))   # 바탕 기준, y 356..408


def codes_background(theme):
    p = pal(theme); base = backdrop(theme, E_W, E_H); im, d = canvas(E_W, E_H)
    tile(d, (10 * SS, 6 * SS, 1100 * SS, 62 * SS), p, c=12)
    for i in range(4):
        y = 72 + i * 67
        chamfer(d, (10 * SS, y * SS, 1100 * SS, (y + 58) * SS), 10 * SS, fill=p["btn"], outline=p["edge"], width=2 * SS)
        d.polygon([(20 * SS, (y + 12) * SS), (26 * SS, (y + 12) * SS), (22 * SS, (y + 46) * SS), (16 * SS, (y + 46) * SS)], fill=RED)
        d.line((344 * SS, (y + 12) * SS, 340 * SS, (y + 46) * SS), fill=p["edge"], width=2 * SS)
    for x0, x1, t in E_BTNS:
        button_art(d, (x0, 356, x1, 408), t, p)
    base.alpha_composite(down(im)); return base


def codes_images(theme):
    import gp2   # GP2 그림(사용자 12/26 시안)
    out = {E_BG: png(codes_background(theme)), 56701: png(Image.new("RGBA", (1, 1), CLEAR))}
    out.update(gp2.codes_art(sys.modules[__name__], png))
    return out


APPS = {"BoostDeck": boost_images, "ShiftDeck": shift_images, "LaunchDeck": launch_images, "EngineCodes": codes_images}


def cover():
    """설정 목록 뒤를 가리는 화면 전체 어두운 판(순정 스포츠 테마 차콜과 비슷, 살짝 비침)."""
    return Image.new("RGBA", (1280, 480), (24, 24, 27, 244))


def strip_images():
    """왼쪽 탭(GP). 덱마다 off/on — off: 투명 + 왼쪽 위 대각선 빨간 바, on: 빨강 채움. 글자 크기는 가장 긴 이름에 맞춰 통일."""
    import merge_apps as M
    p = pal("black"); W, H = M.STRIP_W, M.STRIP_H
    labels = M.STRIP_LABELS
    probe, pd = canvas(W, H)
    sz = 21 * SS; longest = max(labels, key=len)
    while pd.textlength(longest, font=font(NAME_FONT, sz)) > (W - 18) * SS and sz > 12 * SS:
        sz -= SS
    fnt = font(NAME_FONT, sz)
    def tab(label, on):
        im, d = canvas(W, H)
        box = (3 * SS, 3 * SS, (W - 3) * SS, (H - 3) * SS)
        fill = (RED[0], RED[1], RED[2], 235) if on else (0, 0, 0, 0)   # off 는 투명(순정 테마 비침), 선택만 레드
        chamfer(d, box, 12 * SS, fill=fill, outline=p["edge"], width=2 * SS)
        if not on:
            x0, y0, c = box[0], box[1], 12 * SS          # GP 레드 — 좌측 위 챔퍼와 나란한 대각선 바
            inv, off, th = 0.70710678, 0, 5 * SS   # off=0: 챔퍼 대각선 선에 밀착, 얇게
            A = (x0 + c + off * inv, y0 + off * inv); B = (x0 + off * inv, y0 + c + off * inv)
            A2 = (A[0] + th * inv, A[1] + th * inv); B2 = (B[0] + th * inv, B[1] + th * inv)
            d.polygon([A, B, B2, A2], fill=RED)
        d.text(((W / 2) * SS, (H / 2) * SS), label, font=fnt, fill=(WHITE if on else p["ink"]), anchor="mm")
        return png(down(im))
    out = {}
    import gp2   # GP2(사용자 12/26 시안): 어두운 칸 + 아이콘 + 이름, 선택 = 빨강
    for i, label in enumerate(labels):
        out[M.STRIP_ICON_IMG + i] = png(gp2.tab_image(label, i, False, W, H))
        out[M.STRIP_ICON_IMG_ON + i] = png(gp2.tab_image(label, i, True, W, H))
    return out


def main():
    # 테마 하나(사용자 12/19 — 칸까지 투명이라 화이트/블랙을 나눌 필요 없음). 글자 흰색·어두운 테두리 = 예전 블랙 계열.
    for theme in ("black",):
        d = OUT / theme; d.mkdir(parents=True, exist_ok=True)
        for app, fn in APPS.items():
            imgs = fn(theme)
            z = d / (app + ".zip")
            with ZipFile(z, "w", ZIP_DEFLATED) as zf:
                for ident in sorted(imgs):
                    info = ZipInfo(f"{ident}.png", date_time=(2026, 12, 19, 0, 0, 0))
                    zf.writestr(info, imgs[ident], ZIP_DEFLATED)
            print(theme, app, len(imgs), "images", z.stat().st_size // 1024, "kB")
    # 스트립 아이콘(테마 무관, 공유) → art/strip.zip
    simgs = strip_images()
    sz = OUT / "strip.zip"
    with ZipFile(sz, "w", ZIP_DEFLATED) as zf:
        for ident in sorted(simgs):
            zf.writestr(ZipInfo(f"{ident}.png", date_time=(2026, 12, 19, 0, 0, 0)), simgs[ident], ZIP_DEFLATED)
    print("strip", len(simgs), "icons", sz.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
