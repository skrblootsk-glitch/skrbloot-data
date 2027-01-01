"""Nočná kontrola skrbloot.sk a skrbloot.cz.

Beží raz denne (.github/workflows/kontrola.yml). Prejde stránky, porovná ceny s údajmi bota, hľadá veci po termíne,
prázdne stránky, nezmyselné zľavy, zlý jazyk, mŕtve odkazy, chyby v prehliadači a či bot nezaspal.
Každý nález overí ešte raz po pár minútach. E-mail pošle LEN keď chyba ostala aj na druhý raz.
Nikdy neklikne na partnerský odkaz (nerobíme falošné kliky) a návštevy sa nezapočítajú do štatistík.
Výsledok: data/kontrola.json
"""
import concurrent.futures as cf, datetime as dt, html, json, os, random, re, sys, time
import urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

SK, CZ = "https://skrbloot.sk", "https://skrbloot.cz"
UA = {"User-Agent": "Mozilla/5.0 (compatible; SkrblootKontrola)"}
DATA = "https://raw.githubusercontent.com/skrblootsk-glitch/skrbloot-data/main/data/"
DNES = dt.datetime.now(ZoneInfo("Europe/Bratislava")).date()
RYCHLO = "--rychlo" in sys.argv          # bez druhého overenia a bez čakania (na skúšku)
POCKAJ = 420

# stránky, kde musí byť aspoň toľko cien (inak je zoznam prázdny)
MIN_CIEN = {"/": 20, "/najlepsie-zlavy": 10, "/lacne-hry-do-5-eur": 15, "/lacne-hry-do-10-eur": 15, "/hry-na-ps5": 10,
            "/hry-na-switch": 10, "/hry-v-cestine": 10, "/darceky": 8, "/windows-office-kluc": 4, "/roblox-karta": 3,
            "/minecraft-lacno": 1, "/fortnite-balicky": 3, "/game-pass-ps-plus": 4}
# tu sú staré dátumy v poriadku (skončená súťaž, kalendár výpredajov, právne texty, súkromné štatistiky)
DATUM_OK = ("/sutaz", "/soutez", "/steam-vypredaje", "/steam-vyprodeje", "/ochrana", "/hra/", "/cena/", "/statistiky")


class Nalezy(dict):
    def pridaj(self, druh, kde, co):
        self[(druh, kde, re.sub(r"\s+", " ", str(co))[:220])] = 1


def stiahni(u, limit=30, pokusy=3):
    """-> (stav, konečná adresa, text)"""
    for i in range(pokusy):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=limit) as r:
                return r.status, r.geturl(), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429: return e.code, u, ""
            stav = e.code
        except Exception as e:
            stav = type(e).__name__
        time.sleep(2 + 3 * i)
    return stav, u, ""


def naraz(f, zoznam, n=8):
    with cf.ThreadPoolExecutor(n) as ex:
        return list(ex.map(f, zoznam))


def cisty(h):
    h = re.sub(r"<(script|style|svg|noscript|template)\b.*?</\1>", " ", h, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def cena(s):
    return float(re.sub(r"[\s\xa0]", "", s).replace(",", "."))


def cesta(u):
    return urllib.parse.urlsplit(u).path or "/"


# ---------- údaje bota ----------
def udaje(n):
    D = {}
    for f in ("deals", "kinguin", "shop", "free"):
        st, _, t = stiahni(DATA + f + ".json?" + str(int(time.time())))
        try: D[f] = json.loads(t)
        except Exception: n.pridaj("Údaje bota", f + ".json", f"súbor sa nedá prečítať ({st})"); D[f] = {}
    teraz = dt.datetime.now(dt.timezone.utc)
    for f, hod in (("deals", 9), ("kinguin", 20), ("shop", 9), ("free", 9)):
        a = D[f].get("aktualizovane")
        if a:
            vek = (teraz - dt.datetime.fromisoformat(a.replace("Z", "+00:00"))).total_seconds() / 3600
            if vek > hod: n.pridaj("Bot zaspal", f + ".json", f"naposledy aktualizované pred {vek:.0f} hodinami")
    Z = D["deals"].get("zlavy") or []
    if len(Z) < 60: n.pridaj("Údaje bota", "deals.json", f"iba {len(Z)} zliav na Steame")
    videne = set()
    for g in Z:
        k, t = g.get("appid"), g.get("t", "?")
        o, c, d = g.get("o") or 0, g.get("n") or 0, g.get("d") or 0
        if k in videne: n.pridaj("Údaje bota", t, "hra je v zozname dvakrát")
        videne.add(k)
        if c <= 0 or c > o + .005 or not 0 <= d < 100: n.pridaj("Nezmyselná zľava", t, f"{o} € na {c} € (-{d} %)")
        elif o and abs((1 - c / o) * 100 - d) > 2: n.pridaj("Nezmyselná zľava", t, f"{o} € na {c} € nie je -{d} %")
        if g.get("min") and g["min"] > c + .005: n.pridaj("Nezmyselná zľava", t, f"minimum {g['min']} € je vyššie ako cena {c} €")
        if g.get("kg") and g["kg"][0] < .1: n.pridaj("Nezmyselná zľava", t, f"kľúč za {g['kg'][0]} €")
    for g in D["shop"].get("produkty") or []:
        o, c, d = g.get("o") or 0, g.get("n") or 0, g.get("d") or 0
        if c <= 0 or c > o + .005 or not 0 <= d < 96: n.pridaj("Nezmyselná zľava", f"{g.get('t')} ({g.get('s')})", f"{o} € na {c} € (-{d} %)")
    for g in D["free"].get("hry") or []:
        if g.get("konci") and dt.datetime.fromisoformat(g["konci"].replace("Z", "+00:00")) < teraz - dt.timedelta(hours=4):
            n.pridaj("Po termíne", "hry zadarmo", f"{g.get('t')} skončila {g['konci'][:16]}")
    # hlavná cena hry = Steam alebo lacnejší kľúč (Steam darček sa nepočíta)
    return D, {g["appid"]: g["n"] for g in Z}, {g["appid"]: min(g["n"], g["kg"][0]) if g.get("kg") and g["kg"][2:] != ["g"] else g["n"] for g in Z}


# ---------- jedna stránka ----------
def text_stranky(n, u, h):
    p, cz, t = cesta(u), u.startswith(CZ), cisty(h)
    m = re.search(r"\bundefined\b|\bNaN\b|\[object Object\]|__LNG|\$\{|\{\{", t)
    if m: n.pridaj("Pokazený text", u, t[max(0, m.start() - 50):m.end() + 50])
    if not re.search(r"<title>[^<]{8,}</title>", h): n.pridaj("Chýba nadpis", u, "stránka nemá titulok")
    if not re.search(r'name="description" content="[^"]{30,}', h): n.pridaj("Chýba popis", u, "stránka nemá popis pre Google")
    if not re.search(r"<h1[\s>]", h): n.pridaj("Chýba nadpis", u, "stránka nemá hlavný nadpis")
    k = re.search(r'rel="canonical" href="([^"]+)"', h)
    if k and html.unescape(k.group(1)).rstrip("/") != u.split("?")[0].rstrip("/"): n.pridaj("Zlá adresa pre Google", u, k.group(1))
    if 'content="noindex' in h: n.pridaj("Skryté pred Googlom", u, "stránka zo sitemapy má noindex")
    # jazyk: písmená, ktoré druhý jazyk nemá
    if p != "/statistiky":
        for m in list(re.finditer(r"[\wÀ-ž]*[ľĺŕôäĽĹŔÔ][\wÀ-ž]*" if cz else r"[\wÀ-ž]*[ěřůĚŘŮ][\wÀ-ž]*", t))[:60]:
            if m.group(0) in JAZYK_OK: continue
            n.pridaj("Slovenčina na .cz" if cz else "Čeština na .sk", u, "…" + t[max(0, m.start() - 35):m.end() + 35] + "…"); break
    # veci po termíne
    if not p.startswith(DATUM_OK):
        for m in re.finditer(r"\b(do|končí|končia|konci|žrebujeme|losujeme|platí do|platia do)\s+(\d{1,2})\.\s?(\d{1,2})\.(?:\s?(20\d\d))?", t, re.I):
            try:
                r = int(m.group(4) or DNES.year); d = dt.date(r, int(m.group(3)), int(m.group(2)))
                if not m.group(4) and (DNES - d).days > 180: d = d.replace(year=r + 1)
            except ValueError: continue
            if 0 < (DNES - d).days <= 180: n.pridaj("Po termíne", u, "…" + t[max(0, m.start() - 60):m.end() + 25] + "…")
    if len(re.findall(r"\d[\d\s\xa0]*(?:,\d\d)?[\s\xa0](?:€|Kč)", t)) < MIN_CIEN.get(MAPA_SK.get(p, p), 0):
        n.pridaj("Prázdny zoznam", u, "na stránke je podozrivo málo ponúk")


JAZYK_OK = {"ČernýRytíř", "ČernyRytíř", "Rytíř"}
MAPA_SK = {"/nejlepsi-slevy": "/najlepsie-zlavy", "/levne-hry-do-125-kc": "/lacne-hry-do-5-eur", "/levne-hry-do-250-kc": "/lacne-hry-do-10-eur",
           "/darky": "/darceky", "/windows-office-klic": "/windows-office-kluc", "/minecraft-levne": "/minecraft-lacno"}


def ceny_na_stranke(h):
    """prvá cena za každým odkazom na hru: [(appid, cena)]"""
    h = re.sub(r"<(script|style)\b.*?</\1>", " ", h, flags=re.S | re.I)
    kusy = re.split(r'href="(?:https://skrbloot\.(?:sk|cz))?/hra/[^"?#]*-(\d+)(?:[?#][^"]*)?"', h)
    von = []
    for i in range(1, len(kusy) - 1, 2):
        kus = kusy[i + 1]
        if "</section>" in kus: kus = kus[:kus.index("</section>")]
        kus = re.sub(r"<s\b.*?</s>", " ", kus, flags=re.S)
        # tisíce na webe delí pevná medzera; obyčajná medzera znamená, že číslo pred ňou patrí názvu hry (Trepang2 3,25 €)
        kus = cisty(">" + kus.replace("&nbsp;", "¤").replace("\xa0", "¤"))[:260]
        m = re.search(r"(?<![\d,¤])((?:\d{1,3}(?:¤\d{3})+|\d+)(?:,\d\d)?)[ ¤](€|Kč)", kus)
        if m: von.append((int(kusy[i]), cena(m.group(1).replace("¤", "")), m.group(2)))
    return von


def porovnaj_ceny(n, stranky, steam, kluce, nazvy):
    kc = {}
    for u, h in stranky.items():
        cz, p = u.startswith(CZ), cesta(u)
        vypredaj = p.startswith("/steam-")      # stránka výpredaja ukazuje cenu Steamu, kľúč je pri nej ako poznámka
        ocak = steam if vypredaj else kluce
        if p.startswith("/hra/"):
            m = re.search(r'<div class="pr"><b>([^<]+?)[ \xa0](?:€|Kč)</b>', h); a = re.search(r"-(\d+)$", p)
            if not (m and a): continue
            zoz = [(int(a.group(1)), cena(m.group(1)), "Kč" if cz else "€")]
        else: zoz = ceny_na_stranke(h)
        for app, c, mena in zoz:
            if app not in ocak: continue
            if cz != (mena == "Kč"): n.pridaj("Zlá mena", u, f"{nazvy.get(app)}: {c} {mena}"); continue
            if cz and vypredaj: continue
            if cz: kc.setdefault(app, {}).setdefault(c, u)
            elif abs(c - ocak[app]) > .011: n.pridaj("Rozdielna cena", u, f"{nazvy.get(app)}: na stránke {c:.2f} €, správne {ocak[app]:.2f} €")
    for app, v in kc.items():
        if len(v) > 1 and max(v) - min(v) > 1.01: n.pridaj("Rozdielna cena", " / ".join(v.values()), f"{nazvy.get(app)}: " + " a ".join(f"{c:.0f} Kč" for c in v))
    ocak = kluce
    if ocak and len(kc) > 20:      # kurz: všetky české ceny musia vychádzať z rovnakého prepočtu
        k = sorted(min(v) / ocak[a] for a, v in kc.items() if ocak[a] >= 5)
        if k and not 22 < k[len(k) // 2] < 28: n.pridaj("Zlá mena", CZ, f"prepočet vychádza {k[len(k) // 2]:.1f} Kč za euro")


# ---------- skutočný prehliadač ----------
def prehliadac(n):
    try: from playwright.sync_api import sync_playwright
    except ImportError: print("  (bez prehliadača)"); return
    S = {SK: ["/", "/najlepsie-zlavy", "/hry-na-ps5", "/darceky", "/wishlist", "/hra/payday-2-218620"], CZ: ["/", "/nejlepsi-slevy", "/hry-na-switch", "/darky", "/wishlist", "/hra/payday-2-218620"]}
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {}))
        for host, cesty in S.items():
            for w in (390, 1280):
                c = b.new_context(viewport={"width": w, "height": 850}, user_agent=None)
                c.route(re.compile(r"cloudflareinsights|/api/n\b|/api/klik"), lambda r: r.abort())      # nepočítať do štatistík
                pg = c.new_page(); er = []; pg.on("pageerror", lambda e: er.append(str(e)[:140]))
                zar = "mobil" if w == 390 else "počítač"
                for x in cesty:
                    er.clear()
                    try:
                        pg.goto(f"{host}{x}?ja=1", wait_until="load", timeout=60000); pg.wait_for_timeout(2500)
                    except Exception as e: n.pridaj("Stránka sa nenačíta", host + x, f"{zar}: {type(e).__name__}"); continue
                    if er: n.pridaj("Chyba v prehliadači", host + x, f"{zar}: {er[0]}")
                    if pg.evaluate("document.documentElement.scrollWidth-innerWidth") > 2: n.pridaj("Rozbité zobrazenie", host + x, f"{zar}: stránka presahuje do strany")
                    pr = pg.evaluate("""()=>[...document.querySelectorAll('.grid,.row3,#zoz,ul,ol')].filter(e=>e.offsetParent!==null&&!e.children.length).map(e=>e.id||e.className||e.tagName).slice(0,3)""")
                    if pr: n.pridaj("Prázdna časť", host + x, f"{zar}: {', '.join(pr)}")
                    if x == "/":
                        try:
                            pg.fill("#q", "a"); pg.wait_for_timeout(700)
                            if pg.evaluate("document.querySelectorAll('.grid a[href], .grid button').length") < 5: n.pridaj("Nejde hľadanie", host, f"{zar}: hľadanie nič nenašlo")
                        except Exception as e: n.pridaj("Nejde hľadanie", host, f"{zar}: {type(e).__name__}")
                c.close()
        b.close()


# ---------- bot, kľúče, odkazy ----------
def zazemie(n, D):
    tok, repo = os.environ.get("GITHUB_TOKEN"), "skrblootsk-glitch/skrbloot-data"
    if tok:
        for wf, meno, hod in (("bot.yml", "bot so zľavami", 9), ("kinguin.yml", "ceny z Kinguinu", 20), ("instagram.yml", "videá na Instagram", 30), ("video.yml", "tvorba videa", 34)):
            try:
                q = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/runs?per_page=6&status=completed", headers={"Authorization": "Bearer " + tok, **UA})
                R = json.load(urllib.request.urlopen(q, timeout=30))["workflow_runs"]
                vek = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(R[0]["created_at"].replace("Z", "+00:00"))).total_seconds() / 3600
                if vek > hod: n.pridaj("Bot zaspal", meno, f"nebežal už {vek:.0f} hodín")
                if all(r["conclusion"] == "failure" for r in R[:2]): n.pridaj("Bot padá", meno, "posledné dva behy skončili chybou")
            except Exception as e: print("  GitHub API:", type(e).__name__)
    fb = os.environ.get("FB_PAGE_TOKEN")
    if fb:
        for meno, c in (("Facebook", "me?fields=name"), ("Instagram", "17841453035816959?fields=username")):
            try: urllib.request.urlopen(f"https://graph.facebook.com/v21.0/{c}&access_token=" + urllib.parse.quote(fb), timeout=30).read()
            except urllib.error.HTTPError as e:
                if e.code < 500: n.pridaj("Nefunguje kľúč", meno, "Meta kľúč odmieta (zmena hesla?). Postup je v nastroje/META_KLUC.md")
            except Exception: pass
    for k, v in os.environ.items():
        if k.startswith("DISCORD_WEBHOOK") and v:
            st, _, _ = stiahni(v)          # GET iba prečíta názov, nič nepošle
            if st in (401, 404): n.pridaj("Nefunguje kľúč", k, "Discord webhook už neexistuje")
    # vzorka obchodov: priame adresy, nikdy nie partnerský odkaz
    ciele = [(g["t"], f"https://store.steampowered.com/app/{g['appid']}/") for g in random.sample(D["deals"].get("zlavy") or [], min(12, len(D["deals"].get("zlavy") or [])))]
    sm = [(g["t"], urllib.parse.parse_qs(urllib.parse.urlsplit(g.get("url", "")).query).get("desturl", [""])[0]) for g in D["shop"].get("produkty") or []]
    sm = [x for x in sm if x[1].startswith("http")]; ciele += random.sample(sm, min(15, len(sm)))
    mrtve = [(t, u, s) for (t, u), (s, _, _) in zip(ciele, naraz(lambda x: stiahni(x[1], pokusy=2), ciele, 4)) if s in (404, 410)]
    if len(mrtve) >= 3: n.pridaj("Mŕtve odkazy do obchodov", f"{len(mrtve)} z {len(ciele)} vo vzorke", ", ".join(t for t, _, _ in mrtve))


def kolo():
    n = Nalezy(); D, steam, ocak = udaje(n)
    nazvy = {g["appid"]: g["t"] for g in D["deals"].get("zlavy") or []}
    adresy = []
    for host in (SK, CZ):
        for sm, kolko in (("sitemap.xml", 999), ("sitemap-hry.xml", 999 if host == SK else 60), ("sitemap-konzoly.xml", 60 if host == SK else 30)):
            st, _, t = stiahni(f"{host}/{sm}"); L = [html.unescape(x) for x in re.findall(r"<loc>([^<]+)</loc>", t)]
            if not L: n.pridaj("Sitemapa", f"{host}/{sm}", f"je prázdna ({st})")
            adresy += L if len(L) <= kolko else random.sample(L, kolko)
    stranky, odkazy = {}, set()
    for u, (st, kam, h) in zip(adresy, naraz(stiahni, adresy)):
        if st != 200: n.pridaj("Nefunkčná stránka", u, st); continue
        if kam.rstrip("/") != u.rstrip("/"): n.pridaj("Zlá adresa v sitemape", u, "presmeruje na " + kam); continue
        stranky[u] = h; text_stranky(n, u, h)
        if not re.search(r"/(hra|cena)/", u) or random.random() < .1:
            for a in re.findall(r'<a\b[^>]*?href="([^"#]+)', re.sub(r"<script\b.*?</script>", " ", h, flags=re.S)):
                a = urllib.parse.urljoin(u, html.unescape(a)).split("#")[0]
                if a.startswith((SK, CZ)) and "/api/" not in a and "/cdn-cgi/" not in a: odkazy.add(a.split("?")[0])
    porovnaj_ceny(n, stranky, steam, ocak, nazvy)
    zvysok = sorted(a for a in odkazy if a not in stranky); hry = [a for a in zvysok if re.search(r"/(hra|cena)/", a)]
    zvysok = [a for a in zvysok if a not in hry] + random.sample(hry, min(60, len(hry)))
    for a, (st, kam, _) in zip(zvysok, naraz(stiahni, zvysok)):
        if st != 200: n.pridaj("Mŕtvy odkaz na webe", a, st)
        elif urllib.parse.unquote(cesta(kam)).rstrip("/") != urllib.parse.unquote(cesta(a)).rstrip("/"): n.pridaj("Odkaz s presmerovaním", a, "vedie na " + kam)
    # vypredané hry musia mať stránku „vypredané“, nie chybu 404 (Google ich už pozná)
    try: vyp = json.loads(stiahni(DATA + "smarty_vypredane.json?" + str(int(time.time())))[2])
    except Exception: vyp = {}
    for sid in random.sample(sorted(vyp), min(10, len(vyp))):
        a = f"{random.choice((SK, CZ))}/cena/x-{sid}"; st, _, h = stiahni(a)
        if st != 200: n.pridaj("Vypredaná hra", a, f"stránka vracia {st}")
    for u, h in stranky.items():
        if "/cdn-cgi/l/email-protection" in h: n.pridaj("Pokazený e-mail", u, "Cloudflare schoval e-mail za odkaz, ktorý Google hlási ako 404"); break
    print(f"  stránok {len(stranky)}, ďalších odkazov {len(zvysok)}, hier s cenou {len(ocak)}, nálezov {len(n)}")
    prehliadac(n); zazemie(n, D)
    return n, len(stranky) + len(zvysok)


def email(nal, pocet):
    if not os.environ.get("BREVO_API_KEY"): return print("  e-mail: chýba BREVO_API_KEY")
    r = "".join(f"<li style='margin:0 0 10px'><b>{html.escape(d)}</b><br>{html.escape(k)}<br><span style='color:#555'>{html.escape(c)}</span></li>" for d, k, c in nal[:25])
    viac = f"<p>A ešte {len(nal) - 25} ďalších.</p>" if len(nal) > 25 else ""
    t = f"<div style='font:16px/1.5 Arial,sans-serif;max-width:640px'><h2>Skrbloot: nočná kontrola našla chyby ({len(nal)})</h2><p>Skontrolovaných {pocet} stránok. Každú chybu som overil dvakrát.</p><ol>{r}</ol>{viac}<p>Stačí tento e-mail spomenúť Claudovi, opraví to.</p></div>"
    b = json.dumps({"sender": {"name": "Skrbloot kontrola", "email": "novinky@skrbloot.sk"}, "to": [{"email": "skrbloot.sk@gmail.com"}],
                    "subject": f"⚠️ Skrbloot: chyby na webe ({len(nal)})", "htmlContent": t}).encode()
    q = urllib.request.Request("https://api.brevo.com/v3/smtp/email", data=b, headers={"api-key": os.environ["BREVO_API_KEY"], "Content-Type": "application/json", "Accept": "application/json", **UA})
    try: print("  e-mail odoslaný:", urllib.request.urlopen(q, timeout=30).status)
    except urllib.error.HTTPError as e: print("  e-mail sa neodoslal:", e.code, e.read()[:200])


def main():
    print("1. kolo"); n, pocet = kolo()
    if n and not RYCHLO:
        for x in n: print("   ?", *x, sep=" | ")
        print(f"Čakám {POCKAJ // 60} min a overím znova"); time.sleep(POCKAJ); print("2. kolo"); n2, _ = kolo()
        kluc = lambda x: (x[0], x[1] if x[0] not in ("Rozdielna cena", "Mŕtve odkazy do obchodov") else x[2].split(":")[0] if x[0] == "Rozdielna cena" else "")
        prve = {kluc(x) for x in n}; n = {x: 1 for x in n2 if kluc(x) in prve}
    nal = sorted(n)
    for x in nal: print("CHYBA", *x, sep=" | ")
    print("VÝSLEDOK:", len(nal), "chýb,", pocet, "stránok")
    json.dump({"cas": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "stranok": pocet, "chyb": len(nal), "nalezy": [{"druh": a, "kde": b, "co": c} for a, b, c in nal[:60]]},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "kontrola.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    if nal and "--bez-mailu" not in sys.argv: email(nal, pocet)


if __name__ == "__main__": main()
