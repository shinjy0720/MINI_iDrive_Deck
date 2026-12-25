/* 호스트 시험: mini-most-collector 의 묶음 요청·답 풀기·프레임. 가짜 DME 가 OBD 묶음은 받고, DID 묶음은 (모드에 따라) 거절.
 * cc -DGAUGE_TAG='"t"' -Isrc/most -Isrc/common tests/test_most_collector.c src/common/gauge_core.c -lm && ./a.out */
#define main collector_main
#include "../src/tools/most_collector.c"
#undef main
#include <assert.h>
#include <errno.h>

static int did_multi_ok, nreq, multi_seen;
enum most_open_rc most_open(int t) { (void)t; return MOST_UP; }
void most_set_running(const volatile sig_atomic_t *r) { (void)r; }
int most_close(void) { return 0; }
static void put2(uint8_t *p, unsigned v) { p[0] = (uint8_t)(v >> 8); p[1] = (uint8_t)v; }
enum most_rc most_request_wait(uint8_t ecu, const uint8_t *rq, size_t n, uint8_t *resp, size_t cap, size_t *len, unsigned to)
{
    size_t i, o = 1;
    (void)cap; (void)to;
    if (++nreq > 60) g_running = 0;
    if (ecu == 0x18) {   /* 변속기: 22 40A0 → 01 49 (82.25 °C) */
        if (n == 3 && rq[0] == 0x22 && rq[1] == 0x40 && rq[2] == 0xa0) { resp[0] = 0x62; resp[1] = 0x40; resp[2] = 0xa0; resp[3] = 0x01; resp[4] = 0x49; *len = 5; return MOST_REPLY; }
        resp[0] = 0x7f; resp[1] = rq[0]; resp[2] = 0x31; *len = 3; return MOST_REPLY;
    }
    if (ecu != MOST_ECU_DME) return MOST_TIMEOUT;
    if (rq[0] == 0x01) {
        resp[0] = 0x41;
        if (n > 2) multi_seen = 1;
        for (i = 1; i < n; ++i) {
            unsigned pid = rq[i];
            if (pid == 0x24) continue;            /* 이 차는 0x24 안 줌 → 빠짐 */
            resp[o++] = (uint8_t)pid;
            if (pid == 0x0c) { put2(resp + o, 3000 * 4); o += 2; }
            else if (pid == 0x42) { put2(resp + o, 14250); o += 2; }
            else if (pid == 0x05) resp[o++] = 40 + 90;
            else if (pid == 0x5c) resp[o++] = 40 + 100;
            else if (pid == 0x04) resp[o++] = 128;
            else if (pid == 0x0f) resp[o++] = 40 + 25;
            else resp[o++] = 0;
        }
        if (o == 1) { resp[0] = 0x7f; resp[1] = 0x01; resp[2] = 0x12; *len = 3; return MOST_REPLY; }
        *len = o; return MOST_REPLY;
    }
    if (rq[0] == 0x22) {
        if (n > 3 && !did_multi_ok) { resp[0] = 0x7f; resp[1] = 0x22; resp[2] = 0x13; *len = 3; return MOST_REPLY; }
        resp[0] = 0x62;
        for (i = 1; i + 1 < n; i += 2) {
            unsigned did = ((unsigned)rq[i] << 8) | rq[i + 1];
            if (did == 0x5889) { if (n == 3) { resp[0] = 0x7f; resp[1] = 0x22; resp[2] = 0x31; *len = 3; return MOST_REPLY; } continue; }
            put2(resp + o, did); o += 2;
            if (did == 0x4201) { put2(resp + o, 100 * 256); o += 2; }
            else if (did == 0x4205) { put2(resp + o, 200 * 128); o += 2; }
            else if (did == 0x4a49) { put2(resp + o, (unsigned)(65536 - 45)); o += 2; }
            else if (did == 0x580f) resp[o++] = (uint8_t)((25 + 48) / .75);
            else if (did == 0x4300) { put2(resp + o, (unsigned)((105 + 273.15) * 10)); o += 2; }
            else { put2(resp + o, 0); o += 2; }
        }
        *len = o; return MOST_REPLY;
    }
    return MOST_TIMEOUT;
}

static void run(int multi_ok_)
{
    char *argv[] = {"x", "--signals", 0, 0};
    char mask[16];
    int rx = socket(AF_INET, SOCK_DGRAM, 0), one = 1, k;
    struct sockaddr_in a;
    bd_frame f, last;
    char buf[BD_MAX_PACKET + 1];
    unsigned m = (1u << BD_BOOST) | (1u << BD_AFR) | (1u << BD_TIMING) | (1u << BD_IAT) | (1u << BD_COOLANT) |
                 (1u << BD_OIL_TEMP) | (1u << BD_BATTERY) | (1u << BD_RPM) | (1u << BD_LOAD) | (1u << BD_TRANS);
    did_multi_ok = multi_ok_; nreq = 0; multi_seen = 0; g_running = 1; g_n = 0; memset(g_multi_off_until, 0, sizeof g_multi_off_until); memset(g_multi_never, 0, sizeof g_multi_never);
    g_ambient = g_baro = 0; memset(g_observed, 0, sizeof g_observed); g_trans_due = g_trans_fail = 0;
    setsockopt(rx, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    memset(&a, 0, sizeof a); a.sin_family = AF_INET; a.sin_port = htons(BD_UDP_PORT); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    assert(bind(rx, (struct sockaddr *)&a, sizeof a) == 0);
    snprintf(mask, sizeof mask, "%u", m); argv[2] = mask;
    collector_main(3, argv);
    memset(&last, 0, sizeof last);
    k = 0;
    for (;;) {
        ssize_t r = recv(rx, buf, BD_MAX_PACKET, MSG_DONTWAIT);
        if (r <= 0) break;
        buf[r] = 0;
        assert(bd_parse(buf, (size_t)r, &f));
        if (f.valid) last = f;
        ++k;
    }
    close(rx);
    assert(k > 5);
    assert(multi_seen);
    assert(multi_ok(DID, now_ms()) == multi_ok_);
    assert(multi_ok(PID, now_ms()));
    printf("multi_did=%d frames=%d requests=%d boost=%.2f timing=%.1f iat=%.1f cool=%.1f oil=%.0f batt=%.3f rpm=%.0f load=%.1f afr_valid=%d\n",
           multi_ok_, k, nreq, last.value[BD_BOOST], last.value[BD_TIMING], last.value[BD_IAT], last.value[BD_COOLANT],
           last.value[BD_OIL_TEMP], last.value[BD_BATTERY], last.value[BD_RPM], last.value[BD_LOAD], !!(last.valid & (1u << BD_AFR)));
    assert((last.valid & (1u << BD_BOOST)) && last.value[BD_BOOST] > 14.4 && last.value[BD_BOOST] < 14.6);   /* (200-100) kPa → 14.5 psi */
    assert(last.value[BD_TIMING] < -4.4 && last.value[BD_TIMING] > -4.6);
    assert(last.value[BD_RPM] == 3000 && last.value[BD_BATTERY] > 14.24 && last.value[BD_BATTERY] < 14.26);
    assert(last.value[BD_COOLANT] > 104.9 && last.value[BD_COOLANT] < 105.1);
    assert(last.value[BD_OIL_TEMP] == 100 && (last.valid & (1u << BD_IAT)));
    assert(!(last.valid & (1u << BD_AFR)));   /* 0x5889 거절, 0x24 없음 */
    assert((last.valid & (1u << BD_TRANS)) && last.value[BD_TRANS] == 82.25);   /* 변속기(18) 40A0 */
}

int main(void)
{
    run(1);
    run(0);
    puts("most collector OK");
    return 0;
}
