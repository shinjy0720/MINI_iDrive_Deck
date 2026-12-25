/* 기어 추정 시험: 7단 DCT 비슷한 차를 가상으로 몰아 본다(정지 출발, 가속·변속, 정속, 클러치 미끄러짐, 잡음). */
#include "../src/common/gear_estimate.h"
#include <assert.h>
static const double R[8] = {0, 8.1, 13.4, 20.2, 27.6, 34.9, 42.3, 50.1};
static unsigned long long T; static unsigned seed = 7;
static int noise(int a) { seed = seed * 1103515245u + 12345u; return (int)((seed >> 16) % (2 * a + 1)) - a; }
static unsigned step(struct gear_estimate* g, double kph, int gear) {
    T += 100;
    int rpm = gear ? (int)(kph * 1000.0 / R[gear]) : 900;
    return ge_feed(g, T, rpm + noise(15), (int)(kph + 0.5));
}
/* 정지 → 1단부터 top 단까지 가속, 각 단에서 hold 표본만큼 거의 일정하게 */
static void drive(struct gear_estimate* g, int top, int hold, int check) {
    double v = 0; int gear;
    for (int i = 0; i < 20; ++i) step(g, 0, 0);
    for (gear = 1; gear <= top; ++gear) {
        double target = R[gear] * 2.6;          /* 2,600 RPM 까지 */
        for (int i = 0; i < 4; ++i) { v += 0.2; step(g, v, 0); }   /* 변속 중: 비 엉망 */
        while (v < target) { v += 0.25; unsigned e = step(g, v, gear); if (check && e) assert(e == (unsigned)gear); }
        for (int i = 0; i < hold; ++i) { unsigned e = step(g, v, gear); if (check && e) assert(e == (unsigned)gear); }
    }
}
int main(void) {
    struct gear_estimate g; ge_init(&g);
    drive(&g, 7, 30, 0);
    unsigned last = 0;
    for (int i = 0; i < 20; ++i) last = step(&g, R[5] * 2.4, 5);
    printf("1st drive: %u clusters, cruise in 5 -> %u\n", g.count, last);
    assert(last == 5);
    char buf[256]; ge_format(&g, buf, sizeof buf); printf("saved: %s", buf);
    struct gear_estimate h; ge_init(&h); ge_parse(&h, buf);
    for (int i = 0; i < 20; ++i) step(&h, 0, 0);
    for (int i = 0; i < 20; ++i) last = step(&h, R[3] * 2.2, 3);   /* 저장분만 갖고 3단 정속(출발 없이) */
    printf("after reload, cruise in 3 -> %u\n", last);
    assert(last == 3);
    drive(&h, 6, 10, 1);   /* 다시 몰면서 매 표본 맞는지 */
    for (int i = 0; i < 20; ++i) last = step(&h, 0, 0);
    assert(last == 0);
    /* 안 탄 단(4단 건너뜀) 있는 첫 주행 */
    struct gear_estimate s; ge_init(&s); double v = 0;
    for (int i = 0; i < 10; ++i) step(&s, 0, 0);
    int seq[] = {1, 2, 3, 5, 6};
    for (int k = 0; k < 5; ++k) { int gg = seq[k]; while (v < R[gg] * 2.5) { v += .25; step(&s, v, gg); } for (int i = 0; i < 30; ++i) last = step(&s, v, gg); printf("skip test gear %d -> %u\n", gg, last); }
    puts("OK");
    return 0;
}
