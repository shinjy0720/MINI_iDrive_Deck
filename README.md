# MINI iDrive Deck

BMW/MINI NBT Evo iDrive 센터 화면용 게이지 앱(ID6 Apps)의 **MINI GP 스타일 한글판** 빌드와 릴리스.
설치는 [MINI Custom App Installer](https://github.com/shinjy0720/MINI-Custom-App-Installer) 앱의 'iDrive 게이지' 탭에서 합니다(이 레포의 `gauge-*` 릴리스를 받음).

## 들어 있는 앱 (4종)
- 실시간 게이지 (BoostDeck)
- 변속 게이지 (ShiftDeck)
- 런치/가속 타이머 (LaunchDeck)
- 엔진 고장 코드 (EngineCodes)

테마는 화이트(실버) / 블랙(카본) 두 가지 — 릴리스 파일 `MINI-iDrive-Gauges-KO.zip`(화이트), `MINI-iDrive-Gauges-KO-Black.zip`(블랙).
`MINI-iDrive-ID6Apps-EN.zip` 은 원작 전체(영문, 무변경).

## 화면 (gauge-v13, 값은 예시 — 앱 바탕은 투명이라 iDrive 테마 바탕이 보임)

| | 화이트 | 블랙 |
|---|---|---|
| 실시간 게이지 — 막대 | ![](docs/screenshots/white-boost-bars.png) | ![](docs/screenshots/black-boost-bars.png) |
| 실시간 게이지 — 원형 | ![](docs/screenshots/white-boost-dials.png) | ![](docs/screenshots/black-boost-dials.png) |
| 변속 게이지 | ![](docs/screenshots/white-shift.png) | ![](docs/screenshots/black-shift.png) |
| 변속 게이지 — 변속 알림 | ![](docs/screenshots/white-shift-alert.png) | ![](docs/screenshots/black-shift-alert.png) |
| 런치/가속 타이머 — 준비 | ![](docs/screenshots/white-launch-ready.png) | ![](docs/screenshots/black-launch-ready.png) |
| 런치/가속 타이머 — 신기록 | ![](docs/screenshots/white-launch-best.png) | ![](docs/screenshots/black-launch-best.png) |
| 엔진 고장 코드 | ![](docs/screenshots/white-codes.png) | ![](docs/screenshots/black-codes.png) |

사진은 `tools/gauge/preview.py` 가 릴리스 패키지의 실제 화면 XML·그림으로 만든 것(제목줄·글자는 iDrive 를 흉내 냄).

## 구성
- `tools/gauge/build.py` — 원작 릴리스 zip 들을 받아 패키지를 만듦(CI)
- `tools/gauge/gp_xml.py` — 화면 XML 을 MINI 용으로 바꿈(화면 버튼, MINI 게이지 목록, 설정 정리)
- `tools/gauge/gp_art.py` — GP 이미지 생성(로컬에서 돌려 `tools/gauge/art/` 에 커밋)
- `tools/gauge/translations.json` — 화면 글자 한글
- `tools/gauge/check.py` — 만든 패키지 점검(동작·모델·그림 번호, 이미지 크기, 한글판 프로그램 포함) — CI 에서 릴리스 전에
- `tools/gauge/preview.py` — 화면 사진(README) 만들기
- `native/` — 한글판 게이지 프로그램(원작 소스를 고쳐 clang 으로 빌드, `native/README.md`)
- `.github/workflows/gauge-release.yml` — 수동 실행, 태그 `gauge-v<번호>`

## 크레딧
원작: [ID6 Apps](https://github.com/inotbarnacle/ID6_apps_prerelease) (inotbarnacle), MIT. 네 앱의 프로그램(.so)은 원작 소스를 고쳐 다시 빌드하고(`native/`),
진단 작업 프로그램(-qnx)은 원작 그대로 씁니다.
