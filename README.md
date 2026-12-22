**한국어** · [English](README.en.md)

# MINI iDrive Deck

BMW/MINI NBT Evo iDrive 센터 화면용 게이지 앱(ID6 Apps)의 **MINI GP 스타일 한글판** 빌드와 릴리스.
설치는 [MINI Custom App Installer](https://github.com/shinjy0720/MINI-Custom-App-Installer) 앱의 'iDrive 게이지' 탭에서 합니다(이 레포의 `gauge-*` 릴리스를 받음).

- **지금 릴리스: gauge-v45** (2026-12-22) · 원작 ID6 Apps v0.7.20 바탕

## 들어 있는 앱 (게이지 4종 + 엠비언트)
- 실시간 게이지 (BoostDeck)
- 변속 게이지 (ShiftDeck)
- 런치/가속 타이머 (LaunchDeck)
- 엔진 고장 코드 (EngineCodes)
- 엠비언트 조명 (MINIAmbient) — gauge-v33 부터, 우리가 새로 만든 플러그인(아래)

화면 바탕과 칸 안은 투명이라 iDrive 테마 바탕이 그대로 비칩니다(테마 하나) — 릴리스 파일 `MINI-iDrive-Gauges-KO.zip`.
`MINI-iDrive-ID6Apps-EN.zip` 은 원작 전체(영문, 무변경).

## 화면 (gauge-v17, 값은 예시 — 바탕·칸 투명이라 iDrive 테마 바탕이 비침)

| 화면 | |
|---|---|
| 실시간 게이지 — 막대 | ![](docs/screenshots/boost-bars.png) |
| 실시간 게이지 — 원형 | ![](docs/screenshots/boost-dials.png) |
| 변속 게이지 | ![](docs/screenshots/shift.png) |
| 변속 게이지 — 변속 알림 | ![](docs/screenshots/shift-alert.png) |
| 런치/가속 타이머 — 준비 | ![](docs/screenshots/launch-ready.png) |
| 런치/가속 타이머 — 신기록 | ![](docs/screenshots/launch-best.png) |
| 엔진 고장 코드 | ![](docs/screenshots/codes.png) |
| 엠비언트 조명 (gauge-v35) | ![](docs/screenshots/ambient.png) |

사진은 `tools/gauge/preview.py` 가 릴리스 패키지의 실제 화면 XML·그림으로 만든 것(제목줄·글자는 iDrive 를 흉내 냄).

## 엠비언트 조명 (MINIAmbient)
F56 LCI(2021~) 엠비언트 12색 — **라운지 6색(MID·GREEN)** 과 **스포츠 6색(SPORT)**, 천장 토글로 고름 — 의 토글 칸마다 RGB 를 고르는 화면.

- 위: 라운지 / 스포츠 묶음. 오른쪽 위에 지금 고른 칸("라운지 · 천장 토글 1번째 색").
- 왼쪽: 가운데 원형 디스플레이 링 미리보기 + 색상 코드(HEX)·RGB 숫자.
- 오른쪽: 빨강·초록·파랑 — **−5 · − · + · +5**(1씩·5씩, 컨트롤러·터치), 막대는 지금 값을 보여 줌. gauge-v48 에서 막대 터치(투명 버튼 156개)를 뺌 — 한 화면 버튼 수 한도를 넘어 그 뒤 버튼이 전부 안 눌렸음(12/22 실차).
- 아래: 이 묶음의 토글 1~6번 칸(순정 색), '원래대로'(이 칸 순정 색으로), '적용'.
- 고른 색이 링·선택된 묶음 버튼·'적용'·제목 줄 색이 됨(밝은 색이면 글자 검게). iDrive 는 실행 중 그림을 못 그려서 색 그림은 채널 4단계 64색으로 미리 그림(그림 묶음은 800 kB 아래여야 실차에서 나옴, gauge-v40) — 가장 가까운 색으로 보이고, 숫자는 정확한 값.
- 조사 도구 `ambient-bdc-qnx`(같은 패키지, 읽기만): 설치 앱의 'BDC·헤드유닛 읽기'와 '천장 토글 시험'이 헤드유닛에서 돌림 — 헤드유닛 MOST 진단 통로로 BDC 코딩을 UDS 22 로 읽거나(`ambient-bdc-qnx`), MOST C0.0A 값 변화를 기록(`ambient-bdc-qnx watch`). 코드 `native/src/tools/ambient_bdc.c`, 통로 `native/src/most/`(ID6 Apps, MIT).
- 저장: `/var/opt/hmi/data/ID5/MINIAmbient.prefs` (다음에 열어도 그대로).

**지금 상태 (12/22)**
- '적용'은 아직 차 조명에 쓰지 않음: `/var/opt/hmi/data/ID5/MINIAmbient.apply` 요청 파일만 남김.
- **BDC 색 표 위치 확인**(F56 BDC, CAFD 000017BE v083·085 — 사용자 실차 코딩과 [OpenCAFDMap](https://github.com/shamair28/OpenCAFDMap)(MIT) 이름 표로 맞춤):
  - `AMBIENTE_MODUS` = 3070 바이트 107 (출고 06 RGB mit Toggle → 07 RGB Layering mit Toggel 이면 표의 RGB 로 토글)
  - 3076 LciMasterColor = 토글 칸 12개의 RGB: 칸 1~10 은 `(n−1)×21` 부터 GROUP_0, LAYER_1~6 (각 3바이트), 칸 11·12 는 GROUP_0 210·216, LAYER_1 228·240
  - BimmerUtility 로 MODUS 05 + 9번 칸 RGB 를 넣어 실제로 색이 바뀌는 것 확인
- gauge-v45: 조사 도구가 3070~3076 을 먼저 읽음 — 헤드유닛 MOST 진단 통로로 BDC 가 읽히는지 확인 중.

**다음 단계**
1. 설치 앱 'BDC·헤드유닛 읽기'로 3070·3076 이 헤드유닛에서 읽히는지 확인.
2. 읽히면 '적용' = 원래 값 백업 → 고른 12칸 RGB + MODUS 07 쓰기 → 다시 읽어 확인, '원래대로' = 백업 쓰기. 어댑터 없이 iDrive 화면에서.
3. 화면을 라운지·스포츠 묶음 대신 토글 칸 1~12 로(07 에서 몇 칸을 도는지 실차 확인 뒤).

구성: `tools/ambient/ambient_layout.py`(배치·그림 번호), `ambient_art.py`(그림 → `MINIAmbient_Pics.zip`, 로컬에서 돌려 커밋), `ambient_app.py`(manifest·화면 XML, CI), `native/src/plugins/ambient.cpp`(프로그램).

## 구성
- `tools/gauge/build.py` — 원작 릴리스 zip 들을 받아 패키지를 만듦(CI)
- `tools/gauge/gp_xml.py` — 화면 XML 을 MINI 용으로 바꿈(화면 버튼, MINI 게이지 목록, 설정 정리)
- `tools/gauge/gp_art.py` — GP 이미지 생성(로컬에서 돌려 `tools/gauge/art/` 에 커밋)
- `tools/gauge/translations.json` — 화면 글자 한글
- `tools/gauge/check.py` — 만든 패키지 점검(동작·모델·그림 번호, 이미지 크기, 한글판 프로그램 포함) — CI 에서 릴리스 전에
- `tools/gauge/preview.py` — 화면 사진(README) 만들기
- `native/` — 한글판 게이지 프로그램(원작 소스를 고쳐 clang 으로 빌드, `native/README.md`)
- `.github/workflows/gauge-release.yml` — 수동 실행, 태그 `gauge-v<번호>`. PR 이면 빌드·검사만(릴리스 없음) — 초록이면 합침
- `tools/preflight.sh` — 로컬 사전 점검(native 빌드, 원작을 받을 수 있으면 패키지 빌드·검사)

## 크레딧
원작: [ID6 Apps](https://github.com/inotbarnacle/ID6_apps_prerelease) (inotbarnacle), MIT. 네 앱의 프로그램(.so)은 원작 소스를 고쳐 다시 빌드하고(`native/`),
진단 작업 프로그램(-qnx)은 원작 그대로 씁니다.
BDC 코딩 항목 이름·위치: OpenCAFDMap(shamair28, MIT)의 사실만 참고 — BMW CAFD 파일·내용은 레포에 넣지 않습니다.
