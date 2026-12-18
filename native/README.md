# 한글판 게이지 프로그램

원작 ID6 Apps(MIT, `LICENSE-ID6Apps`) 의 네 앱 소스를 고쳐 QNX SDK 없이 빌드합니다(`build.sh`, clang + ld.lld).

바꾼 것
- `src/common/ko_text.h`: 글자를 유니코드로 보냄(프레임워크의 `updateModel(unsigned, const wchar_t*)` 를 실행 중에 찾아 씀).
  없거나 `/var/opt/hmi/data/ID5/MINIDeck.english` 가 있으면 원작처럼 영어.
- 실시간 게이지: 칸 이름을 그림(59000 + 신호*2)으로, 설정·게이지 구성·경고 글자 한글, 차 강조색 팔레트 대신 GP 한 벌.
- 변속 게이지: '변속 알림: N RPM' 한글.
- 런치/가속 타이머: 최고 기록 표시(모델 110~114), 기록 초기화(동작 45).
- 엔진 고장 코드: 상태 줄·안내 한글, 고장 설명 한글(`dme_descriptions_ko.h`).

`qnx/` 는 QNX 6.5 ARM libc 의 필요한 선언만(값은 원작 v0.7.20 .so 의 기계어에서 확인).
