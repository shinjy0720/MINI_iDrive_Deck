#!/bin/bash
# MINI 한글판 게이지 프로그램(BoostDeck·ShiftDeck·LaunchDeck·EngineCodes) 빌드 — QNX SDK 없이 clang + ld.lld.
# 원작: ID6 Apps (inotbarnacle/ID6_apps_prerelease, MIT, LICENSE-ID6Apps) 소스를 고친 것. qnx/ 는 QNX 6.5 libc 선언(값은 원작 .so 에서 확인),
# 실행 때 필요한 프레임워크·libc 는 헤드유닛에 있는 것을 쓰고, 여기서는 이름만 있는 빈 라이브러리(out/stubs)로 링크한다.
set -e
T=(-target armv7-none-eabi -march=armv7-a -mfloat-abi=softfp -mfpu=vfpv3-d16 -ffreestanding -fPIC -O2 -mno-unaligned-access -nostdlib -D__QNX__ -D__QNXNTO__ -D_QNX_SOURCE -fno-strict-aliasing -Iqnx -Isrc/common -Isrc/ipc -Isrc/plugins -Isdk -w)
CXX=(clang "${T[@]}" -std=gnu++98 -fno-exceptions -fno-rtti -nostdinc++ -DID6_NATIVE_APP_ACCENT)
CC=(clang "${T[@]}" -std=gnu99 -include stddef.h)
LD=(ld.lld -shared -m armelf --hash-style=sysv -z norelro --no-undefined-version)
cd "$(dirname "$0")"
mkdir -p out/stubs
"${CC[@]}" -c src/common/gauge_core.c -o out/core.o
"${CC[@]}" -c src/common/launch_timer.c -o out/launch_timer.o
"${CC[@]}" -c rt.c -o out/rt.o
clang "${T[@]}" -c rt_s.S -o out/rt_s.o
for p in boost_deck:BoostDeck shift_deck:ShiftDeck launch_deck:LaunchDeck engine_codes:EngineCodes ambient:MINIAmbient; do
  "${CXX[@]}" -c src/plugins/${p%%:*}.cpp -o out/${p##*:}.o
done
# stubs: every undefined name, bmw::/C++ runtime into the framework / libstdc++ stubs, the rest into libc
U=$(llvm-nm-18 -u out/*.o 2>/dev/null || llvm-nm -u out/*.o)
printf '.text\n' > out/stubs/fw.s; printf '.text\n' > out/stubs/c.s; printf '.text\n' > out/stubs/cxx.s
for s in $(echo "$U" | awk 'NF==2{print $2}' | sort -u); do
  case $s in __aeabi_*|__udivmoddi4|__divmoddi4|__cxa_pure_virtual|__dso_handle) continue;;
    _ZN3bmw*|_ZNK3bmw*|_ZTVN3bmw*|_ZTIN3bmw*) f=fw;; _Zn*|_Zd*|__cxa_*|__gxx_*|_ZTVN10__cxxabiv*) f=cxx;; *) f=c;; esac
  printf '.globl %s\n.type %s,%%function\n%s: bx lr\n' $s $s $s >> out/stubs/$f.s
done
for f in fw c cxx; do clang "${T[@]}" -c out/stubs/$f.s -o out/stubs/$f.o; done
"${LD[@]}" -soname libAppFramework.A.so -o out/stubs/libAppFramework.A.so out/stubs/fw.o
echo > out/stubs/e.c; clang "${T[@]}" -c out/stubs/e.c -o out/stubs/e.o
"${LD[@]}" -soname libCoreFramework.A.so -o out/stubs/libCoreFramework.A.so out/stubs/e.o
"${LD[@]}" -soname libc.so.3 -o out/stubs/libc.so.3 out/stubs/c.o
"${LD[@]}" -soname libstdc++.so.6 -o out/stubs/libstdc++.so.6 out/stubs/cxx.o
"${LD[@]}" -soname libsocket.so.3 -o out/stubs/libsocket.so.3 out/stubs/e.o
"${LD[@]}" -soname libm.so.2 -o out/stubs/libm.so.2 out/stubs/e.o
L=(-Lout/stubs -l:libAppFramework.A.so -l:libCoreFramework.A.so -l:libsocket.so.3 -l:libstdc++.so.6 -l:libm.so.2 -l:libc.so.3)
"${LD[@]}" -soname libBoostDeck.so -o out/libBoostDeck.so out/BoostDeck.o out/core.o out/rt.o out/rt_s.o "${L[@]}"
"${LD[@]}" -soname libShiftDeck.so -o out/libShiftDeck.so out/ShiftDeck.o out/core.o out/rt.o out/rt_s.o "${L[@]}"
"${LD[@]}" -soname libLaunchDeck.so -o out/libLaunchDeck.so out/LaunchDeck.o out/core.o out/launch_timer.o out/rt.o out/rt_s.o "${L[@]}"
"${LD[@]}" -soname libEngineCodes.so -o out/libEngineCodes.so out/EngineCodes.o out/rt.o out/rt_s.o "${L[@]}"
"${LD[@]}" -soname libMINIAmbient.so -o out/libMINIAmbient.so out/MINIAmbient.o out/rt.o out/rt_s.o "${L[@]}"
ls -l out/*.so
