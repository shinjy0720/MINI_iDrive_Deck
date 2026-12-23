#ifndef DECK_BASE_H
#define DECK_BASE_H
// MINI APPS (2026-12-23): 게이지 덱(BoostDeck·ShiftDeck·LaunchDeck·EngineCodes)을 iDrive 한 앱으로 묶기 위한
// 베이스 전환.  CalgonDD/Custom-ID6-Apps 의 "M Apps" 개념(한 호스트 플러그인 + SubApp)을 참고만 하고, 코드는 우리(MIT 베이스)가 새로 씀.
//
//  - 일반 빌드(MINIAPPS 미정의): DECK_BASE = bmw::PluginApp — 덱마다 독립 .so/앱(지금 그대로).
//  - 병합 빌드(-DMINIAPPS):      DECK_BASE = miniapps::SubApp — 덱은 프레임워크 앱이 아니라, 유일한 실제 앱(호스트,
//                               mini_apps.cpp)에 자기 호출을 '덱 id 베이스'를 더해 넘기는 얇은 중계.  프레임워크에
//                               붙는 bmw::PluginApp 은 호스트 하나뿐이다.
//
// id 공간(12/24): RHMI 번호는 16비트(0x10000 씩 더한 판은 실차에서 앱이 아예 안 떴음). 덱마다 번호표(miniapps_ids.h,
// merge_apps.build_idmap 이 만들고 빌드가 대조)로 모델/컴포넌트/액션/상태 번호를 병합 앱 번호로 바꿔 호스트에 넘긴다.
// Boost(호스트, 덱 0)는 표가 없어 그대로. ImageID 값은 번호표가 아니라 충돌 번호만 remap_image 로(= merge_apps.REMAP).

#include "bmw_list.h"
#ifdef MINIAPPS
#include "miniapps_ids.h"
#endif

#ifdef MINIAPPS
namespace miniapps {

class SubApp {
public:
    bmw::PluginApp* host_;   // 프레임워크에 붙은 실제 앱(MiniApps)
    unsigned        deck_;   // 덱 순서(0 Boost·1 Shift·2 Launch·3 EngineCodes = merge_apps.DECKS)

    // 덱 생성자는 : DECK_BASE(disp,name,maj,mn,rhmi,cfg,res) 로 부른다 — 여기선 전부 무시하고, 호스트가 생성 뒤 bind() 로 연결.
    SubApp(bmw::IDispatcher&, bmw::BasicString<char>, unsigned, unsigned,
           bmw::RHMIInterfaceVersion, const bmw::Bundle&, const bmw::Bundle&)
        : host_(0), deck_(0) {}
    virtual ~SubApp() {}

    void attachHost(bmw::PluginApp* host, unsigned deck) { host_ = host; deck_ = deck; }   // 소켓 ::bind 와 안 겹치게 bind 아님

    // 덱 자기 번호 → 병합 앱 번호. 표에 없는 번호: 64800 이상(커버·프레임워크 고정)은 그대로, 그 아래는 0 = 보내지 않음
    // (이 덱 XML 에 없는 번호를 그대로 넘기면 다른 덱의 같은 번호를 건드림 — 0x10000 판에선 범위가 달라 상관없었음)
    unsigned id(unsigned x) const {
        if (deck_ >= sizeof kIdMaps / sizeof kIdMaps[0] || !kIdMaps[deck_].t) return x;
        const unsigned short (*t)[2] = kIdMaps[deck_].t;
        unsigned lo = 0, hi = kIdMaps[deck_].n;
        while (lo < hi) {
            unsigned mid = (lo + hi) >> 1;
            if (t[mid][0] < x) lo = mid + 1; else hi = mid;
        }
        return lo < kIdMaps[deck_].n && t[lo][0] == x ? t[lo][1] : (x >= 64800u ? x : 0u);
    }

    // ko::text 의 유니코드(한글) 입구 — 프레임워크 updateModel(wchar_t*) 를 호스트에 base 더해 적용
    void updateModelWide(void (*fn)(bmw::PluginApp*, unsigned, const wchar_t*), unsigned m, const wchar_t* w) { if (fn && host_) { unsigned k = id(m); if (k) fn(host_, k, w); } }
    // 덱의 자기 스케줄 메시지(각 덱 고유 poll 키) — 그대로 호스트가 큐에 넣고, 돌아오면 invokeDataUpdate 로 덱에 라우팅
    void post(const bmw::Message& m)               { if (host_) host_->post(m); }
    void post(const bmw::Message& m, unsigned ms)  { if (host_) host_->post(m, ms); }

    // --- 덱이 호출하는 메서드: model/컴포넌트/액션/상태/이벤트 번호를 병합 앱 번호로 바꿔 호스트로 중계 ---
    void updateModel(unsigned m, const bmw::DataTableBase& t)     { if (host_) { unsigned k = id(m); if (k) host_->updateModel(k, t); } }
    void updateModel(unsigned m, const bmw::BasicString<char>& s){ if (host_) { unsigned k = id(m); if (k) host_->updateModel(k, s); } }
    void updateModel(unsigned m, int v)                          { if (host_) { unsigned k = id(m); if (k) host_->updateModel(k, v); } }
    void updateModel(unsigned m, bool v)                         { if (host_) { unsigned k = id(m); if (k) host_->updateModel(k, v); } }
    // 그림(ImageID) 값은 base 를 더하지 않는다 — 실차는 55000~65535 밖 그림을 안 띄움(오프셋하면 범위 밖).
    // 대신 '충돌(같은 번호·다른 그림) id 만' 빈 창(60000~)으로 재배치(remap_image). merge_apps.REMAP 과 반드시 일치.
    unsigned remap_image(unsigned id) const {
        if (id >= 65200) return id;              // 공유 프레임워크 그림 고정
        if (deck_ == 1) { if (id >= 57000 && id <= 57014) return 60000 + (id - 57000); if (id == 64802) return 60015; }
        else if (deck_ == 2) { if (id == 64802) return 60016; }
        else if (deck_ == 3) { if (id == 64802) return 60017; }
        return id;                               // Boost(호스트)·나머지는 그대로
    }
    void updateModel(unsigned m, const bmw::ImageID& i)          { if (host_) { bmw::ImageID j = i; j.id = remap_image(i.id); { unsigned k = id(m); if (k) host_->updateModel(k, j); } } }
    void updateModel(unsigned m, const bmw::TextID& t)           { if (host_) { unsigned k = id(m); if (k) host_->updateModel(k, t); } }
    void setProperty(unsigned c, unsigned p, const bmw::Parcel& v){ if (host_) { unsigned k = id(c); if (k) host_->setProperty(k, p, v); } }
    void triggerEvent(unsigned e)                                { if (host_) { unsigned k = id(e); if (k) host_->triggerEvent(k); } }
    void triggerEvent(unsigned e, const bmw::Parcel& v)          { if (host_) { unsigned k = id(e); if (k) host_->triggerEvent(k, v); } }
    void addHandler(unsigned a, const bmw::Delegate<bool, const bmw::Parcel&>& d)              { if (host_) { unsigned k = id(a); if (k) host_->addHandler(k, d); } }
    // 2-인자는 (상태 id, 이벤트 id) — 상태만 바꾸고, 이벤트(11=가시성 등 프레임워크 고정)는 그대로 둔다.
    void addHandler(unsigned state, unsigned event, const bmw::Delegate<bool, const bmw::Parcel&>& d)  { if (host_) { unsigned k = id(state); if (k) host_->addHandler(k, event, d); } }

    // --- 덱이 오버라이드하는 것(호스트가 넘겨 줌) ---
    virtual bool onInit() { return true; }
    virtual bool onFinalize() { return true; }   // 덱의 작업 프로세스 정리 — 호스트 onFinalize 가 넘겨 줌
    virtual bool invokeDataUpdate(unsigned, const bmw::Parcel&) { return false; }   // false = 내 키 아님
};

} // namespace miniapps
#define DECK_BASE miniapps::SubApp
#else
#define DECK_BASE bmw::PluginApp
#endif

#endif // DECK_BASE_H
