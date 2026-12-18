"""Skrbloot – denné TikTok video z dát bota (data/deals.json, data/shop.json).

Spúšťa ho GitHub Actions (.github/workflows/video.yml). Vyrobí
out/skrbloot_<dátum>.mp4 (1080×1920, 30 fps, bez zvuku – hudbu pridáš v TikToku)
a out/popis.txt. Ak je nastavený DISCORD_WEBHOOK_VIDEO, pošle oboje na Discord.
"""
import json, os, sys, subprocess, datetime, random, urllib.request, uuid

KOREN = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(KOREN, "..", "data")
OUT = os.path.join(KOREN, "..", "out")
DNES = datetime.date.today()
DEN = DNES.toordinal()
rnd = random.Random(DEN)
POUZITE = set()


def vyber_poznamku(moz):
    """Vyberie poznámku, ktorá sa v tomto videu ešte neobjavila."""
    nove = [m for m in moz if m not in POUZITE] or moz
    m = nove[0] if len(nove) == 1 else rnd.choice(nove[:2])
    POUZITE.add(m)
    return m


def eur(x):
    return f"{x:.2f}".replace(".", ",") + " €"


def nacitaj(meno, kluc):
    cesta = os.path.join(DATA, meno)
    return json.load(open(cesta, encoding="utf-8")).get(kluc, []) if os.path.exists(cesta) else []


STEAM = nacitaj("deals.json", "zlavy")
SHOP = nacitaj("shop.json", "produkty")
ZNAME = ("dualsense", "dualshock", "ovládač", "controller", "hyperx", "razer", "logitech", "steelseries",
         "nintendo", "pokémon", "pokemon", "funko", "lego", "zelda", "mario", "minecraft", "ea sports fc",
         "call of duty", "gta", "spider-man", "hogwarts", "elden", "assassin", "playstation", "xbox", "meta quest")
NUDA = ("podložk", "kľúčenk", "náhodn", "booster", "chinese", "japanese", "hrnček", "tričko")


def poznamka_steam(g):
    moz = []
    if g.get("d", 0) >= 85:
        moz.append(f"−{g['d']} %? Toto beriem aj ja.")
    if g.get("rev_pct", 0) >= 95:
        moz.append(f"{g['rev_pct']} % hráčov ju odporúča.")
    if g["n"] <= g.get("min", g["n"]) and len(g.get("hist", [])) >= 7:
        moz.append("Lacnejšie som ju ešte nevidel.")
    if g["n"] < 3:
        moz.append("Lacnejšie ako kebab.")
    if g.get("cz"):
        moz.append("A ešte aj v češtine!")
    moz += ["Plnú cenu platia len frajeri.", "Kto čaká na výpredaj, ten si kúpi dve hry.",
            "Peňaženka ďakuje.", "Toto si nenechaj ujsť."]
    return vyber_poznamku(moz)


def poznamka_shop(v):
    moz = [f"Zlacnelo o {v['d']} %. Beriem!"] if v.get("d") else []
    moz += {
        "h": ["Darček, čo sa nevráti.", "Na sviatky ako stvorená.", "Pod stromček ideálna."],
        "a": ["Toto poteší každého hráča.", "Upgrade, za ktorý ti poďakuje.", "Lepšie ako ponožky. Oveľa."],
        "m": ["Na poličku k PC. Povinne.", "Zberateľ sa poteší.", "Malý darček, veľká radosť."],
    }.get(v["cat"], []) + ["Tip Skrblootu."]
    return vyber_poznamku(moz)


def steam_polozka(g):
    tag = "aj v češtine" if g.get("cz") else (f"{g['rev_pct']} % kladných recenzií" if g.get("rev_pct") else "")
    return {"t": g["t"], "img": g["img"], "wide": True, "lab": "PC · Steam",
            "o": eur(g["o"]), "n": eur(g["n"]), "d": f"−{g['d']} %", "tag": tag,
            "note": poznamka_steam(g)}


def shop_polozka(v):
    lab = {"h": f"{v['p']} · Smarty.sk", "a": "Príslušenstvo · Smarty.sk", "m": "Merch · Smarty.sk"}[v["cat"]]
    return {"t": v["t"], "img": v["img"], "wide": False, "lab": lab,
            "o": eur(v["o"]) if v.get("d") else "", "n": eur(v["n"]),
            "d": f"−{v['d']} %" if v.get("d") else "", "tag": "skladom, doručenie do SR",
            "note": poznamka_shop(v)}


def vyber(zoznam, n, posun=True):
    """Vyberie n položiek, každý deň trochu iné (posun podľa dátumu)."""
    if len(zoznam) <= n:
        return zoznam
    zac = (DEN * n) % max(1, min(len(zoznam), n * 4) - n + 1) if posun else 0
    return zoznam[zac:zac + n]


def format_dna():
    popularne = [g for g in STEAM if g.get("rev_n", 0) >= 5000]
    formaty = []
    # 1) Top 5 zliav dňa – čerstvé zľavy majú prednosť
    cerstve = sorted(popularne, key=lambda g: (g.get("od", "") < (DNES - datetime.timedelta(days=1)).isoformat(), -g["d"]))
    if len(cerstve) >= 5:
        formaty.append(("Top 5 zliav dňa", "Steam · overil Skrbloot", [steam_polozka(g) for g in vyber(cerstve, 5)],
                        "Top 5 zliav dňa na Steame 🔥 Ktorú berieš? 👇", ["#steam", "#zľavy", "#pcgaming"]))
    # 2) 5 hier pod 5 €
    lacne = sorted([g for g in popularne if g["n"] <= 5], key=lambda g: -g.get("rev_n", 0))
    if len(lacne) >= 5:
        formaty.append(("5 hier pod 5 €", "Teraz na Steame!", [steam_polozka(g) for g in vyber(lacne, 5)],
                        "5 hier pod 5 € na Steame 🎮💸 Ktorú berieš? 👇", ["#steam", "#lacnehry", "#pcgaming"]))
    # 3) Darčeky zo Smarty (zarábajú)
    dar = [v for v in SHOP if v.get("s", "Smarty.sk") == "Smarty.sk" and 15 <= v["n"] <= 90 and not any(s in v["t"].lower() for s in NUDA)]
    dar.sort(key=lambda v: (-v.get("d", 0), -any(z in v["t"].lower() for z in ZNAME), v["cat"]))
    mix, by, videne = [], {}, set()
    for v in dar:
        kluc = " ".join(v["t"].lower().replace("(", " ").split()[:3])   # bez podobných kusov
        if kluc in videne:
            continue
        videne.add(kluc)
        by.setdefault(v["cat"], []).append(v)
    for c in by:
        by[c] = vyber(by[c], 5)
    while len(mix) < 5 and any(by.values()):
        for c in ("a", "h", "m"):
            if by.get(c) and len(mix) < 5:
                mix.append(by[c].pop(0))
    if len(mix) >= 4:
        formaty.append(("Darčeky pre hráča", "do 90 € · Smarty.sk", [shop_polozka(v) for v in mix],
                        "Darčeky pre hráča, čo nesklamú 🎁 Ktorý by si chcel? 👇", ["#darcek", "#vianoce", "#gaming"]))
    # 4) Hry v češtine
    cz = [g for g in popularne if g.get("cz")]
    if len(cz) >= 5:
        formaty.append(("5 hier v češtine", "v zľave na Steame", [steam_polozka(g) for g in vyber(cz, 5)],
                        "5 hier v češtine v zľave 🇨🇿🎮 Ktorú berieš? 👇", ["#steam", "#cestina", "#zľavy"]))
    if not formaty:
        sys.exit("Málo dát na video.")
    return formaty[DEN % len(formaty)]


HTML = r'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{font-family:AB;src:url(fonts/ArchivoBlack-Regular.ttf)}
@font-face{font-family:DM;src:url(fonts/DMSans.ttf)}
@font-face{font-family:HN;src:url(fonts/ComicRelief-Bold.ttf)}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;font-family:DM,sans-serif;background:#ffd400}
#st{position:absolute;inset:0;overflow:hidden}.abs{position:absolute}.ab{font-family:AB}
</style></head><body><svg width="0" height="0" style="position:absolute"><defs>__SYM__</defs></svg><div id="st"></div>
<script>
const V=__DATA__;const st=document.getElementById("st");
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),ease=x=>1-Math.pow(1-cl(x),3);
const back=x=>{x=cl(x);const c=1.9;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)},p=(t,a,d)=>cl((t-a)/d);
const coins=(t,t0,cx,cy)=>{let h="";const k=p(t,t0,.8);if(k<=0||k>=1)return "";for(let i=0;i<14;i++){const a=i/14*6.283+i,d=120+((i*53)%140);const x=cx+Math.cos(a)*d*ease(k),y=cy+Math.sin(a)*d*ease(k)-260*k+480*k*k;h+=`<div class="abs ab" style="left:${x-28}px;top:${y-28}px;width:56px;height:56px;border-radius:50%;background:#ffd400;border:5px solid #16140f;color:#9a7400;font-size:28px;line-height:46px;text-align:center;opacity:${1-k};transform:rotate(${i*40+k*300}deg)">€</div>`}return h};
const mascot=(x,y,w,rot=0)=>`<svg class="abs" style="left:${x}px;top:${y}px;width:${w}px;height:${w*1.15}px;transform:rotate(${rot}deg)"><use href="#sk"/></svg>`;
const header=label=>`<div class="abs" style="left:60px;top:90px;right:60px;display:flex;align-items:center;gap:18px"><svg style="width:84px;height:97px"><use href="#sk"/></svg><div class="ab" style="font-size:52px;color:#fff">Skrb<span style="color:#e3261b">loot</span></div><div style="margin-left:auto;font-weight:800;font-size:34px;color:#16140f;background:#ffd400;padding:10px 22px;border-radius:999px">${label}</div></div>`;
const fit=t=>t.length>34?44:t.length>26?54:t.length>18?64:72;
function deal(t,i){const g=V.items[i];let h=`<div class="abs" style="inset:0;background:#16140f"></div>`+header(`${esc(V.word)} ${i+1}/${V.items.length}`);
 const bx=.86+.14*back(p(t,0,.22));const u=encodeURI(g.img).replace(/'/g,"%27");const img=g.wide?`#000 url('${u}') center/cover`:`#fff url('${u}') center/contain no-repeat`;
 h+=`<div class="abs" style="left:60px;top:250px;width:960px;height:${g.wide?449:560}px;border-radius:18px;background:${img};box-shadow:16px 16px 0 #000;border:5px solid #f3ecd2;transform:scale(${bx}) rotate(${(1-bx)*-20}deg)"><div style="position:absolute;left:0;top:0;background:#16140f;color:#ffd400;font:800 34px DM;padding:8px 18px;border-bottom-right-radius:14px">${esc(g.lab)}</div></div>`;
 const top=g.wide?770:880,ty=ease(p(t,.05,.25));
 h+=`<div class="abs ab" style="left:50px;right:50px;top:${top+(1-ty)*40}px;opacity:${ty};color:#f3ecd2;font-size:${fit(g.t)}px;line-height:1.05;text-align:center">${esc(g.t)}</div>`;
 const py=top+(g.t.length>26?170:150);
 if(g.o){const op=ease(p(t,.15,.2)),sk=p(t,.25,.25);h+=`<div class="abs" style="left:0;right:0;top:${py}px;text-align:center;opacity:${op}"><span class="ab" style="position:relative;font-size:84px;color:#a79f84">${g.o}<span style="position:absolute;left:-6px;top:52%;height:10px;width:${sk*104}%;background:#e3261b;border-radius:6px"></span></span></div>`}
 const np=back(p(t,.35,.35));h+=`<div class="abs ab" style="left:0;right:0;top:${py+(g.o?100:20)}px;text-align:center;font-size:${g.n.length>8?170:200}px;color:#ffd400;transform:scale(${np});opacity:${cl(np)}">${g.n}</div>`;
 if(g.d){const sp=back(p(t,.55,.3));h+=`<div class="abs ab" style="left:700px;top:190px;background:#e3261b;color:#fff;font-size:96px;white-space:nowrap;padding:12px 30px;border-radius:12px;border:6px solid #16140f;transform:rotate(${12-(1-sp)*30}deg) scale(${sp});opacity:${cl(sp)}">${g.d}</div>`}
 if(g.tag){const tg=ease(p(t,.75,.25));h+=`<div class="abs" style="left:0;right:0;top:${py+(g.o?370:290)}px;text-align:center;opacity:${tg}"><span style="font:800 40px DM;color:#4cc27a;border:4px solid #4cc27a;border-radius:12px;padding:8px 22px">${esc(g.tag)}</span></div>`}
 const nt=back(p(t,.9,.35));h+=`<div class="abs" style="left:150px;right:60px;top:1530px;transform:rotate(${-3+(1-nt)*8}deg) scale(${nt});opacity:${cl(nt)};transform-origin:left center"><div style="background:#ffd400;color:#16140f;font:700 54px/1.15 HN;padding:24px 30px;box-shadow:8px 8px 0 rgba(0,0,0,.4)">${esc(g.note)}</div></div>`;
 if(nt>0)h+=mascot(10,1490+(1-cl(nt))*200,150,-8);h+=coins(t,.35,540,py+200);return h}
function hook(t){const g=V.items[V.items.length-1];const u=encodeURI(g.img).replace(/'/g,"%27");
 let h=`<div class="abs" style="inset:0;background:#16140f"></div>`;
 h+=`<div class="abs" style="left:0;top:0;width:1080px;height:980px;overflow:hidden"><div style="position:absolute;inset:-60px;background:#000 url('${u}') center/cover;filter:blur(36px) brightness(.55)"></div><div style="position:absolute;left:0;right:0;bottom:0;height:300px;background:linear-gradient(transparent,#16140f)"></div></div>`;
 const z=1+t*.035,W=g.wide?1000:700,H=g.wide?467:700,L=(1080-W)/2,T=210;
 const img=g.wide?`#000 url('${u}') center/cover`:`#fff url('${u}') center/contain no-repeat`;
 h+=`<div class="abs" style="left:${L}px;top:${T}px;width:${W}px;height:${H}px;border-radius:18px;background:${img};border:5px solid #f3ecd2;box-shadow:14px 14px 0 #000;transform:scale(${z}) rotate(-1deg)"></div>`;
 h+=`<div class="abs ab" style="left:40px;top:70px;background:#ffd400;color:#16140f;font-size:50px;padding:12px 28px;border-radius:14px;border:5px solid #16140f;transform:rotate(-2deg)">${esc(V.title)}</div>`;
 if(g.d){h+=`<div class="abs ab" style="right:24px;top:${T-60}px;background:#e3261b;color:#fff;font-size:116px;white-space:nowrap;padding:12px 32px;border-radius:14px;border:7px solid #16140f;transform:rotate(${10+Math.sin(t*7)*3}deg) scale(${1+.04*Math.sin(t*9)})">${g.d}</div>`}
 const top=T+H+60;
 h+=`<div class="abs ab" style="left:50px;right:50px;top:${top}px;color:#f3ecd2;font-size:${fit(g.t)}px;line-height:1.05;text-align:center">${esc(g.t)}</div>`;
 const py=top+(g.t.length>26?160:120);
 if(g.o){h+=`<div class="abs" style="left:0;right:0;top:${py}px;text-align:center"><span class="ab" style="position:relative;font-size:96px;color:#a79f84">${g.o}<span style="position:absolute;left:-6px;top:52%;height:12px;width:104%;background:#e3261b;border-radius:6px"></span></span></div>`}
 h+=`<div class="abs ab" style="left:0;right:0;top:${py+(g.o?105:10)}px;text-align:center;font-size:${g.n.length>8?190:230}px;color:#ffd400;transform:scale(${1+.05*Math.sin(t*9)})">${g.n}</div>`;
 if(g.tag){h+=`<div class="abs" style="left:0;right:0;top:${py+(g.o?400:300)}px;text-align:center"><span style="font:800 44px DM;color:#4cc27a;border:4px solid #4cc27a;border-radius:12px;padding:8px 24px">${esc(g.tag)}</span></div>`}
 const n=V.items.length-1;
 h+=`<div class="abs" style="left:230px;right:40px;top:1690px;text-align:center"><span style="font:800 52px DM;color:#16140f;background:#ffd400;padding:16px 34px;border-radius:999px;white-space:nowrap">+ ${n} ${n>=5?"ďalších":"ďalšie"} vo videu ↓</span></div>`;
 h+=mascot(30,1600+Math.sin(t*5)*8,190,-8);return h}
function cta(t){let h=`<div class="abs" style="inset:0;background:#ffd400"></div>`;const a=back(p(t,.1,.5)),b=back(p(t,.5,.5)),c=ease(p(t,1.1,.4));
 h+=mascot(290,230+Math.sin(t*5)*10,500,Math.sin(t*3)*4);
 h+=`<div class="abs ab" style="left:0;right:0;top:880px;text-align:center;font-size:80px;color:#16140f;transform:scale(${a});opacity:${cl(a)}">Ďalšie úlovky nájdeš na</div>`;
 h+=`<div class="abs ab" style="left:60px;right:60px;top:1040px;text-align:center;font-size:130px;color:#fff;background:#16140f;border-radius:24px;padding:30px 0;transform:scale(${b}) rotate(-2deg);opacity:${cl(b)}">skrbloot.sk</div>`;
 h+=`<div class="abs" style="left:40px;right:40px;top:1330px;text-align:center;font:800 52px DM;color:#16140f;opacity:${c}">Sleduj ma, nech neplatíš plnú cenu</div>`;
 h+=`<div class="abs" style="left:0;right:0;top:1780px;text-align:center;font:500 30px DM;color:#6b6452">${esc(V.foot)}</div>`;h+=coins(t,.5,540,1140);return h}
window.draw=(s,t)=>{st.innerHTML=s==="hook"?hook(t):s==="cta"?cta(t):deal(t,+s)};
window.ready=Promise.all([document.fonts.ready,...V.items.map(g=>new Promise(r=>{const i=new Image();i.onload=i.onerror=r;i.src=g.img}))]);
</script></body></html>'''


def render(V, cesta):
    from playwright.sync_api import sync_playwright
    html = HTML.replace("__SYM__", open(os.path.join(KOREN, "mascot.svgsym"), encoding="utf-8").read()) \
               .replace("__DATA__", json.dumps(V, ensure_ascii=False))
    stranka = os.path.join(KOREN, "_v.html")
    open(stranka, "w", encoding="utf-8").write(html)
    sceny = [("hook", 2.2)] + [(str(i), 2.8) for i in range(len(V["items"]))] + [("cta", 2.6)]
    os.makedirs(OUT, exist_ok=True)
    casti = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME") or None,
                               args=["--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto("file://" + stranka)
        pg.evaluate("window.ready")
        pg.wait_for_timeout(300)
        for i, (sc, dur) in enumerate(sceny):
            tmp, hot = os.path.join(OUT, f"_s{i}.tmp.mp4"), os.path.join(OUT, f"_s{i}.mp4")
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", "30",
                                   "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                                   "-pix_fmt", "yuv420p", "-r", "30", "-f", "mp4", tmp], stdin=subprocess.PIPE)
            for f in range(int(dur * 30)):
                pg.evaluate(f"draw('{sc}',{f / 30})")
                ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                sys.exit("ffmpeg zlyhal")
            os.replace(tmp, hot)
            casti.append(hot)
            print("  scéna", sc, "ok", flush=True)
        b.close()
    zoznam = os.path.join(OUT, "_list.txt")
    open(zoznam, "w").write("".join(f"file '{os.path.basename(c)}'\n" for c in casti))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", zoznam,
                    "-c", "copy", "-movflags", "+faststart", cesta], check=True)
    for c in casti + [zoznam, stranka]:
        os.remove(c)


def posli_discord(hook, subory, text):
    if isinstance(subory, str):
        subory = [subory]
    hranica = uuid.uuid4().hex
    telo = (f"--{hranica}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\n"
            "Content-Type: application/json\r\n\r\n").encode() + \
        json.dumps({"username": "Skrbloot", "content": text}).encode()
    for i, f in enumerate(subory):
        typ = "video/mp4" if f.endswith(".mp4") else "image/png"
        telo += (f"\r\n--{hranica}\r\nContent-Disposition: form-data; name=\"files[{i}]\"; "
                 f"filename=\"{os.path.basename(f)}\"\r\nContent-Type: {typ}\r\n\r\n").encode() + open(f, "rb").read()
    telo += f"\r\n--{hranica}--\r\n".encode()
    req = urllib.request.Request(hook, telo, {"Content-Type": f"multipart/form-data; boundary={hranica}",
                                              "User-Agent": "Mozilla/5.0 (Skrbloot bot)"})
    urllib.request.urlopen(req, timeout=120)


def _zlava(p):
    try:
        return int(p["d"].replace("−", "").replace("%", "").strip())
    except (ValueError, KeyError, AttributeError):
        return 0


def zorad(polozky):
    """Najväčšiu zľavu dá na koniec - ukáže ju úvod a video ňou aj skončí."""
    naj = max(range(len(polozky)), key=lambda i: _zlava(polozky[i]))
    return polozky[:naj] + polozky[naj + 1:] + [polozky[naj]]


def main():
    nazov, sub, polozky, popis, tagy = format_dna()
    polozky = zorad(polozky)
    V = {"title": nazov, "sub": sub, "items": polozky,
         "word": "Darček" if "Darček" in nazov else "Úlovok",
         "foot": f"Ceny k {DNES.day}. {DNES.month}. {DNES.year} · môžu sa zmeniť"}
    print("Formát:", nazov, "|", ", ".join(i["t"] for i in polozky))
    video = os.path.join(OUT, f"skrbloot_{DNES.isoformat()}.mp4")
    render(V, video)
    text = (f"{popis}\nĎalšie overené zľavy nájdeš na skrbloot.sk\n"
            f"{' '.join(dict.fromkeys(tagy + ['#hry', '#gaming', '#slovensko', '#skrbloot']))}")
    open(os.path.join(OUT, "popis.txt"), "w", encoding="utf-8").write(text)
    print("Hotovo:", video, os.path.getsize(video) // 1024, "kB")
    hook = os.environ.get("DISCORD_WEBHOOK_VIDEO")
    if hook:
        posli_discord(hook, video, "🎬 **Dnešné video je hotové!** Stiahni, pridaj trendovú hudbu a zverejni 18:00-20:00.\n"
                      "Popis na skopírovanie:\n```\n" + text + "\n```")
        print("Poslané na Discord.")
    # obrázky do Instagram Stories
    try:
        import stories
        obrazky = stories.vyrob()
        if hook and obrazky:
            posli_discord(hook, obrazky, "📸 **Dnešné Stories na Instagram** - ulož si obrázky a pridaj ich do Stories "
                          "(pridaj nálepku s odkazom na skrbloot.sk).")
            print("Stories poslané na Discord.")
    except Exception as e:
        print("Stories sa nepodarili:", e)


if __name__ == "__main__":
    main()
