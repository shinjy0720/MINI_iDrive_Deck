// MINI APPS (2026-12-23): 게이지 4덱(BoostDeck·ShiftDeck·LaunchDeck·EngineCodes)을 iDrive 한 앱으로.
// 프레임워크에 붙는 실제 bmw::PluginApp 은 이 호스트 하나뿐.  각 덱은 miniapps::SubApp 으로 만들어 host 에 'id 베이스'를
// 더해 중계한다(deck_base.h).  좌측 스트립 전환은 병합 XML 의 raAction(targetState)로 처리 — 호스트는 생성·연결·입력 라우팅만.
//
// 이 파일은 병합 빌드(-DMINIAPPS)에서만 쓴다.  일반 빌드에선 각 덱이 자기 .so/앱으로 남는다(폴백).

#include "plugin_factory.h"
#include "deck_base.h"

#ifdef MINIAPPS

// 각 덱 .cpp 의 #ifdef MINIAPPS 에서 정의한 팩토리. 덱 쪽이 extern "C" { } 안에 정의하므로 여기도 C 이름으로 선언해야 한다
// (12/24: C++ 이름으로 선언해 .so 에 make_* 가 '없는 이름'으로 남았고, 실차에서 앱이 아예 로드 안 됨 — build.sh 가 이제 잡음).
extern "C" {
miniapps::SubApp* make_BoostDeck  (bmw::IDispatcher&, bmw::BasicString<char>, bmw::RHMIInterfaceVersion, const bmw::Bundle&, const bmw::Bundle&);
miniapps::SubApp* make_ShiftDeck  (bmw::IDispatcher&, bmw::BasicString<char>, bmw::RHMIInterfaceVersion, const bmw::Bundle&, const bmw::Bundle&);
miniapps::SubApp* make_LaunchDeck (bmw::IDispatcher&, bmw::BasicString<char>, bmw::RHMIInterfaceVersion, const bmw::Bundle&, const bmw::Bundle&);
miniapps::SubApp* make_EngineCodes(bmw::IDispatcher&, bmw::BasicString<char>, bmw::RHMIInterfaceVersion, const bmw::Bundle&, const bmw::Bundle&);
}

namespace {

// 덱 순서 = merge_apps.DECKS = miniapps_ids.h kIdMaps (0 Boost 호스트·1 Shift·2 Launch·3 EngineCodes). 엠비언트는 합본 제외.

class MiniApps : public bmw::PluginApp {
    bmw::IDispatcher&        disp_;
    bmw::BasicString<char>   name_;
    bmw::RHMIInterfaceVersion version_;
    const bmw::Bundle&       cfg_;
    const bmw::Bundle&       res_;
    miniapps::SubApp*        deck_[4];

public:
    MiniApps(bmw::IDispatcher& d, bmw::BasicString<char> n, unsigned maj, unsigned mn,
             bmw::RHMIInterfaceVersion v, const bmw::Bundle& c, const bmw::Bundle& r)
        : bmw::PluginApp(d, n, maj, mn, v, c, r), disp_(d), name_(n), version_(v), cfg_(c), res_(r) {
        for (int i = 0; i < 4; ++i) deck_[i] = 0;
    }
    virtual ~MiniApps() { for (int i = 0; i < 4; ++i) delete deck_[i]; }

    virtual bool onInit() {
        deck_[0] = make_BoostDeck  (disp_, name_, version_, cfg_, res_);
        deck_[1] = make_ShiftDeck  (disp_, name_, version_, cfg_, res_);
        deck_[2] = make_LaunchDeck (disp_, name_, version_, cfg_, res_);
        deck_[3] = make_EngineCodes(disp_, name_, version_, cfg_, res_);
        for (int i = 0; i < 4; ++i)
            if (deck_[i]) { deck_[i]->attachHost(this, (unsigned)i); deck_[i]->onInit(); }
        return true;
    }

    // 덱마다 작업 프로세스(수집기·워커)를 띄우므로, 앱이 끝날 때 넷 모두 정리하게 넘긴다.
    virtual bool onFinalize() {
        for (int i = 0; i < 4; ++i)
            if (deck_[i]) deck_[i]->onFinalize();
        return true;   // 단독 덱들과 같게(기본 onFinalize 는 부르지 않음)
    }

    // 각 덱의 poll 메시지는 덱마다 고유 키 — 키 맞는 덱이 처리. 아무 덱 것도 아니면 프레임워크 기본 처리로(단독 앱 때와 같음).
    virtual bool invokeDataUpdate(unsigned key, const bmw::Parcel& data) {
        for (int i = 0; i < 4; ++i)
            if (deck_[i] && deck_[i]->invokeDataUpdate(key, data)) return true;
        return bmw::PluginApp::invokeDataUpdate(key, data);
    }
};

} // namespace

PluginAppInfo pluginAppInfo = {1, "MINIApps", "owner-development", 1, create_app<MiniApps>, destroy_app};

#endif // MINIAPPS
