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
// id 공간: 덱마다 base(0, 0x10000, 0x20000, 0x30000 — mini_apps.cpp kBase = merge_apps.DECKS)를 두고, 모델/컴포넌트/액션/상태
// id 에 base 를 더한다.  ImageID 값은 더하지 않고 충돌 번호만 remap_image 로 옮긴다(= merge_apps.REMAP, 빌드 때 대조).

#include "bmw_list.h"

#ifdef MINIAPPS
namespace miniapps {

class SubApp {
public:
    bmw::PluginApp* host_;   // 프레임워크에 붙은 실제 앱(MiniApps)
    unsigned        base_;   // 이 덱의 id 오프셋

    // 덱 생성자는 : DECK_BASE(disp,name,maj,mn,rhmi,cfg,res) 로 부른다 — 여기선 전부 무시하고, 호스트가 생성 뒤 bind() 로 연결.
    SubApp(bmw::IDispatcher&, bmw::BasicString<char>, unsigned, unsigned,
           bmw::RHMIInterfaceVersion, const bmw::Bundle&, const bmw::Bundle&)
        : host_(0), base_(0) {}
    virtual ~SubApp() {}

    void attachHost(bmw::PluginApp* host, unsigned base) { host_ = host; base_ = base; }   // 소켓 ::bind 와 안 겹치게 bind 아님

    // ko::text 의 유니코드(한글) 입구 — 프레임워크 updateModel(wchar_t*) 를 호스트에 base 더해 적용
    void updateModelWide(void (*fn)(bmw::PluginApp*, unsigned, const wchar_t*), unsigned m, const wchar_t* w) { if (fn && host_) fn(host_, base_ + m, w); }
    // 덱의 자기 스케줄 메시지(각 덱 고유 poll 키) — 그대로 호스트가 큐에 넣고, 돌아오면 invokeDataUpdate 로 덱에 라우팅
    void post(const bmw::Message& m)               { if (host_) host_->post(m); }
    void post(const bmw::Message& m, unsigned ms)  { if (host_) host_->post(m, ms); }

    // --- 덱이 호출하는 메서드: model/컴포넌트/액션/상태/이벤트 id 에 base 를 더해 호스트로 중계 ---
    void updateModel(unsigned m, const bmw::DataTableBase& t)     { if (host_) host_->updateModel(base_ + m, t); }
    void updateModel(unsigned m, const bmw::BasicString<char>& s){ if (host_) host_->updateModel(base_ + m, s); }
    void updateModel(unsigned m, int v)                          { if (host_) host_->updateModel(base_ + m, v); }
    void updateModel(unsigned m, bool v)                         { if (host_) host_->updateModel(base_ + m, v); }
    // 그림(ImageID) 값은 base 를 더하지 않는다 — 실차는 55000~65535 밖 그림을 안 띄움(오프셋하면 범위 밖).
    // 대신 '충돌(같은 번호·다른 그림) id 만' 빈 창(60000~)으로 재배치(remap_image). merge_apps.REMAP 과 반드시 일치.
    unsigned remap_image(unsigned id) const {
        if (id >= 65200) return id;              // 공유 프레임워크 그림 고정
        if (base_ == 0x10000) { if (id >= 57000 && id <= 57014) return 60000 + (id - 57000); if (id == 64802) return 60015; }
        else if (base_ == 0x20000) { if (id == 64802) return 60016; }
        else if (base_ == 0x30000) { if (id == 64802) return 60017; }
        return id;                               // Boost(호스트)·나머지는 그대로
    }
    void updateModel(unsigned m, const bmw::ImageID& i)          { if (host_) { bmw::ImageID j = i; j.id = remap_image(i.id); host_->updateModel(base_ + m, j); } }
    void updateModel(unsigned m, const bmw::TextID& t)           { if (host_) host_->updateModel(base_ + m, t); }
    void setProperty(unsigned c, unsigned p, const bmw::Parcel& v){ if (host_) host_->setProperty(base_ + c, p, v); }
    void triggerEvent(unsigned e)                                { if (host_) host_->triggerEvent(base_ + e); }
    void triggerEvent(unsigned e, const bmw::Parcel& v)          { if (host_) host_->triggerEvent(base_ + e, v); }
    void addHandler(unsigned a, const bmw::Delegate<bool, const bmw::Parcel&>& d)              { if (host_) host_->addHandler(base_ + a, d); }
    // 2-인자는 (상태 id, 이벤트 id) — 상태만 base 를 더하고, 이벤트(11=가시성 등 프레임워크 고정)는 그대로 둔다.
    void addHandler(unsigned state, unsigned event, const bmw::Delegate<bool, const bmw::Parcel&>& d)  { if (host_) host_->addHandler(base_ + state, event, d); }

    // --- 덱이 오버라이드하는 것(프레임워크가 호스트로 보내면 호스트가 id 범위로 골라 base 를 뺀 뒤 넘긴다) ---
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
