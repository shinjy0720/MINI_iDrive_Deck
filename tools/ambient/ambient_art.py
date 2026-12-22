#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MINI 엠비언트 조명 플러그인(MINIAmbient) 그림 — 게이지 시뮬레이터 '엠비언트 조명 (안)' 화면 그대로.
로컬에서 돌려 결과 zip 을 커밋한다(CI 에 한글 글꼴이 없어도 되게):  python3 tools/ambient/ambient_art.py
결과: tools/ambient/<ambient_layout.IMAGES_ZIP>

iDrive 는 실행 중에 그림을 새로 그릴 수 없으므로, 색이 바뀌는 그림(가운데 링·선택 버튼·적용 버튼·제목 줄)은
채널마다 4단계(0·85·170·255) = 64색으로 미리 그려 둔다(ambient_layout.LEVELS). 숫자(HEX·RGB)는 글자라 정확한 값이 나온다.
"""
import io, sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ambient_layout as L  # noqa: E402

KB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
KR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
EDGE = (230, 236, 240, 220)
CLEAR = (0, 0, 0, 0)
SS = 2


def font(path, size):
    return ImageFont.truetype(path, int(size * SS), index=1)


def chamfer_pts(x0, y0, x1, y1, k):
    return [(x0 + k, y0), (x1, y0), (x1, y1 - k), (x1 - k, y1), (x0, y1), (x0, y0 + k)]


def png(im, colors=None):
    if colors:
        im = im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return b.getvalue()


def down(im):
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


def frame(d, box, fill=None, outline=EDGE, k=14):
    x, y, w, h = box
    pts = chamfer_pts(x * SS, y * SS, (x + w) * SS, (y + h) * SS, k * SS)
    d.polygon(pts, fill=fill)
    if outline: d.line(pts + [pts[0]], fill=outline, width=2 * SS, joint="curve")


def text_c(d, box, t, size, col=(255, 255, 255, 255), bold=False):
    x, y, w, h = box; f = font(KB if bold else KR, size)
    d.text(((x + w / 2) * SS, (y + h / 2) * SS), t, font=f, fill=col, anchor="mm")


def background():
    im = Image.new("RGBA", (L.BG_W * SS, L.BG_H * SS), CLEAR); d = ImageDraw.Draw(im)
    for box in L.SET_BTN: frame(d, box)
    frame(d, L.PANEL, fill=(8, 9, 12, 235))
    for i, name in enumerate(L.CH_NAMES):
        x, y, w, h = L.CH_LABEL[i]; d.text((x * SS, (y + h / 2) * SS), name, font=font(KR, 26), fill=(255, 255, 255, 255), anchor="lm")
        for box, t, size in ((L.MINUS5[i], "−5", 22), (L.MINUS[i], "−", 30), (L.PLUS[i], "+", 30), (L.PLUS5[i], "+5", 22)):
            frame(d, box); text_c(d, box, t, size)
        tx, ty, tw, th = L.TRACK[i]
        d.rectangle((tx * SS, ty * SS, (tx + tw) * SS, (ty + th) * SS), fill=(60, 62, 68, 255))
    frame(d, L.RESET); text_c(d, L.RESET, "원래대로", 26)
    frame(d, L.APPLY)                       # 글자·채움은 따로(색 따라 바뀜)
    return png(down(im))


def solid_frame(w, h, rgb, k=14):
    im = Image.new("RGBA", (w * SS, h * SS), CLEAR); d = ImageDraw.Draw(im)
    pts = chamfer_pts(SS, SS, (w - 1) * SS, (h - 1) * SS, k * SS)
    d.polygon(pts, fill=rgb + (235,)); d.line(pts + [pts[0]], fill=rgb + (255,), width=2 * SS, joint="curve")
    return png(down(im), 16)


def label_img(w, h, t, size, dark):
    im = Image.new("RGBA", (w * SS, h * SS), CLEAR); d = ImageDraw.Draw(im)
    text_c(d, (0, 0, w, h), t, size, (17, 17, 17, 255) if dark else (255, 255, 255, 255))
    return png(down(im))


def ring(rgb, S=L.RING_S, R=L.RING_R):
    im = Image.new("RGBA", (S, S), CLEAR); c = S / 2
    glow = Image.new("RGBA", (S, S), CLEAR); d = ImageDraw.Draw(glow)
    d.ellipse((c - R - 8, c - R - 8, c + R + 8, c + R + 8), outline=rgb + (170,), width=14)
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)))
    big = Image.new("RGBA", (S * SS, S * SS), CLEAR); d = ImageDraw.Draw(big)
    d.ellipse((SS * (c - R - 16), SS * (c - R - 16), SS * (c + R + 16), SS * (c + R + 16)), outline=(21, 23, 27, 255), width=12 * SS)
    d.ellipse((SS * (c - R - 6), SS * (c - R - 6), SS * (c + R + 6), SS * (c + R + 6)), outline=rgb + (255,), width=12 * SS)
    d.ellipse((SS * (c - R + 7), SS * (c - R + 7), SS * (c + R - 7), SS * (c + R - 7)), fill=(5, 6, 7, 255))
    im.alpha_composite(down(big))
    return png(im, 32)


def bar(ch, step):
    tx, ty, tw, th = L.TRACK[0]
    im = Image.new("RGBA", (tw, th), CLEAR); d = ImageDraw.Draw(im)
    w = round(tw * step / L.BAR_STEPS)
    if w: d.rectangle((0, 3, w - 1, th - 4), fill=L.CH_RGB[ch] + (255,))
    return png(im)


def swatch(rgb, n):
    """토글 칸: GP 버튼처럼 왼쪽 위·오른쪽 아래를 깎은 모양 + 얇은 밝은 테두리."""
    w, h = L.SW_W, L.SW_H
    im = Image.new("RGBA", (w * SS, h * SS), CLEAR); d = ImageDraw.Draw(im)
    pts = chamfer_pts(SS, SS, (w - 1) * SS, (h - 1) * SS, 12 * SS)
    d.polygon(pts, fill=rgb + (255,))
    d.line(pts + [pts[0]], fill=(230, 236, 240, 200), width=2 * SS, joint="curve")
    lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    text_c(d, (0, 0, w, h), str(n), 24, (17, 17, 17, 255) if lum > 170 else (255, 255, 255, 255), bold=True)
    return png(down(im))


def outline():
    """고른 칸 표시: 칸보다 3px 큰 같은 모양의 흰 테두리."""
    w, h = L.SW_W + 6, L.SW_H + 6
    im = Image.new("RGBA", (w * SS, h * SS), CLEAR); d = ImageDraw.Draw(im)
    pts = chamfer_pts(2 * SS, 2 * SS, (w - 2) * SS, (h - 2) * SS, 14 * SS)
    d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=3 * SS, joint="curve")
    return png(down(im))


def preview():
    im = Image.new("RGBA", (400, 300), CLEAR)
    r = Image.open(io.BytesIO(ring(L.level_rgb(L.qindex((0, 200, 200)))))).convert("RGBA")
    im.alpha_composite(r, ((400 - r.width) // 2, (300 - r.height) // 2))
    return png(im)


def main():
    files = {L.IMG_BG: background(), L.IMG_CLEAR: png(Image.new("RGBA", (1, 1), CLEAR)), L.IMG_OUTLINE: outline(), 64802: preview()}
    for k, (w, h) in enumerate([(L.SET_BTN[0][2], L.SET_BTN[0][3])] * 2):
        files[L.IMG_SET_TEXT + 2 * k] = label_img(w, h, L.SET_TEXT[k], 22, False)
        files[L.IMG_SET_TEXT + 2 * k + 1] = label_img(w, h, L.SET_TEXT[k], 22, True)
    files[L.IMG_APPLY_TEXT] = label_img(L.APPLY[2], L.APPLY[3], "적용", 26, False)
    files[L.IMG_APPLY_TEXT + 1] = label_img(L.APPLY[2], L.APPLY[3], "적용", 26, True)
    for i in range(L.NCOL):
        rgb = L.level_rgb(i)
        files[L.IMG_RING + i] = ring(rgb)
        files[L.IMG_SET_FILL + i] = solid_frame(L.SET_BTN[0][2], L.SET_BTN[0][3], rgb)
        files[L.IMG_APPLY_FILL + i] = solid_frame(L.APPLY[2], L.APPLY[3], rgb)
        files[L.IMG_LINE + i] = png(Image.new("RGBA", (1260, 3), rgb + (255,)))
    for ch in range(3):
        for s in range(L.BAR_STEPS + 1):
            files[L.IMG_BAR + ch * 64 + s] = bar(ch, s)
    for st in range(2):
        for k in range(6):
            files[L.IMG_SWATCH + st * 6 + k] = swatch(L.DEFAULTS[st][k], k + 1)
    out = HERE / L.IMAGES_ZIP
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        for n in sorted(files):
            z.writestr(ZipInfo("%d.png" % n, date_time=(2026, 12, 20, 0, 0, 0)), files[n], ZIP_DEFLATED)
    print("MINIAmbient 그림 %d개, %d kB" % (len(files), out.stat().st_size // 1024))


if __name__ == "__main__":
    main()
