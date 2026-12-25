/* 기어 추정(사용자 12/26: "기어 허드 미설치여도 값 불러올 수 있게"):
 * CarPlay HUD Wide View 가 없으면 MOST 의 기어(05/00 228)를 받을 길이 없어서, 이미 읽고 있는 RPM 과 속도로 단수를 추정한다.
 * 기어가 물려 있으면 속도/RPM 비(1,000 RPM 당 km/h)가 단마다 거의 일정 → 일정하게 달리는 동안의 비를 묶음(단)으로 배우고,
 * 정지에서 출발해 처음 잡힌 가장 낮은 묶음을 1단으로 센다. 배운 묶음은 파일에 남겨 다음 시동부터 바로 맞춘다.
 * 한계: P·R·N, D/S/M 은 알 수 없음(속도가 거의 0 이면 '-'), 클러치 밟음·토크컨버터 미끄러짐·변속 중에는 '-',
 * 처음 몇 번 주행은 배우는 중(아직 안 탄 단은 안 나옴). 순수 C, 플러그인(C++98)과 시험(gcc)에서 같이 쓴다. */
#ifndef GEAR_ESTIMATE_H
#define GEAR_ESTIMATE_H
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#define GE_MAX 12            /* 묶음 최대 */
#define GE_MATCH 0.05        /* 같은 단으로 볼 비 차이(5 %) */
#define GE_CONFIRM 12        /* 이만큼 쌓여야 단으로 인정 */
#define GE_HOLD_MS 1200      /* 마지막으로 맞은 뒤 이만큼은 그 단 유지 */
#define GE_GAP 1.9           /* 이웃 단 비가 이보다 크면 사이에 안 탄 단이 하나 있다고 봄 */

struct gear_estimate {
    double c[GE_MAX];        /* 묶음 중심: 1,000 RPM 당 km/h */
    unsigned n[GE_MAX];      /* 쌓인 수 */
    unsigned char from_stop[GE_MAX]; /* 정지 뒤 출발에서 잡힌 적 있음(1단 후보) */
    unsigned count;
    int prev_rpm, prev_kph;
    uint64_t prev_ms;
    unsigned steady;         /* 일정하게 달린 연속 표본 수 */
    int stopped;             /* 정지 뒤 아직 첫 단을 못 잡음 */
    unsigned gear;           /* 마지막 추정(0 = 모름) */
    double gear_c;           /* 그 단의 비 */
    unsigned off;            /* 그 단과 안 맞은 연속 표본 */
    uint64_t gear_ms;
    int dirty;
};

static void ge_init(struct gear_estimate* g) { memset(g, 0, sizeof *g); g->stopped = 1; }

/* 인정된 묶음을 낮은 비부터 단 번호로: out[i] = 묶음 i 의 단(0 = 아직 아님). 가장 낮은 인정 묶음이 출발에서 잡힌 적 없으면 0. */
static void ge_rank(const struct gear_estimate* g, unsigned* out) {
    unsigned idx[GE_MAX], m = 0, i, j;
    for (i = 0; i < g->count; ++i) { out[i] = 0; if (g->n[i] >= GE_CONFIRM) idx[m++] = i; }
    for (i = 1; i < m; ++i) for (j = i; j > 0 && g->c[idx[j]] < g->c[idx[j - 1]]; --j) { unsigned t = idx[j]; idx[j] = idx[j - 1]; idx[j - 1] = t; }
    if (!m || !g->from_stop[idx[0]]) return;
    {
        unsigned gear = 1;
        out[idx[0]] = 1;
        for (i = 1; i < m; ++i) {
            gear += g->c[idx[i]] / g->c[idx[i - 1]] > GE_GAP ? 2 : 1;
            out[idx[i]] = gear <= 10 ? gear : 0;
        }
    }
}

/* 서로 5 % 안으로 붙은 묶음은 하나로(출발 표시·수 합침) — 저속에서 속도가 1 km/h 단위라 처음 묶음이 흔들려 갈라지는 것 */
static void ge_merge(struct gear_estimate* g) {
    unsigned i, j;
    for (i = 0; i < g->count; ++i)
        for (j = i + 1; j < g->count; ++j)
            if (fabs(g->c[j] / g->c[i] - 1.0) < GE_MATCH) {
                double t = (double)g->n[i] + g->n[j];
                g->c[i] = (g->c[i] * g->n[i] + g->c[j] * g->n[j]) / t;
                g->n[i] = t > 60000 ? 60000 : (unsigned)t;
                g->from_stop[i] |= g->from_stop[j];
                g->c[j] = g->c[g->count - 1]; g->n[j] = g->n[g->count - 1]; g->from_stop[j] = g->from_stop[g->count - 1];
                --g->count; --j;
            }
}

static int ge_find(const struct gear_estimate* g, double r) {
    int best = -1; double bd = GE_MATCH; unsigned i;
    for (i = 0; i < g->count; ++i) { double d = fabs(r / g->c[i] - 1.0); if (d < bd) { bd = d; best = (int)i; } }
    return best;
}

/* 표본 하나(rpm, km/h; 모르면 음수). 돌려주는 값: 0 모름, 1~10 단. */
static unsigned ge_feed(struct gear_estimate* g, uint64_t now, int rpm, int kph) {
    int steady_now;
    if (rpm < 0 || kph < 0) { g->steady = 0; g->prev_ms = 0; g->gear = 0; return 0; }
    if (kph <= 2) { g->stopped = 1; g->steady = 0; g->gear = 0; g->prev_rpm = rpm; g->prev_kph = kph; g->prev_ms = now; return 0; }
    steady_now = g->prev_ms && now - g->prev_ms < 600 && rpm >= 800 && kph >= 8 &&
                 abs(rpm - g->prev_rpm) <= 120 && abs(kph - g->prev_kph) <= 2;
    g->prev_rpm = rpm; g->prev_kph = kph; g->prev_ms = now;
    g->steady = steady_now ? g->steady + 1 : 0;
    if (g->gear && rpm >= 600) {                     /* 변속·클러치: 비가 지금 단과 2번 연속 8 % 넘게 다르면 바로 '-' */
        double r0 = kph * 1000.0 / rpm;
        g->off = fabs(r0 / g->gear_c - 1.0) > 0.08 ? g->off + 1 : 0;
        if (g->off >= 2) { g->gear = 0; g->off = 0; }
    }
    if (g->steady >= 3) {
        double r = kph * 1000.0 / rpm;
        int k = ge_find(g, r);
        if (k >= 0) {
            double w = g->n[k] < 50 ? 0.1 : 0.02;
            g->c[k] = g->c[k] * (1 - w) + r * w;
            if (g->n[k] < 60000) ++g->n[k];
        } else if (g->steady >= 5) {
            unsigned i, low = 0;
            if (g->count < GE_MAX) k = (int)g->count++;
            else {                                       /* 가득: 가장 적게 쌓인(인정 전) 묶음 자리 */
                for (i = 1; i < GE_MAX; ++i) if (g->n[i] < g->n[low]) low = i;
                if (g->n[low] >= GE_CONFIRM) k = -1; else k = (int)low;
            }
            if (k >= 0) { g->c[k] = r; g->n[k] = 1; g->from_stop[k] = 0; }
        }
        if (k >= 0) {
            if (g->stopped && kph < 25) { if (!g->from_stop[k]) g->dirty = 1; g->from_stop[k] = 1; }
            g->stopped = 0;
            if (g->n[k] == GE_CONFIRM) g->dirty = 1;
            {   unsigned before = g->count; double ck = g->c[k];
                ge_merge(g);
                if (g->count != before) { k = ge_find(g, ck); if (k < 0) return g->gear; } }
            {
                unsigned rank[GE_MAX];
                ge_rank(g, rank);
                if (rank[k]) { g->gear = rank[k]; g->gear_c = g->c[k]; g->gear_ms = now; g->off = 0; }
            }
        }
    }
    if (g->gear && now - g->gear_ms > GE_HOLD_MS) g->gear = 0;
    return g->gear;
}

/* 배운 것 저장/읽기: "ge1 <비> <수> <출발> ..." 한 줄, 인정된 묶음만 */
static int ge_format(const struct gear_estimate* g, char* out, size_t cap) {
    size_t at = 0; unsigned i;
    int w = snprintf(out, cap, "ge1");
    if (w < 0 || (size_t)w >= cap) return -1;
    at = (size_t)w;
    for (i = 0; i < g->count; ++i) {
        if (g->n[i] < GE_CONFIRM) continue;
        w = snprintf(out + at, cap - at, " %.4f %u %u", g->c[i], g->n[i] > 400 ? 400u : g->n[i], (unsigned)g->from_stop[i]);
        if (w < 0 || (size_t)w >= cap - at) return -1;
        at += (size_t)w;
    }
    if (at + 1 < cap) { out[at++] = '\n'; out[at] = 0; }
    return (int)at;
}

static void ge_parse(struct gear_estimate* g, const char* s) {
    const char* p = s;
    if (strncmp(p, "ge1", 3)) return;
    p += 3;
    while (*p && g->count < GE_MAX) {
        double c; unsigned n, f; int used = 0;
        if (sscanf(p, " %lf %u %u%n", &c, &n, &f, &used) != 3 || used <= 0) break;
        p += used;
        if (c > 1.0 && c < 200.0 && n >= GE_CONFIRM) {
            g->c[g->count] = c; g->n[g->count] = n > 400 ? 400 : n; g->from_stop[g->count] = f ? 1 : 0; ++g->count;
        }
    }
}
#endif
