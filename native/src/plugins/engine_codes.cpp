#include "plugin_factory.h"
#include "deck_base.h"
#include "deck_dir.h"
#include "diagnostic_worker.h"
#include "diagnostic_gateway.h"
#include "dme_descriptions.h"
#include "dme_descriptions_ko.h"
#include "ko_text.h"
#include <stdint.h>
#include <stdio.h>
#include <sys/wait.h>

namespace {
const unsigned kCodesPollKey = 0x4543504cu;
const unsigned kCodePageSize = 4;
const char kEngineWorker[] = DECK_DIR("EngineCodes") "engine-codes-qnx";

// 작업 프로그램이 쓰는 영어 줄 → 한글(모르는 줄은 그대로)
void ko_line(const char* in, int length, char* out, size_t size) {
    char line[160];
    snprintf(line,sizeof line,"%.*s",length,in);
    int n=0; unsigned nrc=0;
    if (!ko::on()) { snprintf(out,size,"%s",line); return; }
    if (sscanf(line,"Engine: %d",&n)==1) snprintf(out,size,"엔진 고장 코드 %d개%s",n,strstr(line,"pending/confirmed")?" (대기·확정만)":"");
    else if (sscanf(line,"Clear accepted; %d",&n)==1 && !strstr(line,"recheck")) snprintf(out,size,"지웠습니다 — 남은 코드 %d개",n);
    else if (sscanf(line,"Clear accepted; recheck refused (NRC %x",&nrc)==1) snprintf(out,size,"지웠습니다 — 다시 읽기 거부됨 (NRC %02X)",nrc);
    else if (strstr(line,"Clear refused (NRC 33)")) snprintf(out,size,"지우기 거부됨 (NRC 33): 정식 진단이 필요합니다");
    else if (sscanf(line,"Clear refused (NRC %x",&nrc)==1) snprintf(out,size,"지우기 거부됨 (NRC %02X) — 주차, 시동 끄고 점화만 켠 상태에서",nrc);
    else if (sscanf(line,"Clear rejected by DME (NRC %x",&nrc)==1) snprintf(out,size,"DME 가 지우기를 거부함 (NRC %02X)",nrc);
    else if (!strncmp(line,"Clear unconfirmed",17)) snprintf(out,size,"지우기 확인 안 됨 — 코드를 다시 읽어 보세요");
    else if (!strncmp(line,"Clear acknowledged",18)) snprintf(out,size,"지우기 접수됨 — 다시 확인은 못 함");
    else if (sscanf(line,"Read rejected (NRC %x",&nrc)==1) snprintf(out,size,"읽기 거부됨 (NRC %02X)",nrc);
    else if (!strcmp(line,"No valid code response")) snprintf(out,size,"올바른 응답이 없습니다");
    else if (!strcmp(line,"Diagnostic gateway unavailable")) snprintf(out,size,"진단 연결이 안 됩니다");
    else if (!strncmp(line,"Diagnostics busy",16)) snprintf(out,size,"진단 사용 중 — 잠시 뒤 다시 해 보세요");
    else if (!strncmp(line,"Could not reserve",17)) snprintf(out,size,"진단 연결을 잡지 못했습니다");
    else if (!strncmp(line,"More codes returned",19)) snprintf(out,size,"코드가 더 있음 — 처음 128개만 표시");
    else if (!strcmp(line,"More codes may exist")) snprintf(out,size,"코드가 더 있을 수 있음");
    else snprintf(out,size,"%s",line);
}

void format_code_line(char* text, size_t size, const char* line, int length, char* detail, size_t detail_size) {
    detail[0]=0;
    unsigned code, status;
    int used=0;
    if (sscanf(line,"%6x  status %2x%n",&code,&status,&used)!=2 || used!=length) {
        ko_line(line,length,text,size);
        return;
    }
    if (ko::on()) {
        snprintf(text,size,"%06X   %s",code,(status & 1u) ? "현재" : (status & 4u) ? "대기" : "저장됨");
        snprintf(detail,detail_size,"%s",dme_code_description_ko(code));
        return;
    }
    snprintf(text,size,"%06X   %s",code,(status & 1u) ? "Active" : (status & 4u) ? "Pending" : "Stored");
    snprintf(detail,detail_size,"%s",dme_code_description(code));
}
}

#if defined(__arm__)
typedef char codes_message_size[(sizeof(bmw::Message)==80 && __alignof__(bmw::Message)==8) ? 1 : -1];
#endif

class EngineCodes : public DECK_BASE {
    const char* worker_;
    pid_t codes_pid_;
    int codes_fd_;
    char code_result_[4096];
    size_t code_size_;
    unsigned code_page_;
    unsigned poll_generation_;

    void startCodes(bool clear);
    void pollCodes();
    void renderCodes();
    void reapWorker() {
        if (codes_pid_<=0) return;
        pid_t ended=waitpid(codes_pid_,0,WNOHANG);
        if (ended==codes_pid_ || (ended<0 && errno==ECHILD && kill(codes_pid_,0)!=0 && errno==ESRCH)) codes_pid_=-1;
    }
    void stopWorker() {
        ++poll_generation_;
        if (codes_fd_>=0) { close(codes_fd_); codes_fd_=-1; }
        reapWorker();
        if (codes_pid_>0) kill(codes_pid_,SIGTERM);
    }
    void postPoll() {
        bmw::Parcel data;
        data.writeUInt32(kCodesPollKey);
        data.writeUInt32(poll_generation_);
        post(bmw::Message(0x40000003u,data),100u);
    }

public:
    EngineCodes(bmw::IDispatcher& dispatcher, bmw::BasicString<char> name,
                unsigned major, unsigned minor, bmw::RHMIInterfaceVersion version,
                const bmw::Bundle& config, const bmw::Bundle& resources,
                const char* worker=kEngineWorker)
        : DECK_BASE(dispatcher,name,major,minor,version,config,resources),
          worker_(worker), codes_pid_(-1), codes_fd_(-1), code_size_(0),
          code_page_(0), poll_generation_(0) {}

    virtual ~EngineCodes() { stopWorker(); }
    virtual bool onInit() {
        stopWorker();
        typedef bmw::Delegate<bool,const bmw::Parcel&> Action;
        Action action;
        action.m_obj=this;
        action.m_exec=&Action::execImpl<EngineCodes,&EngineCodes::readEngine>;
        addHandler(23u,action);
        action.m_exec=&Action::execImpl<EngineCodes,&EngineCodes::clearEngine>;
        addHandler(27u,action);
        action.m_exec=&Action::execImpl<EngineCodes,&EngineCodes::nextCodes>;
        addHandler(29u,action);
        code_size_=0;
        code_page_=0;
        clearRows();
        ko::text(this,80u,ko::pick("Select Read engine codes","'엔진 코드 읽기'를 누르세요"));
        ko::text(this,89u,ko::pick("Engine fault memory","엔진 고장 기억"));
        ko::text(this,90u,ko::pick("Clears stored codes and freeze-frame data","저장된 코드와 그때의 기록(프리즈 프레임)을 지웁니다"));
        if (codes_pid_>0) postPoll();
        return true;
    }
    virtual bool onFinalize() { stopWorker(); return true; }
    virtual bool invokeDataUpdate(unsigned key, const bmw::Parcel& data) {
        if (key!=kCodesPollKey) return DECK_BASE::invokeDataUpdate(key,data);
        unsigned generation;
        if (!data.readUInt32(generation)) return false;
        if (generation!=poll_generation_) return true;
        pollCodes();
        if (codes_fd_>=0 || codes_pid_>0) postPoll();
        return true;
    }

    bool readEngine(const bmw::Parcel&) { startCodes(false); return true; }
    bool clearEngine(const bmw::Parcel&) { startCodes(true); return true; }
    bool nextCodes(const bmw::Parcel&) {
        if (codes_fd_<0 && code_size_) { ++code_page_; renderCodes(); }
        return true;
    }
    void clearRows() {
        for (unsigned i=0;i<kCodePageSize;++i) {
            updateModel(81u+i,bmw::BasicString<char>(""));
            updateModel(91u+i,bmw::BasicString<char>(""));
        }
    }
};

void EngineCodes::startCodes(bool clear) {
    reapWorker();
    if (codes_fd_>=0) return;
    if (codes_pid_>0) {
        ko::text(this,80u,ko::pick("Finishing previous diagnostics. Try again in a moment.","앞의 진단을 마치는 중 — 잠시 뒤 다시 해 보세요"));
        return;
    }
    int channel[2];
    if (pipe(channel)<0) {
        ko::text(this,80u,ko::pick("Could not start diagnostics","진단을 시작하지 못했습니다"));
        return;
    }
    const DiagnosticGateway gateway(DECK_DIR("EngineCodes") "gateway-ip.txt");
    const char *args[]={worker_,"--host",gateway.host(),"--transport",gateway.transport(),clear ? "--clear" : "--codes",0};  // MINI: MOST
    if (fcntl(channel[0],F_SETFL,O_NONBLOCK)>=0 &&
        fcntl(channel[0],F_SETFD,FD_CLOEXEC)>=0 && fcntl(channel[1],F_SETFD,FD_CLOEXEC)>=0)
        codes_pid_=launch(args,channel[1]);
    close(channel[1]);
    if (codes_pid_<0) {
        close(channel[0]);
        ko::text(this,80u,ko::pick("Could not start diagnostics","진단을 시작하지 못했습니다"));
        return;
    }
    codes_fd_=channel[0];
    code_size_=0;
    code_page_=0;
    code_result_[0]=0;
    clearRows();
    ko::text(this,80u,clear ? ko::pick("Clearing engine codes...","지우는 중…") : ko::pick("Reading codes...","코드 읽는 중…"));
    updateModel(98u,bmw::ImageID(61411u));   // GP2(12/26): 고장 개수 그림 — 읽는 동안 '-'
    postPoll();
}

void EngineCodes::pollCodes() {
    if (codes_fd_>=0) {
        ssize_t n=read(codes_fd_,code_result_+code_size_,sizeof code_result_-1-code_size_);
        if (n>0) {
            code_size_+=static_cast<size_t>(n);
            code_result_[code_size_]=0;
            return;
        }
        if (n<0 && (errno==EAGAIN || errno==EWOULDBLOCK || errno==EINTR)) return;
        close(codes_fd_);
        codes_fd_=-1;
        if (code_size_) renderCodes();
        else ko::text(this,80u,ko::pick("No diagnostic result returned","진단 결과가 없습니다"));
    }
    reapWorker();
}

void EngineCodes::renderCodes() {
    if (!code_size_) return;
    const char *first=strchr(code_result_,'\n');
    unsigned lines=0;
    for (const char *line=first;line && line[1];line=strchr(line+1,'\n')) ++lines;
    unsigned pages=lines ? (lines+kCodePageSize-1)/kCodePageSize : 1;
    // GP2(12/26): 왼쪽 팔각 칸의 고장 개수(그림 61400+개수, 10 = '9+'). 줄 = 코드 하나
    updateModel(98u,bmw::ImageID(61400u+(lines>9 ? 10u : lines)));
    code_page_%=pages;
    char text[160];
    int header=first ? static_cast<int>(first-code_result_) : static_cast<int>(code_size_);
    if (header>110) header=110;
    char head[160];
    ko_line(code_result_,header,head,sizeof head);
    if (pages>1) snprintf(text,sizeof text,"%s  (%u/%u)",head,code_page_+1,pages);
    else snprintf(text,sizeof text,"%s",head);
    ko::text(this,80u,text);
    const char *line=first ? first+1 : "";
    for (unsigned i=0;i<code_page_*kCodePageSize && *line;++i) {
        const char *end=strchr(line,'\n');
        line=end ? end+1 : "";
    }
    for (unsigned i=0;i<kCodePageSize;++i) {
        const char *end=strchr(line,'\n');
        int length=end ? static_cast<int>(end-line) : static_cast<int>(strlen(line));
        char detail[160];
        format_code_line(text,sizeof text,line,length,detail,sizeof detail);
        ko::text(this,81u+i,text);
        ko::text(this,91u+i,detail);
        line=end ? end+1 : "";
    }
}

extern "C" {
#ifndef MINIAPPS
PluginAppInfo pluginAppInfo = {1, "EngineCodes", "owner-development", 1,
                              create_app<EngineCodes>, destroy_app};
#else
// MINI APPS: 호스트가 이 덱을 만들어 품는다 (개별 pluginAppInfo 는 병합 빌드에서 제외).
miniapps::SubApp* make_EngineCodes(bmw::IDispatcher& d, bmw::BasicString<char> n, bmw::RHMIInterfaceVersion v,
                             const bmw::Bundle& c, const bmw::Bundle& r) { return new EngineCodes(d, n, 1u, 0u, v, c, r); }
#endif
}
