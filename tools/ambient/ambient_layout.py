# -*- coding: utf-8 -*-
"""MINIAmbient 화면 배치·그림 번호(그림 생성 ambient_art.py, 화면 XML ambient_app.py, 프로그램 native/src/plugins/ambient.cpp 가 같이 씀).
좌표는 iDrive 앱 화면 좌표(제목 줄 아래가 y=0) = 게이지 시뮬레이터 '엠비언트 조명 (안)' 좌표."""
BG_W, BG_H = 1260, 420
SET_BTN = [(60 + k * 270, 12, 258, 52) for k in range(2)]
SET_TEXT = ["라운지  MID · GREEN", "스포츠  SPORT"]
PANEL = (60, 82, 388, 250)
RING_CX, RING_CY, RING_R, RING_S = 254, 207, 104, 248
RING_BOX = (RING_CX - RING_S // 2, RING_CY - RING_S // 2, RING_S, RING_S)
CH_NAMES = ["빨강", "초록", "파랑"]
CH_RGB = [(255, 40, 40), (40, 220, 80), (40, 110, 255)]
CH_Y = [86 + i * 82 for i in range(3)]
CH_LABEL = [(480, y, 70, 52) for y in CH_Y]
MINUS = [(556, y, 52, 52) for y in CH_Y]
PLUS = [(1052, y, 52, 52) for y in CH_Y]
TRACK = [(626, y + 18, 408, 16) for y in CH_Y]
VALUE = [(1118, y + 4, 90, 44) for y in CH_Y]
SW_W, SW_H = 96, 52
SWATCH = [(60 + k * 108, 350, SW_W, SW_H) for k in range(6)]
OUTLINE = [(x - 3, y - 3, SW_W + 6, SW_H + 6) for x, y, _, _ in SWATCH]
RESET = (780, 348, 190, 56)
APPLY = (990, 348, 190, 56)
CAP_TOGGLE = (640, 16, 590, 44)
HEX_BOX = (RING_CX - 78, RING_CY - 22, 170, 44)
BAR_STEPS = 51                    # 0..255 를 5 단위
# 막대 위치 터치(터치 전용, 컨트롤러는 건너뜀): 줄마다 52칸, 칸 k = 값 k*5. 끝 칸은 막대 밖 10px 까지.
def touch_cells(i):
    tx, _, tw, _ = TRACK[i]; y = CH_Y[i]
    edges = [tx + round(k * tw / (BAR_STEPS + 1)) for k in range(BAR_STEPS + 2)]
    edges[0] -= 10; edges[-1] += 10
    return [(edges[k], y, edges[k + 1] - edges[k], 52) for k in range(BAR_STEPS + 1)]

# 순정 12색 = 라운지 6(MID·GREEN) + 스포츠 6(SPORT), 천장 토글(BMW 2021 보도자료).
# 12/22 사용자: 라운지 = 화이트·민트(그린)·터콰이즈(청록)·블루·라일락(퍼플)·핑크 (차분한 쿨톤·파스텔),
#              스포츠 = 레드·오렌지·옐로(앰버)·그린·블루·마젠타(퍼플) (채도 높은 웜톤·원색). 이 순서로.
# 칸별 RGB 는 공개 안 됨 → 이름에 맞춘 추정값(BDC 코딩 12/22: 3076 RGB 표는 0, 3071 은 색 번호만 → 실제 RGB 는 BDC·LED 모듈 안).
# 254 까지만(LED 모듈 직접 쓰기에서 FF 는 '안 바꿈').
DEFAULTS = [[(235, 240, 254), (60, 230, 170), (0, 200, 210), (30, 90, 254), (150, 90, 254), (254, 90, 180)],
            [(254, 20, 20), (254, 110, 0), (254, 190, 0), (40, 220, 60), (20, 70, 254), (220, 0, 200)]]

# 그림 번호
# 그림 번호: 실차 12/20 — 70000 대도, 20000 대도 그림이 하나도 안 나옴(글자만). 실차에서 그림이 나오는 앱은 모두 55000~65535 를 씀
# (낮은 번호는 순정 iDrive 그림 구간으로 보임) → 다른 앱이 안 쓰는 60000 대로.
IMG_BG, IMG_CLEAR, IMG_OUTLINE = 60000, 60001, 60002
IMG_SET_TEXT = 60010              # +2*묶음 (+0 흰 글자, +1 검은 글자)
IMG_APPLY_TEXT = 60014            # +0 흰, +1 검은
IMG_RING, IMG_SET_FILL, IMG_APPLY_FILL, IMG_LINE = 60100, 60400, 60700, 61000   # +색 번호(0..215)
IMG_BAR = 61300                   # +채널*64+단계
IMG_SWATCH = 61500                # +묶음*6+칸


# 미리 그리는 색: 채널마다 4단계(0·85·170·255) = 64색. 12/20 v40: 6단계(216색)로는 그림 묶음이 약 1MB(잘 되는 앱의 2배)라
# 실차에서 그림이 하나도 안 나오는 원인 후보 → 줄임. 숫자(HEX·RGB)는 글자라 정확한 값 그대로.
LEVELS = 4
NCOL = LEVELS ** 3
STEP = 255 // (LEVELS - 1)   # 85


def qindex(rgb):
    return sum(((v + STEP // 2) // STEP) * m for v, m in zip(rgb, (LEVELS * LEVELS, LEVELS, 1)))


def level_rgb(i):
    return (i // (LEVELS * LEVELS) * STEP, i // LEVELS % LEVELS * STEP, i % LEVELS * STEP)


# 그림 묶음 파일 이름(v40 에서 바꿈 — iDrive 가 처음 실패한 묶음을 이름으로 기억하고 있을 경우를 피함)
IMAGES_ZIP = "MINIAmbient_Pics.zip"
