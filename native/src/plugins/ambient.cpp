// MINI 엠비언트 조명(MINIAmbient) — iDrive 게이지와 같은 자리에 설치되는 MINI 한글판 플러그인.
// 순정 12색(라운지 6: MID·GREEN, 스포츠 6: SPORT — 천장 토글로 고름)의 각 칸 RGB 를 고르고 저장한다.
// 차(BDC)에 쓰는 일은 아직 하지 않는다: '적용'은 요청 파일을 남기고, BDC 가 읽히는지만 확인한다(읽기만).
// gauge-v47 (12/22): CP Wide View 가 핸들 열선(BDC D074)을 읽은 것처럼 HMI 안에서 헤드유닛 MOST 진단 통로(06.F0, 루틴 0F0B)로 —
// 따로 띄운 도구(v45·v46)는 DSI 라이브러리를 못 불러왔다. 화면을 막지 않게 따로 스레드에서, BDC 3070·3076 을 UDS 22 로 읽고
// 결과 한 줄을 다음 버튼 때 오른쪽 위에. 자세한 기록 /dev/shmem/mini-ambient-bdc.log(설치 앱 'BDC 읽기'의 '지난 실행 결과').
// 배치·번호: tools/ambient/ambient_layout.py, ambient_app.py 와 같음.
#undef ID6_NATIVE_APP_ACCENT
#include "plugin_factory.h"
#include "gauge_preferences.h"
#include "ko_text.h"
#include <pthread.h>
#include <stdio.h>
#include <string.h>
extern "C" {
#include "most_link.h"
#include "dsi_abi.h"
}

namespace {
const char kPrefs[] = "/var/opt/hmi/data/ID5/MINIAmbient.prefs";
const char kApply[] = "/var/opt/hmi/data/ID5/MINIAmbient.apply";
const char kCheckLog[] = "/dev/shmem/mini-ambient-bdc.log";

// BDC 읽기 확인 — 플러그인 하나에 하나(MOST 클라이언트는 프로세스에 하나). 0 쉼, 1 도는 중, 2 결과 있음.
volatile int g_check;
char g_checkMsg[96];

void hexLine(FILE* f, const char* what, const unsigned char* d, size_t n) {
    fprintf(f, "%s (%u):", what, static_cast<unsigned>(n));
    for (size_t i = 0; i < n; ++i) fprintf(f, " %02x", d[i]);
    fprintf(f, "\n");
}

// 한 DID 를 22 로 읽음. 거절이 세션 탓(7F 22 7F/31/22)이면 10 03 뒤 한 번 더. 읽은 바이트 수(DID 뒤), 0 = 못 읽음.
size_t readDid(FILE* f, unsigned did, unsigned* nrc, bool* silent) {
    static unsigned char resp[MOST_INNER_MAX];
    for (int attempt = 0; attempt < 2; ++attempt) {
        const unsigned char rq[3] = {0x22, static_cast<unsigned char>(did >> 8), static_cast<unsigned char>(did)};
        size_t len = 0;
        enum most_rc r = most_request_wait(0x40, rq, 3, resp, sizeof resp, &len, 2000);
        if (r == MOST_REPLY && len >= 3 && resp[0] == 0x62) {
            char what[24]; snprintf(what, sizeof what, "40 %04x", did);
            hexLine(f, what, resp + 3, len - 3);
            return len - 3;
        }
        if (r == MOST_REPLY && len >= 3 && resp[0] == 0x7F) {
            *nrc = resp[2];
            fprintf(f, "40 %04x refused %02x\n", did, resp[2]);
            if (attempt == 0 && (resp[2] == 0x7F || resp[2] == 0x31 || resp[2] == 0x22)) {
                const unsigned char ext[2] = {0x10, 0x03};   // 확장 진단 세션(읽기 권한만 바뀜, 쓰기 아님)
                size_t l2 = 0;
                enum most_rc r2 = most_request_wait(0x40, ext, 2, resp, sizeof resp, &l2, 2000);
                fprintf(f, "40 10 03: %s\n", r2 == MOST_REPLY && l2 >= 1 && resp[0] == 0x50 ? "ok" : "no");
                continue;
            }
            return 0;
        }
        fprintf(f, "40 %04x: %s\n", did, r == MOST_TIMEOUT ? "no answer" : r == MOST_NOROUTE ? "the tunnel refused" : "the tunnel closed");
        if (r == MOST_TIMEOUT) *silent = true;
        return 0;
    }
    return 0;
}

void* checkThread(void*) {
    char msg[96];
    FILE* f = fopen(kCheckLog, "w");
    if (f) fprintf(f, "bdc read: start (MINIAmbient in the HMI, MOST tunnel 06.f0, UDS 22 only, read only)\n");
    enum most_open_rc orc = most_open(5000);
    if (orc != MOST_UP) {
        const char* why = orc == MOST_NO_LIBRARY ? (most_dsi_error()[0] ? most_dsi_error() : "no DSI library")
                        : orc == MOST_NO_TARGET ? "no diagnosis tunnel" : "no MOST server";
        if (f) fprintf(f, "bdc read: the MOST tunnel did not open (%s)\n", why);
        snprintf(msg, sizeof msg, ko::pick("BDC: MOST tunnel not open (%s)", "BDC: MOST 통로 안 열림 (%s)"), why);
    } else {
        unsigned nrc = 0; bool silent = false;
        if (f) fprintf(f, "bdc read: tunnel open\n");
        size_t a = f ? readDid(f, 0x3070, &nrc, &silent) : 0;
        size_t b = f ? readDid(f, 0x3076, &nrc, &silent) : 0;
        if (b) snprintf(msg, sizeof msg, ko::pick("BDC read OK: 3070 %u, 3076 %u bytes", "BDC 읽기 됨: 3070 %u, 3076 %u바이트"),
                        static_cast<unsigned>(a), static_cast<unsigned>(b));
        else if (nrc) snprintf(msg, sizeof msg, ko::pick("BDC refused the read (%02X)", "BDC 가 읽기를 거절 (%02X)"), nrc);
        else if (silent) snprintf(msg, sizeof msg, "%s", ko::pick("BDC did not answer", "BDC 응답 없음"));
        else snprintf(msg, sizeof msg, "%s", ko::pick("BDC: no colour table read", "BDC: 색 표를 못 읽음"));
    }
    if (f) { fprintf(f, "bdc read: %s\nbdc read: done\n", msg); fclose(f); }
    most_close();   // 이 스레드만 기다림(화면은 안 막음)
    memcpy(g_checkMsg, msg, sizeof g_checkMsg);
    __atomic_store_n(&g_check, 2, __ATOMIC_RELEASE);
    return 0;
}
const unsigned char kDefaults[2][6][3] = {
    {{235,240,254},{60,230,170},{0,200,210},{30,90,254},{150,90,254},{254,90,180}},   // tools/ambient/ambient_layout.py DEFAULTS
    {{254,20,20},{254,110,0},{254,190,0},{40,220,60},{20,70,254},{220,0,200}}};
const char* const kSetName[2] = {"라운지", "스포츠"};
const char* const kSetKey[2] = {"lounge", "sport"};
// 그림
// 55000~65535 안(실차에서 그림이 나오는 구간) — tools/ambient/ambient_layout.py 와 같음
const unsigned IMG_CLEAR = 60001, IMG_OUTLINE = 60002, IMG_SET_TEXT = 60010, IMG_APPLY_TEXT = 60014;
const unsigned IMG_RING = 60100, IMG_SET_FILL = 60400, IMG_APPLY_FILL = 60700, IMG_LINE = 61000;
const unsigned IMG_BAR = 61300, IMG_SWATCH = 61500;
// 모델
const unsigned M_LINE = 65300, M_SET_FILL = 210, M_SET_TEXT = 212, M_APPLY_FILL = 214, M_APPLY_TEXT = 215, M_RING = 216;
const unsigned M_BAR = 217, M_SWATCH = 220, M_OUTLINE = 226;
const unsigned M_HEX = 240, M_CAP_TOGGLE = 243, M_VALUE = 244;
// 동작
const unsigned A_SET = 30, A_MINUS = 40, A_SLOT = 50, A_RESET = 60, A_APPLY = 61;
const unsigned A_TOUCH = 100, kCells = 52;   // 막대 위치 터치: A_TOUCH + 채널*52 + 칸, 값 = 칸*5

unsigned level(unsigned v) { return (v + 42) / 85; }   // 4단계(0·85·170·255) — tools/ambient/ambient_layout.py LEVELS 와 같음
}

template <unsigned N> struct TouchReg;

class MINIAmbient : public bmw::PluginApp {
    template <unsigned N> friend struct TouchReg;
    unsigned char colour_[2][6][3];
    unsigned set_, slot_;
    char result_[96];  // 끝난 확인의 결과 한 줄, 한 번 보이고 비움

    unsigned char* cur() { return colour_[set_][slot_]; }
    void load() {
        memcpy(colour_, kDefaults, sizeof colour_);
        set_ = slot_ = 0;
        FILE* f = fopen(kPrefs, "rb");
        if (!f) return;
        unsigned char d[4 + sizeof colour_];
        bool ok = fread(d, 1, sizeof d, f) == sizeof d && fgetc(f) == EOF && d[0] == 'A' && d[1] == 1 && d[2] < 2 && d[3] < 6;
        fclose(f);
        if (!ok) return;
        set_ = d[2]; slot_ = d[3];
        memcpy(colour_, d + 4, sizeof colour_);
    }
    // 바꿀 때마다 저장(다음에 열어도 그대로). 실패하면 오른쪽 위에 알림.
    void commit(const char* status = 0) {
        unsigned char d[4 + sizeof colour_] = {'A', 1, static_cast<unsigned char>(set_), static_cast<unsigned char>(slot_)};
        memcpy(d + 4, colour_, sizeof colour_);
        const bool ok = savePersistentBytes(kPrefs, d, sizeof d);
        draw(ok ? status : ko::pick("Could not save the setting", "설정 저장 실패"));
    }
    void reapCheck() {
        if (__atomic_load_n(&g_check, __ATOMIC_ACQUIRE) != 2) return;
        memcpy(result_, g_checkMsg, sizeof result_);
        __atomic_store_n(&g_check, 0, __ATOMIC_RELEASE);
    }
    // '적용' 때 한 번: 읽기만 하는 확인을 따로 스레드에서(이미 도는 중이면 그대로).
    int startCheck() {
        reapCheck();
        int idle = 0;
        if (!__atomic_compare_exchange_n(&g_check, &idle, 1, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) return 1;
        pthread_t t;
        const bool ok = pthread_create(&t, 0, checkThread, 0) == 0;
        if (ok) pthread_detach(t);
        if (!ok) { __atomic_store_n(&g_check, 0, __ATOMIC_RELEASE); return -1; }
        return 0;
    }
    void caption(const char* status) {
        char t[96];
        reapCheck();
        if (!status && result_[0]) { status = result_; }
        if (status) snprintf(t, sizeof t, "%s", status);
        else snprintf(t, sizeof t, ko::pick("%s - roof toggle colour %u", "%s · 천장 토글 %u번째 색"), ko::on() ? kSetName[set_] : kSetKey[set_], slot_ + 1);
        ko::text(this, M_CAP_TOGGLE, t);
        if (status == result_) result_[0] = 0;
    }
    void draw(const char* status = 0) {
        const unsigned char* c = cur();
        const unsigned q = level(c[0]) * 16 + level(c[1]) * 4 + level(c[2]);
        const bool dark = 299u * c[0] + 587u * c[1] + 114u * c[2] > 170000u;
        updateModel(M_LINE, bmw::ImageID(IMG_LINE + q));
        updateModel(M_RING, bmw::ImageID(IMG_RING + q));
        for (unsigned k = 0; k < 2; ++k) {
            updateModel(M_SET_FILL + k, bmw::ImageID(k == set_ ? IMG_SET_FILL + q : IMG_CLEAR));
            updateModel(M_SET_TEXT + k, bmw::ImageID(IMG_SET_TEXT + 2 * k + (k == set_ && dark ? 1 : 0)));
        }
        updateModel(M_APPLY_FILL, bmw::ImageID(IMG_APPLY_FILL + q));
        updateModel(M_APPLY_TEXT, bmw::ImageID(IMG_APPLY_TEXT + (dark ? 1 : 0)));
        char t[64];
        for (unsigned i = 0; i < 3; ++i) {
            updateModel(M_BAR + i, bmw::ImageID(IMG_BAR + i * 64 + (c[i] + 2) / 5));
            snprintf(t, sizeof t, "%u", c[i]);
            ko::text(this, M_VALUE + i, t);
        }
        for (unsigned k = 0; k < 6; ++k) {
            updateModel(M_SWATCH + k, bmw::ImageID(IMG_SWATCH + set_ * 6 + k));
            updateModel(M_OUTLINE + k, bmw::ImageID(k == slot_ ? IMG_OUTLINE : IMG_CLEAR));
        }
        snprintf(t, sizeof t, "#%02X%02X%02X", c[0], c[1], c[2]);
        ko::text(this, M_HEX, t);
        caption(status);
    }
    template <unsigned S> bool pickSet(const bmw::Parcel&) { set_ = S; slot_ = 0; commit(); return true; }
    template <unsigned K> bool pickSlot(const bmw::Parcel&) { slot_ = K; commit(); return true; }
    template <unsigned Ch, int D> bool step(const bmw::Parcel&) {
        int v = cur()[Ch] + D;
        cur()[Ch] = static_cast<unsigned char>(v < 0 ? 0 : v > 255 ? 255 : v);
        commit(); return true;
    }
    void regTouch(bmw::Delegate<bool, const bmw::Parcel&>& a);
    template <unsigned I> bool touch(const bmw::Parcel&) {
        cur()[I / kCells] = static_cast<unsigned char>(I % kCells * 5 > 255 ? 255 : I % kCells * 5);
        commit(); return true;
    }
    bool reset(const bmw::Parcel&) {
        memcpy(cur(), kDefaults[set_][slot_], 3);
        commit(ko::pick("Restored factory colour", "순정 색으로 되돌림")); return true;
    }
    bool apply(const bmw::Parcel&) {
        // 차에 쓰는 프로그램(다음 단계)이 읽을 요청: 첫 줄 = 이번에 고른 칸, 그 아래 12칸 전체
        char text[512]; int n = 0;
        n += snprintf(text + n, sizeof text - n, "apply %s %u %u %u %u\n", kSetKey[set_], slot_ + 1, cur()[0], cur()[1], cur()[2]);
        for (unsigned s = 0; s < 2; ++s)
            for (unsigned k = 0; k < 6; ++k)
                n += snprintf(text + n, sizeof text - n, "%s %u %u %u %u\n", kSetKey[s], k + 1, colour_[s][k][0], colour_[s][k][1], colour_[s][k][2]);
        bool ok = savePersistentBytes(kApply, reinterpret_cast<const unsigned char*>(text), static_cast<size_t>(n));
        const int c = ok ? startCheck() : -1;
        draw(!ok ? ko::pick("Could not save", "저장 실패")
                 : c == 0 ? ko::pick("Saved - checking the BDC (read only), result on the next press", "저장됨 · BDC 확인 중(읽기만) — 10초 뒤 아무 버튼")
                 : c == 1 ? ko::pick("The BDC check is still running", "BDC 확인이 아직 도는 중 — 잠시 뒤 아무 버튼")
                          : ko::pick("Saved - the BDC check did not start", "저장됨 · BDC 확인을 못 띄움"));
        return true;
    }

public:
    MINIAmbient(bmw::IDispatcher& d, bmw::BasicString<char> name, unsigned maj, unsigned min,
                bmw::RHMIInterfaceVersion v, const bmw::Bundle& cfg, const bmw::Bundle& res)
        : PluginApp(d, name, maj, min, v, cfg, res), set_(0), slot_(0) { memcpy(colour_, kDefaults, sizeof colour_); result_[0] = 0; }
    virtual bool onFinalize() { return true; }   // 도는 확인은 스스로 끝남(읽기 두 번, 각 2초 한도)
    virtual bool onInit() {
        typedef bmw::Delegate<bool, const bmw::Parcel&> Action;
        Action a; a.m_obj = this;
#define ON(id, ...) a.m_exec = &Action::execImpl<MINIAmbient, &MINIAmbient::__VA_ARGS__ >; addHandler(id, a)
        ON(A_SET, pickSet<0>); ON(A_SET + 1, pickSet<1>);
        ON(A_MINUS, step<0, -1>); ON(A_MINUS + 1, step<0, 1>);
        ON(A_MINUS + 2, step<1, -1>); ON(A_MINUS + 3, step<1, 1>);
        ON(A_MINUS + 4, step<2, -1>); ON(A_MINUS + 5, step<2, 1>);
        ON(A_SLOT, pickSlot<0>); ON(A_SLOT + 1, pickSlot<1>); ON(A_SLOT + 2, pickSlot<2>);
        ON(A_SLOT + 3, pickSlot<3>); ON(A_SLOT + 4, pickSlot<4>); ON(A_SLOT + 5, pickSlot<5>);
        ON(A_RESET, reset); ON(A_APPLY, apply);
#undef ON
        regTouch(a);
        load();
        draw();
        return true;
    }
};

// 막대 칸 156개 처리기 등록(칸마다 따로 — iDrive 는 어느 버튼인지 동작 번호로만 알려 줌)
template <unsigned N> struct TouchReg {
    static void go(MINIAmbient* app, bmw::Delegate<bool, const bmw::Parcel&>& a) {
        TouchReg<N - 1>::go(app, a);
        a.m_exec = &bmw::Delegate<bool, const bmw::Parcel&>::execImpl<MINIAmbient, &MINIAmbient::touch<N - 1> >;
        app->addHandler(A_TOUCH + N - 1, a);
    }
};
template <> struct TouchReg<0> { static void go(MINIAmbient*, bmw::Delegate<bool, const bmw::Parcel&>&) {} };

void MINIAmbient::regTouch(bmw::Delegate<bool, const bmw::Parcel&>& a) { TouchReg<3 * kCells>::go(this, a); }

extern "C" {
PluginAppInfo pluginAppInfo = {1, "MINIAmbient", "owner-development", 1, create_app<MINIAmbient>, destroy_app};
}
