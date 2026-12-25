#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MINI APPS 시뮬레이터(한 페이지 HTML) — 합본 패키지(MINIApps.xml + 그림 묶음)를 그대로 씀.
화면 배치·그림은 실제 릴리스와 같고, 프로그램 동작(값·숫자 그림·버튼)은 JS 로 흉내.

  python3 tools/gauge/sim_apps.py dist/MINI-iDrive-Gauges-KO.zip out.html [릴리스 태그]
"""
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import preview_apps as P   # noqa: E402
import merge_apps as M     # noqa: E402
import gp_art as A         # noqa: E402
import gp2                 # noqa: E402


def main():
    pkg = P.Pkg(sys.argv[1])
    out = Path(sys.argv[2])
    tag = sys.argv[3] if len(sys.argv) > 3 else ""
    maps = P.id_maps(Path(__file__).resolve().parents[2] / "native/src/plugins/miniapps_ids.h")
    states = []
    for st in pkg.entry_states():
        comps = []
        for c in st.find("components"):
            p = P.props(c)
            if "20" not in p:
                continue
            comps.append({"t": c.tag[0], "x": int(p["20"]), "y": int(p["21"]), "w": int(p.get("9", 0)), "h": int(p.get("10", 0)),
                          "m": c.get("model") or c.get("imageModel") or "", "a": c.get("action") or ""})
        states.append(comps)
    models = {m.get("id"): int(m.get("imageId")) for m in pkg.app.find("models") if m.get("imageId")}
    imgs = {}
    import io
    for k, im in pkg.img.items():
        b = io.BytesIO(); im.save(b, format="PNG", optimize=True)
        imgs[k] = base64.b64encode(b.getvalue()).decode()
    const = dict(
        SH=dict(LIGHT=A.SH_LIGHT, SWEEP=A.SH_SWEEP, ALERT=A.SH_ALERT, STEPS=A.SH_SWEEP_STEPS, DIGIT=A.SH_DIGIT, WARN=A.SH_DIGIT_WARN,
                TARGET=A.SH_TARGET, MARK=A.SH_MARK, ON=A.SH_ON, OFF=A.SH_OFF, KMH=A.SH_SPEED_KMH, TARGETS=list(A.SH_TARGETS), GEAR=gp2.S2_GEAR),
        L=dict(BG=A.L_BG, STATUS=A.L_STATUS, BAR=A.L_BAR, BAR_STEPS=A.L_BAR_STEPS, BIG=gp2.L2_BIG, GOLD=gp2.L2_GOLD,
               SMALL=gp2.L2_SMALL, GOLD_SMALL=gp2.L2_GOLD_SMALL, SPEED=gp2.L2_SPEED),
        REMAP=[{str(k): v for k, v in r.items()} for r in M.REMAP])
    import re
    root = Path(__file__).resolve().parents[2]
    sdef = [[float(lo), float(hi), t] for lo, hi, t in
            re.findall(r'SIGNAL\(\w+, "[^"]*", ([-\d.]+), ([-\d.]+), (\w+),', (root / "native/src/common/boost_signals.def").read_text())]
    knames = [w for w, _ in re.findall(r'\{"([^"]+)", "([^"]+)"\}', (root / "native/src/common/ko_names.h").read_text())][:len(sdef)]
    # 차의 게이지 구성 목록(상태 510 의 radiobutton, 모델 5300+신호)과 차 기본 칸(_defaults/BoostDeck.signals) 그대로
    picks = []
    for st510 in pkg.app.iter("hmiState"):
        if st510.get("id") == "510":
            picks = [int(c.get("model")) - 5300 for c in st510.find("components") if c.tag == "radiobutton" and c.get("model")]
            break
    import zipfile
    defaults = list(range(9))
    try:
        sig = zipfile.ZipFile(sys.argv[1]).read("_defaults/BoostDeck.signals")
        if sig[:1] == b"B" and len(sig) >= 12:
            defaults = list(sig[3:12])
    except KeyError:
        pass
    data = dict(uclass=gp2.UNIT_CLASS, sdef=sdef, knames=knames, picks=picks, defaults=defaults, states=states, models=models, maps={k: {str(a): b for a, b in v.items()} for k, v in maps.items()},
                imgs=imgs, C=const, tag=tag)
    html = TEMPLATE.replace("/*DATA*/", json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    out.write_text(html, encoding="utf-8")
    print(out, len(html) // 1024, "kB")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MINI iDrive 게이지 시뮬레이터</title>
<style>
:root{--bg:#101114;--card:#1b1d22;--ink:#eceef2;--sub:#9aa0aa;--red:#d61e26;--line:#2c2f36}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:"Noto Sans KR","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif}
.wrap{max-width:1320px;margin:0 auto;padding:16px}
h1{font-size:20px;margin:0 0 4px}.lead{color:var(--sub);font-size:13px;margin:0 0 12px}
.screen{position:relative;width:100%;aspect-ratio:1280/480;background:#000;border-radius:10px;overflow:hidden;border:1px solid var(--line)}
canvas{width:100%;height:100%;display:block;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;user-select:none;-webkit-user-select:none}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0}
.grp{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.grp button{background:var(--card);color:var(--ink);border:0;padding:9px 14px;font:inherit;font-size:14px;cursor:pointer;border-right:1px solid var(--line)}
.grp button:last-child{border-right:0}.grp button.on{background:var(--red);color:#fff}
.lbl{color:var(--sub);font-size:13px;margin-right:2px}
.ctl{display:flex;align-items:center;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 12px;font-size:14px}
.ctl button{background:var(--red);color:#fff;border:0;border-radius:6px;padding:6px 12px;font:inherit;cursor:pointer}
input[type=range]{width:160px;accent-color:var(--red)}
select{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:4px 6px;font:inherit}
#opt{position:absolute;right:0;top:0;bottom:0;width:42%;background:rgba(18,19,23,.97);border-left:2px solid #d61e26;display:none;flex-direction:column;z-index:5}
#opt.on{display:flex}.ohead{display:flex;align-items:center;gap:8px;padding:6px 8px;border-bottom:1px solid #2c2f36;font-size:15px}
.ohead span{flex:1;font-weight:700}.ohead button{background:none;border:0;color:#eceef2;font-size:18px;padding:2px 8px;cursor:pointer}
#olist{overflow-y:auto;flex:1;-webkit-overflow-scrolling:touch}
.orow{display:flex;justify-content:space-between;align-items:center;padding:9px 12px;border-bottom:1px solid #24262c;font-size:14px;cursor:pointer;gap:10px}
.orow:active,.orow:hover{background:#2a1418}.orow .v{color:#ff5a64;white-space:nowrap}.orow.sel{background:#d61e26;color:#fff}.orow.sel .v{color:#fff}
.osec{padding:6px 12px;color:#9aa0aa;font-size:12px;background:#15161a}
.note{color:var(--sub);font-size:12.5px;line-height:1.6;margin-top:10px}
</style></head><body><div class="wrap">
<h1>MINI iDrive 게이지 시뮬레이터 <span id="tag" style="color:var(--sub);font-size:14px"></span></h1>
<p class="lead">실제 릴리스의 그림과 화면 배치(XML)를 그대로 씁니다. 화면 속 탭·버튼을 눌러 보세요.</p>
<div class="bar"><span class="lbl">iDrive 바탕(흉내)</span><div class="grp" id="themes"><button data-t="teal" class="on">화이트(청록)</button><button data-t="black">블랙</button></div></div>
<div class="screen" style="position:relative"><canvas id="c" width="1280" height="480"></canvas><div id="opt"><div class="ohead"><button id="oback">‹</button><span id="otitle">옵션</span><button id="oclose">✕</button></div><div id="olist"></div></div><div id="toast" style="position:absolute;left:50%;bottom:8%;transform:translateX(-50%);background:rgba(0,0,0,.75);color:#fff;padding:6px 14px;border-radius:6px;font-size:14px;opacity:0;transition:opacity .2s;pointer-events:none"></div></div>
<div class="bar">
 <div class="ctl"><button id="drive">주행 시연</button></div>
 <div class="ctl">RPM <input id="rpm" type="range" min="700" max="7200" value="2350"><b id="rpmv">2350</b></div>
 <div class="ctl">속도 <input id="spd" type="range" min="0" max="220" value="62"><b id="spdv">62</b> km/h</div>
 <div class="ctl">기어 <select id="gear"><option value="auto">자동</option><option value="3">P</option><option value="2">R</option><option value="1">N</option><option value="S">S 모드</option><option value="M">M 모드</option><option value="0">HUD 미설치(iDrive 차량 정보로 단수만)</option></select></div>
 <div class="ctl">경고 시연 <select id="alert"><option value="on">보통</option><option value="hot">냉각수 뜨거움(115 °C)</option><option value="lowp">유압 낮음(0.4 bar)</option></select></div>
 <div class="ctl"><button id="optbtn">옵션 ☰ (실시간 게이지)</button></div>
</div>
<p class="note">· 게이지 4종이 <b>MINI APPS</b> 한 앱에 모였습니다. 왼쪽 탭(빨강 = 지금 화면)으로 전환합니다.
 · 실시간 게이지의 '게이지 구성'·'설정'은 iDrive 옵션 메뉴(컨트롤러 옵션 버튼)에 있습니다 — 여기서는 '옵션 ☰' 버튼으로 엽니다.
 · 변속 게이지의 기어: HUD Wide View 있으면 P·R·N·S·M 까지, 없으면 iDrive 차량 정보에서 P·R·N·단수(S/M 표시 없음).
 · 경고(정상 판단)는 냉각수 온도·엔진 오일 온도·유압 세 가지만 봅니다.</p>
</div>
<script>
const D=/*DATA*/;
document.getElementById('tag').textContent='MINI APPS · GP 한글판 '+(D.tag||'');
const c=document.getElementById('c'),g=c.getContext('2d');const OY=48;
const IMG={};let loaded=0;const keys=Object.keys(D.imgs);
keys.forEach(k=>{const im=new Image();im.onload=()=>{loaded++};im.src='data:image/png;base64,'+D.imgs[k];IMG[k]=im});
const DECKS=['BoostDeck','ShiftDeck','LaunchDeck','EngineCodes'];
function M(deck,own){if(!deck)return String(own);const m=D.maps[DECKS[deck]]||{};return String(m[own]||own)}
function R(deck,img){const r=D.C.REMAP[deck]||{};return r[img]||img}
function toast(t){const e=document.getElementById('toast');e.textContent=t;e.style.opacity=1;clearTimeout(toast.h);toast.h=setTimeout(()=>e.style.opacity=0,1600)}
let theme='teal',deck=0;const val={};   // 모델 → 그림 번호 / 글자
function set(dk,own,v){val[M(dk,own)]=typeof v==='number'?R(dk,v):v}
// ---------- 상태
const st={rpm:2350,spd:62,drive:false,t:0,gear:'auto',alert:'on',
 target:3,mode:2,lt:{state:'ready',run:false,start:0,time:0,best:null,recs:[],newBest:false},
 ec:{state:'idle',page:0,codes:[],msg:"'엔진 코드 읽기'를 누르세요"}};
// 실시간 게이지: 칸 9개(왼 1~4, 오른 1~4, 가운데)와 설정 — 차 기본값(build.py mini_defaults)과 같게
st.slots=D.defaults.slice();
st.pref={press:1,speed:1,temp:1,chime:0,cool:4,oilt:9,oilp:2};
const UNITS=["","bar","psi","kPa","deg","°C","°F","%","V","rpm","km/h","mph","g/s","L/h"];
const SD=D.sdef,KN=D.knames;
function glyphs(t){const o=[];for(let i=0;i<t.length;i++){const ch=t[i];if(ch>='0'&&ch<='9'){if(t[i+1]==='.'){o.push(10+ +ch);i++}else o.push(+ch)}else if(ch==='-')o.push(20)}return o}
const isP=t=>t.startsWith('PRESSURE');
// 신호별 시연 값(차가 주는 단위 그대로: 압력 psi/bar/kPa, 온도 °C, 속도 km/h)
function raw(i){const r=st.rpm,v=st.spd,w=Math.sin(st.t/9),load=Math.max(8,Math.min(100,(r-700)/60));
 const hot=st.alert==='hot',lowp=st.alert==='lowp';
 switch(i){case 0:return Math.max(-8,(r-1800)/2600*17);case 1:return 14.7-Math.max(0,(r-3500)/2000)*2;case 2:return 12+(r-2000)/400;
 case 3:return 34+w;case 4:return 82;case 5:return 60+r/80;case 6:return lowp?0.4:1+r/2200;case 7:return hot?115:92+w;case 8:return 0;
 case 9:return 102+w*.5;case 10:return 14.1+w*.05;case 11:return r;case 12:return v;case 13:return load;case 14:return 35+load*1.6;
 case 15:return 3+r/40;case 16:return load*.9;case 17:return 101.3;case 18:return 9;case 19:return r/400;case 20:return 62;case 21:return load*.9;
 case 22:return 12+(r-2000)/400;case 23:return load*1.2;case 24:return 1.6*w;case 25:return -2.3;case 26:return 1.2*w;case 27:return -1.8;
 case 28:return 1-Math.max(0,(r-4000)/12000);case 29:return 520+r/12;case 30:return load*.88;case 31:return 38+w}return 0}
function shown(i,x){const t=SD[i][2],P=st.pref;
 if(isP(t)){const bar=t==='PRESSURE_PSI'?x/14.5037738:t==='PRESSURE_KPA'?x/100:x;return P.press==2?[bar*100,'kPa']:P.press==1?[bar,'bar']:[bar*14.5037738,'psi']}
 if(t==='TEMPERATURE')return P.temp?[x,'°C']:[x*1.8+32,'°F'];if(t==='SPEED')return P.speed?[x,'km/h']:[x/1.609344,'mph'];
 return [x,{DEGREES:'deg',PERCENT:'%',VOLTS:'V',RPM:'rpm',MASS_FLOW:'g/s',FUEL_FLOW:'L/h'}[t]||'']}
function fmt(i,x){let [v,u]=shown(i,x);if(i==0&&Math.abs(v)<.05)v=0;const dec=i==10||i==28?2:(i==11||i==5||i==8)?0:1;return [v.toFixed(dec),u]}
function slots(){return st.slots.map(sig=>{const x=raw(sig),[num,unit]=fmt(sig,x);return [sig,num,unit,(x-SD[sig][0])/(SD[sig][1]-SD[sig][0])]})}
// 경고 기준(boost_preferences.h): 냉각수·오일 온도 (220+5(n-1)-32)/1.8 °C, 유압 n×5 psi(600 rpm 이상)
const tThr=n=>(220+5*(n-1)-32)/1.8,pThr=n=>n*5/14.5037738;
function alertMask(){const P=st.pref;let m=0;if(P.cool&&raw(7)>tThr(P.cool))m|=1;if(P.oilt&&raw(9)>tThr(P.oilt))m|=2;if(P.oilp&&st.rpm>=600&&raw(6)<pThr(P.oilp))m|=4;return m}
function boost(){slots().forEach(([sig,num,unit,f],i)=>{f=Math.max(0,Math.min(1,f));const gg=glyphs(num);
 set(0,390+i,i==8?59000+sig*2+1:(i>=4?61140+sig:59000+sig*2));
 if(i<4){set(0,320+i,55000+Math.round(f*32));for(let k=0;k<6;k++)set(0,1400+i*10+k,k<gg.length?61000+gg[k]:(k==gg.length?61060+UNITS.indexOf(unit):57000))}
 else if(i<8){set(0,320+i,61100+Math.round(f*32));const at=5-gg.length,ui=UNITS.indexOf(unit),cl=D.uclass[ui];
  for(let c=0;c<4;c++)for(let k=0;k<6;k++){const mid=c==0?1400+i*10+k:1500+(i-4)*18+(c-1)*6+k;set(0,mid,c!=cl?57000:k==5?61060+ui:k<at?57000:61000+gg[k-at])}}
 else{set(0,328,58000+Math.round(f*20));const odd=gg.length%2==1,cells=odd?5:4,at=Math.floor((cells-gg.length)/2);
  for(let k=0;k<9;k++){const five=k<5,kk=five?k:k-5;set(0,1480+k,(five==odd&&kk>=at&&kk<at+gg.length)?61030+gg[kk-at]:57000)}set(0,1489,61080+UNITS.indexOf(unit))}});
 const P=st.pref,off=!P.cool&&!P.oilt&&!P.oilp,m=alertMask();
 set(0,68,m?61191+m:off?61191:61190);set(0,119,'')}
function shift(){const S=D.C.SH,tg=S.TARGETS[st.target],sh=st.rpm>=tg;
 const bars=Math.min(S.STEPS,Math.floor((st.rpm*S.STEPS+4000)/8000));set(1,54,(sh?S.ALERT:S.SWEEP)+bars);
 const disp=Math.round(st.rpm/10)*10;let t=String(disp),off=Math.floor((4-t.length)/2);
 for(let i=0;i<4;i++){const ch=t[i-off];set(1,60+i,(sh?S.WARN:S.DIGIT)+(ch===undefined?11:+ch))}
 t=String(st.spd);off=Math.floor((3-t.length)/2);for(let i=0;i<3;i++){const ch=t[i-off];set(1,70+i,S.DIGIT+(ch===undefined?11:+ch))}
 const ap=st.rpm-(tg-2000);set(1,55,S.LIGHT+(sh?13:ap>0?Math.floor(ap*12/2000):0));
 set(1,56,S.TARGET+st.target);set(1,68,S.MARK+st.target);set(1,57,sh?S.ON:S.OFF);set(1,64,S.KMH);
 let gi=0;const gs=st.gear;
 if(gs==='0'){const ratio=st.spd>2?st.rpm/st.spd:0;gi=st.spd<=2?0:4+(ratio>70?0:ratio>45?1:ratio>33?2:ratio>26?3:ratio>21?4:5)}else if(gs==='1'||gs==='2'||gs==='3')gi=+gs;else{
  const ratio=st.spd>0?st.rpm/st.spd:0;let n=st.spd<3?1:ratio>70?1:ratio>45?2:ratio>33?3:ratio>26?4:ratio>21?5:6;
  gi=4+(n-1)+(gs==='S'?10:gs==='M'?20:0)}
 set(1,76,S.GEAR+gi)}
function lcodes(t){const o=[];for(let i=0;i<t.length;i++){const ch=t[i];if(ch>='0'&&ch<='9'&&t[i+1]==='.'){o.push(12+ +ch);i++}else o.push(ch>='0'&&ch<='9'?+ch:ch==='.'?10:11)}return o}
function lrow(base,width,t,align,sec){const gg=lcodes(t);if(sec&&gg.length&&gg.length<width)gg.push(22);const pad=align==1?Math.floor((width-gg.length)/2):align==2?0:width-gg.length;
 const o=[];for(let i=0;i<width;i++)o.push(base+((i-pad>=0&&i-pad<gg.length)?gg[i-pad]:11));return o}
function launch(){const L=D.C.L,lt=st.lt;set(2,50,L.BG+st.mode);
 const S={idle:0,ready:1,running:2,done:lt.newBest?4:3,aborted:5}[lt.state]||0;set(2,51,L.STATUS+S);
 const fin=st.mode==3?200:100,start=st.mode==3?100:0;let bar=lt.state==='done'?L.BAR_STEPS:Math.max(0,Math.min(L.BAR_STEPS,Math.floor((st.spd-start)*L.BAR_STEPS/(fin-start))));set(2,52,L.BAR+bar);
 const gold=lt.state==='done'&&lt.newBest;const tt=(lt.time/1000).toFixed(2);
 lrow(gold?L.GOLD:L.BIG,5,tt,2,true).forEach((v,i)=>set(2,60+i,v));
 lrow(L.SPEED,3,String(st.spd),1).forEach((v,i)=>set(2,70+i,v));
 [75,80,85].forEach((m,k)=>lrow(L.SMALL,5,lt.recs[k]!=null?(lt.recs[k]/1000).toFixed(2):'',2).forEach((v,i)=>set(2,m+i,v)));
 lrow(L.GOLD_SMALL,5,lt.best!=null?(lt.best/1000).toFixed(2):'',2).forEach((v,i)=>set(2,110+i,v))}
const DEMO=[["P0301","1번 실린더 실화 감지 · 현재"],["P0171","연료 혼합기 너무 희박 (뱅크 1) · 대기"],["P0420","촉매 효율 기준 미달 (뱅크 1) · 저장됨"],["P0128","냉각수 온도 조절기 — 온도 낮음"],["P0456","증발 가스 누설(작음) 감지"]];
function codes(){const e=st.ec;set(3,80,e.msg);const n=e.codes.length;set(3,98,e.state==='busy'?61411:e.state==='done'?61400+Math.min(n,10):61411);
 for(let i=0;i<4;i++){const r=e.codes[e.page*4+i];set(3,81+i,r?r[0]:'');set(3,91+i,r?r[1]:'')}}
// ---------- 동작(합본 동작 번호 → 덱 자기 번호)
function own(dk,id){const m=D.maps[DECKS[dk]]||{};for(const k in m)if(String(m[k])===String(id))return +k;return +id}
// 탭 동작 번호는 합치기 때 다시 매겨져서 바뀜 → 고정 번호 대신 왼쪽 탭 줄의 위치(위에서 몇 번째)로 덱을 정함
const TAB={};D.states.forEach(L=>L.forEach(k=>{if(k.t==='b'&&k.a&&k.x<150&&k.w<120)TAB[+k.a]=Math.round((k.y-45)/91)}));
function act(a){a=+a;if(a in TAB){deck=TAB[a];return}
 if(deck==1){const o=own(1,a);if(o>=400&&o<=404)st.target=o-400}
 else if(deck==2){const o=own(2,a);if(o==43)st.mode=2;else if(o==44)st.mode=3;else if(o==46){{const n=performance.now();if(st.clrAt&&n-st.clrAt<2500){st.lt.best=null;st.lt.recs=[];st.clrAt=0;toast('기록을 지웠습니다')}else{st.clrAt=n;toast('한 번 더 누르면 기록을 지웁니다')}}}
  if(o==43||o==44){st.lt.state='ready';st.lt.time=0}}
 else if(deck==3){const o=own(3,a),e=st.ec;
  if(o==23){e.state='busy';e.msg='코드 읽는 중…';setTimeout(()=>{e.state='done';e.codes=DEMO.slice();e.page=0;e.msg='DME · 고장 코드 '+e.codes.length+'개'},900)}
  else if(o==29&&e.codes.length){e.page=(e.page+1)%Math.ceil(e.codes.length/4);e.msg='DME · 고장 코드 '+e.codes.length+'개  ('+(e.page+1)+'/'+Math.ceil(e.codes.length/4)+')'}
  else if(o==25){{const n=performance.now();if(!(st.ecAt&&n-st.ecAt<2500)){st.ecAt=n;toast('한 번 더 누르면 저장된 코드를 지웁니다');return}st.ecAt=0;e.state='busy';e.msg='지우는 중…';setTimeout(()=>{e.state='done';e.codes=[];e.page=0;e.msg='DME · 고장 코드 없음'},900)}}}}
// ---------- 그리기
function draw(){g.fillStyle=theme==='teal'?'#33899c':'#26262a';g.fillRect(0,0,1280,480);
 g.fillStyle='#e6e6e8';g.font='28px "Noto Sans KR",sans-serif';g.textBaseline='top';g.fillText('MINI APPS',57,8);g.fillText('18:49',1100,8);g.fillStyle='#5ad1d1';g.fillRect(0,46,1260,2);
 for(const k of D.states[deck]){const y=k.y+OY;
  if(k.t==='l'){const t=val[k.m];if(t){g.fillStyle='#fff';g.font='26px "Noto Sans KR",sans-serif';g.textBaseline='middle';g.fillText(t,k.x,y+k.h/2);g.textBaseline='top'}continue}
  if(!k.m)continue;const id=val[k.m]!==undefined?val[k.m]:D.models[k.m];const im=IMG[id];if(!im||!im.complete||!k.w)continue;
  const s=Math.min(k.w/im.width,k.h/im.height);g.drawImage(im,k.x,y,im.width*s,im.height*s)}
 if(flash&&performance.now()-flash.t<180){const k=flash.k;g.fillStyle='rgba(255,255,255,.25)';g.fillRect(k.x,k.y+OY,k.w,k.h)}}
// 터치·마우스 모두(pointerdown): 손가락은 조금 빗나가도 가장 가까운 버튼(16 px 안)을 누른 걸로, 누른 곳은 잠깐 밝게
let flash=null;
function hit(cx,cy){const r=c.getBoundingClientRect(),x=(cx-r.left)*1280/r.width,y=(cy-r.top)*480/r.height-OY;let best=null,bd=17;
 for(const k of D.states[deck]){if(k.t!=='b'||!k.a)continue;const dx=Math.max(k.x-x,0,x-(k.x+k.w)),dy=Math.max(k.y-y,0,y-(k.y+k.h)),d=Math.hypot(dx,dy);if(d<bd){bd=d;best=k}}
 if(best){flash={k:best,t:performance.now()};act(best.a)}}
c.addEventListener('pointerdown',ev=>{ev.preventDefault();hit(ev.clientX,ev.clientY)});
c.addEventListener('contextmenu',ev=>ev.preventDefault());
document.querySelectorAll('#themes button').forEach(b=>b.onclick=()=>{theme=b.dataset.t;document.querySelectorAll('#themes button').forEach(x=>x.classList.toggle('on',x===b))});
const rpm=document.getElementById('rpm'),spd=document.getElementById('spd');
rpm.oninput=()=>{st.rpm=+rpm.value;document.getElementById('rpmv').textContent=st.rpm};
spd.oninput=()=>{st.spd=+spd.value;document.getElementById('spdv').textContent=st.spd};
document.getElementById('gear').onchange=e=>st.gear=e.target.value;
document.getElementById('alert').onchange=e=>st.alert=e.target.value;
// ---------- 옵션 메뉴(실시간 게이지): 게이지 구성 · 설정 — 차의 옵션 메뉴와 같은 항목
const OPT=document.getElementById('opt'),OL=document.getElementById('olist'),OT=document.getElementById('otitle');let ostack=[];
const SLOTN=['왼쪽 1','왼쪽 2','왼쪽 3','왼쪽 4','오른쪽 1','오른쪽 2','오른쪽 3','오른쪽 4','가운데(큰 칸)'];
function tVal(n){if(!n)return'끔';const c=tThr(n);return st.pref.temp?c.toFixed(1)+' °C':Math.round(c*1.8+32)+' °F'}
function pVal(n){if(!n)return'끔';const b=pThr(n);return st.pref.press==1?b.toFixed(2)+' bar':st.pref.press==2?Math.round(b*100)+' kPa':Math.round(n*5)+' psi'}
const SET=[
 ['압력 단위','press',['psi','bar','kPa']],['속도 단위','speed',['mph','km/h']],['온도 단위','temp',['°F','°C']],
 ['경고 방식','chime',['화면 + 알림음','화면만']],
 ['냉각수 온도 높음 경고','cool',null,10,tVal],['엔진 오일 온도 높음 경고','oilt',null,10,tVal],['유압 낮음 경고','oilp',null,6,pVal]];
function row(txt,val,on,sel){const d=document.createElement('div');d.className='orow'+(sel?' sel':'');d.innerHTML='<span></span><span class="v"></span>';d.children[0].textContent=txt;d.children[1].textContent=val||'';d.onclick=on;OL.appendChild(d)}
function sec(t){const d=document.createElement('div');d.className='osec';d.textContent=t;OL.appendChild(d)}
function show(v){OL.innerHTML='';OL.scrollTop=0;const top=ostack.length<=1;document.getElementById('oback').style.visibility=top?'hidden':'visible';
 if(v.k==='root'){OT.textContent='실시간 게이지 옵션';row('게이지 구성','›',()=>go({k:'slots'}));row('설정','›',()=>go({k:'set'}))}
 else if(v.k==='slots'){OT.textContent='게이지 구성';sec('칸을 고르면 보여 줄 항목을 바꿉니다');st.slots.forEach((g,i)=>row(SLOTN[i],KN[g],()=>go({k:'pick',i})))}
 else if(v.k==='pick'){OT.textContent=SLOTN[v.i]+' 항목';(D.picks.length?D.picks:KN.map((_,g)=>g)).forEach(g=>{const n=KN[g];row(n,'',()=>{st.slots[v.i]=g;toast(SLOTN[v.i]+' → '+n);back()},st.slots[v.i]===g)})}
 else if(v.k==='set'){OT.textContent='설정';SET.forEach((s,i)=>{const c=st.pref[s[1]];row(s[0],s[2]?s[2][c]:s[4](c),()=>go({k:'choose',i}))})}
 else if(v.k==='choose'){const s=SET[v.i];OT.textContent=s[0];const n=s[2]?s[2].length:s[3];
  for(let c=0;c<n;c++)row(s[2]?s[2][c]:s[4](c),'',()=>{st.pref[s[1]]=c;back()},st.pref[s[1]]===c)}}
function go(v){ostack.push(v);show(v)}function back(){if(ostack.length>1)ostack.pop();show(ostack[ostack.length-1])}
function openOpt(){deck=0;ostack=[];go({k:'root'});OPT.classList.add('on')}
document.getElementById('optbtn').onclick=openOpt;document.getElementById('oback').onclick=back;
document.getElementById('oclose').onclick=()=>OPT.classList.remove('on');
document.getElementById('drive').onclick=()=>{st.drive=!st.drive;document.getElementById('drive').textContent=st.drive?'멈춤':'주행 시연';
 if(st.drive){st.spd=st.mode==3?100:0;st.vf=null;st.lt.state='ready';st.lt.time=0}};
let last=performance.now();
function tick(now){const dt=now-last;last=now;st.t++;
 if(st.drive){const lt=st.lt,start=st.mode==3?100:0,fin=st.mode==3?200:100;
  if(lt.state==='ready'&&st.spd<=start+0.5){lt.state='running';lt.start=now;lt.newBest=false}
  if(lt.state==='running'){const acc=st.mode==3?7.5:16;st.vf=Math.min(fin,(st.vf==null?st.spd:st.vf)+acc*dt/1000);st.spd=Math.round(st.vf);st.rpm=Math.min(6900,2000+((st.vf*48)%4800));lt.time=now-lt.start;
   if(st.vf>=fin){st.vf=null;lt.state='done';lt.newBest=lt.best==null||lt.time<lt.best;if(lt.newBest)lt.best=lt.time;lt.recs.unshift(lt.time);lt.recs=lt.recs.slice(0,3);st.drive=false;document.getElementById('drive').textContent='주행 시연'}}
}
 rpm.value=st.rpm;document.getElementById('rpmv').textContent=Math.round(st.rpm);spd.value=st.spd;document.getElementById('spdv').textContent=Math.round(st.spd);
 st.rpm=Math.round(st.rpm);boost();shift();launch();codes();draw();requestAnimationFrame(tick)}
requestAnimationFrame(tick);
</script></body></html>"""

if __name__ == "__main__":
    main()
