// MINI 엠비언트 조명(MINIAmbient) — iDrive 게이지와 같은 자리에 설치되는 MINI 한글판 플러그인.
// 순정 12색(라운지 6: MID·GREEN, 스포츠 6: SPORT — 천장 토글로 고름)의 각 칸 RGB 를 고르고 저장한다.
// 차(BDC)에 쓰는 일은 아직 하지 않는다: 컬러 표 위치를 실차에서 확인하기 전이라 '적용'은 요청 파일만 남긴다.
// 배치·번호: tools/ambient/ambient_layout.py, ambient_app.py 와 같음.
#undef ID6_NATIVE_APP_ACCENT
#include "plugin_factory.h"
#include "gauge_preferences.h"
#include "ko_text.h"
#include <stdio.h>
#include <string.h>

namespace {
const char kPrefs[] = "/var/opt/hmi/data/ID5/MINIAmbient.prefs";
const char kApply[] = "/var/opt/hmi/data/ID5/MINIAmbient.apply";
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
    void caption(const char* status) {
        char t[96];
        if (status) snprintf(t, sizeof t, "%s", status);
        else snprintf(t, sizeof t, ko::pick("%s - roof toggle colour %u", "%s · 천장 토글 %u번째 색"), ko::on() ? kSetName[set_] : kSetKey[set_], slot_ + 1);
        ko::text(this, M_CAP_TOGGLE, t);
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
        draw(ok ? ko::pick("Saved - writing to the car comes later", "저장됨 · 차에 쓰기는 BDC 확인 뒤")
                : ko::pick("Could not save", "저장 실패"));
        return true;
    }

public:
    MINIAmbient(bmw::IDispatcher& d, bmw::BasicString<char> name, unsigned maj, unsigned min,
                bmw::RHMIInterfaceVersion v, const bmw::Bundle& cfg, const bmw::Bundle& res)
        : PluginApp(d, name, maj, min, v, cfg, res), set_(0), slot_(0) { memcpy(colour_, kDefaults, sizeof colour_); }
    virtual bool onFinalize() { return true; }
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
