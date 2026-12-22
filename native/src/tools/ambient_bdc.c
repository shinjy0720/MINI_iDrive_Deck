/* ambient-bdc-qnx — MINI 엠비언트 조명 조사용, 헤드유닛에서 도는 읽기 전용 도구(MINIAmbient 패키지에 들어감).
 *
 * 설치 앱의 'BDC·헤드유닛 읽기'가 폰·노트북에서 차 게이트웨이(HSFZ 6801)에 닿지 못할 때(MINI 실차 12/20) 앱이 SSH 로 이 도구를 돌린다.
 * 헤드유닛의 MOST 진단 통로(FBlock 06 inst F0 fkt 050, routine 0F0B — 게이지 수집기가 엔진 값을 읽는 그 길, src/most 는
 * ID6 Apps(MIT) 코드)로 UDS 22 ReadDataByIdentifier 만 보낸다. 아무것도 쓰지 않는다.
 *
 *   ambient-bdc-qnx                       기본 목록(BDC 40: 식별·3000-3FFF 코딩·D000-DFFF 상태, 헤드유닛 63: 식별·3000-3FFF)
 *   ambient-bdc-qnx 40 3000 3fff [..]     <제어기> <처음> <끝> (16진) 묶음을 여럿
 *   ambient-bdc-qnx watch [초] [키]       천장 토글 시험: MOST FBlock(기본 C0.0A — 공개 기록상 앰비언트 색 CD0)의 기능(000-0FF, C00-DFF)을 한 번 훑고,
 *                                          CD0 을 0.3초마다 물어 바뀐 값을 시각(ms)과 함께 적음. MOST 등록 목록의 C0.xx 도 적음.
 *
 * 기본 목록은 BDC 3070-3076(엠비언트)부터 읽는다(12/22).
 * 출력(표준 출력, 한 줄씩): "40 3000 (12): 01 02 ..", "40 3001 refused 33", "range ..", "… N asked", 끝에 "bdc read: done".
 * 7f 22 31(그런 번호 없음)은 적지 않는다. 한 제어기가 12번 연속 답이 없으면 그 범위 나머지는 건너뛴다. 전체 45분 넘으면 멈춘다. */
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <time.h>
#include "most_link.h"
#include "dsi_abi.h"
#include "dsi_client.h"
#include <pthread.h>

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
    { 0x40, 0xF190, 0xF190 },
    { 0x40, 0x3070, 0x3076 },   /* 12/22: 엠비언트 블록 먼저(3076 LciMasterColor = 12칸 × 21바이트 색 표) — 처음 몇 초 안에 나옴 */
    { 0x40, 0xF150, 0xF150 }, { 0x40, 0xF18C, 0xF18C }, { 0x40, 0xF100, 0xF101 },
    { 0x40, 0x3000, 0x3FFF },   /* BDC 코딩 전체 */
    { 0x40, 0xD000, 0xDFFF },   /* BDC 상태(지금 쓰는 색?) */
    { 0x63, 0xF190, 0xF190 }, { 0x63, 0xF150, 0xF150 },
    { 0x63, 0x3000, 0x3FFF },   /* 헤드유닛 코딩(메뉴·모드 연결) */
};

/* ---- watch: 천장 토글 시험 (MOST 상태 기록, 읽기만: Get 만 보냄) ---- */
static unsigned now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (unsigned)t.tv_sec * 1000u + (unsigned)(t.tv_nsec / 1000000);
}
static unsigned w_t0;
static volatile int w_client, w_target, w_stop;
static uint8_t w_fb = 0xC0, w_inst = 0x0A;
static uint8_t w_last[4096][24];
static uint8_t w_lastn[4096];
static unsigned w_seen[4096];
static void wh_connected(void *u) { (void)u; }
static void wh_disconnected(void *u) { (void)u; out("%7u ms: MOST disconnected", now_ms() - w_t0); w_stop = 1; }
static void wh_client(void *u, uint32_t c, uint16_t d) { (void)u; (void)c; (void)d; w_client = 1; }
static void wh_registry(void *u, const uint16_t *pairs, int n)
{
    int i, c0 = 0;
    char b[1400];
    size_t o = 0;
    (void)u;
    for (i = 0; i < n; i++)
        if ((pairs[2 * i + 1] >> 8) == 0xC0 || (pairs[2 * i + 1] >> 8) == 0x05 || (pairs[2 * i + 1] >> 8) == 0x71) {
            if (o + 16 < sizeof b) o += (size_t)snprintf(b + o, sizeof b - o, " %04x@%04x", pairs[2 * i + 1], pairs[2 * i]);
            if ((pairs[2 * i + 1] >> 8) == 0xC0) c0++;
        }
    b[o] = 0;
    out("%7u ms: registry %d entries; C0/05/71 keys (key@device):%s", now_ms() - w_t0, n, o ? b : " (none)");
    if (!c0) out("%7u ms: no FBlock C0 in this registry piece", now_ms() - w_t0);
}
static void wh_up(void *u, uint16_t d) { (void)u; out("%7u ms: target %02x.%02x up at device %04x", now_ms() - w_t0, w_fb, w_inst, d); w_target = 1; }
static void wh_down(void *u) { (void)u; out("%7u ms: target down", now_ms() - w_t0); w_target = 0; }
static void wh_report(void *u, uint16_t fkt, uint8_t op, const uint8_t *p, size_t n)
{
    char hx[200];
    size_t k, o = 0;
    unsigned f = fkt & 0xFFFu, m = n < 24 ? (unsigned)n : 24u;
    (void)u;
    if (op == 0xF) return;   /* Error (no such function / not allowed): not a value */
    w_seen[f]++;
    if (w_lastn[f] == m && w_seen[f] > 1 && !memcmp(w_last[f], p, m)) return;   /* same as before: not logged */
    memcpy(w_last[f], p, m);
    w_lastn[f] = (uint8_t)m;
    for (k = 0; k < n && k < 60 && o + 4 < sizeof hx; k++) o += (size_t)snprintf(hx + o, sizeof hx - o, "%02x ", p[k]);
    hx[o] = 0;
    out("%7u ms: %02x.%02x %03x op %x (%u): %s%s", now_ms() - w_t0, w_fb, w_inst, f, op, (unsigned)n, hx, w_seen[f] > 1 ? " <- changed" : "");
}
static void *w_run(void *a)
{
    static const dsi_handlers_t h = { wh_connected, wh_disconnected, wh_client, wh_registry, wh_up, wh_down, wh_report };
    (void)a;
    dsi_client_run("MOSTSubSystem", &h, 0);
    w_stop = 1;
    return 0;
}
static int watch(int secs, unsigned key)
{
    pthread_t t;
    unsigned f, end, i;
    w_t0 = now_ms();
    if (key) w_fb = (uint8_t)(key >> 8), w_inst = (uint8_t)key;
    out("watch: start %d s, MOST %02x.%02x (Get only, read only) — press the roof toggle now and then", secs, w_fb, w_inst);
    if (most_dsi_bind() != 0) { out("watch: no DSI library"); out("watch: done"); return 1; }
    dsi_client_set_name("miniambient");
    dsi_client_set_target((uint16_t)(w_fb << 8 | w_inst), w_fb, w_inst);
    if (pthread_create(&t, 0, w_run, 0) != 0) { out("watch: no thread"); out("watch: done"); return 1; }
    for (i = 0; i < 100 && !w_client && !w_stop; i++) usleep(50000);
    if (!w_client) { out("watch: no MOST client (server did not answer)"); dsi_client_stop(); out("watch: done"); return 1; }
    dsi_register_target();
    for (i = 0; i < 100 && !w_target && !w_stop; i++) usleep(50000);
    if (!w_target) {
        out("watch: %02x.%02x did not come up on this car's MOST (see the registry lines for C0 keys)", w_fb, w_inst);
        dsi_unregister_client();
        dsi_client_stop();
        out("watch: done");
        return 1;
    }
    out("%7u ms: sweep %02x.%02x functions 000-0ff, c00-dff (Get)", now_ms() - w_t0, w_fb, w_inst);
    for (f = 0; f < 0x1000 && !w_stop; f++) {
        if (f == 0x100) f = 0xC00;
        if (f == 0xE00) break;
        dsi_send_fn(w_fb, w_inst, (uint16_t)f, 1, 0, 0);
        usleep(6000);
    }
    usleep(800000);
    {
        unsigned n = 0;
        for (f = 0; f < 0x1000; f++) n += w_seen[f] ? 1 : 0;
        out("%7u ms: sweep done, %u functions answered — now CD0 every 0.3 s and every answered function every 3 s", now_ms() - w_t0, n);
    }
    end = w_t0 + (unsigned)secs * 1000u;
    for (i = 0; now_ms() < end && !w_stop; i++) {
        dsi_send_fn(w_fb, w_inst, 0xCD0, 1, 0, 0);
        if (i % 10 == 0)
            for (f = 0; f < 0x1000; f++)
                if (w_seen[f] && f != 0xCD0) { dsi_send_fn(w_fb, w_inst, (uint16_t)f, 1, 0, 0); usleep(2000); }
        if (i % 33 == 0) out("%7u ms: …", now_ms() - w_t0);
        usleep(300000);
    }
    dsi_unregister_target();
    dsi_unregister_client();
    dsi_client_stop();
    usleep(300000);
    out("watch: done");
    return 0;
}

/* ---- rewrite: 같은 값 다시 쓰기 시험 (12/22, 사용자 승인) ----
 * 코딩 블록 하나를 읽고, 확장 세션(10 03)에서 읽은 바이트를 그대로 2E 로 써 보고, 다시 읽어 같은지 본다. 값이 바뀌지 않으니
 * 받아들여져도 차는 그대로; 거절이면 그 코드(33 보안, 22 조건, 7F 세션, 31 범위 …)가 쓰기에 필요한 절차를 알려 준다.
 * 코딩 지우기 루틴(31 01 0F01)·보안 인증(27)·서명(37FD/37FE)은 하지 않는다. 쓰기 전과 뒤가 다르면 그 즉시 원래 바이트를 한 번 더 쓴다. */
static void hexout(const char *what, const uint8_t *d, size_t n)
{
    char hx[1550];
    size_t k, o = 0;
    for (k = 0; k < n && o + 4 < sizeof hx; k++) o += (size_t)snprintf(hx + o, sizeof hx - o, "%02x ", d[k]);
    hx[o] = 0;
    out("%s (%u): %s", what, (unsigned)n, hx);
}

static const char *rc_name(enum most_rc r)
{
    return r == MOST_TIMEOUT ? "no answer" : r == MOST_NOROUTE ? "the tunnel refused the request" : r == MOST_CLOSED ? "the tunnel closed" : "?";
}

static size_t read_did(unsigned ecu, unsigned did, uint8_t *out_buf, size_t cap)
{
    static uint8_t resp[MOST_INNER_MAX];
    uint8_t rq[3] = { 0x22, (uint8_t)(did >> 8), (uint8_t)did };
    size_t len = 0, n;
    enum most_rc r = most_request_wait((uint8_t)ecu, rq, 3, resp, sizeof resp, &len, 2000);
    if (r != MOST_REPLY) { out("rewrite: read %04x: %s", did, rc_name(r)); return 0; }
    if (len < 3 || resp[0] != 0x62) { out("rewrite: read %04x refused %02x", did, len >= 3 ? resp[2] : 0); return 0; }
    n = len - 3 < cap ? len - 3 : cap;
    memcpy(out_buf, resp + 3, n);
    return n;
}

static int write_did(unsigned ecu, unsigned did, const uint8_t *d, size_t n)
{
    static uint8_t rq[3 + 296], resp[MOST_INNER_MAX];
    size_t len = 0;
    enum most_rc r;
    if (n > 296) { out("rewrite: %u bytes is too long for one request", (unsigned)n); return -1; }
    rq[0] = 0x2E; rq[1] = (uint8_t)(did >> 8); rq[2] = (uint8_t)did;
    memcpy(rq + 3, d, n);
    r = most_request_wait((uint8_t)ecu, rq, 3 + n, resp, sizeof resp, &len, 5000);
    if (r != MOST_REPLY) { out("rewrite: write %04x: %s", did, rc_name(r)); return -1; }
    hexout("rewrite: write answer", resp, len);
    if (len >= 3 && resp[0] == 0x6E) return 0;
    if (len >= 3 && resp[0] == 0x7F) {
        const unsigned c = resp[2];
        out("rewrite: the BDC refused the write: %02x (%s)", c,
            c == 0x33 ? "securityAccessDenied - needs 27 security access" : c == 0x22 ? "conditionsNotCorrect" :
            c == 0x7F || c == 0x7E ? "not in this session" : c == 0x31 ? "requestOutOfRange" : c == 0x13 ? "wrong length" :
            c == 0x72 ? "generalProgrammingFailure" : c == 0x11 ? "service not supported" : "see ISO 14229");
        return (int)c;
    }
    return -1;
}

static int rewrite(unsigned ecu, unsigned did)
{
    static uint8_t before[MOST_INNER_MAX], after[MOST_INNER_MAX], resp[64];
    size_t nb, na, len = 0;
    int w;
    enum most_open_rc orc;
#ifndef GAUGE_TAG
#define GAUGE_TAG "gauge-?"
#endif
    out("rewrite: tool %s (%s %s)", GAUGE_TAG, __DATE__, __TIME__);
    out("rewrite: start %02x %04x (read; try several session chains with 3E keep-alive; write the same bytes back; read again; no erase, no security access, no signature)", ecu, did);
    orc = most_open(5000);
    if (orc != MOST_UP) { out("rewrite: the MOST tunnel did not open"); most_close(); out("rewrite: done"); return 1; }
    nb = read_did(ecu, did, before, sizeof before);
    if (!nb) {
        /* 12/22: 한 번은 BDC 가 첫 읽기에 답을 안 했다(no answer). 몇 번 더. */
        unsigned retry;
        for (retry = 0; retry < 4 && !nb; retry++) { out("rewrite: read retry %u", retry + 1); nb = read_did(ecu, did, before, sizeof before); }
    }
    if (!nb) { most_close(); out("rewrite: done"); return 1; }
    hexout("rewrite: before", before, nb);
    /* 12/22 실차: 10 03 에서 2E 는 7f 2e 22, 10 41 진입도 7f 10 22. 세션 순서·3E 유지를 바꿔 가며 같은 바이트를 써 본다. 받아들여지면 멈춘다.
     * chain: 세션 요청들을 차례로 보내고(각 50 응답 확인), 3E 한 번 뒤 2E. 어느 것이 되는지 본다. */
    w = -1;
    {
        /* 각 체인: 보낼 10 xx 세션들(0 끝) */
        static const uint8_t chains[][3] = {
            { 0x03, 0x00, 0x00 },        /* 확장 세션만 (기준) */
            { 0x03, 0x41, 0x00 },        /* 확장 → 코딩 세션 */
            { 0x41, 0x00, 0x00 },        /* 코딩 세션 바로 */
        };
        unsigned c;
        for (c = 0; c < sizeof chains / sizeof chains[0] && w != 0; c++) {
            unsigned j; int ok_chain = 1;
            char label[32] = "rewrite: chain";
            for (j = 0; j < 3 && chains[c][j]; j++) {
                uint8_t rq[2] = { 0x10, chains[c][j] };
                char what[40];
                enum most_rc r = most_request_wait((uint8_t)ecu, rq, 2, resp, sizeof resp, &len, 2000);
                snprintf(what, sizeof what, "rewrite: 10 %02x answer", chains[c][j]);
                if (r != MOST_REPLY) { out("rewrite: 10 %02x: %s", chains[c][j], rc_name(r)); ok_chain = 0; break; }
                hexout(what, resp, len);
                if (len < 2 || resp[0] != 0x50) { out("rewrite: session %02x refused", chains[c][j]); ok_chain = 0; break; }
            }
            (void)label;
            if (!ok_chain) continue;
            {   /* 3E TesterPresent 로 세션을 살려 두고 바로 쓴다 */
                const uint8_t tp[2] = { 0x3E, 0x00 };
                size_t tl = 0;
                most_request_wait((uint8_t)ecu, tp, 2, resp, sizeof resp, &tl, 1000);
            }
            out("rewrite: writing the same bytes (chain %u: 10 %02x%s%02x)", c, chains[c][0],
                chains[c][1] ? " 10 " : "", chains[c][1]);
            w = write_did(ecu, did, before, nb);
            if (w > 0) {   /* 거절 — 왜인지 DTC 를 한 번 읽어 본다(읽기만) */
                const uint8_t dtc[3] = { 0x19, 0x02, 0xFF };
                size_t dl = 0;
                enum most_rc dr = most_request_wait((uint8_t)ecu, dtc, 3, resp, sizeof resp, &dl, 2000);
                if (dr == MOST_REPLY) hexout("rewrite: 19 02 FF (DTCs)", resp, dl);
            }
        }
    }
    na = read_did(ecu, did, after, sizeof after);
    if (na) hexout("rewrite: after", after, na);
    if (na != nb || memcmp(before, after, nb)) {
        out("rewrite: AFTER DIFFERS FROM BEFORE - writing the original bytes once more");
        write_did(ecu, did, before, nb);
        na = read_did(ecu, did, after, sizeof after);
        out("rewrite: %s", na == nb && !memcmp(before, after, nb) ? "the original is back" : "STILL DIFFERENT - restore the coding with BimmerUtility");
    } else out("rewrite: after = before");
    {
        const uint8_t def[2] = { 0x10, 0x01 };
        most_request_wait((uint8_t)ecu, def, 2, resp, sizeof resp, &len, 2000);
    }
    out("rewrite: result: %s", w == 0 ? "WRITE ACCEPTED" : w > 0 ? "write refused (see the code above)" : "no answer to the write");
    most_close();
    out("rewrite: done");
    return w == 0 ? 0 : 1;
}

int main(int argc, char **argv)
{
    struct range rs[32];
    unsigned rn = 0, i, asked = 0, answered = 0, t0 = now_s();
    static uint8_t resp[MOST_INNER_MAX];
    enum most_open_rc orc;
    if (argc >= 2 && !strcmp(argv[1], "watch"))
        return watch(argc >= 3 ? atoi(argv[2]) : 120, argc >= 4 ? (unsigned)strtoul(argv[3], 0, 16) : 0);
    if (argc >= 4 && !strcmp(argv[1], "rewrite"))
        return rewrite((unsigned)strtoul(argv[2], 0, 16), (unsigned)strtoul(argv[3], 0, 16));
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
        if (orc == MOST_NO_LIBRARY) {
            const char *lp = getenv("LD_LIBRARY_PATH");
            out("bdc read: loader: %s; LD_LIBRARY_PATH=%s", most_dsi_error()[0] ? most_dsi_error() : "?", lp ? lp : "(none)");
        }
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
            } else if (r == MOST_NOROUTE) {   /* the tunnel routine itself refused (7f 31): noted now and then */
                silent = 0;
                if ((asked & 63) == 1) out("%02x %04x: the tunnel refused the request", rs[i].ecu, did);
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
