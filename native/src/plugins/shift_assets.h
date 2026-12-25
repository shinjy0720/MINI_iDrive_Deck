// 변속 게이지 그림 번호·변속 알림 표. tools/gauge/gp_art.py(SH_*) 와 같아야 함 — build_miniapps 가 kShiftTargets 대조.
static const unsigned kSweepSteps = 128u;
static const unsigned kSweepBase = 56400u;
static const unsigned kSweepAlert = 56529u;
static const unsigned kSpeedLegendMph = 55916u;
static const unsigned kSpeedLegendKmh = 56660u;
static const unsigned kLightBase = 55866u;
static const unsigned kTargetBase = 57000u;
static const unsigned kDigitBase = 55890u;
static const unsigned kDigitWarn = 55902u;
static const unsigned kMarkBase = 57030u;
static const unsigned kShiftOff = 55914u;
static const unsigned kShiftOn = 55915u;
static const unsigned kGearImage = 61500u;   // GP2(12/26): 가운데 칸 기어 34장(gp2.py S2_GEAR)
static const unsigned kDefaultTarget = 3u;   // 6,500
static const unsigned kShiftTargets[] = {5000, 5500, 6000, 6500, 7000};   // 사용자 12/23: 다섯 가지만
