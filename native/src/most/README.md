# src/most — MOST 진단 통로 (ID6 Apps, MIT)

`inotbarnacle/ID6_apps_prerelease` 의 `source/native/src/common/most/` 그대로(라이선스: `../../LICENSE-ID6Apps`, MIT).
바꾼 것: 로그를 `fprintf(stderr)` 대신 `write(2)` 로(QNX stdio 선언 없이 빌드하려고), DSI 라이브러리를 못 찾을 때 메시지만.
쓰는 곳: `src/tools/ambient_bdc.c`(ambient-bdc-qnx, 엠비언트 조사용 읽기 전용 도구).
