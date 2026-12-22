#!/bin/sh
# What the gauge release workflow builds and checks, on this computer, before a merge (12/22: fewer failed releases).
#   sh tools/preflight.sh [upstream tag]     (default v0.7.20; the upstream ID6 apps are downloaded once into up/, gitignored)
set -eu
cd "$(dirname "$0")/.."
UP=${1:-v0.7.20}
bash native/build.sh > /tmp/gauge-native.log 2>&1 || { tail -30 /tmp/gauge-native.log; exit 1; }
T=${UP_TREE:-up/tree-$UP}   # UP_TREE: an unpacked upstream release somewhere else
if [ ! -d "$T" ]; then
  rm -rf up/zips && mkdir -p up/zips
  if ! gh release download "$UP" --repo inotbarnacle/ID6_apps_prerelease --pattern '*.zip' --dir up/zips 2>/dev/null; then
    echo "preflight: native build ok; upstream $UP not downloadable here (set UP_TREE) — the packages are checked by the pull request"
    exit 0
  fi
  mkdir -p "$T"
  for z in up/zips/*.zip; do
    case "$z" in *Trio-Collector*) continue;; esac
    unzip -o -q "$z" -d "$T"
  done
fi
rm -rf /tmp/gauge-dist
python3 tools/gauge/build.py --src "$T" --out /tmp/gauge-dist
python3 tools/gauge/check.py /tmp/gauge-dist/MINI-iDrive-Gauges-KO.zip
echo "preflight: ok (/tmp/gauge-dist)"
