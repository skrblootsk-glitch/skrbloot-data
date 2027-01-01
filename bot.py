"""Skrbloot bot – zbiera zľavy zo Steamu a hry zadarmo z Epicu.

Beží na GitHub Actions každé 3 hodiny. Výsledky ukladá do deals.json,
free.json a history.json, ktoré si web skrbloot načíta pri otvorení.
Používa len štandardnú knižnicu Pythonu.
"""
import json, os, re, time, html, datetime, urllib.request, urllib.parse

PRAVIDLA = {
    "min_zlava": 40,          # % zľavy
    "min_recenzii": 2000,     # počet recenzií na Steame (len známe hry)
    "min_hodnotenie": 80,     # % pozitívnych recenzií
    "max_strany": 8,          # 8 × 100 výsledkov zo Steamu
    "max_zliav": 300,         # koľko zliav ide na web
    "discord_max": 8,         # max. nových zliav na Discord za jedno spustenie
}
UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; +https://skrbloot.netlify.app)",
      "Accept-Language": "sk,en;q=0.8"}
TERAZ = datetime.datetime.now(datetime.timezone.utc)
DNES = TERAZ.date().isoformat()
VYPREDAJE = [  # veľké Steam výpredaje (zo Steamworks kalendára)
    ("Steam Winter Sale", "2026-12-17", "2027-01-04"),
    ("Steam Spring Sale", "2027-03-18", "2027-03-25"),
    ("Steam Summer Sale", "2027-06-24", "2027-07-08"),
]
AVATAR = "https://raw.githubusercontent.com/skrblootsk-glitch/skrbloot-data/main/avatar.png"

_STOP = {"the", "of", "a", "an", "and"}
_ZLE = re.compile(r"\b(vr|dlc|language only|soundtrack|ost|season pass|expansion|upgrade|bundle)\b")
_ROM = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8"}


def _norm(s):
    s = re.sub(r"\([^)]*\)", " ", s.lower().replace("’", "").replace("'", ""))
    return [_ROM.get(w, w) for w in re.sub(r"[^a-z0-9]+", " ", s).split()]


def kg_ok(titul, nazov):
    """Sedí produkt z Kinguinu na hru zo Steamu? (chráni pred zlým steam_id vo feede, DLC, VR, jazykovými verziami)"""
    jadro = re.split(r"\s*(?::|\||—|–| - )\s*", re.sub(r"[™®©]", "", titul))[0]
    slova = set(_norm(nazov))
    if any(w not in slova for w in _norm(jadro) if w not in _STOP):
        return False
    t = " ".join(_norm(titul))
    return not any(m not in t for m in _ZLE.findall(" ".join(_norm(nazov))))


def stiahni(url, pokusy=3):
    for i in range(pokusy):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            print(f"  ! {url[:80]}… pokus {i + 1}: {e}")
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"Nepodarilo sa stiahnuť {url}")


def web_url(t, appid):
    """Adresa stránky hry na skrbloot.sk – musí sedieť so slug() vo functions/hra/[slug].js."""
    import unicodedata
    x = "".join(c for c in unicodedata.normalize("NFD", str(t)) if not "\u0300" <= c <= "\u036f").lower()
    x = re.sub(r"[™®©]", "", x)
    x = re.sub(r"[^a-z0-9]+", "-", x).strip("-")[:60].rstrip("-")
    return f"https://skrbloot.sk/hra/{x}-{appid}"


def cena(txt):
    """'59,99€' alebo '59.99€' -> 59.99"""
    t = re.sub(r"[^\d,.]", "", txt or "")
    if not t:
        return None
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def steam_hladaj(extra=""):
    """Vráti zoznam položiek z vyhľadávania Steamu (zľavnené hry)."""
    vysledky, videne = [], set()
    for strana in range(PRAVIDLA["max_strany"]):
        url = ("https://store.steampowered.com/search/results/?query&specials=1&cc=sk&l=english"
               f"&category1=998&count=100&start={strana * 100}&infinite=1&json=1{extra}")
        data = json.loads(stiahni(url))
        blok = data.get("results_html", "")
        riadky = re.split(r'(?=<a href="https://store\.steampowered\.com/app/)', blok)
        for r in riadky:
            m = re.search(r'data-ds-appid="(\d+)"', r)
            if not m:
                continue
            appid = int(m.group(1))
            if appid in videne:  # počas výpredaja sa stránky posúvajú, hra môže prísť dvakrát
                continue
            nazov = re.search(r'<span class="title">(.*?)</span>', r, re.S)
            pct = re.search(r'class="discount_pct"[^>]*>\s*-?(\d+)%', r)
            orig = re.search(r'class="discount_original_price"[^>]*>(.*?)</div>', r, re.S)
            fin = re.search(r'class="discount_final_price[^"]*"[^>]*>(.*?)</div>', r, re.S)
            rec = re.search(r'data-tooltip-html="[^"]*?(\d+)% of the ([\d,\.]+) user reviews', r)
            if not (nazov and pct and orig and fin):
                continue
            videne.add(appid)
            vysledky.append({
                "appid": appid,
                "t": html.unescape(nazov.group(1)).strip(),
                "d": int(pct.group(1)),
                "o": cena(orig.group(1)),
                "n": cena(fin.group(1)),
                "rev_pct": int(rec.group(1)) if rec else 0,
                "rev_n": int(re.sub(r"[^\d]", "", rec.group(2))) if rec else 0,
            })
        if data.get("total_count", 0) <= (strana + 1) * 100:
            break
        time.sleep(1.5)
    return vysledky


def over_ceny(polozky):
    """Vyhľadávanie Steamu ukáže pri niektorých hrách cenu balíka (napr. dve hry spolu) namiesto samotnej hry.
    Preto sa cena, pôvodná cena aj zľava každej hry prepíšu podľa jej vlastnej ceny (price_overview).
    Hra, ktorú Steam samostatne nepredáva, vypadne. Vráti len overené položky; pri oprave si zapamätá
    cenu balíka v x["balik"], aby sa dala vymazať z histórie."""
    von, opravene, bez = [], [], []
    stare = {}
    if os.path.exists("data/deals.json"):
        stare = {d["appid"]: d for d in json.load(open("data/deals.json"))["zlavy"]}
    for i in range(0, len(polozky), 100):
        kus = polozky[i:i + 100]
        try:
            data = json.loads(stiahni("https://store.steampowered.com/api/appdetails?filters=price_overview&cc=sk&appids="
                                      + ",".join(str(x["appid"]) for x in kus)))
        except Exception as e:
            print("  ! overenie cien zlyhalo:", e)
            data = None
        for x in kus:
            if data is None:            # Steam neodpovedal: nechať len hry s rovnakou cenou ako naposledy
                st = stare.get(x["appid"])
                if st and st["n"] == x["n"] and st["o"] == x["o"]:
                    von.append(x)
                continue
            d = (data.get(str(x["appid"])) or {}).get("data")
            po = d.get("price_overview") if isinstance(d, dict) else None
            if not po or po.get("currency") != "EUR":
                bez.append(x["t"]); continue
            n, o = round(po["final"] / 100, 2), round(po["initial"] / 100, 2)
            if (n, o) != (x["n"], x["o"]):
                opravene.append(f"{x['t']}: {x['o']}/{x['n']} -> {o}/{n}")
                if x["n"] != n:
                    x["balik"] = x["n"]
                x["n"], x["o"], x["d"] = n, o, po.get("discount_percent") or 0
            von.append(x)
        time.sleep(1.5)
    print(f"  ceny overené: {len(von)}, opravené (balíky): {len(opravene)}, bez samostatnej ceny: {len(bez)}")
    for t in opravene[:20]:
        print("   ", t)
    if bez:
        print("    nepredáva sa samostatne:", ", ".join(bez[:10]))
    return von


def epic_zadarmo():
    url = ("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
           "?locale=sk&country=SK&allowCountries=SK")
    data = json.loads(stiahni(url))
    vystup = []
    for h in data["data"]["Catalog"]["searchStore"]["elements"]:
        promo = (h.get("promotions") or {}).get("promotionalOffers") or []
        for blok in promo:
            for o in blok.get("promotionalOffers", []):
                if o.get("discountSetting", {}).get("discountPercentage") != 0:
                    continue
                zac = datetime.datetime.fromisoformat(o["startDate"].replace("Z", "+00:00"))
                kon = datetime.datetime.fromisoformat(o["endDate"].replace("Z", "+00:00"))
                if not (zac <= TERAZ <= kon):
                    continue
                slug = (h.get("productSlug") or "") or next(
                    (m.get("pageSlug") for m in (h.get("catalogNs") or {}).get("mappings") or []), "")
                vystup.append({
                    "t": h.get("title"),
                    "kde": "Epic Games Store",
                    "do": kon.date().isoformat(),
                    "konci": kon.isoformat().replace("+00:00", "Z"),   # presný koniec (UTC), web ukáže čas a odpočet
                    "img": next((k.get("url") for typ in ("OfferImageWide", "DieselStoreFrontWide", "Thumbnail")
                                 for k in (h.get("keyImages") or []) if k.get("type") == typ and k.get("url")), ""),
                    "url": f"https://store.epicgames.com/p/{slug}" if slug else "https://store.epicgames.com/free-games",
                })
    return vystup


def posli(hook, payload):
    """Pošle správu na Discord webhook. Vráti True, ak sa podarilo."""
    if not hook:
        return False
    req = urllib.request.Request(hook, json.dumps(payload).encode(),
                                 {"Content-Type": "application/json", **UA})
    try:
        urllib.request.urlopen(req, timeout=20); time.sleep(1)
        return True
    except Exception as e:
        print("  ! Discord:", e)
        return False


def main():
    os.makedirs("data", exist_ok=True)
    historia = json.load(open("data/history.json")) if os.path.exists("data/history.json") else {}
    # od kedy je hra v zľave (keď zo zliav vypadne a vráti sa, je znova nová)
    od_kedy = json.load(open("data/seen.json")) if os.path.exists("data/seen.json") else {}
    stare = {d["appid"] for d in json.load(open("data/deals.json"))["zlavy"]} if os.path.exists("data/deals.json") else set()

    print("Steam: hľadám zľavy…")
    vsetky = steam_hladaj()
    print(f"  stiahnutých {len(vsetky)} ponúk")
    print("Steam: hľadám hry v češtine…")
    try:
        cz = {x["appid"] for x in steam_hladaj("&supportedlang=czech")}
    except Exception as e:
        print("  ! čeština sa nepodarila:", e)
        cz = set()

    kand = [x for x in vsetky if x["o"] and x["n"] and x["n"] > 0 and x["d"] >= PRAVIDLA["min_zlava"]
            and x["rev_n"] >= PRAVIDLA["min_recenzii"] and x["rev_pct"] >= PRAVIDLA["min_hodnotenie"]]
    overene = {x["appid"] for x in over_ceny(kand)}
    vsetky = [x for x in vsetky if x["appid"] in overene]

    deals, zamietnute = [], 0
    for x in vsetky:
        if not (x["o"] and x["n"]) or x["n"] <= 0:
            zamietnute += 1; continue
        if x["d"] < PRAVIDLA["min_zlava"] or x["rev_n"] < PRAVIDLA["min_recenzii"] or x["rev_pct"] < PRAVIDLA["min_hodnotenie"]:
            zamietnute += 1; continue
        k = str(x["appid"])
        h = historia.setdefault(k, [])
        balik = x.pop("balik", None)
        if balik is not None:            # cena balíka do histórie hry nepatrí
            h[:] = [z for z in h if z[1] != balik]
        if not h or h[-1][0] != DNES:
            h.append([DNES, x["n"]])
        else:
            h[-1][1] = min(h[-1][1], x["n"])
        historia[k] = h[-200:]
        x.update({
            "p": "PC", "s": "Steam", "f": "k", "cat": "h",
            "cz": x["appid"] in cz,
            "od": od_kedy.setdefault(k, h[0][0] if x["appid"] in stare else DNES),
            "min": min(c for _, c in historia[k]),
            "hist": historia[k][-60:],
            "img": f"https://cdn.akamai.steamstatic.com/steam/apps/{x['appid']}/header.jpg",
            "url": f"https://store.steampowered.com/app/{x['appid']}/",
            "web": web_url(x["t"], x["appid"]),
        })
        deals.append(x)

    # najprv hity: veľká zľava × obľúbenosť, čerstvé zľavy dostanú bonus
    def skore(d):
        dni = (TERAZ.date() - datetime.date.fromisoformat(d["od"])).days
        bonus = 1.8 if dni <= 1 else 1.4 if dni <= 3 else 1.0
        return d["d"] * min(d["rev_n"], 200000) ** 0.25 * bonus
    deals.sort(key=lambda d: -skore(d))
    aktivne = {str(d["appid"]) for d in deals}
    od_kedy = {k: v for k, v in od_kedy.items() if k in aktivne}
    deals = deals[:PRAVIDLA["max_zliav"]]

    # nové hry majú obrázky na inej adrese (s hashom) – zistíme ju zo Steamu a zapamätáme si ju
    obr = json.load(open("data/obr.json")) if os.path.exists("data/obr.json") else {}
    nove_obr = 0
    for d in deals:
        k = str(d["appid"])
        if k not in obr and nove_obr < 60:
            nove_obr += 1
            try:
                info = json.loads(stiahni(f"https://store.steampowered.com/api/appdetails?appids={k}&filters=basic&cc=sk"))
                obr[k] = ((info.get(k) or {}).get("data") or {}).get("header_image", "").split("?")[0]
            except Exception as e:
                print("  ! Obrázok", k, e)
            time.sleep(1.2)
        if obr.get(k):
            d["img"] = obr[k]
    obr = {k: v for k, v in obr.items() if k in aktivne}
    json.dump(obr, open("data/obr.json", "w"), separators=(",", ":"))

    try:
        free = epic_zadarmo()
    except Exception as e:
        print("  ! Epic sa nepodaril:", e)
        free = json.load(open("data/free.json"))["hry"] if os.path.exists("data/free.json") else []
    free = [g for g in free if g.get("kde") not in ("Steam", "GOG")]
    # ďalšie hry zadarmo (Steam -100 %, GOG) a hry v predplatnom (PS Plus, Game Pass)
    predplatne = []
    try:
        import zadarmo
        for zdroj in (lambda: zadarmo.steam(vsetky), zadarmo.gog):
            try:
                for f in zdroj():
                    if f["url"] not in {g["url"] for g in free}:
                        free.append(f)
            except Exception as e:
                print("  ! Zadarmo:", e)
        predplatne = zadarmo.predplatne()
    except Exception as e:
        print("  ! Zadarmo modul:", e)
    if not predplatne and os.path.exists("data/free.json"):
        predplatne = json.load(open("data/free.json")).get("predplatne", [])

    # Smarty.sk (eHUB) – hry na konzoly, príslušenstvo a merch
    obchod = []
    try:
        import smarty
        obchod = smarty.spracuj(DNES)
        # Kinguin kredity a predplatné (kinguin.py ich vyberá z feedu)
        try:
            if os.path.exists("data/kinguin.json"):
                obchod += json.load(open("data/kinguin.json")).get("obchod", [])
        except Exception as e:
            print("  ! Kinguin kredity:", e)
        # Xupe.sk / Xupe.cz (Dognet) - len na web, Discord a e-mail ostávajú pri Smarty a Kinguine
        try:
            import xupe
            xu = xupe.spracuj(DNES)
        except Exception as e:
            print("  ! Xupe:", e)
            xu = []
        try:   # ČernýRytíř.cz (eHUB) - doskové hry a karty, len pre skrbloot.cz
            import cernyrytir
            xu += cernyrytir.spracuj(DNES)
        except Exception as e:
            print("  ! ČernýRytíř:", e)
        try:   # eshop.EVOLVEO.sk (eHUB) - herné príslušenstvo, len pre skrbloot.sk
            import evolveo
            xu += evolveo.spracuj(DNES)
        except Exception as e:
            print("  ! EVOLVEO:", e)
        try:   # Windows a Office kľúče (Dognet) - samostatný súbor data/softver.json pre /windows-office-kluc
            import softver
            softver.spracuj(DNES)
        except Exception as e:
            print("  ! Softvér:", e)
        json.dump({"aktualizovane": TERAZ.isoformat(timespec="minutes"), "produkty": obchod + xu},
                  open("data/shop.json", "w"), ensure_ascii=False, separators=(",", ":"))
    except Exception as e:
        print("  ! Smarty sa nepodaril:", e)

    # najlacnejší kľúč na Kinguine (kinguin.py ho zisťuje z feedu 4x denne)
    try:
        kdata = json.load(open("data/kinguin.json")) if os.path.exists("data/kinguin.json") else {}
        kg = {a: k for a, k in kdata.get("hry", {}).items() if len(k) < 4 or k[3] != "g"}
        darc = {**{a: k for a, k in kdata.get("hry", {}).items() if len(k) > 3 and k[3] == "g"}, **kdata.get("darceky", {})}
        for d in deals:
            k = kg.get(str(d["appid"]))
            # nezmyselné ponuky (drahšie ako plná cena na Steame) neukazujeme
            if k and k[0] <= max(d["o"], d["n"]) * 1.3 and kg_ok(d["t"], k[2]):
                d["kg"] = [k[0], k[1], "k"]
            # Steam darček (kd) len keď je lacnejší ako Steam aj kľúč; nikdy nie je hlavná cena
            z = darc.get(str(d["appid"]))
            if z and z[0] < min(d["n"], d["kg"][0] if "kg" in d else 9e9) - .005 and kg_ok(d["t"], z[2]):
                d["kd"] = [z[0], z[1]]
        print(f"Kinguin: cena kľúča pri {sum(1 for d in deals if 'kg' in d)} hrách, lacnejší darček pri {sum(1 for d in deals if 'kd' in d)}")
    except Exception as e:
        print("  ! Kinguin ceny:", e)

    # žánre zo Steamu (pre stránky /zlavy/rpg a pod.): pamätáme si ich v data/zanre.json, nové dopĺňame po kúskoch
    try:
        zanre = json.load(open("data/zanre.json")) if os.path.exists("data/zanre.json") else {}
        nove = [str(d["appid"]) for d in deals if str(d["appid"]) not in zanre][:80]
        for a in nove:
            try:
                j = json.loads(stiahni(f"https://store.steampowered.com/api/appdetails?appids={a}&filters=genres&l=english", pokusy=1))
                zanre[a] = [g["id"] for g in ((j.get(a) or {}).get("data") or {}).get("genres", [])] if (j.get(a) or {}).get("success") else []
            except Exception as e:
                print("  ! žáner", a, e); break
            time.sleep(1.2)
        json.dump(zanre, open("data/zanre.json", "w"), separators=(",", ":"))
        for d in deals:
            if zanre.get(str(d["appid"])):
                d["g"] = zanre[str(d["appid"])]
        print(f"Žánre: {sum(1 for d in deals if d.get('g'))}/{len(deals)} hier (nových {len(nove)})")
    except Exception as e:
        print("  ! žánre:", e)

    json.dump({"aktualizovane": TERAZ.isoformat(timespec="minutes"), "zlavy": deals},
              open("data/deals.json", "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"aktualizovane": TERAZ.isoformat(timespec="minutes"), "hry": free, "predplatne": predplatne},
              open("data/free.json", "w"), ensure_ascii=False, indent=1)
    # archív hier zadarmo pre stránku /hry-zadarmo (posledných 60)
    try:
        fh = json.load(open("data/free_hist.json")) if os.path.exists("data/free_hist.json") else []
        znamy = {(h["url"], h.get("do", "")) for h in fh}
        for g in free:
            if (g["url"], g.get("do", "")) not in znamy:
                fh.insert(0, {"t": g["t"], "kde": g["kde"], "url": g["url"], "do": g.get("do", ""), "od": DNES})
        json.dump(fh[:60], open("data/free_hist.json", "w"), ensure_ascii=False, indent=1)
    except Exception as e:
        print("  ! Archív zadarmo:", e)
    json.dump(historia, open("data/history.json", "w"), separators=(",", ":"))
    json.dump(od_kedy, open("data/seen.json", "w"), separators=(",", ":"))

    # čo už išlo na Discord: {appid: [dátum, cena]} – rovnakú hru znova pošleme
    # až po 14 dňoch, alebo skôr, ak zlacnela ešte viac
    poslane = json.load(open("data/posted.json")) if os.path.exists("data/posted.json") else {}
    def uz_bola(d):
        p = poslane.get(str(d["appid"]))
        if not p:
            return False
        dni = (datetime.date.fromisoformat(DNES) - datetime.date.fromisoformat(p[0])).days
        return dni < 14 and d["n"] >= p[1] - 0.01

    nove = [d for d in deals if d["appid"] not in stare and not uz_bola(d)
            and (d["d"] >= 60 or (d["n"] <= d["min"] and len(d["hist"]) >= 7))]
    hook = os.environ.get("DISCORD_WEBHOOK")
    try:   # orientačná cena v Kč pre Čechov (Steam aj v Česku účtuje v €)
        from newsletter import kc
    except Exception:
        kc = lambda x: f"{round(x * 24.3)} Kč"
    for d in nove[:PRAVIDLA["discord_max"]]:
        minimum = d["n"] <= d["min"] and len(d["hist"]) >= 7
        if d.get("kg"):
            kin = f"https://www.kinguin.net/category/{d['kg'][1]}?r=x8mammnuu0q1j&data1=discord&data2={d['appid']}"
            kin_txt = ("Darček" if d["kg"][2:] == ["g"] else "Kľúč") + f" na Kinguine za {d['kg'][0]:.2f} €".replace(".", ",") + f" (≈ {kc(d['kg'][0])})"
        else:
            kin = ("https://www.kinguin.net/listing?phrase=" + urllib.parse.quote(d["t"])
                   + f"&r=x8mammnuu0q1j&data1=discord&data2={d['appid']}")
            kin_txt = "Kľúč na Kinguine"
        popis = (f"~~{d['o']:.2f} €~~ → **{d['n']:.2f} €** (≈ {kc(d['n'])})  ·  **−{d['d']} %**"
                 + ("\n🏆 Historické minimum!" if minimum else "")
                 + f"\n👍 {d['rev_pct']} % kladných z {d['rev_n']:,} recenzií".replace(",", " ")
                 + ("\n🇨🇿 V češtine" if d["cz"] else "")
                 + f"\n\n🛒 [Kúpiť na Steame]({d['url']})  ·  🔑 [{kin_txt}]({kin})"
                 + f"\n📈 [Graf ceny a stráženie ceny]({d['web']})")
        payload = {
            "username": "Skrbloot",
            "avatar_url": AVATAR,
            "embeds": [{
                "title": d["t"], "url": d["web"], "description": popis,
                "color": 0xFFC83D, "image": {"url": d["img"]},
                "footer": {"text": "Steam · overil Skrbloot"},
            }],
        }
        try:
            import discord_extra
            payload = discord_extra.ping_mega(payload, d, poslane, DNES)
        except Exception as e:
            print("  ! Mega ping:", e)
        if hook and stare:   # pri úplne prvom spustení Discord nespamujeme
            req = urllib.request.Request(hook, json.dumps(payload).encode(),
                                         {"Content-Type": "application/json", **UA})
            try:
                urllib.request.urlopen(req, timeout=20); time.sleep(1)
                poslane[str(d["appid"])] = [DNES, d["n"]]
            except Exception as e:
                print("  ! Discord:", e)
        else:
            print("[Discord – len výpis]", d["t"], d["n"])

    # Smarty.sk -> Discord: zľavy a "Darček dňa" (odkazy sú partnerské)
    hook_shop = os.environ.get("DISCORD_WEBHOOK_SHOP") or hook
    def shop_embed(v, nadpis, farba):
        cena = (f"~~{v['o']:.2f} €~~ → **{v['n']:.2f} €** (≈ {kc(v['n'])})  ·  **−{v['d']} %**" if v["d"]
                else f"**{v['n']:.2f} €** (≈ {kc(v['n'])})")
        druh = {"h": f"Hra pre {v['p']}", "a": "Príslušenstvo", "m": "Merch"}.get(v["cat"], "")
        return {"username": "Skrbloot", "avatar_url": AVATAR, "embeds": [{
            "title": f"{nadpis}{v['t']}", "url": v["url"],
            "description": f"{cena}\n{druh} · skladom na Smarty.sk",
            "color": farba, "thumbnail": {"url": v["img"]},
            "footer": {"text": "Smarty.sk · partnerský odkaz, cenu ti nezvyšuje"},
        }]}

    if stare:
        def smarty_bola(v):
            p = poslane.get(f"smarty:{v['sid']}")
            if not p:
                return False
            dni = (datetime.date.fromisoformat(DNES) - datetime.date.fromisoformat(p[0])).days
            return dni < 14 and v["n"] >= p[1] - 0.01
        zlacnene = [v for v in obchod if v["d"] >= 10 and v["cat"] in ("h", "a") and not smarty_bola(v)]
        # rovnaká hra na viac platforiem = jedna správa (nie PS5, PC a Xbox zvlášť)
        PLAT = re.compile(r"\s*\((PS5|PS4|XSX|XONE|XBOX[^)]*|PC|SWITCH[^)]*|NSW[^)]*)\)\s*$", re.I)
        MENO = {"XSX": "Xbox Series", "XONE": "Xbox One", "SWITCH": "Switch", "SWITCH 2": "Switch 2"}
        skupiny = {}
        for v in zlacnene:
            skupiny.setdefault((v["cat"], PLAT.sub("", v["t"]).strip()), []).append(v)
        for (cat, nazov), vs in list(skupiny.items())[:4]:
            vs.sort(key=lambda v: v["n"])
            emb = shop_embed(vs[0], "", 0xE3261B)
            if len(vs) > 1:
                def plat(v):
                    m = PLAT.search(v["t"])
                    k = m.group(1).upper() if m else v["p"]
                    return MENO.get(k, k)
                riadky = "\n".join(f"[{plat(v)}]({v['url']}): ~~{v['o']:.2f} €~~ → **{v['n']:.2f} €** (≈ {kc(v['n'])}) · **−{v['d']} %**"
                                   for v in vs)
                emb["embeds"][0]["title"] = nazov
                emb["embeds"][0]["description"] = f"{riadky}\nCena sa líši podľa platformy · skladom na Smarty.sk"
            if posli(hook_shop, emb):
                for v in vs:
                    poslane[f"smarty:{v['sid']}"] = [DNES, v["n"]]

        # Darček dňa: raz denne podvečer (od 16:00 nášho času)
        if f"gift:{DNES}" not in poslane and TERAZ.hour >= 15:
            nuda = re.compile(r"podložk|kľúčenk|náhodn|booster|chinese|japanese", re.I)
            nedavno = {k.split(":", 1)[1] for k, v in poslane.items() if k.startswith("darcek:")}
            kandidati = [v for v in obchod if 15 <= v["n"] <= 90 and not nuda.search(v["t"])
                         and v["sid"] not in nedavno]
            kandidati.sort(key=lambda v: (-v["d"], v["sid"]))
            if kandidati:
                vyber = [v for v in kandidati if v["d"]] or kandidati
                v = vyber[int(DNES.replace("-", "")) % len(vyber)]
                if posli(hook_shop, shop_embed(v, "🎁 Darček dňa: ", 0xFFC83D)):
                    poslane[f"gift:{DNES}"] = [DNES, 0]
                    poslane[f"darcek:{v['sid']}"] = [DNES, v["n"]]

    # týždenný e-mail so zľavami (štvrtok podvečer)
    # Epic mení hru zadarmo vo štvrtok o 17:00 nášho času: e-mail čaká, kým nová hra nabehne (najneskôr do 18:00 UTC)
    o3h = (TERAZ + datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
    konci_hned = any(str(f.get("konci") or "9")[:16] < o3h for f in free)
    if os.environ.get("BREVO_API_KEY") and TERAZ.weekday() == 3 and TERAZ.hour >= 15 \
            and (not konci_hned or TERAZ.hour >= 18) and f"news:{DNES}" not in poslane:
        try:
            import newsletter
            if newsletter.posli_tyzdenny(deals, obchod, free, TERAZ.date()):
                poslane[f"news:{DNES}"] = [DNES, 0]
        except Exception as e:
            print("  ! Newsletter:", e)

    # stráženie ceny – e-maily ľuďom, ktorým hra klesla na cieľovú cenu
    if os.environ.get("BREVO_API_KEY"):
        try:
            import straz
            straz.spusti()
        except Exception as e:
            print("  ! Stráženie:", e)

    # hry zadarmo -> #zadarmo
    hook_free = os.environ.get("DISCORD_WEBHOOK_FREE")
    for g in free:
        kluc = f"free:{g['url']}:{g.get('do', '')}"
        if kluc in poslane:
            continue
        if g.get("do"):
            do = datetime.date.fromisoformat(g["do"])
            kedy = f"⏰ Stihni si ju vziať do **{do.day}. {do.month}.**"
        else:
            kedy = "⏰ Stihni si ju vziať, kým akcia trvá."
        payload = {"username": "Skrbloot", "avatar_url": AVATAR, "embeds": [{
            "title": f"🎁 {g['t']} - ZADARMO",
            "url": g["url"],
            "description": f"Na **{g['kde']}** úplne zadarmo, hra ti ostane navždy.\n{kedy}\n\n🎁 [Všetky hry zadarmo na jednom mieste](https://skrbloot.sk/hry-zadarmo)",
            "color": 0x4CC27A,
            "footer": {"text": "skrbloot.sk · hry zadarmo"},
        }]}
        try:
            import discord_extra
            payload = discord_extra.ping_zadarmo(payload)
        except Exception as e:
            print("  ! Ping zadarmo:", e)
        if posli(hook_free, payload):
            poslane[kluc] = [DNES, 0]
        elif not hook_free:
            print("[Zadarmo – len výpis]", g["t"])

    # nové hry v predplatnom (PS Plus, Game Pass) -> #zadarmo
    for pr in predplatne:
        kluc = f"pred:{pr['url']}"
        if kluc in poslane or not hook_free:
            continue
        hry = "\n".join(f"• {h}" for h in pr["hry"]) or "Pozri si celý zoznam v článku."
        payload = {"username": "Skrbloot", "avatar_url": AVATAR, "embeds": [{
            "title": f"🎮 {pr['sluzba']}: {pr['nadpis']}",
            "url": pr["url"],
            "description": f"{hry}\n\nHráš, kým máš predplatné. Celý zoznam na skrbloot.sk",
            "color": 0x2F6FDB,
            "footer": {"text": "skrbloot.sk · v predplatnom"},
        }]}
        if posli(hook_free, payload):
            poslane[kluc] = [DNES, 0]

    # začiatok veľkých výpredajov -> #oznamy
    hook_news = os.environ.get("DISCORD_WEBHOOK_NEWS")
    for nazov, od, do_ in VYPREDAJE:
        kluc = f"sale:{od}"
        if kluc in poslane or not (od <= DNES <= do_):
            continue
        d1, d2 = datetime.date.fromisoformat(od), datetime.date.fromisoformat(do_)
        payload = {"username": "Skrbloot", "avatar_url": AVATAR,
                   "content": "@everyone",
                   "allowed_mentions": {"parse": ["everyone"]},
                   "embeds": [{
            "title": f"🔥 {nazov} práve začal!",
            "url": "https://skrbloot.sk",
            "description": (f"Výpredaj beží od **{d1.day}. {d1.month}.** do **{d2.day}. {d2.month}. {d2.year}**.\n"
                            "Najlepšie overené zľavy nájdeš v 🔥│pc-zľavy a na **skrbloot.sk**. Skrbloot už vyhrabáva! 💰"),
            "color": 0xE3261B,
            "footer": {"text": "skrbloot.sk"},
        }]}
        if posli(hook_news, payload):
            poslane[kluc] = [DNES, 0]
        elif not hook_news:
            print("[Oznam – len výpis]", nazov)

    # Discord extra: Hádaj cenu (#pokec) a Týždeň v skratke (#novinky)
    try:
        import discord_extra
        discord_extra.spusti(deals, poslane, TERAZ)
    except Exception as e:
        print("  ! Discord extra:", e)

    # Facebook stránka Skrbloot.sk -> hra dňa / TOP 5 a hry zadarmo
    if os.environ.get("FB_PAGE_TOKEN"):
        try:
            import fb
            fb.spusti(deals, free, poslane, DNES, TERAZ,
                      rucne=os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch")
        except Exception as e:
            print("  ! Facebook:", e)

    # staré záznamy (> 60 dní) zahodíme, nech súbor nerastie
    poslane = {k: v for k, v in poslane.items()
               if (datetime.date.fromisoformat(DNES) - datetime.date.fromisoformat(v[0])).days < 60}
    json.dump(poslane, open("data/posted.json", "w"), separators=(",", ":"))

    print(f"\nHotovo: {len(deals)} zliav na web, zamietnutých {zamietnute}, "
          f"hry v češtine {sum(d['cz'] for d in deals)}, zadarmo {len(free)}, nových {len(nove)}.")


if __name__ == "__main__":
    main()
