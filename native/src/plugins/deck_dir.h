#ifndef DECK_DIR_H
#define DECK_DIR_H
#ifdef MINIAPPS  // MINI APPS(12/24): 설치 앱은 매니페스트 있는 폴더만 설치 → 작업 프로그램·게이트웨이 파일도 MINIApps 폴더에
#define DECK_DIR(d) "/var/opt/hmi/data/ID5/Plugins/MINIApps/"
#else
#define DECK_DIR(d) "/var/opt/hmi/data/ID5/Plugins/" d "/"
#endif
#endif
