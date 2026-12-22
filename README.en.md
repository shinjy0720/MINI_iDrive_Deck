[한국어](README.md) · **English**

# MINI iDrive Deck

A **Korean, MINI GP-style** build and release of the gauge apps (ID6 Apps) for the BMW / MINI NBT Evo iDrive centre screen.
Install it from the 'iDrive gauges' tab of the [MINI Custom App Installer](https://github.com/shinjy0720/MINI-Custom-App-Installer) app (it downloads this repo's `gauge-*` releases).

- **Current release: gauge-v45** (2026-12-22) · based on the original ID6 Apps v0.7.20

## Apps inside (4 gauges + ambient)
- Live gauges (BoostDeck)
- Shift gauge (ShiftDeck)
- Launch / acceleration timer (LaunchDeck)
- Engine fault codes (EngineCodes)
- Ambient lighting (MINIAmbient) — since gauge-v33, a plugin of our own (below)

The screen background and the boxes are transparent, so the iDrive theme background shows through (one theme) — release file `MINI-iDrive-Gauges-KO.zip`.
`MINI-iDrive-ID6Apps-EN.zip` is the whole original, in English, unchanged.

## Screens (gauge-v17, example values — transparent, so the iDrive theme background shows)

| Screen | |
|---|---|
| Live gauges — bars | ![](docs/screenshots/boost-bars.png) |
| Live gauges — dials | ![](docs/screenshots/boost-dials.png) |
| Shift gauge | ![](docs/screenshots/shift.png) |
| Shift gauge — shift alert | ![](docs/screenshots/shift-alert.png) |
| Launch timer — ready | ![](docs/screenshots/launch-ready.png) |
| Launch timer — new best | ![](docs/screenshots/launch-best.png) |
| Engine fault codes | ![](docs/screenshots/codes.png) |
| Ambient lighting (gauge-v35) | ![](docs/screenshots/ambient.png) |

The pictures are made by `tools/gauge/preview.py` from the release package's real screen XML and images (the title bar and text imitate the iDrive). The screens are in Korean.

## Ambient lighting (MINIAmbient)
A screen to pick an RGB colour for each slot of the F56 LCI (2021+) ambient light's 12 colours — **6 lounge colours (MID, GREEN)** and **6 sport colours (SPORT)**, chosen with the roof toggle.

- Top: lounge / sport groups. Top right: the slot picked now.
- Left: a preview of the round centre-display ring + colour code (HEX) and RGB numbers.
- Right: red, green and blue — **−5 · − · + · +5** (steps of 1 and 5, controller or touch); the bars show the value. gauge-v48 removed touching the bars (156 invisible buttons) — over the per-screen button limit, every button after them stopped working (car, 12/22).
- Bottom: toggle slots 1–6 of this group, 'original' (this slot's stock colour), 'apply'.
- The picked colour tints the ring, the selected group button, 'apply' and the title line (dark text on light colours). The iDrive cannot draw at run time, so colour images are pre-drawn with 4 levels per channel (64 colours; the image pack must stay under 800 kB to show in a car, gauge-v40) — you see the nearest colour, the numbers are exact.
- Probe `ambient-bdc-qnx` (same package, read only): run on the head unit by the installer's 'Read BDC and head unit' and 'roof toggle test' — reads BDC coding with UDS 22 through the head unit's MOST diagnosis tunnel (`ambient-bdc-qnx`), or logs MOST C0.0A changes (`ambient-bdc-qnx watch`). Code `native/src/tools/ambient_bdc.c`, tunnel `native/src/most/` (ID6 Apps, MIT).
- Saved in `/var/opt/hmi/data/ID5/MINIAmbient.prefs` (kept for next time).

**Status (12/22)**
- 'Apply' does not write to the car's lights yet: it only leaves a request file `/var/opt/hmi/data/ID5/MINIAmbient.apply`.
- **The BDC colour table is located** (F56 BDC, CAFD 000017BE v083/085 — matched against a user's real coding and the [OpenCAFDMap](https://github.com/shamair28/OpenCAFDMap) (MIT) name table):
  - `AMBIENTE_MODUS` = block 3070 byte 107 (factory 06 RGB mit Toggle → with 07 RGB Layering mit Toggel the toggle uses the table's RGB)
  - 3076 LciMasterColor = RGB of the 12 toggle slots: slots 1–10 start at `(n−1)×21` with GROUP_0, then LAYER_1–6 (3 bytes each); slots 11 and 12 have GROUP_0 at 210 / 216 and LAYER_1 at 228 / 240
  - Confirmed in a car with BimmerUtility: MODUS 05 + RGB in slot 9 changes the light
- gauge-v45: the probe reads 3070–3076 first — checking whether the BDC can be read through the head unit's MOST diagnosis tunnel.

**Next steps**
1. Check with the installer's 'Read BDC and head unit' that 3070 and 3076 can be read from the head unit.
2. If so, 'apply' = back up the original values → write the 12 slots' RGB + MODUS 07 → read back to confirm; 'original' = write the backup. From the iDrive screen, no adapter.
3. Lay the screen out as toggle slots 1–12 instead of lounge / sport groups (once a car shows how many slots 07 cycles through).

Parts: `tools/ambient/ambient_layout.py` (layout, image numbers), `ambient_art.py` (images → `MINIAmbient_Pics.zip`, run locally and committed), `ambient_app.py` (manifest and screen XML, CI), `native/src/plugins/ambient.cpp` (the program).

## Parts
- `tools/gauge/build.py` — builds the package from the original release zips (CI)
- `tools/gauge/gp_xml.py` — turns the screen XML into the MINI version (screen buttons, MINI gauge list, tidied settings)
- `tools/gauge/gp_art.py` — makes the GP images (run locally, committed to `tools/gauge/art/`)
- `tools/gauge/translations.json` — Korean screen text
- `tools/gauge/check.py` — checks the package (actions, models, image numbers, image sizes, the Korean programs included) — in CI before a release
- `tools/gauge/preview.py` — README screen pictures
- `native/` — the Korean gauge programs (original source changed, built with clang, `native/README.md`)
- `.github/workflows/gauge-release.yml` — manual run, tag `gauge-v<number>`. On a pull request it only builds and checks (no release) — merged when green
- `tools/preflight.sh` — local check (native build; package build and check when the original can be downloaded)

## Credits
Original: [ID6 Apps](https://github.com/inotbarnacle/ID6_apps_prerelease) (inotbarnacle), MIT. The four apps' programs (.so) are rebuilt from changed original source (`native/`);
the diagnostic job programs (-qnx) are used as they are.
BDC coding item names and positions: facts only from OpenCAFDMap (shamair28, MIT) — no BMW CAFD files or contents are kept in this repo.
