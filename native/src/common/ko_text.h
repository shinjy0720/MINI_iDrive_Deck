// MINI 한글판: iDrive 에 글자를 넘길 때 한글(유니코드)로 보내는 도우미.
// 원작은 bmw::BasicString<char>(Latin-1, '°' = \260)로만 글자를 보낸다. 프레임워크에 있는 유니코드 입구
// bmw::PluginApp::updateModel(unsigned, const wchar_t*) 를 실행 중에 찾아(dlsym) 쓰고, 없거나
// /var/opt/hmi/data/ID5/MINIDeck.english 가 있으면 원작처럼 영어를 보낸다(앱이 뜨지 않는 일이 없게 직접 import 하지 않음).
#ifndef KO_TEXT_H
#define KO_TEXT_H
#include "plugin_factory.h"
#include <dlfcn.h>
#include <unistd.h>

namespace ko {
typedef void (*WideUpdate)(bmw::PluginApp*, unsigned, const wchar_t*);
inline WideUpdate wide() {
    static int state = 0;
    static WideUpdate fn = 0;
    if (!state) {
        state = 1;
        if (access("/var/opt/hmi/data/ID5/MINIDeck.english", F_OK) != 0) {
            void* lib = dlopen("libAppFramework.A.so", RTLD_NOW);
            if (lib) fn = reinterpret_cast<WideUpdate>(dlsym(lib, "_ZN3bmw9PluginApp11updateModelEjPKw"));
        }
    }
    return fn;
}
inline bool on() { return wide() != 0; }
inline const char* pick(const char* en, const char* kr) { return on() ? kr : en; }
// UTF-8 → 유니코드. UTF-8 이 아닌 바이트(원작의 \260 등)는 Latin-1 글자로 본다.
// 템플릿: 일반 빌드는 app = bmw::PluginApp 파생, 병합(MINI APPS) 빌드는 app = miniapps::SubApp 파생.
// 둘 다 updateModel(평문)·updateModelWide(유니코드) 를 제공하고, SubApp 은 그 안에서 id 에 base 를 더해 호스트로 넘긴다.
template <class A>
inline void text(A* app, unsigned model, const char* s) {
    WideUpdate fn = wide();
    if (!fn) { app->updateModel(model, bmw::BasicString<char>(s)); return; }
    wchar_t out[256];
    unsigned n = 0;
    const unsigned char* p = reinterpret_cast<const unsigned char*>(s);
    while (*p && n < 255) {
        unsigned c = *p;
        if (c < 0x80) p += 1;
        else if ((c & 0xE0) == 0xC0 && (p[1] & 0xC0) == 0x80) { c = ((c & 0x1F) << 6) | (p[1] & 0x3F); p += 2; }
        else if ((c & 0xF0) == 0xE0 && (p[1] & 0xC0) == 0x80 && (p[2] & 0xC0) == 0x80) {
            c = ((c & 0x0F) << 12) | ((p[1] & 0x3F) << 6) | (p[2] & 0x3F); p += 3;
        } else p += 1;
        out[n++] = static_cast<wchar_t>(c);
    }
    out[n] = 0;
    app->updateModelWide(fn, model, out);
}
}
#endif
