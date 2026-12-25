#include "plugin_factory.h"
#include "deck_base.h"
#include "deck_dir.h"
#include "diagnostic_worker.h"
#include "diagnostic_gateway.h"
#include "drive_frame.h"
#include "gauge_core.h"
#include "gauge_preferences.h"
#include "shift_assets.h"
#include "ko_text.h"
#include "gear_estimate.h"
#include "cds_gear.h"
#include <arpa/inet.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <sys/socket.h>
#include <sys/wait.h>

namespace {
const unsigned kShiftPoll=0x53484654u;
const char kShiftWorker[]=DECK_DIR("ShiftDeck") "shift-deck-qnx";
const char kPreferences[]="/var/opt/hmi/data/ID5/ShiftDeck.v3.prefs";       // 5단계(5,000~7,000)
const char kV2Preferences[]="/var/opt/hmi/data/ID5/ShiftDeck.v2.prefs";     // 예전 21단계(6,000~8,000, 100 단위)
const unsigned kEaseMs=50;
const char kGearLearned[]="/var/opt/hmi/data/ID5/ShiftDeck.gears";   // 기어 추정이 배운 단별 비
}

class ShiftDeck : public DECK_BASE {
    int socket_;
    pid_t child_;
    unsigned generation_;
    bool visible_;
    unsigned target_;
    uint64_t retry_at_;
    drive_frame frame_;
    unsigned bar_, lights_;
    unsigned gear_shown_;   // GP2(12/26): 가운데 칸 기어 그림
    uint64_t gear_read_ms_;
    unsigned gear_raw_, gear_sm_;
    uint64_t gear_seen_ms_;
    gear_estimate est_;      // HUD 없을 때: RPM·속도로 단 추정
    unsigned est_gear_;
    uint64_t est_saved_ms_;
    unsigned gear_seq_;
    // CarPlay HUD Wide View 의 HMI 쪽이 MOST 에서 읽어 쓰는 파일: "drv1 <seq> <mode> <rpm> <gear> <S/M>"
    // gear = 05/00 228 그대로(1 N, 2 R, 3 P, 4+n 전진 n단), S/M = 1 S, 2 M. 없거나 2초 넘게 안 바뀌면 '-'.
    void readGear(uint64_t now) {
        if (gear_read_ms_ && now - gear_read_ms_ < 200) return;
        gear_read_ms_ = now;
        char b[96];
        int fd = open("/dev/shmem/carplaymenu-drive", O_RDONLY);
        if (fd < 0) return;
        ssize_t n = read(fd, b, sizeof b - 1);
        close(fd);
        if (n <= 4 || b[0] != 'd' || b[1] != 'r' || b[2] != 'v' || b[3] != '1') return;
        b[n] = 0;
        unsigned v[5] = {0, 0, 0, 0, 0}, k = 0;
        const char* c = b + 4;
        while (*c && k < 5) {
            while (*c == ' ') ++c;
            bool neg = *c == '-'; if (neg) ++c;
            unsigned x = 0; bool any = false;
            while (*c >= '0' && *c <= '9') { x = x * 10 + static_cast<unsigned>(*c - '0'); ++c; any = true; }
            if (!any) break;
            v[k++] = neg ? 0 : x;
            while (*c && *c != ' ') ++c;
        }
        if (k < 4) return;   // 기어 칸 없는 예전 HMI
        if (v[0] != gear_seq_) { gear_seq_ = v[0]; gear_seen_ms_ = now; }
        gear_raw_ = v[3] < 255 ? v[3] : 0;
        gear_sm_ = k >= 5 && (v[4] == 1 || v[4] == 2) ? v[4] : 0;
    }
    // 그림 번호: 0 '-', 1 N, 2 R, 3 P, 4~13 1~10단, 14~23 S1~10, 24~33 M1~10 (gp2.py S2_GEAR)
    // 값 고르는 순서: HUD 파일(S/M 까지, 2초 안) → iDrive 차량 정보(CDS driving.gear, 같은 수) → RPM·속도 추정(숫자만)
    static bool known(unsigned g) { return (g >= 1 && g <= 3) || (g >= 5 && g <= 14); }   // 05/00 228 수 중 그릴 수 있는 것
    unsigned gearImage(uint64_t now) const {
        unsigned g = 0, sm = 0;
        if (gear_seen_ms_ && now - gear_seen_ms_ <= 2000 && known(gear_raw_)) { g = gear_raw_; sm = gear_sm_; }
        else if (known(cdsgear::g_gear)) g = cdsgear::g_gear;
        else return est_gear_ >= 1 && est_gear_ <= 10 ? kGearImage + 3 + est_gear_ : kGearImage;
        if (g <= 3) return kGearImage + g;
        return kGearImage + 4 + (g - 5) + (sm == 1 ? 10u : sm == 2 ? 20u : 0u);
    }
    int rpm_,kph_;
    unsigned rpm_digits_[4],kph_digits_[3]; // image last sent for each digit; ~0u = unknown
    bool shift_;
    bool metric_;
    double rpm_from_;
    uint64_t rpm_started_;
    double animatedRpm(uint64_t now) const {
        if (!rpm_started_ || now-rpm_started_>=kEaseMs) return frame_.rpm;
        const double remaining=1.-static_cast<double>(now-rpm_started_)/kEaseMs;
        return frame_.rpm+(rpm_from_-frame_.rpm)*remaining*remaining;
    }

    void label(unsigned id,const char* value) { ko::text(this,id,value); }
    void reap() {
        if (child_<=0) return;
        pid_t ended=waitpid(child_,0,WNOHANG);
        if (ended==child_ || (ended<0 && errno==ECHILD && kill(child_,0)!=0 && errno==ESRCH)) child_=-1;
    }
    void stopChild() {
        reap();
        if (child_>0) kill(child_,SIGTERM);
    }
    void loadLearned() {
        char b[512]; FILE* f=fopen(kGearLearned,"rb");
        if (!f) return;
        size_t n=fread(b,1,sizeof b-1,f); fclose(f); b[n]=0;
        ge_parse(&est_,b);
    }
    void saveLearned(uint64_t now,bool force) {
        if (!est_.dirty || (!force && est_saved_ms_ && now-est_saved_ms_<30000)) return;
        char b[512]; int n=ge_format(&est_,b,sizeof b);
        if (n>0 && savePersistentBytes(kGearLearned,reinterpret_cast<const unsigned char*>(b),static_cast<size_t>(n))) est_.dirty=0;
        est_saved_ms_=now;
    }
    void shutdown() {
        saveLearned(bd_mono_ms(),true);
        visible_=false;
        ++generation_;
        stopChild();
        if (socket_>=0) { close(socket_); socket_=-1; }
    }
    void postPoll() {
        bmw::Parcel data;
        data.writeUInt32(kShiftPoll);
        data.writeUInt32(generation_);
        post(bmw::Message(0x40000003u,data),visible_ ? 16u : 150u);
    }
    void forgetDigits() { memset(rpm_digits_,0xff,sizeof rpm_digits_); memset(kph_digits_,0xff,sizeof kph_digits_); gear_shown_=0xffffffffu; }
    void digits(unsigned model, unsigned width, const char* text, unsigned base, bool center, unsigned* shown) {
        unsigned length=static_cast<unsigned>(strlen(text));
        unsigned offset=center && length<width ? (width-length)/2 : 0;
        for (unsigned i=0;i<width;++i) {
            char c=i>=offset && i-offset<length ? text[i-offset] : ' ';
            const unsigned image=base+(c==' ' ? 11u : c=='-' ? 10u : c-'0');
            if (image==shown[i]) continue;
            updateModel(model+i,bmw::ImageID(image));
            shown[i]=image;
        }
    }
    void draw(uint64_t now) {
        bool live=visible_ && frame_.sampled_ms && frame_.sampled_ms<=now &&
                  now-frame_.sampled_ms<DRIVE_STALE_MS;
        int rpm=live ? frame_.rpm : -1;
        int kph=live ? frame_.kph : -1;
        int target=static_cast<int>(kShiftTargets[target_]);
        bool shift=rpm>=target;
        const int eased_rpm=rpm>=0 ? static_cast<int>(animatedRpm(now)+.5) : -1;
        unsigned bars=eased_rpm>0 ? (eased_rpm*kSweepSteps+4000)/8000 : 0;
        if (bars>kSweepSteps) bars=kSweepSteps;
        unsigned image=(shift ? kSweepAlert : kSweepBase)+bars;
        if (image!=bar_) {
            updateModel(54u,bmw::ImageID(image));
            bar_=image;
        }
        int approach=rpm-(target-2000);
        unsigned lights=shift ? 13u : approach>0 ? static_cast<unsigned>(approach)*12/2000 : 0u;
        if (lights!=lights_) {
            updateModel(55u,bmw::ImageID(kLightBase+lights));
            lights_=lights;
        }
        char text[48];
        const int displayed_rpm=eased_rpm<0 ? -1 : (eased_rpm+5)/10*10;
        if (displayed_rpm!=rpm_ || shift!=shift_) {
            if (displayed_rpm<0) strcpy(text,"--");
            else snprintf(text,sizeof text,"%d",displayed_rpm>9990 ? 9990 : displayed_rpm);
            digits(60u,4u,text,shift ? kDigitWarn : kDigitBase,true,rpm_digits_);
            rpm_=displayed_rpm;
        }
        if (kph!=kph_) {
            if (kph<0) strcpy(text,"--");
            else {
            int speed=(kph*621371+500000)/1000000;
            if (metric_) speed=kph;
            snprintf(text,sizeof text,"%d",speed);
        }
            digits(70u,3u,text,kDigitBase,true,kph_digits_);   // GP2: 속도도 가운데 맞춤
            kph_=kph;
        }
        if (shift!=shift_) {
            updateModel(57u,bmw::ImageID(shift ? kShiftOn : kShiftOff));
            shift_=shift;
        }
        readGear(now);
        const unsigned gi=gearImage(now);
        if (gi!=gear_shown_) {
            updateModel(76u,bmw::ImageID(gi));
            gear_shown_=gi;
        }
    }
    bool visibility(const bmw::Parcel& event) {
        bool show;
        if (!event.readBool(show) || show==visible_) return true;
        visible_=show;
        frame_.sampled_ms=0;
        rpm_started_=0;
        if (show) retry_at_=0;
        else stopChild();
        draw(bd_mono_ms());
        // The poll loop ends while hidden; a new generation retires any tick still queued.
        if (show && socket_>=0) { ++generation_; postPoll(); }
        return true;
    }
    template <unsigned Index> bool setTarget(const bmw::Parcel&) {
        target_=Index;
        saveGaugePreferences(kPreferences, target_, metric_);
        showTarget();
        draw(bd_mono_ms());
        return true;
    }
    template <bool Metric> bool setUnits(const bmw::Parcel&) {
        metric_=Metric;
        saveGaugePreferences(kPreferences, target_, metric_);
        kph_=-2;
        updateModel(64u,bmw::ImageID(metric_ ? kSpeedLegendKmh : kSpeedLegendMph));
        draw(bd_mono_ms());
        return true;
    }
    void showTarget() {
        char text[48];
        snprintf(text,sizeof text,ko::pick("Shift light at %u RPM","변속 알림: %u RPM"),kShiftTargets[target_]);
        label(53u,text);
        updateModel(56u,bmw::ImageID(kTargetBase+target_));
        updateModel(68u,bmw::ImageID(kMarkBase+target_));
    }

public:
    ShiftDeck(bmw::IDispatcher& d,bmw::BasicString<char> name,unsigned maj,unsigned min,
              bmw::RHMIInterfaceVersion version,const bmw::Bundle& cfg,const bmw::Bundle& res)
        : DECK_BASE(d,name,maj,min,version,cfg,res),socket_(-1),child_(-1),generation_(0),
          visible_(false),target_(kDefaultTarget),retry_at_(0),bar_(0),lights_(0),
          gear_shown_(0xffffffffu),gear_read_ms_(0),gear_raw_(0),gear_sm_(0),gear_seen_ms_(0),gear_seq_(0),
          est_gear_(0),est_saved_ms_(0),rpm_(-2),kph_(-2),shift_(false),metric_(false) {
        memset(&frame_,0,sizeof frame_);
        ge_init(&est_);
        loadLearned();
        forgetDigits();
        rpm_from_=0;
        rpm_started_=0;
    }
    virtual ~ShiftDeck() { shutdown(); }
    virtual bool onFinalize() { shutdown(); return true; }
    virtual bool onInit() {
        shutdown();
        memset(&frame_,0,sizeof frame_);
        bar_=0;
        lights_=static_cast<unsigned>(-1);
        rpm_=kph_=-2;
        forgetDigits();
        shift_=false;
        socket_=socket(AF_INET,SOCK_DGRAM,0);
        if (socket_>=0) {
            struct sockaddr_in address;
            memset(&address,0,sizeof address);
            address.sin_family=AF_INET;
            address.sin_port=htons(DRIVE_PORT);
            address.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
            if (fcntl(socket_,F_SETFL,O_NONBLOCK)<0 || fcntl(socket_,F_SETFD,FD_CLOEXEC)<0 ||
                bind(socket_,reinterpret_cast<struct sockaddr*>(&address),sizeof address)<0) {
                close(socket_);
                socket_=-1;
            }
        }
        typedef bmw::Delegate<bool,const bmw::Parcel&> Action;
        Action action;
        action.m_obj=this;
        action.m_exec=&Action::execImpl<ShiftDeck,&ShiftDeck::visibility>;
        addHandler(100u,11u,action);
        typedef bool (*Handler)(void*,const bmw::Parcel&);
#define TARGET(i) &Action::execImpl<ShiftDeck,&ShiftDeck::setTarget<i> >
        const Handler targets[]={
            TARGET(0),TARGET(1),TARGET(2),TARGET(3),TARGET(4)
        };
#undef TARGET
        for (unsigned i=0;i<sizeof targets/sizeof targets[0];++i) {
            action.m_exec=targets[i];
            addHandler(400u+i,action);
        }
        if (!loadGaugePreferences(kPreferences, sizeof kShiftTargets / sizeof kShiftTargets[0], target_, metric_)) {
            unsigned old;   // 예전 값(6,000+100×n)을 가장 가까운 새 단계로
            if (loadGaugePreferences(kV2Preferences, 21u, old, metric_)) {
                const unsigned rpm=6000u+100u*old; unsigned best=0;
                for (unsigned i=1;i<sizeof kShiftTargets/sizeof kShiftTargets[0];++i) {
                    const unsigned d0=rpm>kShiftTargets[best] ? rpm-kShiftTargets[best] : kShiftTargets[best]-rpm;
                    const unsigned d1=rpm>kShiftTargets[i] ? rpm-kShiftTargets[i] : kShiftTargets[i]-rpm;
                    if (d1<d0) best=i;
                }
                target_=best;
            }
        }
        action.m_exec=&Action::execImpl<ShiftDeck,&ShiftDeck::setUnits<false> >;
        addHandler(46u,action);
        action.m_exec=&Action::execImpl<ShiftDeck,&ShiftDeck::setUnits<true> >;
        addHandler(47u,action);
        updateModel(64u,bmw::ImageID(metric_ ? kSpeedLegendKmh : kSpeedLegendMph));
        updateModel(57u,bmw::ImageID(kShiftOff));
        showTarget();
        draw(bd_mono_ms());
        if (socket_>=0) postPoll();
        return true;
    }
    virtual bool invokeDataUpdate(unsigned key,const bmw::Parcel& data) {
        if (key!=kShiftPoll) return DECK_BASE::invokeDataUpdate(key,data);
        unsigned generation;
        if (!data.readUInt32(generation)) return false;
        if (generation!=generation_ || socket_<0) return true;
        reap();
        uint64_t now=bd_mono_ms();
#ifdef MINIAPPS
        cdsgear::start(host_);   // 기어: iDrive 차량 정보 구독(한 번)
#else
        cdsgear::start(this);
#endif
        if (visible_ && child_<=0 && now>=retry_at_) {
            const DiagnosticGateway gateway(DECK_DIR("ShiftDeck") "gateway-ip.txt");
            const char* args[]={kShiftWorker,"--host",gateway.host(),"--transport",gateway.transport(),0};  // MINI: MOST
            child_=launch(args,-1);
            retry_at_=now+1000;
        }
        for (unsigned i=0;i<8;++i) {
            drive_frame next;
            ssize_t n=recv(socket_,&next,sizeof next,0);
            if (n<=0) break;
            if (n==sizeof next && visible_ && next.sampled_ms>=frame_.sampled_ms &&
                next.sampled_ms<=now && next.rpm>=-1 && next.rpm<=16383 &&
                next.kph>=-1 && next.kph<=255) {
                if (next.rpm!=frame_.rpm) {
                    const bool continuous=next.rpm>=0 && frame_.rpm>=0 && frame_.sampled_ms &&
                                          now-frame_.sampled_ms<DRIVE_STALE_MS;
                    rpm_from_=continuous ? animatedRpm(now) : next.rpm;
                    rpm_started_=continuous ? now : 0;
                }
                frame_=next;
                est_gear_=ge_feed(&est_,next.sampled_ms,next.rpm,next.kph);
            }
        }
        draw(now);
        saveLearned(now,false);
        if (visible_ || child_>0) postPoll();
        return true;
    }
};

extern "C" {
#ifndef MINIAPPS
PluginAppInfo pluginAppInfo={1,"ShiftDeck","owner-development",1,
                            create_app<ShiftDeck>,destroy_app};
#else
// MINI APPS: 호스트가 이 덱을 만들어 품는다 (개별 pluginAppInfo 는 병합 빌드에서 제외).
miniapps::SubApp* make_ShiftDeck(bmw::IDispatcher& d, bmw::BasicString<char> n, bmw::RHMIInterfaceVersion v,
                             const bmw::Bundle& c, const bmw::Bundle& r) { return new ShiftDeck(d, n, 1u, 0u, v, c, r); }
#endif
}
