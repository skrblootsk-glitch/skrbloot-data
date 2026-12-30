"""Skrbloot - denné TikTok video, nový štýl (od 21. 12. 2026).

Čo sa zmenilo oproti video.py (podľa analýzy TikToku: ľudia odchádzali v 1. sekunde):
- žiadna úvodná žltá karta - od prvej snímky celoobrazovkový obal hry v pohybe,
- hook veta hore už v 1. snímke, najsilnejšia zľava ide PRVÁ,
- rýchle strihy (~1,8 s na hru), cena "dopadne" so zatrasením obrazu,
- krátke (~9 s), aby ho ľudia pozreli celé a pustili znova,
- na konci otázka do komentárov, maskot len malý podpis.

Od 31. 12. 2026 je hlavný štýl plastelínová scénka (scenky.py + sceny.py + plast.py), toto je záloha.

Výstup: out/skrbloot_<dátum>.mp4 (1080x1920, 30 fps)
a out/popis.txt. Spúšťa ho .github/workflows/video.yml.
"""
import json, os, sys, subprocess, datetime, random, urllib.request

KOREN = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(KOREN, "..", "data")
OUT = os.path.join(KOREN, "..", "out")
DNES = datetime.date.today()
DEN = DNES.toordinal()
rnd = random.Random(DEN)
CDN = "https://cdn.akamai.steamstatic.com/steam/apps/{}/library_600x900_2x.jpg"


def eur(x):
    return f"{x:.2f}".replace(".", ",") + " €"


def nacitaj(meno, kluc):
    cesta = os.path.join(DATA, meno)
    return json.load(open(cesta, encoding="utf-8")).get(kluc, []) if os.path.exists(cesta) else []


STEAM = nacitaj("deals.json", "zlavy")
# pamäť použitých hier {appid: dátum}; workflow ju drží v GitHub Release "video"
POUZITE_SUBOR = os.path.join(OUT, "pouzite.json")
try:
    # opakovaný beh v ten istý deň nahrádza dnešné video, preto sa dnešné hry nerátajú ako použité
    POUZITE = {a: d for a, d in json.load(open(POUZITE_SUBOR, encoding="utf-8")).items() if d != DNES.isoformat()}
except Exception:
    POUZITE = {}
# hry z videí, ktoré vznikli ručne mimo bota
for _a, _d in (json.load(open(os.path.join(KOREN, "pouzite_rucne.json"), encoding="utf-8")) if os.path.exists(os.path.join(KOREN, "pouzite_rucne.json")) else {}).items():
    POUZITE[_a] = max(_d, POUZITE.get(_a, ""))


def kratke_meno(t):
    for z in ("™", "®", " Game of the Year Edition", " Game of the Year", " GOTY Edition", " Definitive Edition", ": 2026 Edition"):
        t = t.replace(z, "")
    return t.strip().rstrip("-:–, ").strip()


def format_dna():
    """Vráti (hook, hry, popis, tagy). Každý deň iný hook a iné hry."""
    pop = [g for g in STEAM if g.get("rev_n", 0) >= 8000 and g.get("appid") and g.get("t") == "steam" or
           (g.get("rev_n", 0) >= 8000 and g.get("appid"))]
    formaty = []
    a = sorted([g for g in pop if g["n"] < 3], key=lambda g: (-g["d"], -g.get("rev_n", 0)))
    if len(a) >= 4:
        formaty.append(("Lacnejšie ako kebab", a, "Hry lacnejšie ako kebab 🥙 Ktorú berieš? 👇",
                        ["#steam", "#lacnehry", "#pcgaming"]))
    b = sorted([g for g in pop if g["d"] >= 85], key=lambda g: -g.get("rev_n", 0))
    if len(b) >= 4:
        formaty.append(("Mínus 85 % a viac", b, "Zľavy −85 % a viac na Steame 🔥 Ktorú berieš? 👇",
                        ["#steam", "#zľavy", "#pcgaming"]))
    c = sorted([g for g in pop if g["n"] <= 5 and g.get("rev_pct", 0) >= 93], key=lambda g: -g.get("rev_n", 0))
    if len(c) >= 4:
        formaty.append(("Top hry do 5 €", c, "Top hodnotené hry do 5 € 🎮 Ktorú berieš? 👇",
                        ["#steam", "#hry", "#zľavy"]))
    d = sorted([g for g in pop if g.get("cz") and g["n"] <= 10], key=lambda g: -g["d"])
    if len(d) >= 4:
        formaty.append(("Po česky a v zľave", d, "Hry v češtine v zľave 🇨🇿 Ktorú berieš? 👇",
                        ["#steam", "#cestina", "#zľavy"]))
    if not formaty:
        sys.exit("Málo dát na video.")
    if os.environ.get("TEST_HRY"):          # ručný test: konkrétne hry, formát kebab
        ids = [int(x) for x in os.environ["TEST_HRY"].split(",")]
        hry = [g for i in ids for g in STEAM if g.get("appid") == i]
        return "Lacnejšie ako kebab", hry, "Hry lacnejšie ako kebab 🥙 Ktorú berieš? 👇", ["#steam", "#lacnehry", "#pcgaming"]
    # hry, ktoré už boli vo videu za posledných 60 dní, sa nepoužijú
    hranica = (DNES - datetime.timedelta(days=60)).isoformat()
    nedavno = {int(a) for a, d in POUZITE.items() if d >= hranica}
    poradie = formaty[DEN % len(formaty):] + formaty[:DEN % len(formaty)]
    for hook, zoz, popis, tagy in poradie:
        hry = [g for g in zoz if g["appid"] not in nedavno][:4]
        if len(hry) >= 4:
            break
    else:                                   # všetko už bolo: vezmi najdávnejšie použité
        hook, zoz, popis, tagy = poradie[0]
        hry = sorted(zoz, key=lambda g: POUZITE.get(str(g["appid"]), ""))[:4]
    hry.sort(key=lambda g: -g["d"])          # najväčšia zľava ide prvá
    return hook, hry, popis, tagy


def stiahni_obal(g, kam):
    """Zvislý obal (600x900) zo Steam CDN, inak vodorovný obrázok z dát."""
    for url, zvisly in ((CDN.format(g["appid"]), True), (g.get("img"), False)):
        if not url:
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Skrbloot bot)"})
            dat = urllib.request.urlopen(req, timeout=20).read()
            if len(dat) > 5000:
                cesta = os.path.join(kam, f"{g['appid']}{'v' if zvisly else 'h'}.jpg")
                open(cesta, "wb").write(dat)
                return os.path.basename(cesta), zvisly
        except Exception:
            pass
    return None, False


def trailer(g, kam, dlzka, strihy=False):
    """Vystrihne kus akcie z oficiálneho traileru na Steame (preskočí úvodné logá).
    Vráti cestu k 1080x1920 klipu alebo None (vtedy sa použije obal hry)."""
    try:
        req = urllib.request.Request(f"https://store.steampowered.com/api/appdetails?appids={g['appid']}&cc=sk&l=slovak",
                                     headers={"User-Agent": "Mozilla/5.0 (Skrbloot bot)"})
        d = json.loads(urllib.request.urlopen(req, timeout=20).read())[str(g["appid"])]["data"]
    except Exception as e:
        print("  trailer: appdetails zlyhal", g["appid"], e)
        return None
    for m in d.get("movies") or []:
        url = (m.get("mp4") or {}).get("max") or (m.get("mp4") or {}).get("480") or m.get("hls_h264") or m.get("dash_h264")
        if not url:
            continue
        cesta = os.path.join(kam, f"{g['appid']}_t.mp4")
        dlhy = os.path.join(kam, f"{g['appid']}_dlhy.mp4")
        try:
            celk = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", url],
                                        capture_output=True, text=True, timeout=60).stdout.strip() or 60)
        except Exception:
            celk = 60
        zac = max(4, celk * 0.2)
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{zac:.1f}", "-i", url, "-t", "14", "-an",
                            "-vf", "scale=-2:1920,crop=1080:1920,fps=30,eq=saturation=1.15:contrast=1.05",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", dlhy],
                           capture_output=True, timeout=180)
        if r.returncode != 0 or not os.path.exists(dlhy):
            print("  trailer: sťahovanie zlyhalo", g["appid"], r.stderr[-200:])
            continue
        # malé šedé snímky -> jas a pohyb každej snímky
        W, H = 27, 48
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", dlhy, "-vf", f"scale={W}:{H},format=gray",
                              "-f", "rawvideo", "-"], capture_output=True).stdout
        n = len(raw) // (W * H)
        if n < 70:
            continue
        fr = [raw[i * W * H:(i + 1) * W * H] for i in range(n)]
        # čierne pásy hore a dole (filmový formát) sa vo výslednom klipe orežú
        riad = [max(max(f[y * W:(y + 1) * W]) for f in fr[::5]) for y in range(H)]
        pas = 0
        while pas < H // 5 and riad[pas] < 24 and riad[H - 1 - pas] < 24:
            pas += 1
        orez = 1 - 2 * (pas + (1 if pas else 0)) / H
        jas = [sum(f) / (W * H) / orez for f in fr]
        poh = [0] + [sum(abs(x - y) for x, y in zip(fr[i], fr[i - 1])) / (W * H) for i in range(1, n)]
        okno = int(dlzka * 30) + 1
        best, bi = -1, None
        for i in range(0, n - okno, 3):
            j = jas[i:i + okno]
            if min(j) < 28:                 # žiadne prechody do čiernej
                continue
            m = poh[i + 1:i + okno]
            if not strihy and max(m) > 60:  # žiadny tvrdý strih uprostred
                continue
            if strihy:                      # kvíz: hlavne svetlý a pestrý záber, prvá pol sekunda najviac
                skore = min(sum(m) / len(m), 14) * 2 + sum(j) / okno + sum(j[:15]) / 15 - (60 if min(j[:15]) < 45 else 0)
            else:
                skore = sum(m) + sum(j) / okno * 0.5
            if skore > best:
                best, bi = skore, i
        if bi is None:
            print("  trailer: žiadny svetlý úsek", g["appid"])
            continue
        filt = []
        if pas:
            h = int(1920 * orez) // 2 * 2
            w = int(h * 1080 / 1920) // 2 * 2
            filt.append(f"crop={w}:{h},scale=1080:1920:flags=lanczos")
        priem = sum(jas[bi:bi + okno]) / okno
        if strihy and priem < 95:            # tmavý trailer zosvetliť
            filt.append(f"eq=gamma={min(1.45, 1 + (95 - priem) / 110):.2f}:saturation=1.15")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{bi / 30:.3f}", "-i", dlhy, "-t", f"{dlzka:.2f}"] +
                           (["-vf", ",".join(filt)] if filt else []) + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", cesta],
                           capture_output=True)
        if r.returncode == 0 and os.path.getsize(cesta) > 50000:
            print(f"  trailer: {g['appid']} úsek od {zac + bi / 30:.1f} s, jas {priem:.0f}, pás {pas}")
            return cesta
    print("  trailer: hra nemá video", g["appid"])
    return None


HTML = r'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{font-family:AB;src:url(__F__/ArchivoBlack-Regular.ttf)}
@font-face{font-family:DM;src:url(__F__/DMSans.ttf)}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;background:transparent;font-family:DM,sans-serif}
.a{position:absolute}.ab{font-family:AB}
.st{-webkit-text-stroke:14px #000;paint-order:stroke fill}
</style></head><body><svg width="0" height="0" style="position:absolute"><defs>__SYM__</defs></svg><div id="s" class="a" style="inset:0;overflow:hidden"></div>
<script>
const V=__DATA__,S=document.getElementById("s");
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),eo=x=>1-Math.pow(1-cl(x),3),p=(t,a,d)=>cl((t-a)/d);
const bk=x=>{x=cl(x);const c=2.2;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fs=t=>t.length>26?62:t.length>18?76:92;
function hra(i,t,T){const g=V.items[i],u=g.img;
 // trasenie pri dopade ceny
 const sh=t>.2?Math.exp(-(t-.2)*9):0,sx=Math.sin(t*90)*26*sh,sy=Math.cos(t*77)*20*sh;
 const z=1.18-.13*eo(t/.35)-.05*(t/T);
 let h="";
 if(!g.tr){h+=`<div class="a" style="inset:-80px;background:#000 url('${u}') center/cover;filter:blur(40px) brightness(.45)"></div>`;
 h+=`<div class="a" style="left:${sx}px;top:${sy}px;width:1080px;height:1920px;transform:scale(${z})">`;
 h+= g.v?`<div class="a" style="left:0;top:150px;width:1080px;height:1620px;background:url('${u}') center/cover"></div>`
        :`<div class="a" style="left:0;top:560px;width:1080px;height:505px;background:url('${u}') center/cover"></div>`;
 h+=`</div>`}
 h+=`<div class="a" style="left:0;right:0;bottom:0;height:1080px;background:linear-gradient(transparent,rgba(0,0,0,.92) 50%)"></div>`;
 h+=`<div class="a" style="left:0;right:0;top:0;height:420px;background:linear-gradient(rgba(0,0,0,.75),transparent)"></div>`;
 // meno hry
 const nm=i===0?1:eo(p(t,0,.15));
 h+=`<div class="a ab st" style="left:50px;right:50px;top:${1000+(1-nm)*30}px;opacity:${nm};color:#fff;font-size:${fs(g.t)}px;line-height:1.02;text-align:center">${esc(g.t)}</div>`;
 // stará cena
 h+=`<div class="a" style="left:0;right:0;top:${g.t.length>18?1215:1150}px;text-align:center;opacity:${nm}"><span class="ab" style="position:relative;font-size:70px;color:#cfc8b0">${g.o}<span class="a" style="left:-8px;top:48%;height:10px;width:${(i===0?1:p(t,.08,.15))*108}%;background:#e3261b;border-radius:6px"></span></span></div>`;
 // nová cena - dopad
 const t0=i===0?0:.12,k=i===0?eo(p(t,0,.25)):p(t,t0,.12),sc=i===0?(1.12-.12*k)*(1+.03*Math.sin(t*10)):t<t0?0:(1+2.2*(1-k))*(1+.03*Math.sin(t*10));
 h+=`<div class="a ab st" style="left:${g.tr?sx:0}px;right:${g.tr?-sx:0}px;top:${(g.t.length>18?1300:1240)+(g.tr?sy:0)}px;text-align:center;font-size:250px;line-height:1;color:#ffd400;transform:scale(${sc});opacity:${i===0?1:cl(k*3)}">${g.n}</div>`;
 // nálepka zľavy
 const sp=i===0?1:bk(p(t,.42,.25));
 h+=`<div class="a ab" style="right:40px;top:860px;background:#e3261b;color:#fff;font-size:92px;padding:6px 26px;border-radius:14px;border:7px solid #000;transform:rotate(${8-(1-sp)*40}deg) scale(${sp});opacity:${cl(sp)}">−${g.d} %</div>`;
 h+=hornaLista(i,T,t);return h}
function hornaLista(i,T,t){// hook je hore stále, v 1. sekunde väčší
 const big=i===0?1-eo(p(t,.9,.35)):0,f=86+40*big;
 return `<div class="a" style="left:30px;right:30px;top:${110+50*big}px;display:flex;flex-direction:column;align-items:center;gap:22px"><div class="ab st" style="text-align:center;color:#fff;font-size:${f}px;line-height:1.05">${esc(V.hook)}</div><span style="font:800 40px DM;color:#000;background:#ffd400;padding:8px 22px;border-radius:999px">${i+1}/${V.items.length} · Steam · ${esc(V.dok)}</span></div>`;
 return h}
function koniec(t){const a=bk(p(t,0,.3)),b=eo(p(t,.25,.3));
 let h=`<div class="a" style="inset:0;background:#ffd400"></div>`;
 h+=`<div class="a ab" style="left:40px;right:40px;top:560px;text-align:center;color:#000;font-size:128px;line-height:1.05;transform:scale(${a});opacity:${cl(a)}">Ktorú<br>berieš?</div>`;
 h+=`<div class="a ab" style="left:0;right:0;top:880px;text-align:center;font-size:150px;transform:translateY(${Math.sin(t*12)*14}px)">👇</div>`;
 h+=`<div class="a" style="left:0;right:0;top:1130px;text-align:center;opacity:${b}"><span class="ab" style="font-size:72px;color:#fff;background:#000;padding:16px 40px;border-radius:20px">skrbloot.sk</span></div>`;
 h+=`<svg class="a" style="left:400px;top:1330px;width:280px;height:322px;transform:rotate(${Math.sin(t*6)*6}deg)"><use href="#sk"/></svg>`;
 h+=`<div class="a" style="left:0;right:0;top:1700px;text-align:center;font:500 30px DM;color:#5c5440">${esc(V.foot)}</div>`;return h}
window.draw=(sc,t,T)=>{S.innerHTML=sc==="k"?koniec(t):hra(+sc,t,T)};
window.ready=Promise.all([document.fonts.ready,...V.items.map(g=>new Promise(r=>{const i=new Image();i.onload=i.onerror=r;i.src=g.img}))]);
</script></body></html>'''


def render(V, cesta, priecinok, html=HTML, sceny=None):
    from playwright.sync_api import sync_playwright
    html = html.replace("__SYM__", open(os.path.join(KOREN, "mascot.svgsym"), encoding="utf-8").read()) \
               .replace("__F__", "file://" + os.path.join(KOREN, "fonts")) \
               .replace("__DATA__", json.dumps(V, ensure_ascii=False))
    stranka = os.path.join(priecinok, "_v.html")
    open(stranka, "w", encoding="utf-8").write(html)
    sceny = sceny or [(str(i), 1.9 if i == 0 else 1.7) for i in range(len(V["items"]))] + [("k", 1.6)]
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
            tr = V["items"][int(sc)].get("tr") if sc != "k" else None
            vstup = ["-i", tr, "-f", "image2pipe", "-framerate", "30", "-c:v", "png", "-i", "-",
                     "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p"] if tr else \
                    ["-f", "image2pipe", "-framerate", "30", "-c:v", "mjpeg", "-i", "-"]
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error"] + vstup +
                                  ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "5M", "-bufsize", "8M",   # do 10 MB kvôli Discordu
                                   "-pix_fmt", "yuv420p", "-r", "30", "-f", "mp4", tmp], stdin=subprocess.PIPE)
            for f in range(int(dur * 30)):
                pg.evaluate(f"draw('{sc}',{f / 30},{dur})")
                ff.stdin.write(pg.screenshot(type="png", omit_background=True) if tr else
                               pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                sys.exit("ffmpeg zlyhal")
            os.replace(tmp, hot)
            casti.append(hot)
        b.close()
    zoznam = os.path.join(OUT, "_list.txt")
    open(zoznam, "w").write("".join(f"file '{os.path.basename(c)}'\n" for c in casti))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", zoznam,
                    "-c", "copy", "-movflags", "+faststart", cesta], check=True)
    for c in casti + [zoznam]:
        os.remove(c)


def vypis(video, img):
    """Pôvodný štýl: štyri hry s cenami. Vráti (popis, tagy, použité appid)."""
    hook, hry, popis, tagy = format_dna()
    items = []
    for g in hry:
        sub, zvisly = stiahni_obal(g, img)
        if sub:
            items.append({"t": kratke_meno(g["t"]), "img": sub, "v": zvisly,
                          "o": eur(g["o"]), "n": eur(g["n"]), "d": g["d"],
                          "tr": trailer(g, img, 1.95) if os.environ.get("BEZ_TRAILERA") != "1" else None})
    if len(items) < 3:
        sys.exit("Nepodarilo sa stiahnuť obrázky.")
    V = {"hook": hook, "items": items, "dok": "do 4. 1." if DNES <= datetime.date(2027, 1, 4) and DNES >= datetime.date(2026, 12, 18) else "teraz",
         "foot": f"Ceny k {DNES.day}. {DNES.month}. {DNES.year} · môžu sa zmeniť"}
    print("Formát:", hook, "|", ", ".join(i["t"] for i in items))
    render(V, video, img)
    return popis, tagy, [g["appid"] for g in hry]


def main():
    os.makedirs(OUT, exist_ok=True)
    img = os.path.join(OUT, "_img")
    os.makedirs(img, exist_ok=True)
    video = os.path.join(OUT, f"skrbloot_{DNES.isoformat()}.mp4")
    # od 31. 12. 2026: každý deň v týždni iná plastelínová scénka so Skrblootom, v nedeľu kvíz „Uhádneš cenu?“
    # keď sa niektorá nepodarí, skúsi sa ďalšia a úplne nakoniec pôvodný výpis zliav
    TYZDEN = ["armady", "box", "vaha", "armady", "box", "vaha", "kviz"]
    styl = os.environ.get("STYL") or ("vypis" if os.environ.get("TEST_HRY") else TYZDEN[DNES.weekday()])
    von = None
    for s in ([] if styl == "vypis" else [styl] + ([] if os.environ.get("STYL") else [x for x in ("box", "vaha", "armady", "kviz") if x != styl])):
        try:
            if s == "kviz":
                import kviz
                von = kviz.vyrob(video, img)
            else:
                import scenky
                von = scenky.vyrob(s, video, img)
        except Exception as e:
            print("Štýl", s, "sa nepodaril:", repr(e))
        if von:
            break
    popis, tagy, appidy = von or vypis(video, img)
    if not os.environ.get("TEST_HRY") and not os.environ.get("TEST"):
        for a in appidy:
            POUZITE[str(a)] = DNES.isoformat()
        json.dump(POUZITE, open(POUZITE_SUBOR, "w", encoding="utf-8"), indent=0)
    text = (f"{popis}\nOverené ceny nájdeš na skrbloot.sk\n"
            f"{' '.join(dict.fromkeys(tagy + ['#hry', '#gaming', '#slovensko', '#skrbloot']))}")
    open(os.path.join(OUT, "popis.txt"), "w", encoding="utf-8").write(text)
    print("Hotovo:", video, os.path.getsize(video) // 1024, "kB")
    hook_url = os.environ.get("DISCORD_WEBHOOK_VIDEO")
    if hook_url:
        from video import posli_discord
        posli_discord(hook_url, video, "🎬 **Dnešné video je hotové!** Stiahni ho a zverejni 18:00-20:00.\n"
                      + ("Video má vlastný zvuk: nechaj ho na 100 %, prípadnú hudbu pod ním stiahni na 10-20 %.\n" if von else "Pridaj trendovú hudbu.\n") +
                      "Popis na skopírovanie:\n```\n" + text + "\n```")
        print("Poslané na Discord.")
        try:
            import stories
            obrazky = stories.vyrob()
            if obrazky:
                posli_discord(hook_url, obrazky, "📸 **Dnešné Stories na Instagram** - ulož si obrázky a pridaj ich do Stories "
                              "(pridaj nálepku s odkazom na skrbloot.sk).")
        except Exception as e:
            print("Stories sa nepodarili:", e)


if __name__ == "__main__":
    main()
