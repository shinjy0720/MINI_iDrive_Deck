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

## 구성
- `tools/gauge/build.py` — 원작 릴리스 zip 들을 받아 패키지를 만듦(CI)
- `tools/gauge/gp_xml.py` — 화면 XML 을 MINI 용으로 바꿈(화면 버튼, MINI 게이지 목록, 설정 정리)
- `tools/gauge/gp_art.py` — GP 이미지 생성(로컬에서 돌려 `tools/gauge/art/` 에 커밋)
- `tools/gauge/translations.json` — 화면 글자 한글
- `.github/workflows/gauge-release.yml` — 수동 실행, 태그 `gauge-v<번호>`

## 크레딧
원작: [ID6 Apps](https://github.com/inotbarnacle/ID6_apps_prerelease) (inotbarnacle), MIT. 프로그램(.so)과 작업 프로그램은 원작 그대로이며,
이 레포는 화면 XML·이미지와 설치 기본값만 바꿉니다.
