// 기어 단수를 iDrive 에서 직접 받기(사용자 12/26: "단수를 직접 받아올 수 있게") —
// iDrive 가 앱에 주는 차량 정보(CDS)의 driving.gear 를 구독한다. iDrive 앱이 쓰는 PluginApp::cdsAddPropertyChangedEventHandler 를
// 실행 중에 찾아(dlsym) 부름(읽기만). 값은 MOST 05/00 228 과 같은 수: 1 N, 2 R, 3 P, 4+n = 전진 n단
// (CP Wide View 0.2.0-beta.54 실차 12/18 MINI: P 3, D 1단 5, 패들 + 6 — 같은 사용자 코드의 방식, 사실만).
// S/M 구분은 CDS 에 없음(driving.shiftIndicator 계속 0) → S/M 은 HUD 가 있을 때만.
#ifndef CDS_GEAR_H
#define CDS_GEAR_H
#include "bmw_list.h"
#include "gauge_core.h"
#include <dlfcn.h>
#include <stdint.h>

namespace cdsgear {
typedef bmw::Delegate<bool, const bmw::BasicString<unsigned short>&> GearDelegate;
typedef void (*CdsFn)(bmw::PluginApp*, bmw::BasicString<char>&, unsigned, const GearDelegate&);

static volatile unsigned g_gear = 0;      // 마지막 값(0 = 아직 없음)
static volatile unsigned g_updates = 0;   // 받은 횟수
static bool g_started = false;

// {"gear":5} 같은 글에서 마지막 ':' 뒤 숫자. 없으면 -1
static int lastNumber(const unsigned short* p) {
    if (!p) return -1;
    int colon = -1;
    for (int i = 0; p[i] && i < 200; ++i) if (p[i] == ':') colon = i;
    const unsigned short* q = colon >= 0 ? p + colon + 1 : p;
    while (*q == ' ') ++q;
    if (*q < '0' || *q > '9') return -1;
    int x = 0;
    while (*q >= '0' && *q <= '9' && x < 1000) x = x * 10 + (*q++ - '0');
    return x;
}
static bool onGear(void*, const bmw::BasicString<unsigned short>& v) {
    const unsigned short* text = *reinterpret_cast<const unsigned short* const*>(&v);   // BasicString 첫 칸 = 글 버퍼
    const int x = lastNumber(text);
    if (x >= 0 && x <= 255) { g_gear = static_cast<unsigned>(x); ++g_updates; }
    return true;
}
static void* frameworkSym(const char* name) {
    static const char* const libs[2] = {"libAppFramework.A.so", "libCoreFramework.A.so"};
    for (int i = 0; i < 2; ++i) {
        void* h = dlopen(libs[i], RTLD_NOW);   // HMI 가 이미 올려 둔 그 라이브러리
        void* s = h ? dlsym(h, name) : 0;
        if (s) return s;
    }
    return 0;
}
// 앱 스레드에서 한 번 등록(iDrive 앱들처럼 Runnable 로 넘겨 실행)
class Subscribe : public bmw::Runnable {
    bmw::PluginApp* app_;
public:
    explicit Subscribe(bmw::PluginApp* app) : app_(app) {}
    virtual void run() {
        CdsFn cds = reinterpret_cast<CdsFn>(frameworkSym(
            "_ZN3bmw9PluginApp33cdsAddPropertyChangedEventHandlerERNS_11BasicStringIcEEjRKNS_8DelegateIbRKNS1_ItEEvvvEE"));
        if (cds) {
            bmw::BasicString<char> name("driving.gear");
            GearDelegate d;
            d.m_obj = 0;
            d.m_exec = &onGear;
            cds(app_, name, 0, d);
        }
        delete this;
    }
};
static void start(bmw::PluginApp* app) {
    if (g_started || !app) return;
    g_started = true;
    app->post(new Subscribe(app), 1000u);
}
}  // namespace cdsgear
#endif
