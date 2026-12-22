"""Skrbloot - kvíz „Uhádneš cenu?“ (od 22. 12. 2026), strieda sa so štýlom z video2.py.

Prečo: pri obyčajnom výpise cien ľudia odchádzali po 2,3 s. V kvíze musia počkať na odpoveď,
a na konci majú čo napísať do komentára (skóre). Tri známe hry, tri možnosti ceny, odpočet, odhalenie.
Všetko dôležité je mimo miest, ktoré prekrýva TikTok (spodok od cca 1500 px, pravý okraj).
Zvuk: krátke tikanie a cinknutie, ktoré si skript sám vyrobí.
"""
import array, math, os, random, subprocess, wave

import video2 as V2

HADAJ, ODHAL, KONIEC = 2.4, 1.3, 1.8

HTML = r'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{font-family:AB;src:url(__F__/ArchivoBlack-Regular.ttf)}
@font-face{font-family:DM;src:url(__F__/DMSans.ttf)}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;background:transparent;font-family:DM,sans-serif}
.a{position:absolute}.ab{font-family:AB}
.st{-webkit-text-stroke:14px #000;paint-order:stroke fill}
</style></head><body><svg width="0" height="0" style="position:absolute"><defs>__SYM__</defs></svg><div id="s" class="a" style="inset:0;overflow:hidden"></div>
<script>
const V=__DATA__,H=__H__,S=document.getElementById("s");
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),eo=x=>1-Math.pow(1-cl(x),3),p=(t,a,d)=>cl((t-a)/d);
const bk=x=>{x=cl(x);const c=2.2;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fs=t=>t.length>30?52:t.length>26?56:t.length>20?66:t.length>14?76:92;
function hra(i,t,T){const g=V.items[i],u=g.img,r=t-H,od=r>=0;
 const sh=od?Math.exp(-r*8):0,sx=Math.sin(t*90)*24*sh,sy=Math.cos(t*77)*18*sh;
 let h="";
 if(!g.tr){const z=1.2-.1*(t/T);
  h+=`<div class="a" style="inset:-80px;background:#000 url('${u}') center/cover;filter:blur(40px) brightness(.45)"></div>`;
  h+= g.v?`<div class="a" style="left:0;top:0;width:1080px;height:1620px;background:url('${u}') center/cover;transform:scale(${z})"></div>`
         :`<div class="a" style="left:0;top:340px;width:1080px;height:505px;background:url('${u}') center/cover;transform:scale(${z})"></div>`}
 h+=`<div class="a" style="left:0;right:0;top:0;height:460px;background:linear-gradient(rgba(0,0,0,.6),transparent)"></div>`;
 h+=`<div class="a" style="left:0;right:0;bottom:0;height:1150px;background:linear-gradient(transparent,rgba(0,0,0,.8) 45%)"></div>`;
 // záblesk pri odhalení
 if(od&&r<.18)h+=`<div class="a" style="inset:0;background:#fff;opacity:${.55*(1-r/.18)}"></div>`;
 // otázka hore + postup
 h+=`<div class="a ab st" style="left:30px;right:30px;top:170px;text-align:center;color:#fff;font-size:118px;line-height:1">Uhádneš cenu?</div>`;
 h+=`<div class="a" style="left:0;right:0;top:318px;display:flex;justify-content:center;align-items:center;gap:18px">`;
 V.items.forEach((x,k)=>{const hot=k<i||k===i&&od;h+=`<span class="ab" style="width:78px;height:78px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:42px;border:6px solid #000;background:${hot?"#ffd400":k===i?"#fff":"rgba(255,255,255,.35)"};color:#000">${k+1}</span>`});
 if(i<2)h+=`<span style="font:800 40px DM;color:#fff;background:rgba(0,0,0,.7);padding:12px 24px;border-radius:14px">👈 ${esc(V.lak)}</span>`;
 h+=`</div>`;
 // obal hry, aby ju človek hneď spoznal
 if(g.v&&g.img){const q=i===0?1:bk(p(t,0,.25)),w=280,vy=420;
  h+=`<div class="a" style="left:${(1080-w)/2}px;top:432px;width:${w}px;height:${vy}px;border-radius:20px;border:8px solid #fff;box-shadow:0 14px 50px rgba(0,0,0,.6);background:#222 url('${u}') center/cover;transform:rotate(${-3+2*Math.sin(t*2.6)}deg) scale(${q*(1+.03*Math.sin(t*3))});opacity:${cl(q*2)}"></div>`}
 // meno hry
 const nm=i===0?1:eo(p(t,0,.18));
 h+=`<div class="a ab st" style="left:50px;right:50px;bottom:${1920-985}px;opacity:${nm};transform:translateY(${(1-nm)*30}px);color:#fff;font-size:${fs(g.t)}px;line-height:1.04;text-align:center">${esc(g.t)}</div>`;
 // odpočet
 const zb=cl(1-t/H),W=800;
 if(!od)h+=`<div class="a" style="left:140px;top:1005px;width:${W}px;height:26px;border-radius:13px;background:rgba(255,255,255,.25);border:4px solid #000;overflow:hidden"><div style="width:${zb*100}%;height:100%;background:${zb<.34?"#e3261b":"#ffd400"}"></div></div>`;
 // možnosti
 g.m.forEach((c,k)=>{const ok=k===g.ok,y=1056+k*150,ins=i===0?1:bk(p(t,.05+k*.07,.22));
  let sc=ins,op=cl(ins*2),bg="rgba(20,18,13,.92)",fg="#fff",bo="#fff",x=0,yy=y;
  if(od){if(ok){const q=eo(p(r,0,.28));sc=1+.16*Math.sin(Math.PI*cl(r/.3))+.06*q;bg="#ffd400";fg="#000";bo="#000";x=sx;yy=y+sy}else{op=.32}}
  h+=`<div class="a ab" style="left:140px;top:${yy}px;width:${W}px;height:130px;border-radius:26px;border:7px solid ${bo};background:${bg};color:${fg};opacity:${op};transform:translateX(${x}px) scale(${sc});display:flex;align-items:center;padding:0 34px;font-size:78px;z-index:${ok?2:1}"><span style="font-size:52px;width:76px;height:76px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:${od&&ok?"#000":"#ffd400"};color:${od&&ok?"#ffd400":"#000"}">${"ABC"[k]}</span><span style="flex:1;text-align:center;padding-right:76px;white-space:nowrap">${c}</span></div>`});
 // po odhalení: stará cena a zľava
 if(od){const q=bk(p(r,.12,.25)),yk=1056+g.ok*150;
  h+=`<div class="a ab" style="right:60px;top:${g.ok===0?yk+88:yk-74}px;z-index:5;background:#e3261b;color:#fff;font-size:74px;padding:4px 22px;border-radius:14px;border:7px solid #000;transform:rotate(${7-(1-q)*40}deg) scale(${q});opacity:${cl(q)}">−${g.d} %</div>`;
  h+=`<div class="a" style="left:0;right:0;top:988px;text-align:center;opacity:${eo(p(r,.1,.2))}"><span style="font:800 44px DM;color:#fff">na Steame ${esc(V.dok)}, bežne <span style="position:relative;white-space:nowrap">${g.o}<i class="a" style="left:-4px;right:-4px;top:52%;height:6px;background:#e3261b;transform:rotate(-4deg)"></i></span></span></div>`}
 // maskot sa teší pri odhalení
 const my=od?-Math.abs(Math.sin(r*11))*46*Math.exp(-r*1.6):0;
 h+=`<svg class="a" style="left:84px;top:${690+my}px;width:180px;height:207px;transform:rotate(${Math.sin(t*(od?16:5))*(od?9:4)}deg)"><use href="#sk"/></svg>`;
 return h}
function koniec(t){const a=bk(p(t,0,.25));
 let h=`<div class="a" style="inset:0;background:#ffd400"></div>`;
 h+=`<div class="a ab" style="left:30px;right:30px;top:330px;text-align:center;color:#000;font-size:136px;line-height:1.02;transform:scale(${a});opacity:${cl(a*2)}">Koľko si<br>trafil?</div>`;
 h+=`<div class="a" style="left:0;right:0;top:680px;display:flex;justify-content:center;gap:28px">`;
 [0,1,2,3].slice(0,V.items.length+1).forEach(k=>{const b=bk(p(t,.15+k*.08,.22));h+=`<span class="ab" style="width:180px;height:180px;border-radius:36px;display:flex;align-items:center;justify-content:center;font-size:112px;background:#000;color:#ffd400;transform:scale(${b*(1+.05*Math.sin(t*9+k))})">${k}</span>`});
 h+=`</div><div class="a ab" style="left:0;right:0;top:930px;text-align:center;color:#000;font-size:66px">Napíš do komentára 👇</div>`;
 h+=`<svg class="a" style="left:420px;top:1060px;width:240px;height:276px;transform:rotate(${Math.sin(t*7)*7}deg)"><use href="#sk"/></svg>`;
 h+=`<div class="a" style="left:0;right:0;top:1370px;text-align:center"><span class="ab" style="font-size:62px;color:#fff;background:#000;padding:12px 36px;border-radius:18px">skrbloot.sk</span></div>`;
 h+=`<div class="a" style="left:0;right:0;top:1490px;text-align:center;font:500 30px DM;color:#5c5440">${esc(V.foot)}</div>`;return h}
window.draw=(sc,t,T)=>{S.innerHTML=sc==="k"?koniec(t):hra(+sc,t,T)};
window.ready=Promise.all([document.fonts.ready,...V.items.map(g=>new Promise(r=>{const i=new Image();i.onload=i.onerror=r;i.src=g.img}))]);
</script></body></html>'''


def pekna(x):
    """Najbližšia cena, aká na Steame naozaj býva (x,99 alebo x,49)."""
    kand = [k + d for k in range(0, 80) for d in (0.49, 0.99)]
    return min(kand, key=lambda c: abs(c - x))


def moznosti(n, rnd, vzor):
    """Tri ceny: správna a dve uveriteľné. vzor určuje, či je správna najnižšia, stredná alebo najvyššia."""
    nas = {"nizka": (1.9, 3.4), "stred": (0.5, 2.0), "vysoka": (0.35, 0.62)}[vzor]
    ine = []
    for k in nas:
        c = pekna(n * k * rnd.uniform(0.94, 1.06))
        while c in ine or abs(c - n) < max(0.45, n * 0.18):
            c = round(c + (0.5 if c >= n else -0.5), 2)
            if c <= 0:
                c = pekna(n * 2.6)
        ine.append(c)
    return sorted(ine + [n])


def vyber(rnd, kolko=3):
    hranica = (V2.DNES - V2.datetime.timedelta(days=60)).isoformat()
    nedavno = {int(a) for a, d in V2.POUZITE.items() if d >= hranica}
    k = [g for g in V2.STEAM if g.get("appid") and g.get("rev_n", 0) >= 20000 and g.get("rev_pct", 0) >= 80
         and g["d"] >= 65 and 0.9 <= g["n"] <= 15 and g["appid"] not in nedavno]
    # najviac zaujme veľká a známa hra za smiešnu cenu
    k.sort(key=lambda g: -(math.log10(g["rev_n"]) - 3.5) ** 2 * (g["o"] - g["n"]) ** .5)
    k = k[:12]
    rnd.shuffle(k)
    von, ceny = [], set()
    for g in k:                              # rôzne ceny, nech sa odpoveď neopakuje
        if g["n"] in ceny:
            continue
        von.append(g); ceny.add(g["n"])
        if len(von) == kolko + 3:            # tri náhradné, keby hra nemala trailer
            break
    return von


def zvuk(cesta, pocet, dlzka):
    F = 44100
    b = array.array("f", bytes(4 * int(F * dlzka)))

    def ton(t0, f, d, hlas, pokles, f2=None):
        z = int(t0 * F)
        faza = 0.0
        for i in range(int(d * F)):
            if z + i >= len(b):
                break
            x = i / F
            ff = f if f2 is None else f2 + (f - f2) * math.exp(-x * 30)
            faza += 2 * math.pi * ff / F
            b[z + i] += hlas * math.sin(faza) * math.exp(-x * pokles) * min(1, i / 60)

    for h in range(pocet):
        z = h * (HADAJ + ODHAL)
        for k in range(8):                   # tikanie, ku koncu vyššie
            ton(z + 0.05 + k * (HADAJ / 8), 900 + (250 if k % 2 else 0) + (200 if k > 5 else 0), .05, .16 + .02 * k, 70)
        ton(z + HADAJ, 160, .35, .75, 11, 50)                # úder
        for f, o in ((1047, 0), (1319, .06), (1568, .12)):   # cinknutie
            ton(z + HADAJ + .03 + o, f, .6, .2, 6)
    z = pocet * (HADAJ + ODHAL)
    for f, o in ((784, 0), (988, .08), (1175, .16), (1568, .24)):
        ton(z + o, f, .7, .18, 5)
    w = wave.open(cesta, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(F)
    w.writeframes(array.array("h", (int(max(-1, min(1, v)) * 30000) for v in b)).tobytes())
    w.close()


def vyrob(video, img):
    """Vráti (popis, tagy, použité appid) alebo None, keď nie je dosť hier."""
    rnd = random.Random(V2.DEN * 7 + 3)
    kand = vyber(rnd)
    hry, zaloha = [], []
    bez = os.environ.get("BEZ_TRAILERA") == "1"
    for g in kand:
        sub, zv = V2.stiahni_obal(g, img)
        tr = None if bez else V2.trailer(g, img, HADAJ + ODHAL + .05, strihy=True)
        if not (sub or tr):
            continue
        (hry if tr or bez else zaloha).append((g, sub or "", zv, tr))
        if len(hry) == 3:
            break
    hry = (hry + zaloha)[:3]
    if len(hry) < 3:
        return None
    hry.sort(key=lambda x: x[0]["d"] * x[0]["o"])      # najprekvapivejšia hra ide posledná
    hry[:2] = sorted(hry[:2], key=lambda x: -x[0]["rev_n"])   # a začína sa tou známejšou z ostatných dvoch
    vzory = ["stred", "vysoka"]
    rnd.shuffle(vzory)
    vzory.append("nizka")
    items = []
    for (g, sub, zv, tr), vz in zip(hry, vzory):
        m = moznosti(g["n"], rnd, vz)
        items.append({"t": V2.kratke_meno(g["t"]), "img": sub, "v": zv, "tr": tr, "o": V2.eur(g["o"]), "d": g["d"],
                      "m": [V2.eur(c) for c in m], "ok": m.index(g["n"])})
    D = V2.DNES
    zima = V2.datetime.date(2026, 12, 18) <= D <= V2.datetime.date(2027, 1, 4)
    V = {"items": items, "dok": "do 4. 1." if zima else "teraz", "lak": "tretia je najťažšia",
         "foot": f"Ceny k {D.day}. {D.month}. {D.year} · môžu sa zmeniť"}
    print("Kvíz:", ", ".join(f"{i['t']} {i['m']} ok={i['ok']}" for i in items))
    T = HADAJ + ODHAL
    nemy = video + ".nemy.mp4"
    V2.render(V, nemy, img, HTML.replace("__H__", str(HADAJ)), [(str(i), T) for i in range(3)] + [("k", KONIEC)])
    wav = os.path.join(V2.OUT, "_z.wav")
    zvuk(wav, 3, 3 * T + KONIEC)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", nemy, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", video], check=True)
    os.remove(nemy); os.remove(wav)
    return ("Uhádneš cenu všetkých troch hier? 🤔 Napíš skóre do komentára 👇",
            ["#kviz", "#steam", "#pcgaming"], [g["appid"] for g, *_ in hry])
