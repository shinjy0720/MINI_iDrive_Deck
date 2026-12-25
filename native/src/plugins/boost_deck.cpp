// Native NBT EVO RA plugin. Models are touched only on the HMI dispatcher.
// Network diagnostics run in the separate collector process, never in HmiMain3D.
#include "plugin_factory.h"
#include "deck_base.h"
#include "deck_dir.h"
#include "deck_accent.h"
#include "gauge_core.h"
#include "dial_scales.h"
#include "diagnostic_worker.h"
#include "diagnostic_gateway.h"
#include "boost_preferences.h"
#include "dct_settings.h"
#include "ko_text.h"
#include "ko_names.h"
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/wait.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#if defined(__arm__)
// C++98 target ABI gates. Host builds have 64-bit pointers and cannot prove these.
typedef char bd_pointer_size[(sizeof(void*)==4) ? 1 : -1];
typedef char bd_parcel_size[(sizeof(bmw::Parcel)==20) ? 1 : -1];
typedef char bd_message_size[(sizeof(bmw::Message)==80 && __alignof__(bmw::Message)==8) ? 1 : -1];
typedef char bd_std_string_size[(sizeof(std::string)==4) ? 1 : -1];
typedef char bd_delegate_size[(sizeof(bmw::Delegate<bool,const bmw::Parcel&>)==8) ? 1 : -1];
#endif

namespace {
// In the installed AppFramework, this message reads a UInt32 key from its
// Parcel and dispatches through the primary invokeDataUpdate virtual.
const unsigned kDataUpdateMessage = 0x40000003u;
const unsigned kPollKey = 0x4244504cu; // BDPL, private to this app
const unsigned kActivePollIntervalMs = 25u;
const unsigned kIdlePollIntervalMs = 250u;
// Without a new packet the display only changes when a reading goes stale (2.5 s or more).
const unsigned kStaleCheckMs = 250u;
const unsigned kMostHoldMs = 10000u;   // MOST: 화면 숫자 유지 시간
const char kCollector[] = DECK_DIR("BoostDeck") "boostdeck-collector-qnx";
// 12/24: MINI(MOST) 전용 빠른 수집기 — 한 요청에 여러 값(native/src/tools/most_collector.c). 원작 수집기는 HSFZ(gateway-ip 있을 때)와 경고음.
const char kMostCollector[] = DECK_DIR("BoostDeck") "mini-most-collector-qnx";
#ifndef X_OK
#define X_OK 1
#endif
const char kPreferences[] = "/var/opt/hmi/data/ID5/BoostDeck.prefs";
const unsigned kBarCount = 9;
const unsigned kVerticalSlot = 8;
const char* const kGaugeCaptions[][2] = {
#define SIGNAL(id, name, lo, hi, unit, wide, narrow) {wide, narrow},
#include "boost_signals.def"
#undef SIGNAL
};
const unsigned kVerticalFirst = 58000;
const unsigned kVerticalSteps = 20;
const unsigned kTransparent = 57000;
const unsigned kDialFirst = 57001;
const unsigned kCircularSteps = 12;
const unsigned kAlertSignals[] = {BD_COOLANT, BD_OIL_TEMP, BD_OIL};
// GP2 화면(사용자 12/26 시안): 숫자를 그림으로 — 칸마다 글자칸 5개(오른쪽 맞춤) + 단위 그림, 가운데 칸(9번째)은 큰 숫자를
// 가운데 맞춤(5칸/4칸 두 벌 중 글자 수 홀짝에 맞는 쪽). 그림 번호는 tools/gauge/gp_art.py(G2_*)와 같아야 함.
// 글자 그림: 0~9 숫자, 10~19 '숫자.'(점을 앞 숫자에 붙임), 20 '-'. 빈칸 = 투명.
const unsigned kGlyphSmall = 61000u, kGlyphBig = 61030u;
const unsigned kUnitSmall = 61060u, kUnitBig = 61080u;
const unsigned kBarRightFirst = 61100u;   // 오른쪽 칸 막대(오른쪽→왼쪽), 33단계
const unsigned kNameRightFirst = 61140u;  // 오른쪽 칸 이름(오른쪽 맞춤) + 신호
const unsigned kStatusOk = 61190u;        // 경고 없을 때 상태 줄 표시(초록 점)
const unsigned kStatusOff = 61191u;       // 경고 3개 모두 꺼짐(회색 점)
const unsigned kCellModel = 1400u;        // 칸 i: 1400+i*10+k(글자칸 0~4), +5 단위. 가운데: 1480~1484(5칸) 1485~1488(4칸) 1489 단위
const unsigned kRowCells = 5;
// 오른쪽 칸 단위 폭 묶음(gp2.UNIT_CLASS 와 같게, kUnitNames 순서): 묶음마다 칸 한 벌이 오른쪽 끝에 맞춰 놓여 있음
const unsigned char kUnitClass[] = {0, 2, 1, 2, 0, 1, 1, 1, 0, 3, 3, 3, 2, 2};
const unsigned kUnitClasses = 4;
const unsigned kRightClassModel = 1500u;   // 묶음 1~3: 1500 + (칸-4)*18 + (묶음-1)*6 + k
const char* const kUnitNames[] = {"", "bar", "psi", "kPa", "deg", "\260C", "\260F", "%", "V", "rpm", "km/h", "mph", "g/s", "L/h"};
unsigned unitIndex(const char* u) {
    for (unsigned k=0;k<sizeof kUnitNames/sizeof kUnitNames[0];++k) if (!strcmp(u,kUnitNames[k])) return k;
    return 0;
}
// "102.0" → 글자 그림 번호들(점은 앞 숫자에 붙임). 돌려주는 값 = 글자 수
unsigned glyphCodes(const char* text, unsigned char* out, unsigned max) {
    unsigned n=0;
    for (const char* c=text; *c && n<max; ++c) {
        if (*c>='0' && *c<='9') {
            if (c[1]=='.') { out[n++]=static_cast<unsigned char>(10+(*c-'0')); ++c; }
            else out[n++]=static_cast<unsigned char>(*c-'0');
        } else if (*c=='-') out[n++]=20;
    }
    return n;
}
const char* const kSettingLabels[] = {
    "Pressure", "Speed", "Temperature", "Gauge style", "Alert mode",
    "Coolant high", "Oil temp high", "Oil pressure low"
};
const char* const kKoSettingLabels[] = {
    "압력 단위", "속도 단위", "온도 단위", "게이지 스타일", "경고 방식",
    "냉각수 온도 높음 경고", "엔진 오일 온도 높음 경고", "유압 낮음 경고"
};
// 설정 값 글자(영어 → 한글). 단위·숫자는 그대로
const char* koValue(const char* en) {
    static const char* const map[][2] = {{"Bars", "막대"}, {"Circular dials", "원형"},
        {"Screen + soft chime", "화면 + 알림음"}, {"Screen only", "화면만"}, {"Off", "끔"}};
    if (!ko::on()) return en;
    for (unsigned i = 0; i < sizeof map / sizeof map[0]; ++i) if (!strcmp(en, map[i][0])) return map[i][1];
    return en;
}

void settingValue(const BoostPreferences& prefs, unsigned row, unsigned choice, char* text, size_t size) {
    static const char* const values[][3]={
        {"psi","bar","kPa"}, {"mph","km/h",0}, {"\260F","\260C",0},
        {"Bars","Circular dials",0}, {"Screen + soft chime","Screen only",0},
    };
    if (row<BOOST_COOLANT_ALERT) snprintf(text,size,"%s",values[row][choice]);
    else if (!choice) snprintf(text,size,"Off");
    else {
        const unsigned alarm=row-BOOST_COOLANT_ALERT, signal=kAlertSignals[alarm];
        const unsigned units=prefs.units(signal);
        const double value=bd_display_selected(signal,boostAlertThreshold(alarm,choice),units);
        const int decimals=units==1 ? (alarm==2 ? 2 : 1) : 0;
        snprintf(text,size,"%.*f %s",decimals,value,bd_unit_selected(signal,units));
    }
}
const char kAssignments[] = "/var/opt/hmi/data/ID5/BoostDeck.signals";

}

class BoostDeck : public DECK_BASE {
    int fd_;
    unsigned poll_generation_;
    unsigned gaugeAccent_;
    bd_frame frame_;
    uint64_t received_;
    uint64_t refreshed_;
    pid_t collector_;
    bool stopping_;
    bool gauges_visible_;
    BoostPreferences preferences_;
    BoostAlerts alerts_;
    pid_t tone_;
    uint64_t last_tone_;
    unsigned alert_mask_;
    uint64_t retry_at_;
    unsigned char signals_[2][kBarCount];
    bool diesel_;
    bool most_;   // 컬렉터가 MOST 로 읽는 중(느림)
    unsigned editing_;
    void loadAssignments();
    void updateAssignments();
    bool saveAssignments();
    void assignmentsChanged();
    void startVisibleCollector();
    void updateSettings();
    void updateAlerts(uint64_t now, uint64_t elapsed);
    void stopTone();
    void reapTone();
    void restartCollector();
    char labels_[kBarCount][128];
    unsigned images_[kBarCount], dials_[kBarCount];
    unsigned cells_[kBarCount][24];   // 마지막으로 보낸 글자칸·단위 그림(같으면 안 보냄)
    void showCells(unsigned slot, const char* number, const char* unit);
    // What each gauge was last built from; an unchanged gauge needs no formatting.
    struct Shown { bool valid, fresh, circular; unsigned signal, units; double value; };
    Shown shown_[kBarCount];
    void postPoll();
public:
    BoostDeck(bmw::IDispatcher& d, bmw::BasicString<char> name, unsigned maj, unsigned mn,
              bmw::RHMIInterfaceVersion rhmi, const bmw::Bundle& cfg, const bmw::Bundle& res)
        : DECK_BASE(d,name,maj,mn,rhmi,cfg,res), fd_(-1), poll_generation_(0),
          received_(0), refreshed_(0), collector_(-1), stopping_(false), gauges_visible_(false),
          tone_(-1), last_tone_(0), alert_mask_(0x80000000u),
          retry_at_(0), diesel_(false), most_(false), editing_(kBarCount) {
        resetDisplay();
    }
    virtual ~BoostDeck() { shutdown(); }
    virtual bool onInit();
    virtual bool onFinalize() { shutdown(); return true; }
    virtual bool invokeDataUpdate(unsigned key, const bmw::Parcel& data);
    bool gaugeVisibility(const bmw::Parcel&);
    bool changeDctTemperature(const bmw::Parcel&) {
        const bool saved=toggleDctTemperature();
        if (saved) restartCollector();
        updateSettings();
        updateModel(118u,bmw::BasicString<char>(saved ? "" : "Could not save DCT setting"));
        return true;
    }
    template <unsigned Row, unsigned Choice> bool changeSetting(const bmw::Parcel&) {
        if (preferences_.choice[Row]==Choice) return true;
        BoostPreferences changed=preferences_;
        changed.choice[Row]=Choice;
        if (!changed.save(kPreferences)) {
            ko::text(this,118u,ko::pick("Could not save settings","설정을 저장하지 못했습니다"));
            return true;
        }
        preferences_=changed;
        if (Row>=BOOST_COOLANT_ALERT) {
            alerts_.reset(Row-BOOST_COOLANT_ALERT);
            restartCollector();
        }
        updateModel(118u,bmw::BasicString<char>(""));
        updateSettings();
        refresh();
        return true;
    }
    template <unsigned Slot> bool editGauge(const bmw::Parcel& event) {
        bool show;
        if (event.readBool(show)) {
            if (show) {
                editing_=Slot;
                for (unsigned signal=0;signal<BD_COUNT;++signal)
                    updateModel(5300u+signal,signals_[diesel_][Slot]==signal);
            }
            else if (editing_==Slot) editing_=kBarCount;
        }
        return true;
    }
    template <unsigned Signal> bool changeGauge(const bmw::Parcel&) {
        if (editing_<kBarCount && signals_[diesel_][editing_]!=Signal) {
            unsigned char& selected=signals_[diesel_][editing_];
            const unsigned char before=selected;
            selected=Signal;
            if (saveAssignments()) assignmentsChanged();
            else {
                selected=before;
                ko::text(this,340u+editing_,ko::pick("Could not save gauge selection","게이지 선택을 저장하지 못했습니다"));
            }
        }
        return true;
    }
    template <bool Diesel> bool changeProfile(const bmw::Parcel&) {
        if (diesel_!=Diesel) {
            diesel_=Diesel;
            if (saveAssignments()) assignmentsChanged();
            else {
                diesel_=!Diesel;
                ko::text(this,360u,ko::pick("Could not save engine profile","엔진 종류를 저장하지 못했습니다"));
            }
        }
        return true;
    }
    void reapCollector() {
        if (collector_ <= 0) return;
        pid_t ended = waitpid(collector_, 0, WNOHANG);
        if (ended == collector_ || (ended<0 && errno==ECHILD && kill(collector_,0)!=0 && errno==ESRCH)) {
            collector_ = -1;
            stopping_ = false;
        }
    }
    void stopCollector() {
        reapCollector();
        if (collector_ > 0 && !stopping_) {
            kill(collector_, SIGTERM);
            stopping_ = true;
        }
    }
    void shutdown() {
        gauges_visible_=false;
        stopCollector();
        stopTone();
        if (fd_>=0) { close(fd_); fd_=-1; }
    }
    void resetDisplay() {
        memset(&frame_,0,sizeof frame_); memset(labels_,0,sizeof labels_);
        memset(images_,0,sizeof images_); memset(dials_,0,sizeof dials_); memset(cells_,0,sizeof cells_);
        memset(shown_,0,sizeof shown_);
        received_=0;
    }
    void refresh();
    void poll();
};

bool BoostDeck::onInit() {
    shutdown();
    bd_engine_scale();   // MINI: the engine the app set (3-cylinder / B46 / B48)
    resetDisplay();
    loadAssignments();
    struct sockaddr_in a;
    fd_=socket(AF_INET,SOCK_DGRAM,0);
    memset(&a,0,sizeof a); a.sin_family=AF_INET; a.sin_port=htons(BD_UDP_PORT);
    a.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    if (fd_>=0 && (fcntl(fd_,F_SETFL,O_NONBLOCK)<0 || fcntl(fd_,F_SETFD,FD_CLOEXEC)<0 ||
        bind(fd_,reinterpret_cast<struct sockaddr*>(&a),sizeof a)<0)) {
        close(fd_); fd_=-1;
    }
    bmw::Delegate<bool,const bmw::Parcel&> action;
    action.m_obj=this;
    // BMW sends event 11 with a bool when this HMI state becomes visible or hidden.
    action.m_exec=&bmw::Delegate<bool,const bmw::Parcel&>::execImpl<BoostDeck,&BoostDeck::gaugeVisibility>;
    addHandler(100u,11u,action);
    typedef bmw::Delegate<bool,const bmw::Parcel&> Action;
    action.m_exec=&Action::execImpl<BoostDeck,&BoostDeck::changeDctTemperature>;
    addHandler(5750u,action);
    typedef bool (*Handler)(void*,const bmw::Parcel&);
    static const Handler settingHandlers[BOOST_SETTING_COUNT][10] = {
#define C(row, choice) &Action::execImpl<BoostDeck,&BoostDeck::changeSetting<row, choice> >
#define TWO(row) C(row, 0), C(row, 1)
#define SIX(row) TWO(row), C(row, 2), C(row, 3), C(row, 4), C(row, 5)
#define TEN(row) SIX(row), C(row, 6), C(row, 7), C(row, 8), C(row, 9)
        {TWO(BOOST_PRESSURE), C(BOOST_PRESSURE, 2)}, {TWO(BOOST_SPEED)},
        {TWO(BOOST_TEMPERATURE)}, {TWO(BOOST_STYLE)}, {TWO(BOOST_CHIME)},
        {TEN(BOOST_COOLANT_ALERT)}, {TEN(BOOST_OIL_TEMP_ALERT)},
        {SIX(BOOST_OIL_PRESSURE_ALERT)}
#undef TEN
#undef SIX
#undef TWO
#undef C
    };
    for (unsigned row=0;row<BOOST_SETTING_COUNT;++row) {
        for (unsigned choice=0;choice<kBoostChoices[row];++choice) {
            action.m_exec=settingHandlers[row][choice];
            addHandler(2400u+20u*row+choice,action);
        }
    }
    action.m_exec=&Action::execImpl<BoostDeck,&BoostDeck::changeProfile<false> >;
    addHandler(502u,action);
    action.m_exec=&Action::execImpl<BoostDeck,&BoostDeck::changeProfile<true> >;
    addHandler(503u,action);
    static const Handler editors[] = {
#define EDIT(slot) &Action::execImpl<BoostDeck,&BoostDeck::editGauge<slot> >
        EDIT(0), EDIT(1), EDIT(2), EDIT(3), EDIT(4), EDIT(5),
        EDIT(6), EDIT(7), EDIT(8)
#undef EDIT
    };
    for (unsigned i=0;i<kBarCount;++i) {
        action.m_exec=editors[i];
        addHandler(510u+i,11u,action);
    }
    static const Handler changes[] = {
#define SIGNAL(id, name, lo, hi, unit, wide, narrow) &Action::execImpl<BoostDeck,&BoostDeck::changeGauge<BD_##id> >,
#include "boost_signals.def"
#undef SIGNAL
    };
    for (unsigned i=0;i<BD_COUNT;++i) {
        action.m_exec=changes[i];
        addHandler(600u+i,action);
    }
    preferences_.load(kPreferences);
    // MINI GP 한글판: 막대·원형 그림은 차 강조색과 상관없이 GP 빨강 한 벌(팔레트 0)만 씀
    gaugeAccent_=0;
    updateSettings();
    updateAssignments();
    if (fd_>=0) {
        ++poll_generation_;
        postPoll();
    }
    return true;
}

// MINI (12/20 실차): '설정' 화면 버튼(gp_xml 이 만든 component 602, 컨트롤러로는 선택 안 됨)으로 설정에 갔다 오면 iDrive 가
// 커서를 그 버튼에 되돌려 오른쪽에 설정 목록 미리 보기가 뜸. → 게이지 화면을 떠날 때 버튼을 숨기고(속성 3 = 보임),
// 돌아와 커서가 다른 데 잡힌 뒤(0.6초) 다시 보이게 한다.
// 12/20: '게이지 구성'(602)과 '설정'(603, 맨 오른쪽) 둘 다 터치 전용 — 둘 다 숨겼다 다시 보이게.
static const unsigned kTouchButtons[] = {602u, 603u}, kPropVisible = 3u;
static uint64_t g_show_settings_at = 0;
// 12/20 (사용자 제안): 숨겼다 보이게 해도 미리 보기가 남음 → 돌아오고 0.7초 뒤 지금 모양 버튼 동작을 한 번 실행
// (XML actionEvent 9910 = 막대 2060, 9911 = 원형 2061). 그 실행이 게이지 화면을 다시 열어 보임 신호가 또 오므로 3초 안에는 다시 안 함.
static uint64_t g_click_at = 0, g_last_click = 0;
static bool g_was_hidden = false;
static int g_shown_style = -1;   // 막대/원형 버튼 표시 — 화면이 다시 보이면 다시 보냄

template <class A> static void settingsButtonVisible(A* app, bool on) {
    for (unsigned i = 0; i < sizeof kTouchButtons / sizeof kTouchButtons[0]; ++i) {
        bmw::Parcel value(on);
        app->setProperty(kTouchButtons[i], kPropVisible, value);
    }
}

bool BoostDeck::gaugeVisibility(const bmw::Parcel& event) {
    bool visible;
    if (!event.readBool(visible) || gauges_visible_==visible) return true;
    gauges_visible_=visible;
    if (visible) g_shown_style=-1;
    if (!visible) { settingsButtonVisible(this,false); g_show_settings_at=0; g_click_at=0; g_was_hidden=true; }
    else {
        const uint64_t now=bd_mono_ms();
        g_show_settings_at=now+600;
        if (g_was_hidden && (!g_last_click || now-g_last_click>3000)) g_click_at=now+700;
    }
    if (visible) updateModel(1880u,bmw::BasicString<char>(dctTemperatureLabel()));
    if (visible) {
        retry_at_=0;
        startVisibleCollector();
        // The poll loop ends while hidden; a new generation retires any tick still queued.
        if (fd_>=0) { ++poll_generation_; postPoll(); }
    } else {
        stopCollector();
        stopTone();
        received_=0;
        memset(&frame_,0,sizeof frame_);
        refresh();
    }
    return true;
}

void BoostDeck::startVisibleCollector() {
    if (!gauges_visible_ || collector_>0 || fd_<0 ||
        bd_mono_ms()<retry_at_) return;
    const DiagnosticGateway gateway(DECK_DIR("BoostDeck") "gateway-ip.txt");
    unsigned mask=0;
    for (unsigned i=0;i<kBarCount;++i) mask |= 1u << signals_[diesel_][i];
    for (unsigned i=0;i<3;++i)
        if (preferences_.choice[BOOST_COOLANT_ALERT+i]) mask |= 1u<<kAlertSignals[i];
    if (preferences_.choice[BOOST_OIL_PRESSURE_ALERT]) mask |= 1u<<BD_RPM;
    char selected[16];
    snprintf(selected,sizeof selected,"%u",mask);
    const char *args[]={kCollector,"--host",gateway.host(),"--session","--signals",selected,
                       "--transport",gateway.transport(),0,0,0};   // MINI: gateway-ip 없으면 MOST
    unsigned next=8;
    if (mask & (1u<<BD_ETHANOL)) args[next++]="--ethanol";
    if (diesel_) args[next]="--diesel";
    most_=!strcmp(gateway.transport(),"most");
    if (most_ && access(kMostCollector,X_OK)==0) {
        const char *fast[]={kMostCollector,"--signals",selected,diesel_ ? "--diesel" : 0,0};
        collector_=launch(fast,-1);
    } else {
        collector_=launch(args,-1);
    }
    retry_at_=bd_mono_ms()+2000;
}

void BoostDeck::updateSettings() {
    char label[80];
    updateModel(1880u,bmw::BasicString<char>(dctTemperatureLabel()));
    for (unsigned row=0;row<BOOST_SETTING_COUNT;++row) {
        char value[32];
        settingValue(preferences_,row,preferences_.choice[row],value,sizeof value);
        snprintf(label,sizeof label,"%s: %s",ko::pick(kSettingLabels[row],kKoSettingLabels[row]),koValue(value));
        ko::text(this,120u+row,label);
        for (unsigned choice=0;choice<kBoostChoices[row];++choice) {
            settingValue(preferences_,row,choice,value,sizeof value);
            ko::text(this,700u+row*20u+choice,koValue(value));
            updateModel(5000u+row*20u+choice,preferences_.choice[row]==choice);
        }
    }
}

void BoostDeck::reapTone() {
    if (tone_>0) {
        pid_t ended=waitpid(tone_,0,WNOHANG);
        if (ended==tone_ || (ended<0 && errno==ECHILD && kill(tone_,0)!=0 && errno==ESRCH)) tone_=-1;
    }
}

void BoostDeck::stopTone() {
    reapTone();
    if (tone_>0) kill(tone_,SIGTERM);
}

void BoostDeck::updateAlerts(uint64_t now, uint64_t elapsed) {
    unsigned mask=0;
    bool chime=false;
    for (unsigned i=0;i<3;++i) {
        const unsigned option=preferences_.choice[BOOST_COOLANT_ALERT+i];
        const unsigned signal=kAlertSignals[i];
        if (i==2 && received_ && bd_is_fresh(&frame_,BD_RPM,elapsed) && frame_.value[BD_RPM]<600)
            alerts_.reset(i);
        const bool valid=received_ && bd_is_fresh(&frame_,signal,elapsed) &&
            (i!=2 || (bd_is_fresh(&frame_,BD_RPM,elapsed) && frame_.value[BD_RPM]>=600));
        bool entered=false;
        const uint64_t sample=valid && received_>frame_.age_ms[signal] ?
            received_-frame_.age_ms[signal] : 0;
        if (alerts_.evaluate(i,option!=0,sample!=0,frame_.value[signal],
                             option ? boostAlertThreshold(i,option) : 0,sample,entered))
            mask|=1u<<i;
        chime=chime || entered;
    }
    // GP2(사용자 12/26): 경고 3개가 모두 꺼져 있으면 '정상' 대신 '경고 꺼짐'(아무것도 판단하지 않으니까)
    const bool all_off=!preferences_.choice[BOOST_COOLANT_ALERT] && !preferences_.choice[BOOST_OIL_TEMP_ALERT] &&
                       !preferences_.choice[BOOST_OIL_PRESSURE_ALERT];
    const unsigned state=mask | (all_off ? 0x10u : 0u);
    if (state!=alert_mask_) {
        static const char* const en[]={"Coolant hot", "Oil temp high", "Oil pressure low"};
        static const char* const kr[]={"냉각수 온도 높음", "엔진 오일 온도 높음", "유압 낮음"};
        const char* const* text=ko::on() ? kr : en;
        static const unsigned priority[]={2,0,1};
        char banner[96]="";
        for (unsigned i=0;i<3;++i) {
            if (!(mask&(1u<<priority[i]))) continue;
            if (*banner) strcat(banner," | ");
            strcat(banner,text[priority[i]]);
        }
        if (!*banner) strcpy(banner,all_off ? (ko::on() ? "경고 꺼짐" : "Alerts off") : (ko::on() ? "정상 — 모든 값이 범위 안" : "OK — all values in range"));
        // 12/26: 글자는 그림(가운데 맞춤, 61190 정상 / 61191 꺼짐 / 61191+mask 경고)으로 — 글자 칸은 비움(banner 는 영어판용으로 남김)
        ko::text(this,119u,ko::on() ? "" : banner);
        updateModel(68u,bmw::ImageID(mask ? kStatusOff+(mask&7u) : all_off ? kStatusOff : kStatusOk));
        alert_mask_=state;
    }
    if (chime && !preferences_.choice[BOOST_CHIME] && tone_<0 &&
        (!last_tone_ || now-last_tone_>=12000)) {
        const char* args[]={kCollector,"--alert-tone",0};
        tone_=launch(args,-1);
        last_tone_=now;
    }
}

void BoostDeck::postPoll() {
    // The framework copies the Message and Parcel into its own queue. Entries
    // carry only data, so clearing the queue needs no code from this module.
    bmw::Parcel data;
    data.writeUInt32(kPollKey);
    data.writeUInt32(poll_generation_);
    bmw::Message message(kDataUpdateMessage, data);
    post(message, collector_ > 0 ? kActivePollIntervalMs : kIdlePollIntervalMs);
}

bool BoostDeck::invokeDataUpdate(unsigned key, const bmw::Parcel& data) {
    if (key!=kPollKey) return DECK_BASE::invokeDataUpdate(key,data);
    unsigned generation;
    if (!data.readUInt32(generation)) return false;
    if (fd_<0 || generation!=poll_generation_) return true;
    poll();
    if (fd_>=0 && generation==poll_generation_ && (gauges_visible_ || collector_>0)) postPoll();
    return true;
}

void BoostDeck::poll() {
    if (g_show_settings_at && bd_mono_ms()>=g_show_settings_at) { g_show_settings_at=0; settingsButtonVisible(this,true); }
    if (g_click_at && bd_mono_ms()>=g_click_at) {
        g_click_at=0; g_last_click=bd_mono_ms();
        triggerEvent(preferences_.choice[BOOST_STYLE] ? 9911u : 9910u);
    }
    reapCollector();
    reapTone();
    startVisibleCollector();
    // A bounded non-blocking drain: at most 8 packets per UI tick. Each accepted packet replaces the one
    // before it, so what remains is the valid packet with the highest sent_ms (the last one on a tie).
    // Only that one gets the full parse; the others are ranked by a cheap look at their sent_ms.
    static char packets[8][BD_MAX_PACKET+1];
    unsigned long long sent[8];
    ssize_t sizes[8];
    unsigned count=0;
    while (fd_>=0 && count<8) {
        const ssize_t k=recv(fd_,packets[count],BD_MAX_PACKET,0);
        if (k<=0) break;
        packets[count][k]=0;
        sizes[count]=k;
        sent[count]=0;
        if (sscanf(packets[count],"%*s %*u %*u %*u %llu",&sent[count])!=1) sent[count]=0;
        ++count;
    }
    // MINI 진단(12/20): 게이지가 띄운 컬렉터는 MOST 로 값을 받는데 화면은 '--' → 받는 쪽 상태를 /tmp/boostdeck-status.txt 로(2초마다).
    static unsigned long st_recv=0, st_ok=0, st_parse=0, st_demo=0, st_future=0, st_old=0;
    static uint64_t st_written=0, st_last_sent=0;
    static char st_last[96];
    st_recv+=count;
    if (count) { snprintf(st_last,sizeof st_last,"%.90s",packets[count-1]); for (char* q=st_last;*q;++q) if (*q=='\n') *q=' '; }
    bool changed=false;
    while (gauges_visible_ && !stopping_) {
        unsigned best=count;
        for (unsigned n=0;n<count;++n)
            if (sent[n] && (best==count || sent[n]>=sent[best])) best=n;
        if (best==count) break;
        bd_frame next;
        sent[best]=0; // used up, whether it is accepted or not
        const bool parsed=bd_parse(packets[best],static_cast<size_t>(sizes[best]),&next)!=0;
        if (!parsed) ++st_parse;
        else if (next.demo) ++st_demo;
        else if (!next.sent_ms || next.sent_ms>bd_mono_ms()) { ++st_future; st_last_sent=next.sent_ms; }
        else if (received_ && next.sent_ms<received_) { ++st_old; st_last_sent=next.sent_ms; }
        if (parsed && !next.demo && next.sent_ms && next.sent_ms<=bd_mono_ms() &&
            (!received_ || next.sent_ms>=received_)) {
            frame_=next; received_=next.sent_ms; // queued UDP does not reset sample age
            ++st_ok;
            changed=true;
            break;
        }
    }
    {
        const uint64_t t=bd_mono_ms();
        if (t-st_written>=2000) {
            st_written=t;
            FILE* f=fopen("/tmp/boostdeck-status.txt","w");
            if (f) {
                fprintf(f,"now=%llu fd=%d visible=%d stopping=%d collector=%d received=%llu valid=0x%x\n"
                          "packets=%lu accepted=%lu parse_fail=%lu demo=%lu future=%lu older=%lu last_bad_sent=%llu\n"
                          "last=%s\n",
                        (unsigned long long)t,fd_,gauges_visible_?1:0,stopping_?1:0,(int)collector_,
                        (unsigned long long)received_,frame_.valid,st_recv,st_ok,st_parse,st_demo,st_future,st_old,
                        (unsigned long long)st_last_sent,st_last);
                fclose(f);
            }
        }
    }
    const uint64_t now=bd_mono_ms();
    if (changed || now-refreshed_>=kStaleCheckMs) {
        refreshed_=now;
        refresh();
    }
}

void BoostDeck::loadAssignments() {
    static const unsigned char dieselDefaults[kBarCount]={
        BD_BOOST, BD_LOAD, BD_RPM, BD_IAT, BD_TRANS, BD_RAIL,
        BD_MAF, BD_COOLANT, BD_MAP
    };
    diesel_=false;
    for (unsigned i=0;i<kBarCount;++i) signals_[0][i]=static_cast<unsigned char>(i);
    memcpy(signals_[1],dieselDefaults,sizeof dieselDefaults);
    FILE* file=fopen(kAssignments,"rb");
    if (!file) return;
    const unsigned previousSlots=11;
    unsigned char data[3+2*previousSlots];
    const size_t length=fread(data,1,sizeof data,file);
    const bool complete=fgetc(file)==EOF && !ferror(file);
    fclose(file);
    if (!complete || length<3 || data[0]!='B' || data[2]>1) return;
    unsigned stride=0;
    if (data[1]==2 && length==3+sizeof signals_) stride=kBarCount;
    if (data[1]==1 && length==3+2*previousSlots) stride=previousSlots;
    if (!stride) return;
    for (unsigned profile=0;profile<2;++profile)
        for (unsigned i=0;i<kBarCount;++i)
            if (data[3+profile*stride+i]>=BD_COUNT) return;
    diesel_=data[2]!=0;
    for (unsigned profile=0;profile<2;++profile)
        memcpy(signals_[profile],data+3+profile*stride,kBarCount);
}

void BoostDeck::updateAssignments() {
    for (unsigned i=0;i<kBarCount;++i) {
        char name[64];
        if (ko::on()) snprintf(name,sizeof name,"게이지 %u: %s",i+1,kKoGaugeNames[signals_[diesel_][i]][0]);
        else snprintf(name,sizeof name,"Gauge %u: %s",i+1,bd_name(signals_[diesel_][i]));
        ko::text(this,340u+i,name);
        const unsigned signal=signals_[diesel_][i];
        const char* caption=kGaugeCaptions[signal][i==kVerticalSlot];
        updateModel(370u+i,bmw::BasicString<char>(caption));
        // 칸 이름은 그림(한글, GP 글씨체)으로: 59000 + 신호*2 (+1 세로 칸)
        // GP2: 왼쪽 4칸 = 왼쪽 맞춤(59000+신호*2), 오른쪽 4칸 = 오른쪽 맞춤(61140+신호), 가운데 = 가운데 맞춤(+1)
        updateModel(390u+i,bmw::ImageID(i==kVerticalSlot ? kKoNameImageFirst+signal*2u+1u :
                                         i>=4 ? kNameRightFirst+signal : kKoNameImageFirst+signal*2u));
    }
    ko::text(this,360u,diesel_ ? ko::pick("Engine profile: Diesel","엔진 종류: 디젤") : ko::pick("Engine profile: Gasoline","엔진 종류: 가솔린"));
    updateModel(5210u,!diesel_);
    updateModel(5211u,diesel_);
    refresh();
}

bool BoostDeck::saveAssignments() {
    unsigned char data[3+sizeof signals_]={'B',2,static_cast<unsigned char>(diesel_)};
    memcpy(data+3,signals_,sizeof signals_);
    return savePersistentBytes(kAssignments,data,sizeof data);
}

void BoostDeck::restartCollector() {
    stopCollector();
    received_=0;
    memset(&frame_,0,sizeof frame_);
    retry_at_=0;
}

void BoostDeck::assignmentsChanged() {
    restartCollector();
    for (unsigned i=0;i<3;++i) alerts_.reset(i);
    updateAssignments();
}

void BoostDeck::showCells(unsigned slot, const char* number, const char* unit) {
    unsigned char g[8];
    const bool big=slot==kVerticalSlot;
    const unsigned n=glyphCodes(number,g,big ? 5 : kRowCells);
    const unsigned base=big ? kGlyphBig : kGlyphSmall;
    unsigned want[24];
    unsigned models[24], count=0;
    if (!big && slot<4) {   // 왼쪽 칸(사용자 12/26): 왼쪽부터 숫자, 바로 뒤 칸에 단위 — 오른쪽 칸을 거울로
        for (unsigned k=0;k<=kRowCells;++k) {
            want[count]=k<n ? base+g[k] : k==n ? kUnitSmall+unitIndex(unit) : kTransparent;
            models[count++]=kCellModel+slot*10u+k;
        }
    } else if (!big) {   // 오른쪽 칸: 단위 폭 묶음에 맞는 벌만 오른쪽 맞춤 5칸 + 단위, 나머지 벌은 비움
        const unsigned ui=unitIndex(unit);
        const unsigned cls=ui<sizeof kUnitClass ? kUnitClass[ui] : 3u;
        for (unsigned c=0;c<kUnitClasses;++c) {
            for (unsigned k=0;k<=kRowCells;++k) {
                const unsigned at=kRowCells-n;   // 앞쪽 빈칸
                unsigned img=kTransparent;
                if (c==cls) img=k==kRowCells ? kUnitSmall+ui : k<at ? kTransparent : base+g[k-at];
                want[count]=img;
                models[count++]=c==0 ? kCellModel+slot*10u+k : kRightClassModel+(slot-4u)*18u+(c-1u)*6u+k;
            }
        }
    } else {      // 가운데: 글자 수가 홀수면 5칸 벌, 짝수면 4칸 벌(반 칸 어긋난 자리)에 가운데 맞춤
        const bool odd=n%2u==1u;
        const unsigned cells=odd ? 5u : 4u, at=(cells-(n<cells ? n : cells))/2u;
        for (unsigned k=0;k<9;++k) {
            const bool five=k<5;
            const unsigned kk=five ? k : k-5;
            unsigned img=kTransparent;
            if (five==odd && kk>=at && kk-at<n) img=base+g[kk-at];
            want[count]=img; models[count++]=kCellModel+80u+k;
        }
        want[count]=kUnitBig+unitIndex(unit); models[count++]=kCellModel+89u;
    }
    for (unsigned k=0;k<count;++k) {
        if (cells_[slot][k]==want[k]) continue;
        updateModel(models[k],bmw::ImageID(want[k]));
        cells_[slot][k]=want[k];
    }
}

void BoostDeck::refresh() {
    const uint64_t now=bd_mono_ms();
    const uint64_t elapsed=received_ ? now-received_ : static_cast<uint64_t>(BD_STALE_MS);
    updateAlerts(now,elapsed);
    const bool circular=false;   // GP2: 막대만(원형 칸 없음)
    // 지금 모양 버튼 빨강 표시(gp_xml 모델 680 막대 / 681 원형, 그림 56301/56302, 투명 57000)
    if (g_shown_style!=(circular ? 1 : 0)) {
        g_shown_style=circular ? 1 : 0;
        updateModel(680u,bmw::ImageID(circular ? 57000u : 56301u));
        updateModel(681u,bmw::ImageID(circular ? 56302u : 57000u));
    }
    for (unsigned i=0;i<kBarCount;++i) {
        const unsigned signal=signals_[diesel_][i];
        // MINI(MOST, 12/24 실차 영상): 값마다 2.5~3.5 초보다 늦게 와서 숫자와 '--' 가 번갈아 깜빡임 →
        // MOST 일 때는 화면 숫자만 마지막 값을 kMostHoldMs 동안 둠(경고 판단은 그대로 엄격).
        const bool fresh=received_ && (bd_is_fresh(&frame_,signal,elapsed) ||
            (most_ && signal<BD_COUNT && (frame_.valid & (1u<<signal)) &&
             elapsed<kMostHoldMs && frame_.age_ms[signal]<kMostHoldMs-elapsed));
        const double value=fresh ? frame_.value[signal] : 0;
        const unsigned units=preferences_.units(signal);
        Shown& shown=shown_[i];
        if (shown.valid && shown.fresh==fresh && shown.circular==circular && shown.signal==signal &&
            shown.units==units && shown.value==value) continue;
        shown.valid=true; shown.fresh=fresh; shown.circular=circular; shown.signal=signal;
        shown.units=units; shown.value=value;
        char label[128];
        const bool vertical=i==kVerticalSlot;
        const unsigned steps=vertical ? kVerticalSteps : kDialSteps;
        unsigned image=circular ? kTransparent : vertical ? kVerticalFirst : i>=4 ? kBarRightFirst : kBarFirst;
        unsigned dial=circular ? kDialFirst : kTransparent;
        if (fresh) {
            const char *unit=bd_unit_selected(signal,units);
            double reading=bd_display_selected(signal,value,units);
            if (signal==BD_BOOST && fabs(reading)<0.05) reading=0;
            const int decimals=signal==BD_BATTERY || signal==BD_LAMBDA_TARGET ? 2 :
                signal==BD_RPM || signal==BD_RAIL || signal==BD_ETHANOL ? 0 : 1;
            snprintf(label,sizeof label,"%.*f%s%s",decimals,reading,
                     *unit && *unit!='%' ? " " : "",unit);
            char number[32];
            snprintf(number,sizeof number,"%.*f",decimals,reading);
            showCells(i,number,unit);
            const int fill=bd_bar(signal,value);
            if (circular) {
                const unsigned step=(fill*kCircularSteps+500)/1000;
                dial+=1+gaugeAccent_*(kCircularSteps+1)+step;
            } else {
                const unsigned step=(fill*steps+500)/1000;
                if (step) image+=gaugeAccent_*steps+step;
            }
        } else {
            strcpy(label,"--");
            showCells(i,"--","");
        }
        if (image!=images_[i]) {
            updateModel(320u+i,bmw::ImageID(image));
            images_[i]=image;
        }
        if (dial!=dials_[i]) {
            updateModel(330u+i,bmw::ImageID(dial));
            dials_[i]=dial;
        }
        if (strcmp(label,labels_[i])) {
            updateModel(300u+i,bmw::BasicString<char>(label));
            strcpy(labels_[i],label);
        }
    }
}

extern "C" {
#ifndef MINIAPPS
PluginAppInfo pluginAppInfo = {1, "BoostDeck", "owner-development", 1,
                              create_app<BoostDeck>, destroy_app};
#else
// MINI APPS: 호스트가 이 덱을 만들어 품는다 (개별 pluginAppInfo 는 병합 빌드에서 제외).
miniapps::SubApp* make_BoostDeck(bmw::IDispatcher& d, bmw::BasicString<char> n, bmw::RHMIInterfaceVersion v,
                             const bmw::Bundle& c, const bmw::Bundle& r) { return new BoostDeck(d, n, 1u, 0u, v, c, r); }
#endif
}
