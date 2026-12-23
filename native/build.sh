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
# 12/22: the MOST tunnel code (src/most, ID6 Apps, MIT) — the ambient tool and, since gauge-v47, MINIAmbient itself (in the HMI)
for f in dsi_bind dsi_client most_link most_proto; do "${CC[@]}" -Isrc/most -c src/most/$f.c -o out/most_$f.o; done
for p in boost_deck:BoostDeck shift_deck:ShiftDeck launch_deck:LaunchDeck engine_codes:EngineCodes ambient:MINIAmbient; do
  "${CXX[@]}" -Isrc/most -c src/plugins/${p%%:*}.cpp -o out/${p##*:}.o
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
"${LD[@]}" -soname libMINIAmbient.so -o out/libMINIAmbient.so out/MINIAmbient.o out/most_*.o out/rt.o out/rt_s.o "${L[@]}"

# MINI APPS (2026-12-23): 게이지 4덱(엠비언트 제외 — 용량)을 한 앱으로 묶은 병합 .so. 같은 소스를 -DMINIAPPS 로 다시 컴파일(덱=SubApp, 호스트=실제 앱) →
# out/m/ 에 따로 빌드해 일반 5앱 객체는 건드리지 않는다. 스텁은 일반 빌드 것을 그대로 쓴다(심볼 집합 동일).
MXX=("${CXX[@]}" -Isrc/most -DMINIAPPS)
mkdir -p out/m
for p in boost_deck:BoostDeck shift_deck:ShiftDeck launch_deck:LaunchDeck engine_codes:EngineCodes mini_apps:mini_apps; do
  "${MXX[@]}" -c src/plugins/${p%%:*}.cpp -o out/m/${p##*:}.o
done
"${LD[@]}" -soname libMINIApps.so -o out/libMINIApps.so \
  out/m/BoostDeck.o out/m/ShiftDeck.o out/m/LaunchDeck.o out/m/EngineCodes.o out/m/mini_apps.o \
  out/core.o out/launch_timer.o out/rt.o out/rt_s.o "${L[@]}"

ls -l out/*.so
# 12/24: 각 .so 에 남은 '없는 이름'(정의 안 된 심볼)이 헤드유닛 라이브러리(스텁이 흉내 낸 이름)에 없는 것이면 멈춤 — 실차에서는
# 그런 .so 가 로드되지 않아 앱이 메뉴에서 통째로 빠진다(MINI APPS 0.8.0/0.8.1: make_* 를 C++ 이름으로 찾아 안 뜸).
NM=$(command -v llvm-nm-18 || command -v llvm-nm)
HAVE=$($NM -D --defined-only out/stubs/lib*.so* 2>/dev/null | awk 'NF==3{print $3}' | sort -u)
for so in out/*.so; do
  MISS=$($NM -D -u "$so" | awk '{print $NF}' | sort -u | grep -vxF -e "$HAVE" | grep -v -e '^__aeabi_' -e '^__udivmoddi4$' -e '^__divmoddi4$' -e '^__cxa_pure_virtual$' -e '^__dso_handle$' -e '^_ITM_' -e '^__gmon_start__$' || true)
  if [ -n "$MISS" ]; then echo "정의 안 된 이름이 남은 $so:"; echo "$MISS" | head -20; exit 1; fi
done
echo "정의 안 된 이름 점검 OK"
# 12/20: ambient-bdc-qnx — 엠비언트 조사용 읽기 전용 도구(헤드유닛 MOST 진단 통로로 UDS 22). 실행 파일: 우리 _start(crt_start.S) +
# src/most(ID6 Apps, MIT) + 헤드유닛의 libc.so.3·libsocket.so.3(DSI 라이브러리가 libsocket 을 씀), 로더 /usr/lib/ldqnx.so.2.
"${CC[@]}" -Isrc/most -DGAUGE_TAG="\"${GAUGE_TAG:-gauge-dev}\"" -c src/tools/ambient_bdc.c -o out/ambient_bdc.o
clang "${T[@]}" -c crt_start.S -o out/crt_start.o
# 12/24: mini-most-collector-qnx — MINI 실시간 게이지용 빠른 MOST 수집기(묶음 요청, 읽기만). 같은 _start·src/most·스텁.
"${CC[@]}" -Isrc/most -DGAUGE_TAG="\"${GAUGE_TAG:-gauge-dev}\"" -c src/tools/most_collector.c -o out/mmc_collector.o
U2=$(llvm-nm-18 -u out/most_*.o out/ambient_bdc.o out/mmc_collector.o out/crt_start.o out/rt.o out/rt_s.o 2>/dev/null || llvm-nm -u out/most_*.o out/ambient_bdc.o out/mmc_collector.o out/crt_start.o out/rt.o out/rt_s.o)
printf '.text\n' > out/stubs/c2.s
for s in $(echo "$U2" | awk 'NF==2{print $2}' | sort -u); do
  case $s in __aeabi_*|__udivmoddi4|__divmoddi4|main) continue;; esac
  printf '.globl %s\n.type %s,%%function\n%s: bx lr\n' $s $s $s >> out/stubs/c2.s
done
clang "${T[@]}" -c out/stubs/c2.s -o out/stubs/c2.o
mkdir -p out/stubs/exe
"${LD[@]}" -soname libc.so.3 -o out/stubs/exe/libc.so.3 out/stubs/c2.o
"${LD[@]}" -soname libsocket.so.3 -o out/stubs/exe/libsocket.so.3 out/stubs/e.o
ld.lld -m armelf --hash-style=sysv -z norelro --no-rosegment -z max-page-size=0x1000 -e _start --image-base=0x100000 -dynamic-linker /usr/lib/ldqnx.so.2 \
  -o out/ambient-bdc-qnx out/crt_start.o out/ambient_bdc.o out/most_*.o out/rt.o out/rt_s.o -Lout/stubs/exe -l:libsocket.so.3 -l:libc.so.3
ld.lld -m armelf --hash-style=sysv -z norelro --no-rosegment -z max-page-size=0x1000 -e _start --image-base=0x100000 -dynamic-linker /usr/lib/ldqnx.so.2 \
  -o out/mini-most-collector-qnx out/crt_start.o out/mmc_collector.o out/most_*.o out/rt.o out/rt_s.o -Lout/stubs/exe -l:libsocket.so.3 -l:libc.so.3
ls -l out/ambient-bdc-qnx out/mini-most-collector-qnx
