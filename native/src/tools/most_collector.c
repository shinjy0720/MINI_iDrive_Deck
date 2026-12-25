/* mini-most-collector-qnx — MINI 실시간 게이지용 빠른 수집기(헤드유닛 MOST 진단 통로 전용, 읽기만).
 *
 * 왜: MINI 는 헤드유닛 쪽 HSFZ 로 DME 에 닿지 않아(실차 12/19) MOST 통로로만 값을 읽는다. 원작 수집기(ID6 Apps, MIT)는
 * HSFZ 에 맞춰 값 하나에 요청 하나, OBD 값은 2초에 한 번씩 물어서, MOST 에서는 값마다 2.5~3.5초가 걸려 화면이 '--' 로
 * 깜빡였다(사용자 12/24 영상).
 * 어떻게: 한 요청에 여러 값을 묻는다.
 *   - OBD 모드 01: 한 요청에 PID 6개까지(SAE J1979 가 허용하는 묶음 요청). 답 = 41 + (PID, 데이터)…
 *   - UDS 22: 한 요청에 DID 여러 개. 답 = 62 + (DID, 데이터)…
 *   묶음이 거절되면(부정 응답·답 없음·모양이 안 맞음) 그 종류는 하나씩 묻기로 돌아간다.
 *   빨리 변하는 값(부스트·RPM·속도·부하·점화·공연비…)은 매 바퀴, 온도·전압·대기압은 2초마다.
 * 내보내는 것: 원작과 같은 UDP 프레임(NBG8, 127.0.0.1:42860)을 값이 들어올 때마다. 게이지(boost_deck.cpp)가 그대로 받는다.
 * 상태: /tmp/minimost-status.txt (2초마다) — 요청 수, 평균/최대 응답 시간, 한 바퀴 시간, 묶음 사용 여부, 값별 갱신 간격.
 *
 *   mini-most-collector-qnx --signals <mask> [--diesel]
 * 부모(HMI)가 바뀌거나 SIGTERM 이면 MOST 등록을 풀고 끝낸다. 쓰기 요청은 하나도 없다(22·01 만). */
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <time.h>
#include <signal.h>
#include <sys/socket.h>
#include <arpa/inet.h>
#include "most_link.h"
#include "gauge_core.h"

static volatile sig_atomic_t g_running = 1;
static void on_term(int s) { (void)s; g_running = 0; }

static uint64_t now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000u + (uint64_t)(t.tv_nsec / 1000000);
}
static void sleep_ms(unsigned ms) { struct timespec t = { (time_t)(ms / 1000), (long)(ms % 1000) * 1000000L }; nanosleep(&t, 0); }

/* ---- 읽을 것 ---- */
enum kind { DID, PID };
enum { SLOW_MS = 2000, AMBIENT_MS = 1500, FAIL_MS = 120000, REQ_TIMEOUT_MS = 600 };
struct item {
    unsigned char kind, len;     /* 데이터 바이트 수 */
    unsigned short code;         /* DID 또는 PID */
    int slot;                    /* BD_* (-1: 계산용 — 대기압) */
    unsigned period;             /* 0 = 매 바퀴 */
    uint64_t due, failed_until;
    double value; uint64_t at;   /* 마지막 값(계산용) */
    int fallback_of;             /* 이 항목은 slot 의 DID 값이 없을 때만 */
};
static struct item g_items[40];
static unsigned g_n;

static unsigned obd_len(unsigned pid)
{
    switch (pid) {
    case 0x0c: case 0x10: case 0x23: case 0x5e: case 0x42: case 0x3c: case 0x43: case 0x44: return 2;
    case 0x24: return 4;
    default: return 1;
    }
}
static void add(enum kind k, unsigned code, int slot, unsigned period, int fallback_of)
{
    struct item *it;
    if (g_n >= sizeof g_items / sizeof g_items[0]) return;
    it = &g_items[g_n++];
    memset(it, 0, sizeof *it);
    it->kind = (unsigned char)k; it->code = (unsigned short)code; it->slot = slot; it->period = period;
    it->len = (unsigned char)(k == DID ? (code == 0x580f ? 1 : 2) : obd_len(code));
    it->fallback_of = fallback_of;
}

/* 원작 수집기와 같은 DID/PID·같은 환산(gauge_core.c bd_decode_did / bd_decode_obd) */
static int decode(const struct item *it, const unsigned char *p, double *out)
{
    unsigned r = it->len == 1 ? p[0] : ((unsigned)p[0] << 8) | p[1];
    double x, lo, hi;
    if (it->kind == DID) {
        switch (it->code) {
        case 0x4201: x = r / 256.0; lo = 40; hi = 115; break;
        case 0x4205: x = r / 128.0; lo = 20; hi = 450; break;
        case 0x5889: x = r * 16.0 / 65535.0; lo = .5; hi = 2; break;
        case 0x4a49: if (r == 65535) return 0; x = (r & 0x8000 ? (int)r - 65536 : (int)r) / 10.0; lo = -64; hi = 64; break;
        case 0x580f: if (r == 255) return 0; x = r * .75 - 48; lo = -48; hi = 143.25; break;
        case 0x56d7: if (r == 65535) return 0; x = r / 50.0; lo = 0; hi = 500; break;
        case 0x586f: if (r == 65535) return 0; x = r / 1000.0; lo = 0; hi = 20; break;
        case 0x4300: if (r == 65535) return 0; x = r / 10.0 - 273.15; lo = -48; hi = 150; break;
        default: return 0;
        }
    } else {
        switch (it->code) {
        case 0x04: case 0x11: case 0x2f: case 0x49: case 0x4c: x = p[0] * (100.0 / 255); lo = 0; hi = 100; break;
        case 0x06: case 0x07: case 0x08: case 0x09: x = ((int)p[0] - 128) * (100.0 / 128); lo = -100; hi = 100; break;
        case 0x0e: x = p[0] / 2.0 - 64; lo = -64; hi = 63.5; break;
        case 0x24: x = (((unsigned)p[0] << 8) | p[1]) / 32768.0; lo = .5; hi = 2; break;
        case 0x3c: x = r / 10.0 - 40; lo = -40; hi = 6513.5; break;
        case 0x43: x = r * 100.0 / 255; lo = 0; hi = 25700; break;
        case 0x44: x = r / 32768.0; lo = 0; hi = 2; break;
        case 0x05: case 0x0f: case 0x46: x = (double)p[0] - 40; lo = -40; hi = 215; break;
        case 0x0b: case 0x0d: case 0x33: x = p[0]; lo = 0; hi = 255; break;
        case 0x0c: x = r * .25; lo = 0; hi = 16383; break;
        case 0x10: x = r * .01; lo = 0; hi = 655; break;
        case 0x23: x = r * .1; lo = 0; hi = 6553; break;
        case 0x5e: x = r * .05; lo = 0; hi = 3276; break;
        case 0x5c: x = (double)p[0] - 40; lo = -40; hi = 170; break;
        case 0x42: x = r / 1000.0; lo = 6; hi = 18; break;
        default: return 0;
        }
    }
    if (!__builtin_isfinite(x) || x < lo || x > hi) return 0;
    *out = x;
    return 1;
}

/* ---- 프레임 ---- */
static bd_frame g_f;
static uint64_t g_observed[BD_COUNT];
static int g_sock = -1;
static struct sockaddr_in g_dest;

static void send_frame(void)
{
    char pkt[BD_MAX_PACKET];
    uint64_t t = now_ms();
    int n, k;
    unsigned i;
    g_f.seq++;
    n = snprintf(pkt, sizeof pkt, "NBG8 %lu 0 %u %llu", (unsigned long)g_f.seq, g_f.valid, (unsigned long long)t);
    for (i = 0; i < BD_COUNT && n > 0 && n < (int)sizeof pkt; ++i) {
        uint64_t age = t - g_observed[i];
        unsigned a = (g_f.valid & (1u << i)) ? (age > 999999 ? 999999u : (unsigned)age) : 999999u;
        double v = g_f.value[i];
        long whole = (long)v, frac;
        int neg = v < 0 && whole == 0;
        frac = (long)((v - (double)whole) * 10000.0);
        if (frac < 0) frac = -frac;
        /* 소수점은 '.' 고정(받는 쪽 bd_parse 가 로캘 소수점으로 바꿔 읽음) */
        k = snprintf(pkt + n, sizeof pkt - (size_t)n, " %s%ld.%04ld %u", neg ? "-" : "", whole, frac, a);
        if (k < 0) return;
        n += k;
    }
    if (n <= 0 || n >= (int)sizeof pkt - 1) return;
    pkt[n++] = '\n';
    sendto(g_sock, pkt, (size_t)n, 0, (const struct sockaddr *)&g_dest, sizeof g_dest);
}
static void set_value(int slot, double v)
{
    if (slot < 0 || slot >= BD_COUNT) return;
    g_f.value[slot] = v; g_observed[slot] = now_ms(); g_f.valid |= 1u << slot;
}

/* ---- 통계 ---- */
static unsigned long st_req, st_ok, st_nrc, st_silent, st_multi_obd, st_multi_did, st_values;
static uint64_t st_ms_sum, st_ms_max, st_cycle_ms, st_written;
/* 묶음 요청: 거절되면 10초 동안 하나씩(그 사이 이 차가 안 주는 번호를 가려냄) → 다시 묶음. 하나씩은 다 되는데 묶음만
   거절되면 그 종류는 이번 실행 동안 하나씩. [0] = OBD, [1] = DID */
static uint64_t g_multi_off_until[2];
static int g_multi_never[2];
static int multi_ok(enum kind k, uint64_t t) { return !g_multi_never[k == DID] && t >= g_multi_off_until[k == DID]; }
static uint64_t st_slot_gap[BD_COUNT];
static char st_last[96];

static void write_status(void)
{
    FILE *f;
    unsigned i;
    uint64_t t = now_ms();
    if (t - st_written < 2000) return;
    st_written = t;
    f = fopen("/tmp/minimost-status.tmp", "w");
    if (!f) return;
    fprintf(f, "mini-most-collector %s\nrequests=%lu ok=%lu nrc=%lu silent=%lu values=%lu avg_ms=%lu max_ms=%lu cycle_ms=%lu\n"
               "obd_multi=%d (%lu) did_multi=%d (%lu) last=%s\n", GAUGE_TAG, st_req, st_ok, st_nrc, st_silent, st_values,
            st_req ? (unsigned long)(st_ms_sum / st_req) : 0ul, (unsigned long)st_ms_max, (unsigned long)st_cycle_ms,
            multi_ok(PID, t), st_multi_obd, multi_ok(DID, t), st_multi_did, st_last);
    for (i = 0; i < BD_COUNT; ++i)
        if (st_slot_gap[i]) fprintf(f, "slot %u gap_ms=%lu age_ms=%lu\n", i, (unsigned long)st_slot_gap[i], (unsigned long)(t - g_observed[i]));
    fclose(f);
    rename("/tmp/minimost-status.tmp", "/tmp/minimost-status.txt");
}

/* 한 요청. 1 = 긍정 답(resp,len), -2 = 부정 답, 0 = 답 없음, -1 = 통로 닫힘 */
static int ask_ecu(uint8_t ecu, const unsigned char *rq, size_t n, unsigned char *resp, size_t cap, size_t *len);
static int ask(const unsigned char *rq, size_t n, unsigned char *resp, size_t cap, size_t *len)
{ return ask_ecu(MOST_ECU_DME, rq, n, resp, cap, len); }
static int ask_ecu(uint8_t ecu, const unsigned char *rq, size_t n, unsigned char *resp, size_t cap, size_t *len)
{
    uint64_t t0 = now_ms(), dt;
    enum most_rc r;
    *len = 0;
    r = most_request_wait(ecu, rq, n, resp, cap, len, REQ_TIMEOUT_MS);
    dt = now_ms() - t0;
    ++st_req; st_ms_sum += dt; if (dt > st_ms_max) st_ms_max = dt;
    if (r == MOST_CLOSED) return -1;
    if (r != MOST_REPLY) { ++st_silent; return 0; }
    if (*len >= 3 && resp[0] == 0x7f) {
        ++st_nrc;
        snprintf(st_last, sizeof st_last, "NRC %02x on %02x %02x%02x", resp[2], rq[0], n > 1 ? rq[1] : 0, n > 2 ? rq[2] : 0);
        return -2;
    }
    ++st_ok;
    return 1;
}

static void got(struct item *it, double v, uint64_t t)
{
    it->value = v; it->at = t; it->failed_until = 0;
    if (it->slot >= 0) {
        if (g_observed[it->slot]) { uint64_t gap = t - g_observed[it->slot]; st_slot_gap[it->slot] = gap; }
        set_value(it->slot, v);
        ++st_values;
    }
}

/* 계산 값: 부스트(절대압 − 대기압, psi), 공연비(람다 × 14.7) */
static struct item *g_ambient, *g_baro;
static void derive(struct item *it, double v, uint64_t t)
{
    if (it->slot == BD_BOOST) {
        struct item *ref = it->kind == DID ? g_ambient : g_baro;
        it->value = v; it->at = t; it->failed_until = 0;
        if (!ref || !ref->at || t - ref->at > 6000) return;
        v = (v - ref->value) * .145037738;
    } else if (it->slot == BD_AFR) {
        v *= 14.7;
    }
    got(it, v, t);
}

static void mark_failed(struct item *it, uint64_t t) { it->failed_until = t + FAIL_MS; }

static int wanted_now(struct item *it, uint64_t t)
{
    if (t < it->failed_until || t < it->due) return 0;
    if (it->fallback_of >= 0) {   /* DID 값이 살아 있으면 OBD 대신 안 물음 */
        unsigned j;
        for (j = 0; j < g_n; ++j)
            if (g_items[j].kind == DID && g_items[j].slot == it->fallback_of && !g_items[j].failed_until && g_items[j].at &&
                t - g_items[j].at < 4000) return 0;
    }
    return 1;
}

/* 한 묶음 요청(np 개, np==1 이면 하나 묻기). 반환 -1 = 통로 닫힘, 0 = 묶음이 안 돼 하나씩으로 바꿈, 1 = 처리함 */
static int do_batch(enum kind k, struct item **pick, unsigned np, uint64_t t)
{
    unsigned char rq[16], resp[160];
    size_t n = 1, len, pos = 1;
    unsigned q, seen = 0;
    uint64_t now;
    int rc;
    rq[0] = k == PID ? 0x01 : 0x22;
    for (q = 0; q < np; ++q) {
        if (k == PID) rq[n++] = (unsigned char)pick[q]->code;
        else { rq[n++] = (unsigned char)(pick[q]->code >> 8); rq[n++] = (unsigned char)pick[q]->code; }
        pick[q]->due = pick[q]->period ? t + pick[q]->period : 0;
    }
    rc = ask(rq, n, resp, sizeof resp, &len);
    now = now_ms();
    if (rc == -1) return -1;
    if (rc == 1) {
        /* 답 풀기: 41 (pid data)… / 62 (did data)… — 순서가 다를 수 있어 번호로 찾음, 모르는 번호가 나오면 거기서 멈춤 */
        while (pos < len) {
            struct item *hit = 0;
            unsigned code;
            double v;
            if (k == PID) code = resp[pos++];
            else { if (pos + 2 > len) break; code = ((unsigned)resp[pos] << 8) | resp[pos + 1]; pos += 2; }
            for (q = 0; q < np; ++q) if (pick[q]->code == code) { hit = pick[q]; break; }
            if (!hit || pos + hit->len > len) break;
            seen |= 1u << q;
            if (decode(hit, resp + pos, &v)) derive(hit, v, now); else mark_failed(hit, now);
            pos += hit->len;
        }
    }
    if (np > 1) {
        if (k == PID) ++st_multi_obd; else ++st_multi_did;
        if (!seen) {   /* 거절·답 없음·모양이 안 맞음 → 잠시 하나씩 */
            int all_good = 1;
            for (q = 0; q < np; ++q) { if (!pick[q]->at || now - pick[q]->at > 5000) all_good = 0; pick[q]->due = 0; }
            if (all_good) g_multi_never[k == DID] = 1;   /* 하나씩은 다 되는 번호들 → 묶음 자체가 안 되는 차 */
            else g_multi_off_until[k == DID] = now + 10000;
            snprintf(st_last, sizeof st_last, "%s multi refused%s", k == PID ? "OBD" : "DID", all_good ? " (for good)" : "");
            return 0;
        }
    }
    for (q = 0; q < np; ++q) if (!(seen & (1u << q))) mark_failed(pick[q], now);   /* 답에 없음 = 이 차는 안 줌(2분 뒤 다시) */
    if (seen) send_frame();
    return 1;
}

/* 변속기 온도(12/26 사용자 "예전에 불러와진 값"): DME 가 아니라 변속기(EGS, 0x18)에 따로 22 40A0, 2초마다.
 * 실차 12/18(패들 없는 DCT, EGS 0F2380): 40A0 = 01 49 → ÷4 = 82.25 °C(원작 v0.7.20 GSGE01 표와 같음, CP Wide View 가 MOST 통로로 읽음).
 * 거절·답 없음이면 2분 쉬고 다시(아이신 6단 등 다른 변속기는 번호가 달라 '--'). */
static uint64_t g_trans_due, g_trans_fail;
static int g_want_trans;
static int run_trans(uint64_t t)
{
    unsigned char rq[3] = {0x22, 0x40, 0xa0}, resp[16];
    size_t len;
    int rc;
    if (!g_want_trans || t < g_trans_due || t < g_trans_fail) return 0;
    g_trans_due = t + SLOW_MS;
    rc = ask_ecu(0x18, rq, sizeof rq, resp, sizeof resp, &len);
    if (rc == -1) return -1;
    if (rc == 1 && len >= 5 && resp[0] == 0x62 && resp[1] == 0x40 && resp[2] == 0xa0) {
        double c = (((unsigned)resp[3] << 8) | resp[4]) / 4.0;
        if (c >= -40 && c <= 200) {
            set_value(BD_TRANS, c);
            g_observed[BD_TRANS] = t; ++st_values;
            return 0;
        }
    }
    g_trans_fail = t + FAIL_MS;
    return 0;
}

/* 지금 물을 같은 종류를 묶어서: OBD 6개, DID 7개(요청 15바이트)까지. 반환 -1 = 통로 닫힘 */
static int run_kind(enum kind k, uint64_t t)
{
    struct item *pick[8];
    unsigned np = 0, j;
    const unsigned maxn = multi_ok(k, t) ? (k == PID ? 6u : 7u) : 1u;
    for (j = 0; j < g_n && g_running; ++j) {
        if (g_items[j].kind != k || !wanted_now(&g_items[j], t)) continue;
        pick[np++] = &g_items[j];
        if (np == maxn) {
            int rc = do_batch(k, pick, np, t);
            if (rc < 0) return -1;
            if (rc == 0) return 0;   /* 하나씩으로 바뀜: 다음 바퀴에 다시 */
            np = 0;
        }
    }
    if (np && g_running && do_batch(k, pick, np, t) < 0) return -1;
    return 0;
}

static void build_list(unsigned mask, int diesel)
{
#define W(s) (mask & (1u << (s)))
    g_want_trans = !diesel && W(BD_TRANS);
    if (!diesel) {
        if (W(BD_BOOST)) { add(DID, 0x4201, -1, AMBIENT_MS, -1); g_ambient = &g_items[g_n - 1]; add(DID, 0x4205, BD_BOOST, 0, -1); }
        if (W(BD_AFR)) { add(DID, 0x5889, BD_AFR, 0, -1); add(PID, 0x24, BD_AFR, 0, BD_AFR); }
        if (W(BD_TIMING)) add(DID, 0x4a49, BD_TIMING, 0, -1);
        if (W(BD_IAT)) { add(DID, 0x580f, BD_IAT, SLOW_MS, -1); add(PID, 0x0f, BD_IAT, SLOW_MS, BD_IAT); }
        if (W(BD_RAIL)) { add(DID, 0x56d7, BD_RAIL, 0, -1); add(PID, 0x23, BD_RAIL, 0, BD_RAIL); }
        if (W(BD_OIL)) add(DID, 0x586f, BD_OIL, 0, -1);
        if (W(BD_COOLANT)) { add(DID, 0x4300, BD_COOLANT, SLOW_MS, -1); add(PID, 0x05, BD_COOLANT, SLOW_MS, BD_COOLANT); }
    } else {
        if (W(BD_BOOST)) { add(PID, 0x33, -1, AMBIENT_MS, -1); g_baro = &g_items[g_n - 1]; add(PID, 0x0b, BD_BOOST, 0, -1); }
        if (W(BD_IAT)) add(PID, 0x0f, BD_IAT, SLOW_MS, -1);
        if (W(BD_COOLANT)) add(PID, 0x05, BD_COOLANT, SLOW_MS, -1);
        if (W(BD_RAIL)) add(PID, 0x23, BD_RAIL, 0, -1);
    }
    if (W(BD_BARO) && !g_baro) add(PID, 0x33, BD_BARO, SLOW_MS, -1);
    else if (W(BD_BARO)) g_baro->slot = BD_BARO;
    if (W(BD_OIL_TEMP)) add(PID, 0x5c, BD_OIL_TEMP, SLOW_MS, -1);
    if (W(BD_BATTERY)) add(PID, 0x42, BD_BATTERY, SLOW_MS, -1);
    if (W(BD_RPM)) add(PID, 0x0c, BD_RPM, 0, -1);
    if (W(BD_SPEED)) add(PID, 0x0d, BD_SPEED, 0, -1);
    if (W(BD_LOAD)) add(PID, 0x04, BD_LOAD, 0, -1);
    if (W(BD_MAP)) add(PID, 0x0b, BD_MAP, 0, -1);
    if (W(BD_MAF)) add(PID, 0x10, BD_MAF, 0, -1);
    if (W(BD_THROTTLE)) add(PID, 0x11, BD_THROTTLE, 0, -1);
    if (W(BD_AMBIENT)) add(PID, 0x46, BD_AMBIENT, SLOW_MS, -1);
    if (W(BD_FUEL_RATE)) add(PID, 0x5e, BD_FUEL_RATE, 0, -1);
    if (W(BD_FUEL_LEVEL)) add(PID, 0x2f, BD_FUEL_LEVEL, SLOW_MS, -1);
    if (W(BD_ACCELERATOR)) add(PID, 0x49, BD_ACCELERATOR, 0, -1);
    if (W(BD_SPARK_ADVANCE)) add(PID, 0x0e, BD_SPARK_ADVANCE, 0, -1);
    if (W(BD_ABS_LOAD)) add(PID, 0x43, BD_ABS_LOAD, 0, -1);
    if (W(BD_STFT_B1)) add(PID, 0x06, BD_STFT_B1, 0, -1);
    if (W(BD_LTFT_B1)) add(PID, 0x07, BD_LTFT_B1, SLOW_MS, -1);
    if (W(BD_STFT_B2)) add(PID, 0x08, BD_STFT_B2, 0, -1);
    if (W(BD_LTFT_B2)) add(PID, 0x09, BD_LTFT_B2, SLOW_MS, -1);
    if (W(BD_LAMBDA_TARGET)) add(PID, 0x44, BD_LAMBDA_TARGET, 0, -1);
    if (W(BD_CAT_TEMP)) add(PID, 0x3c, BD_CAT_TEMP, SLOW_MS, -1);
    if (W(BD_THROTTLE_TARGET)) add(PID, 0x4c, BD_THROTTLE_TARGET, 0, -1);
#undef W
}

/* MOST 등록 풀기. 라이브러리 보내기에 시간 한도가 없어 5초로 묶음(넘으면 SIGALRM 으로 끝남). */
static void close_link(void)
{
    alarm(5);
    most_close();
    alarm(0);
}

int main(int argc, char **argv)
{
    unsigned mask = 0, i;
    int diesel = 0;
    pid_t parent = getppid();
    for (i = 1; i < (unsigned)argc; ++i) {
        if (!strcmp(argv[i], "--signals") && i + 1 < (unsigned)argc) mask = (unsigned)strtoul(argv[++i], 0, 10);
        else if (!strcmp(argv[i], "--diesel")) diesel = 1;
    }
    if (!mask) { static const char u[] = "usage: mini-most-collector-qnx --signals <mask> [--diesel]\n"; write(2, u, sizeof u - 1); return 2; }
    signal(SIGTERM, on_term);
    signal(SIGINT, on_term);
    most_set_running(&g_running);
    build_list(mask, diesel);
    g_sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (g_sock < 0) return 1;
    memset(&g_dest, 0, sizeof g_dest);
    g_dest.sin_family = AF_INET; g_dest.sin_port = htons(BD_UDP_PORT); g_dest.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    memset(&g_f, 0, sizeof g_f);
    while (g_running && getppid() == parent) {
        enum most_open_rc orc = most_open(3000);
        if (orc != MOST_UP) {
            snprintf(st_last, sizeof st_last, "MOST open %d", (int)orc);
            write_status();
            close_link();
            if (orc == MOST_NO_LIBRARY) return 1;
            for (i = 0; i < 20 && g_running; ++i) sleep_ms(100);
            continue;
        }
        snprintf(st_last, sizeof st_last, "MOST up");
        while (g_running && getppid() == parent) {
            uint64_t t = now_ms();
            if (run_kind(PID, t) < 0 || run_kind(DID, t) < 0 || run_trans(t) < 0) break;   /* 통로 닫힘: 다시 열기 */
            st_cycle_ms = now_ms() - t;
            send_frame();
            write_status();
            if (st_cycle_ms < 30) sleep_ms(30 - (unsigned)st_cycle_ms);   /* 다 실패·멈춤이어도 헛돌지 않게 */
        }
        g_f.valid = 0;   /* 값 없음을 게이지에 알림 */
        send_frame();
        close_link();
    }
    write_status();
    return 0;
}
