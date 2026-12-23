#ifndef DECK_BASE_H
#define DECK_BASE_H
// MINI APPS (2026-12-23): 게이지 덱(BoostDeck·ShiftDeck·LaunchDeck·EngineCodes·MINIAmbient)을 iDrive 한 앱으로 묶기 위한
// 베이스 전환.  CalgonDD/Custom-ID6-Apps 의 "M Apps" 개념(한 호스트 플러그인 + SubApp)을 참고만 하고, 코드는 우리(MIT 베이스)가 새로 씀.
//
//  - 일반 빌드(MINIAPPS 미정의): DECK_BASE = bmw::PluginApp — 덱마다 독립 .so/앱(지금 그대로).
//  - 병합 빌드(-DMINIAPPS):      DECK_BASE = miniapps::SubApp — 덱은 프레임워크 앱이 아니라, 유일한 실제 앱(호스트,
//                               mini_apps.cpp)에 자기 호출을 '덱 id 베이스'를 더해 넘기는 얇은 중계.  프레임워크에
//                               붙는 bmw::PluginApp 은 호스트 하나뿐이다.
//
// id 공간: 덱마다 base(0, 0x4000, 0x8000, …)를 두고, 모델/컴포넌트/액션/상태/이벤트 id 에 base 를 더한다.  ImageID/TextID 의
// '값'(그림·문자 리소스 id)은 더하지 않는다(공유 리소스 풀) — updateModel 의 첫 인자 model 에만 base 를 더한다.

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

    void bind(bmw::PluginApp* host, unsigned base) { host_ = host; base_ = base; }

    // --- 덱이 호출하는 메서드: model/컴포넌트/액션/상태/이벤트 id 에 base 를 더해 호스트로 중계 ---
    void updateModel(unsigned m, const bmw::DataTableBase& t)     { if (host_) host_->updateModel(base_ + m, t); }
    void updateModel(unsigned m, const bmw::BasicString<char>& s){ if (host_) host_->updateModel(base_ + m, s); }
    void updateModel(unsigned m, int v)                          { if (host_) host_->updateModel(base_ + m, v); }
    void updateModel(unsigned m, bool v)                         { if (host_) host_->updateModel(base_ + m, v); }
    void updateModel(unsigned m, const bmw::ImageID& i)          { if (host_) host_->updateModel(base_ + m, i); }
    void updateModel(unsigned m, const bmw::TextID& t)           { if (host_) host_->updateModel(base_ + m, t); }
    void setProperty(unsigned c, unsigned p, const bmw::Parcel& v){ if (host_) host_->setProperty(base_ + c, p, v); }
    void triggerEvent(unsigned e)                                { if (host_) host_->triggerEvent(base_ + e); }
    void triggerEvent(unsigned e, const bmw::Parcel& v)          { if (host_) host_->triggerEvent(base_ + e, v); }
    void addHandler(unsigned a, const bmw::Delegate<bool, const bmw::Parcel&>& d)              { if (host_) host_->addHandler(base_ + a, d); }
    void addHandler(unsigned s, unsigned a, const bmw::Delegate<bool, const bmw::Parcel&>& d)  { if (host_) host_->addHandler(base_ + s, base_ + a, d); }

    // --- 덱이 오버라이드하는 것(프레임워크가 호스트로 보내면 호스트가 id 범위로 골라 base 를 뺀 뒤 넘긴다) ---
    virtual bool onInit() { return true; }
    virtual bool invokeDataUpdate(unsigned, const bmw::Parcel&) { return false; }
};

} // namespace miniapps
#define DECK_BASE miniapps::SubApp
#else
#define DECK_BASE bmw::PluginApp
#endif

#endif // DECK_BASE_H
