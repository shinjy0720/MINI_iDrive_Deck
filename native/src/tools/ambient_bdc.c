/* ambient-bdc-qnx — MINI 엠비언트 조명 조사용, 헤드유닛에서 도는 읽기 전용 도구(MINIAmbient 패키지에 들어감).
 *
 * 설치 앱의 'BDC·헤드유닛 읽기'가 폰·노트북에서 차 게이트웨이(HSFZ 6801)에 닿지 못할 때(MINI 실차 12/20) 앱이 SSH 로 이 도구를 돌린다.
 * 헤드유닛의 MOST 진단 통로(FBlock 06 inst F0 fkt 050, routine 0F0B — 게이지 수집기가 엔진 값을 읽는 그 길, src/most 는
 * ID6 Apps(MIT) 코드)로 UDS 22 ReadDataByIdentifier 만 보낸다. 아무것도 쓰지 않는다.
 *
 *   ambient-bdc-qnx                       기본 목록(BDC 40: 식별·3000-3FFF 코딩·D000-DFFF 상태, 헤드유닛 63: 식별·3000-3FFF)
 *   ambient-bdc-qnx 40 3000 3fff [..]     <제어기> <처음> <끝> (16진) 묶음을 여럿
 *
 * 출력(표준 출력, 한 줄씩): "40 3000 (12): 01 02 ..", "40 3001 refused 33", "range ..", "… N asked", 끝에 "bdc read: done".
 * 7f 22 31(그런 번호 없음)은 적지 않는다. 한 제어기가 12번 연속 답이 없으면 그 범위 나머지는 건너뛴다. 전체 45분 넘으면 멈춘다. */
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <time.h>
#include "most_link.h"

static void out(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
static void out(const char *fmt, ...)
{
    char b[1600];
    int k;
    va_list ap;
    va_start(ap, fmt);
    k = vsnprintf(b, sizeof b - 1, fmt, ap);
    va_end(ap);
    if (k < 0) return;
    if (k > (int)sizeof b - 2) k = (int)sizeof b - 2;
    b[k++] = '\n';
    write(1, b, (size_t)k);
}

static unsigned now_s(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (unsigned)t.tv_sec;
}

struct range { unsigned ecu, from, to; };
static const struct range defaults[] = {
    { 0x40, 0xF190, 0xF190 }, { 0x40, 0xF150, 0xF150 }, { 0x40, 0xF18C, 0xF18C }, { 0x40, 0xF100, 0xF101 },
    { 0x40, 0x3000, 0x3FFF },   /* BDC 코딩(엠비언트 색 표가 있을 곳) */
    { 0x40, 0xD000, 0xDFFF },   /* BDC 상태(지금 쓰는 색?) */
    { 0x63, 0xF190, 0xF190 }, { 0x63, 0xF150, 0xF150 },
    { 0x63, 0x3000, 0x3FFF },   /* 헤드유닛 코딩(메뉴·모드 연결) */
};

int main(int argc, char **argv)
{
    struct range rs[32];
    unsigned rn = 0, i, asked = 0, answered = 0, t0 = now_s();
    static uint8_t resp[MOST_INNER_MAX];
    enum most_open_rc orc;
    for (i = 1; i + 2 < (unsigned)argc && rn < 32; i += 3) {
        rs[rn].ecu = (unsigned)strtoul(argv[i], 0, 16);
        rs[rn].from = (unsigned)strtoul(argv[i + 1], 0, 16);
        rs[rn].to = (unsigned)strtoul(argv[i + 2], 0, 16);
        if (rs[rn].ecu <= 0xFF && rs[rn].from <= rs[rn].to && rs[rn].to <= 0xFFFF) rn++;
    }
    if (!rn)
        for (i = 0; i < sizeof defaults / sizeof defaults[0]; i++) rs[rn++] = defaults[i];
    out("bdc read: start (ambient-bdc-qnx, MOST tunnel 06.f0, UDS 22 only, read only)");
    orc = most_open(5000);
    if (orc != MOST_UP) {
        out("bdc read: the MOST tunnel did not open (%s)",
            orc == MOST_NO_LIBRARY ? "no DSI library" : orc == MOST_NO_TARGET ? "no diagnosis tunnel on this car's MOST" : "no MOST server");
        most_close();
        out("bdc read: done");
        return 1;
    }
    out("bdc read: tunnel open");
    for (i = 0; i < rn; i++) {
        unsigned did, silent = 0, stop = 0;
        out("range %02x %04x-%04x", rs[i].ecu, rs[i].from, rs[i].to);
        for (did = rs[i].from; did <= rs[i].to && !stop; did++) {
            uint8_t rq[3] = { 0x22, (uint8_t)(did >> 8), (uint8_t)did };
            size_t len = 0;
            enum most_rc r = most_request_wait((uint8_t)rs[i].ecu, rq, 3, resp, sizeof resp, &len, 700);
            asked++;
            if (r == MOST_REPLY && len >= 3 && resp[0] == 0x62) {
                char hx[1550];
                size_t k, o = 0;
                answered++, silent = 0;
                for (k = 3; k < len && o + 4 < sizeof hx; k++) o += (size_t)snprintf(hx + o, sizeof hx - o, "%02x ", resp[k]);
                hx[o] = 0;
                out("%02x %04x (%u): %s", rs[i].ecu, did, (unsigned)(len - 3), hx);
            } else if (r == MOST_REPLY && len >= 3 && resp[0] == 0x7F) {
                silent = 0;
                if (resp[2] != 0x31) out("%02x %04x refused %02x", rs[i].ecu, did, resp[2]);
            } else if (r == MOST_TIMEOUT) {
                if (++silent >= 12) {
                    out("%02x silent from %04x: rest of the range skipped", rs[i].ecu, did - 11);
                    stop = 1;
                }
            } else if (r == MOST_NOROUTE) {
                silent = 0;
                if (++asked && (asked & 63) == 0) out("%02x %04x: the tunnel refused the request", rs[i].ecu, did);
            } else if (r == MOST_CLOSED) {
                out("bdc read: the tunnel closed");
                i = rn;
                stop = 1;
            }
            if ((asked & 255) == 0) out("… %u asked, %u answered, %u s", asked, answered, now_s() - t0);
            if (now_s() - t0 > 45 * 60) {
                out("bdc read: 45 min: stopped");
                i = rn;
                stop = 1;
            }
        }
    }
    out("bdc read: %u asked, %u answered, %u s", asked, answered, now_s() - t0);
    most_close();
    out("bdc read: done");
    return 0;
}
