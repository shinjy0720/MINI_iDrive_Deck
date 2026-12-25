#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MINI GP 한글판 화면 XML 만들기.

원작 앱의 XML(원작 릴리스 그대로)을 받아 MINI 용으로 구조를 바꾼다. 프로그램(.so)은 건드리지 않으므로
원작 프로그램이 이미 가진 동작 번호(action)와 모델 번호만 쓴다. 이미지 번호·크기는 gp_art.py 와 짝.

- 실시간 게이지(BoostDeck): 칸 높이를 줄이고 아래에 화면 버튼 줄(설정 / 게이지 구성 / 막대 / 원형),
  선택 목록에서 MINI 에 없는 항목 빼기, 설정에서 화면 버튼과 겹치는 줄·DCT 줄 빼기.
- 변속 게이지(ShiftDeck): 원작 프로그램(400+i 동작, 21단계)에 맞는 XML 을 새로 씀 — 프리셋 줄, 6,000~7,000.
- 런치/가속 타이머(LaunchDeck): 0–100·100–200 화면 버튼, 상태 줄 자리 옮김, mph 구간 메뉴 뺌.
- 엔진 고장 코드(EngineCodes): GP 바탕 + 화면 버튼(읽기 / 다음 쪽 / 지우기), 확인 화면에 '취소'.
표준 라이브러리만 사용.
"""
import xml.etree.ElementTree as ET

import gp_art as A
import gp2

# MINI 에서 값이 안 나오는 신호(선택 목록에서 뺌) — 원작 SIGNAL 이름 그대로
BOOST_DROP = {"Active ethanol", "STFT bank 2", "LTFT bank 2", "Intercooler coolant", "Outside air", "Fuel level", "Fuel rate"}
# 설정에서 뺄 줄: DCT 온도(실험, M DCT 용), 게이지 스타일(화면 버튼), 게이지 구성(화면 버튼)
BOOST_SETTINGS_DROP = {"1880", "123", "1050"}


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


def _image_props(el):
    props = el.find("properties")
    ids = {p.get("id") for p in props.findall("property")}
    if "2" not in ids: ET.SubElement(props, "property", id="2", value="false")
    if "3" not in ids: ET.SubElement(props, "property", id="3", value="true")


def _button(parent, ident, action, model, x, y, w, h):
    b = ET.SubElement(parent, "button", id=str(ident), action=str(action), imageModel=str(model))
    _props(b, x=x, y=y, w=w, h=h)
    return b


def _model_ids(app):
    return {m.get("id") for m in app.find("models")}


def _new_image_model(app, ident, image):
    assert str(ident) not in _model_ids(app), "model id 충돌: %s" % ident
    ET.SubElement(app.find("models"), "imageIdModel", id=str(ident), imageId=str(image))


def _state(app, ident):
    for st in app.iter("hmiState"):
        if st.get("id") == str(ident):
            return st
    raise KeyError("state %s 없음" % ident)


def _by_id(parent, ident):
    for e in parent.iter():
        if e.get("id") == str(ident) and e is not parent:
            return e
    raise KeyError("id %s 없음" % ident)


def _remove(parent, pred):
    n = 0
    for p in list(parent.iter()):
        for c in list(p):
            if pred(c):
                p.remove(c); n += 1
    return n


def _dump(root):
    ET.indent(root, space="  ")
    return "<?xml version='1.0' encoding='utf-8'?>\n" + ET.tostring(root, encoding="unicode") + "\n"


# ------------------------------------------------------------------------------------------- BoostDeck
def boost(xml_text):
    root = ET.fromstring(xml_text)
    app = root.find("pluginApp")
    main = _state(app, 100)
    comps = main.find("components")
    # 12/20 실차(사용자 제안): 설정·게이지 구성에 갔다 오면 커서가 거기 되돌아가 미리 보기가 뜸 → 플러그인이 돌아올 때
    # 지금 모양(막대/원형) 버튼을 누른 것처럼 그 동작(2060/2061: 모양 저장 + 게이지 화면)을 한 번 실행한다(actionEvent).
    ev = app.find("events")
    if ev is None:
        ev = ET.Element("events")
        kids = list(app)
        app.insert(kids.index(app.find("models")) + 1, ev)
    ET.SubElement(ev, "actionEvent", id="9910", action="2060")
    ET.SubElement(ev, "actionEvent", id="9911", action="2061")
    # 바탕: 버튼 줄까지 덮도록 420
    _props(_by_id(comps, 209), x=24, y=13, w=1172, h=420)
    # 칸 배치(gp_art.boost_tile_xy 와 같음). 이름 y+10, 값 y+46, 막대 y+150, 원형 y+84
    for i in range(9):
        x, y = A.boost_tile_xy(i)
        X, Y = x + 24, y + 13
        if i < 8:
            _props(_by_id(comps, 260 + i), x=X + 15, y=Y + 10, w=216, h=40)
            _props(_by_id(comps, 310 + i), x=X + 15, y=Y + 46, w=216, h=48)
            _props(_by_id(comps, 280 + i), x=X + 15, y=Y + 150, w=210, h=15)
            _props(_by_id(comps, 290 + i), x=X + 67, y=Y + 84, w=96, h=96)
        else:
            _props(_by_id(comps, 260 + i), x=X + 10, y=Y + 10, w=120, h=46)
            _props(_by_id(comps, 280 + i), x=X + 50, y=Y + 52, w=40, h=250)
            _props(_by_id(comps, 290 + i), x=X + 22, y=Y + 128, w=96, h=96)
            _props(_by_id(comps, 310 + i), x=X + 14, y=Y + 304, w=112, h=54)
    # 칸 이름: 글자(라벨) 대신 그림(한글 GP 글씨체). 한글판 프로그램이 모델 390+i 에 59000+신호*2(+1) 를 넣음
    for i in range(9):
        lab = _by_id(comps, 260 + i)
        pr = {p.get("id"): p.get("value") for p in lab.iter("property")}
        idx = list(comps).index(lab)
        comps.remove(lab)
        img = ET.Element("image", id=str(260 + i), model=str(390 + i))
        _props(img, x=pr["20"], y=pr["21"], w=pr["9"], h=pr["10"]); _image_props(img)
        comps.insert(idx, img)
        _new_image_model(app, 390 + i, 57000)
    # 화면 버튼(그림은 바탕에, 위에 투명 버튼). 투명 이미지 모델 66 → 57000
    _new_image_model(app, 66, 57000)
    # 실차 12/20 00:16(gauge-v20): 설정을 독립 상태로 해도 '설정'에 초점이 가면 목록이 오른쪽에 미리 보임 — iDrive 는 버튼의
    # hmiAction 이 목록 상태를 가리키면 미리 보여 줌. → 설정 버튼은 묶음 동작(raAction + hmiAction 520)으로: 열기는 같고,
    # 미리 보기 대상이 바로 안 보이게(막대·원형 버튼이 이미 쓰는 묶음 방식, 그쪽은 미리 보기 없음).
    acts = app.find("actions")
    used = {e.get("id") for e in app.iter() if e.get("id")}
    sid = 2990
    while any(str(sid + k) in used for k in range(3)): sid += 3
    comb = ET.SubElement(acts, "combinedAction", id=str(sid))
    inner = ET.SubElement(comb, "actions")
    ET.SubElement(inner, "raAction", id=str(sid + 1))
    ET.SubElement(inner, "hmiAction", id=str(sid + 2), target="520")
    actions = {"설정": sid, "게이지 구성": 500, "막대": 2060, "원형": 2061}
    y0, y1 = A.BOOST_BTN_Y
    # 막대/원형 선택 표시(빨강): 버튼 아래 그림 690/691, 모델 680/681 — 프로그램이 지금 모양 쪽만 빨간 그림, 나머지는 투명
    for k, (x0, x1, text, _) in enumerate(A.BOOST_BUTTONS[:2]):
        im = ET.SubElement(comps, "image", id=str(690 + k), model=str(680 + k))
        _props(im, x=x0 + 24, y=y0 + 13, w=x1 - x0, h=y1 - y0); _image_props(im)
        _new_image_model(app, 680 + k, 57000)
    for k, (x0, x1, text, _) in enumerate(A.BOOST_BUTTONS):
        b = _button(comps, 600 + k, actions[text], 66, x0 + 24, y0 + 13, x1 - x0, y1 - y0)
        if text in ("설정", "게이지 구성"):   # 12/20 동영상: '게이지 구성'(목록 500, 부모 520)에 초점이 가도 설정 목록이 미리 보임
            # 실차 12/20 00:48: 묶음 동작으로도 미리 보기가 남음 → 사용자 요청 "iDrive 토글로는 선택 안 되게, 터치로만".
            # 속성 2(선택 가능)=false: 컨트롤러 초점이 건너뛰어 미리 보기가 안 뜸. 터치로 열리는지는 실차 확인.
            ET.SubElement(b.find("properties"), "property", id="2", value="false")
    # 막대/원형 선택은 원작의 '게이지 스타일' 설정 동작을 그대로 쓰되, 고른 뒤 게이지 화면으로 돌아오게
    for cid in ("2060", "2061"):
        comb = _by_id(app.find("actions"), cid)
        for h in comb.iter("hmiAction"):
            h.set("target", "100")
    # 설정: DCT·게이지 스타일·게이지 구성 줄 빼기
    settings = _state(app, 520)
    _remove(settings, lambda c: c.tag == "button" and c.get("id") in BOOST_SETTINGS_DROP)
    # 실차 12/19 23:39: '설정'에 초점만 가도 iDrive 가 설정 목록(부모 100 의 하위 상태)을 오른쪽 칸(x≈880~)에 게이지 위로 미리 보여
    # 오른쪽 칸·글자가 비쳐 겹침. 목록 상태 안의 그림은 목록 위로 그려져(gauge-v15 검은 상자) 불투명 바탕은 못 깖
    # → 설정을 하위 상태가 아닌 독립 상태로(parentId 없음): 전체 화면으로 열리게. 뒤로 가기는 iDrive 기록대로 게이지로.
    settings.attrib.pop("parentId", None)
    # 게이지 선택 목록(510~518): MINI 에서 안 나오는 신호 빼기
    for sid in range(510, 519):
        st = _state(app, sid)
        _remove(st, lambda c: c.tag == "radiobutton" and c.get("text") in BOOST_DROP)
    # 옵션 메뉴의 '설정' 은 뺌: iDrive 가 옵션 칸(오른쪽) 안에 설정 목록을 띄워 게이지 위에 겹쳐 보임(실차 12/19).
    # 화면 아래 '설정' 버튼으로 열면 전체 화면
    opts = main.find("optionComponents")
    _remove(opts, lambda c: c.tag == "button" and c.get("action") == "520")
    if not len(opts):
        main.remove(opts)
    # '속도' 단위 화면 제목(신호 이름 'Speed' 와 글자가 같아 번역표와 따로)
    _state(app, 522).set("text", "속도 단위")
    gp2.boost_layout(app, main, sid)   # GP2 배치(사용자 12/26 시안)
    return _dump(root)


# ------------------------------------------------------------------------------------------- ShiftDeck
def shift(xml_text):
    """원작 패키지의 XML 은 프로그램과 안 맞아(예전 5단계) 새로 쓴다. entryButton·미리보기 등은 원작 것을 둔다."""
    root = ET.fromstring(xml_text)
    app = root.find("pluginApp")
    app.set("text", "변속 게이지")
    # 동작
    acts = app.find("actions"); acts.clear()
    ET.SubElement(acts, "hmiAction", id="10", target="100")
    ET.SubElement(acts, "hmiAction", id="40", target="101")
    ET.SubElement(acts, "hmiAction", id="48", target="102")
    for i in range(len(A.SH_TARGETS)):
        ET.SubElement(acts, "raAction", id=str(400 + i))
    ET.SubElement(acts, "raAction", id="46")
    ET.SubElement(acts, "raAction", id="47")
    # 모델: 원작 미리보기 모델(648xx·65300)은 두고 나머지는 새로
    models = app.find("models")
    keep = [m for m in models if m.get("id") in ("65300", "64801", "64803")]
    models.clear()
    ET.SubElement(models, "raDataModel", id="53", modelType="Richtext")
    init = {54: A.SH_SWEEP, 55: A.SH_LIGHT, 56: A.SH_TARGET + A.SH_DEFAULT, 57: A.SH_OFF, 60: A.SH_DIGIT + 11, 61: A.SH_DIGIT + 11,
            62: A.SH_DIGIT + 11, 63: A.SH_DIGIT + 0, 64: A.SH_SPEED_KMH, 65: A.SH_RPM_LEGEND, 66: A.SH_SCALE,
            67: A.SH_LOWER, 68: A.SH_MARK + A.SH_DEFAULT, 70: A.SH_DIGIT + 11, 71: A.SH_DIGIT + 11, 72: A.SH_DIGIT + 0,
            73: A.SH_BG}
    for mid, img in init.items():
        ET.SubElement(models, "imageIdModel", id=str(mid), imageId=str(img))
    for m in keep:
        models.append(m)
    states = app.find("hmiStates")
    preview = [s for s in states if s.get("id") == "64800"]
    states.clear()
    main = ET.SubElement(states, "hmiState", id="100", text="변속 게이지")
    opts = ET.SubElement(main, "optionComponents")
    ET.SubElement(opts, "button", id="31", action="48", text="속도 단위")
    comps = ET.SubElement(main, "components")
    L = 52

    def img(ident, model, x, y, w, h):
        e = ET.SubElement(comps, "image", id=str(ident), model=str(model)); _props(e, x=x, y=y, w=w, h=h); _image_props(e)

    img(199, 73, L, 10, 1104, 420)            # GP 바탕(우리 추가)
    img(201, 55, L, 10, 1104, 76)             # 시프트 라이트
    img(210, 64, 72, 92, 200, 179)            # 속도 글자
    img(216, 70, 72, 120, 67, 109)
    img(217, 71, 139, 120, 67, 109)
    img(218, 72, 206, 120, 67, 109)
    img(206, 60, 470, 100, 64, 100)           # RPM 숫자
    img(207, 61, 534, 100, 64, 100)
    img(208, 62, 598, 100, 64, 100)
    img(209, 63, 662, 100, 64, 100)
    img(211, 65, 584, 200, 68, 35)            # 'RPM'
    img(202, 56, 990, 96, 153, 135)           # 변속 알림 큰 숫자
    img(203, 57, 454, 196, 350, 42)           # 변속!
    img(200, 54, L, 262, 1104, 80)            # 변속 막대
    img(212, 66, L, 342, 1104, 40)            # 눈금 0~7
    img(214, 68, L, A.SH_MARK_Y, 1104, A.SH_MARK_H)   # ▼ + 프리셋 줄(지금 값 빨강)
    # 프리셋 버튼(투명) — 위 그림 위에
    ET.SubElement(models, "imageIdModel", id="75", imageId=str(A.SH_LOWER))
    py = A.SH_MARK_Y + A.SH_PRESET_Y
    for k, (bx0, bx1) in enumerate(A.shift_preset_boxes()):
        act = 400 + A.SH_TARGETS.index(A.SH_PRESETS[k])
        _button(comps, 230 + k, act, 75, L + bx0, py, bx1 - bx0, A.SH_PRESET_H)
    # 변속 알림 목록(옵션 메뉴, 5,000~7,000 다섯 가지)
    lst = ET.SubElement(states, "hmiState", id="101", parentId="100", text="변속 알림 RPM")
    c = ET.SubElement(lst, "components")
    ET.SubElement(c, "label", id="300", model="53")
    for i, rpm in enumerate(A.SH_TARGETS):
        if rpm > 7000: break
        ET.SubElement(c, "button", id=str(301 + i), action=str(400 + i), text=f"{rpm:,} RPM")
    spd = ET.SubElement(states, "hmiState", id="102", parentId="100", text="속도 단위")
    c = ET.SubElement(spd, "components")
    ET.SubElement(c, "button", id="341", action="47", text="km/h")
    ET.SubElement(c, "button", id="342", action="46", text="mph")
    for s in preview:
        states.append(s)
    gp2.shift_layout(comps)   # GP2 배치(사용자 12/26 시안)
    ET.SubElement(models, "imageIdModel", id="76", imageId=str(gp2.S2_GEAR))   # GP2: 기어(가운데 칸)
    for m in models:          # 없앤 그림(시프트 라이트·'RPM' 글자)을 가리키던 모델은 투명으로
        if m.get("id") in ("55", "65"):
            m.set("imageId", str(A.SH_LOWER))
    return _dump(root)


# ------------------------------------------------------------------------------------------- LaunchDeck
def launch(xml_text):
    root = ET.fromstring(xml_text)
    app = root.find("pluginApp")
    main = _state(app, 100)
    opts = main.find("optionComponents")
    _remove(opts, lambda c: c.tag == "button" and c.get("action") in ("41", "42"))
    comps = main.find("components")
    sx, sy, sw, sh = A.L_STATUS_RECT
    _props(_by_id(comps, 201), x=52 + sx, y=10 + sy, w=sw, h=sh)
    _new_image_model(app, 90, A.L_CLEAR)
    for k, (x0, x1, mode) in enumerate(A.L_MODE_BTNS):
        _button(comps, 240 + k, 41 + mode, 90, 52 + x0, 10 + 16, x1 - x0, 44)
    # 최고 기록(작은 금색 숫자 5칸, 한글판 프로그램이 모델 110~114 를 채움)
    bx, by = A.L_BEST
    for k in range(5):
        _new_image_model(app, 110 + k, 57861)
        e = ET.SubElement(comps, "image", id=str(250 + k), model=str(110 + k))
        _props(e, x=52 + bx + k * 34, y=10 + by, w=34, h=50); _image_props(e)
    # 기록 초기화 → 확인 화면(101) → '기록 지우기'(동작 45, 한글판 프로그램) / '취소'
    acts = app.find("actions")
    ET.SubElement(acts, "hmiAction", id="46", target="101")
    comb = ET.SubElement(acts, "combinedAction", id="60")
    ca = ET.SubElement(comb, "actions")
    ET.SubElement(ca, "raAction", id="45")
    ET.SubElement(ca, "hmiAction", id="61", target="100")
    ET.SubElement(acts, "hmiAction", id="62", target="100")
    r0, r1 = A.L_RESET_BTN
    _button(comps, 245, 46, 90, 52 + r0, 10 + 16, r1 - r0, 44)
    states = app.find("hmiStates")
    conf = ET.Element("hmiState", id="101", parentId="100", text="이 구간 기록을 지울까요?")
    cc = ET.SubElement(conf, "components")
    ET.SubElement(cc, "button", id="300", action="60", text="기록 지우기 (최고·최근 3회)")
    ET.SubElement(cc, "button", id="301", action="62", text="취소")
    states.insert(1, conf)
    gp2.launch_layout(app, comps, app.find("models"))   # GP2 배치(사용자 12/26 시안)
    return _dump(root)


# ------------------------------------------------------------------------------------------- EngineCodes
def codes(xml_text):
    root = ET.fromstring(xml_text)
    app = root.find("pluginApp")
    _new_image_model(app, 96, A.E_BG)
    _new_image_model(app, 97, 56701)
    ET.SubElement(app.find("actions"), "hmiAction", id="26", target="101")
    main = _state(app, 101)
    comps = main.find("components")
    bg = ET.Element("image", id="400", model="96"); _props(bg, x=40, y=10, w=A.E_W, h=A.E_H); _image_props(bg)
    comps.insert(0, bg)
    acts = {"엔진 코드 읽기": 23, "다음 쪽": 29, "코드 지우기": 25}
    read = _by_id(comps, 310)
    comps.remove(read)
    for k, (x0, x1, t) in enumerate(A.E_BTNS):
        _button(comps, 410 + k, acts[t], 97, 40 + x0, 10 + 356, x1 - x0, 52)
    # 글자 칸을 GP 줄 안쪽에 맞춤: 상태 줄은 빨간 탭 오른쪽, 코드는 빨간 표시 오른쪽, 설명은 나눔선 오른쪽
    _props(_by_id(comps, 320), x=70, y=18, w=1060, h=56)
    for i in range(4):
        y = 10 + 72 + i * 67
        _props(_by_id(comps, 321 + i), x=40 + 36, y=y, w=290, h=58)
        _props(_by_id(comps, 330 + i), x=40 + 356, y=y, w=740, h=58)
    confirm = _state(app, 102)
    c = confirm.find("components")
    ET.SubElement(c, "button", id="345", action="26", text="취소")
    gp2.codes_layout(app, comps)   # GP2 배치(사용자 12/26 시안)
    return _dump(root)


# ------------------------------------------------------------------------- 설정·확인 화면 덮개
# 실차 12/19: 설정 목록(부모가 있는 상태)을 열면 iDrive 가 목록을 게이지 화면 위에 얹어 그려 칸·글자가 비쳐 겹침
# (옵션 메뉴·화면 버튼 어느 쪽으로 열어도). 앱 바탕은 투명이라 → 큰 그림이 없는 하위 상태마다 맨 앞(맨 뒤에 그림)에
# 화면 전체를 덮는 어두운 그림 하나를 깐다. 게이지 화면(큰 바탕 그림이 있는 상태)은 그대로 투명.
COVER_MODEL, COVER_IMAGE = 9990, 54990


def _big_image(st):
    comps = st.find("components")
    for im in (comps if comps is not None else []):
        if im.tag == "image":
            pr = {q.get("id"): q.get("value") for q in im.iter("property")}
            if int(pr.get("10", "0")) >= 300:
                return True
    return False


def cover_sub_states(xml_text):
    root = ET.fromstring(xml_text)
    app = root.find("pluginApp")
    used = {e.get("id") for e in app.iter() if e.get("id")}
    n = 0
    for st in app.iter("hmiState"):
        if not st.get("parentId") or _big_image(st):
            continue
        comps = st.find("components")
        if comps is None:
            comps = ET.SubElement(st, "components")
        cid = 9900 + n
        while str(cid) in used: cid += 1
        used.add(str(cid))
        im = ET.Element("image", id=str(cid), model=str(COVER_MODEL))
        ET.SubElement(im, "properties")
        _props(im, x=0, y=0, w=1280, h=480)
        _image_props(im)
        comps.insert(0, im)
        n += 1
    if n:
        _new_image_model(app, COVER_MODEL, COVER_IMAGE)
    return _dump(root)


def _with_cover(fn):
    return lambda xml_text: cover_sub_states(fn(xml_text))


# 실차 12/19 14:35 (gauge-v15): iDrive ID6 는 하위 목록 상태를 화면 오른쪽 칸(x≈880~)에 띄우고 앞 화면은 그대로 둔다.
# 덮개 그림은 그 칸 안에 목록보다 위로 그려져 목록이 가려지고 검은 상자만 보였음 → 덮개는 쓰지 않음(cover_sub_states 는 남겨 둠).
BUILDERS = {"BoostDeck": boost, "ShiftDeck": shift, "LaunchDeck": launch, "EngineCodes": codes}
