"""Kinguin feed -> data/kinguin.json (najlacnejší kľúč pre Steam hry, ktoré Skrbloot sleduje).

Spúšťa .github/workflows/kinguin.yml každých 6 hodín. Feed má ~2 GB XML, preto ho
čítame prúdom (curl -> po kúskoch) a nič nedržíme v pamäti celé.
Pre každú hru (Steam appid) nechá najlacnejší kľúč, ktorý funguje na Slovensku
aj v Česku. Cena je VRÁTANE najnižšieho servisného poplatku Kinguinu, aby
sme ľuďom neukazovali cenu, ktorú pri pokladni nezaplatia.
Výstup: {"aktualizovane": ..., "hry": {"appid": [cena_eur, "id/slug", "názov", "k" kľúč / "g" darček]}}
"""
import json, os, re, subprocess, sys, datetime

URL = "https://feeds.kinguin.net/xml/AFF_multicurrency_en_AED.xml"
KOREN = os.path.dirname(os.path.abspath(__file__))
VYSTUP = os.path.join(KOREN, "data", "kinguin.json")
ZLE = re.compile(r"\b(account|soundtrack|artbook|ost)\b", re.I)


def tag(it, t):
    m = re.search(r"<" + t + r">(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</" + t + r">", it, re.S)
    return m.group(1).strip() if m else ""


def region_ok(reg, obmedzenia):
    zakazane = set(obmedzenia.replace(" ", "").split(",")) if obmedzenia else set()
    if "SK" in zakazane or "CZ" in zakazane:
        return False
    if "REGION FREE" in reg.upper() or "EUROPE" in reg.upper():
        return True
    # "OTHER" / "Rest of the world - custom" funguje len s vymenovanými výnimkami, kde nie sme
    return bool(zakazane) and ("OTHER" in reg.upper() or "CUSTOM" in reg.upper())


def spracuj_polozku(it):
    """Vráti (appid, cena_eur, cesta, nazov, typ) alebo None. typ: k = kľúč, g = darček na Steam."""
    # GAME = kľúč alebo Steam Gift, ALTERGIFT = predajca hru pošle ako darček na tvoj Steam účet
    if ("<g:product_type>GAME</g:product_type>" not in it
            and "<g:product_type>ALTERGIFT</g:product_type>" not in it) or "<g:platform>" not in it:
        return None
    if tag(it, "g:platform") != "Steam":
        return None
    sid = tag(it, "g:steam_id")
    if not sid.isdigit() or tag(it, "g:availability") != "in stock":
        return None
    if tag(it, "g:steam_type") not in ("", "app"):
        return None
    nazov = tag(it, "title")
    if ZLE.search(nazov) or not region_ok(tag(it, "g:region"), tag(it, "g:country_limitations")):
        return None
    try:
        if int(tag(it, "g:quantity") or 0) <= 0:
            return None
    except ValueError:
        pass
    najlepsia, cesta = None, ""
    for pd in re.findall(r"<price_details>(.*?)</price_details>", it, re.S):
        if tag(pd, "currency") != "EUR" or tag(pd, "country") != "DE":
            continue
        try:
            spolu = float(tag(pd, "price")) + float(tag(pd, "shipping") or 0)
        except ValueError:
            continue
        m = re.search(r"kinguin\.net/category/([^?\]]+)", pd)
        if m and (najlepsia is None or spolu < najlepsia):
            najlepsia, cesta = spolu, m.group(1)
    if najlepsia is None or najlepsia <= 0:
        return None
    typ = "g" if tag(it, "g:product_type") == "ALTERGIFT" or re.search(r"\bgift\b", nazov, re.I) else "k"
    return sid, round(najlepsia, 2), cesta, nazov, typ


# ---------- kredity a predplatné (kategória "Predplatné a kredity" na webe) ----------
SLUZBY = [  # (regex v názve, platforma na webe, krátky názov služby)
    (r"game pass ultimate", "Xbox", "Xbox Game Pass Ultimate"),
    (r"game pass premium", "Xbox", "Xbox Game Pass Premium"),
    (r"game pass essential", "Xbox", "Xbox Game Pass Essential"),
    (r"game pass for pc|pc game pass", "PC", "PC Game Pass"),
    (r"\bea play\b", "Xbox", "EA Play"),
    (r"nintendo switch online.*family", "Switch", "Nintendo Switch Online Family"),
    (r"nintendo switch online", "Switch", "Nintendo Switch Online"),
    (r"playstation plus (essential|extra|premium)|ps plus (essential|extra|premium)", "PS5", "PlayStation Plus"),
    (r"ubisoft\+|ubisoft plus", "PC", "Ubisoft+"),
]
KARTY = [  # darčekové karty: berieme len lacnejšie ako ich hodnota
    (r"steam wallet", "PC"), (r"xbox live|xbox gift|xbox \S*card", "Xbox"),
    (r"playstation network|\bpsn\b", "PS5"), (r"nintendo eshop", "Switch"),
    (r"roblox", "PC"), (r"spotify", "PC"), (r"netflix", "PC"),
]
ZLE_OBCHOD = re.compile(r"\b(trial|account|7 days|14 days|only for new)\b", re.I)


def _eu(nazov, reg, obmedzenia):
    zakazane = set(obmedzenia.replace(" ", "").split(",")) if obmedzenia else set()
    if "SK" in zakazane or "CZ" in zakazane:
        return False
    return ("EUROPE" in reg.upper() or "REGION FREE" in reg.upper()
            or re.search(r"\bEU\b|\bSK\b|\bCZ\b|Slovakia|Czech", nazov) is not None)


def spracuj_kredit(it):
    """Vráti produkt pre obchod (kredity/predplatné) alebo None."""
    if "<g:product_type>PREPAID</g:product_type>" not in it:
        return None
    nazov = tag(it, "title")
    if ZLE_OBCHOD.search(nazov) or not _eu(nazov, tag(it, "g:region"), tag(it, "g:country_limitations")):
        return None
    if tag(it, "g:availability") != "in stock":
        return None
    cena, cesta = None, ""
    for pd in re.findall(r"<price_details>(.*?)</price_details>", it, re.S):
        if tag(pd, "currency") != "EUR" or tag(pd, "country") != "DE":
            continue
        try:
            spolu = float(tag(pd, "price")) + float(tag(pd, "shipping") or 0)
        except ValueError:
            continue
        m = re.search(r"kinguin\.net/category/([^?\]]+)", pd)
        if m and (cena is None or spolu < cena):
            cena, cesta = spolu, m.group(1)
    if not cena:
        return None
    cena = round(cena, 2)
    for vzor, plat, sluzba in SLUZBY:
        if re.search(vzor, nazov, re.I):
            m = re.search(r"(\d+)\s*(month|months|mesiac)", nazov, re.I)
            r_ = re.search(r"(\d+)\s*(year|years)", nazov, re.I)
            mesiace = int(m.group(1)) if m else (12 * int(r_.group(1)) if r_ else 0)
            if not mesiace:
                d_ = re.search(r"(\d+)\s*days", nazov, re.I)
                mesiace = round(int(d_.group(1)) / 30) if d_ else 0
            if not mesiace:
                return None
            return {"kluc": (sluzba, mesiace), "t": nazov, "p": plat, "o": cena, "n": cena, "d": 0,
                    "cesta": cesta, "img": tag(it, "g:image_link"), "id": tag(it, "g:id")}
    for vzor, plat in KARTY:
        if re.search(vzor, nazov, re.I):
            m = re.search(r"(?:€\s?(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s?(?:EUR|€))", nazov, re.I)
            if not m or re.search(r"USD|GBP|PLN|TRY|ARS|INR|BRL|HKD|TWD|VND|THB|IDR|MXN|AUD|CAD|QAR|CRC|CHF|NOK|SEK|DKK|HUF|RON|CZK", nazov):
                return None
            hodnota = float((m.group(1) or m.group(2)).replace(",", "."))
            if cena >= hodnota:          # drahšie ako hodnota karty = nie je to výhodné
                return None
            return {"kluc": (vzor, hodnota), "t": nazov, "p": plat, "o": hodnota, "n": cena,
                    "d": round((hodnota - cena) / hodnota * 100), "cesta": cesta,
                    "img": tag(it, "g:image_link"), "id": tag(it, "g:id")}
    return None


# ---------- hry na konzoly (kľúče na Xbox, PlayStation, Switch) ----------
def _konzola(nazov, plat):
    for t in (nazov.lower(), plat.lower()):     # názov má prednosť, platforma vo feede býva zle
        if "xbox" in t:
            return "Xbox"
        if "ps5" in t or "playstation 5" in t:
            return "PS5"
        if "ps4" in t or "playstation 4" in t:
            return "PS4"
        if "switch" in t or "nintendo" in t:
            return "Switch"
    return None


EDICIE = re.compile(r"\+ ?pre-?order bonus( dlc)?|\(.*?\)|"
                    r"\b(eu|european union|global|en|cd key|account|"
                    r"(ultimate|deluxe|gold|premium|standard|complete|definitive|launch|digital deluxe|"
                    r"collector'?s|special|game of the year|goty|enhanced)( edition)?|"
                    r"xbox.*|ps5.*|ps4.*|playstation.*|nintendo.*)", re.I)


def spracuj_konzolu(it):
    """Kľúč na konzolovú hru (EU / bez regiónu, funguje v SK aj CZ) alebo None."""
    if "<g:product_type>GAME</g:product_type>" not in it:
        return None
    plat = tag(it, "g:platform")
    if not re.search(r"xbox|playstation|nintendo|switch", plat, re.I):
        return None
    nazov = tag(it, "title")
    if ZLE.search(nazov) or not region_ok(tag(it, "g:region"), tag(it, "g:country_limitations")):
        return None
    if tag(it, "g:availability") != "in stock":
        return None
    p = _konzola(nazov, plat)
    if not p:
        return None
    try:
        mc = int(tag(it, "g:metacritic_score") or 0)
        ks = int(tag(it, "g:quantity") or 0)
    except ValueError:
        mc, ks = 0, 0
    if mc < 70 and ks < 50:          # neznáme hry bez hodnotenia a s pár kusmi vynecháme
        return None
    try:   # Kinguin sám uvádza zľavu oproti bežnej cene - predražené kľúče (zľava pod 15 %) nechceme
        if int(tag(it, "g:discount") or 0) < 15:
            return None
    except ValueError:
        return None
    cena, cesta = None, ""
    for pd in re.findall(r"<price_details>(.*?)</price_details>", it, re.S):
        if tag(pd, "currency") != "EUR" or tag(pd, "country") != "DE":
            continue
        try:
            spolu = float(tag(pd, "price")) + float(tag(pd, "shipping") or 0)
        except ValueError:
            continue
        m = re.search(r"kinguin\.net/category/([^?\]]+)", pd)
        if m and (cena is None or spolu < cena):
            cena, cesta = spolu, m.group(1)
    if not cena or cena < 3:
        return None
    zaklad = re.sub(r"\s+", " ", EDICIE.sub(" ", nazov)).strip(" -:").lower()   # jedna hra = jedna ponuka
    return {"kluc": (p, zaklad), "t": nazov, "p": p, "n": round(cena, 2), "cesta": cesta,
            "img": tag(it, "g:image_link"), "id": tag(it, "g:id"), "skore": mc + min(ks, 200) / 10}


# ---------- témy pre samostatné stránky (Roblox, Minecraft, Fortnite) ----------
TEMY = {  # téma: (musí byť v názve, ďalšia podmienka). Len kľúče a karty, žiadne "Items >" od predajcov
    "roblox": (r"\broblox\b", r"e-?card|gift ?card|\bcard\b"),
    "minecraft": (r"\bminecraft\b", r"\b(cd )?key\b"),
    "fortnite": (r"\bfortnite\b", r"\b(cd )?key\b|v-?bucks.*\bcard\b|\bcard\b.*v-?bucks"),
}
ZLE_TEMA = re.compile(r"\b(account|soundtrack|artbook|ost|skin pack only|steam altergift)\b|"
                      r"USD|GBP|PLN|TRY|ARS|INR|BRL|HKD|TWD|VND|THB|IDR|MXN|AUD|CAD|CHF|NOK|SEK|DKK|HUF|RON|SAR|AED|NZD|\$|£|\bRoW\b|"
                      r"\b(us|uk|latam|turkey|india|brazil|asia|global key only)\b", re.I)


def spracuj_temu(it):
    """Produkt pre stránky /roblox-karta, /minecraft, /fortnite-v-bucks alebo None."""
    nazov = tag(it, "title")
    tema = None
    for t, (vzor, dalsi) in TEMY.items():
        if re.search(vzor, nazov, re.I) and (not dalsi or re.search(dalsi, nazov, re.I)):
            tema = t
            break
    if not tema or ZLE_TEMA.search(nazov) or tag(it, "g:availability") != "in stock":
        return None
    # "Items > ..." a "Top-up" sú predmety a dobitia, ktoré predajca posiela do účtu (často chce prihlásenie) - nie
    if " > " in nazov or re.search(r"twitch drops|top-?up|private server|\bitems?\b|\bskin|cape|hoodie", nazov, re.I):
        return None
    if tema == "minecraft" and re.search(r"\bdlc\b", nazov, re.I) and not re.search(r"minecoins", nazov, re.I):
        return None
    reg, obm = tag(it, "g:region"), tag(it, "g:country_limitations")
    if not (region_ok(reg, obm) or _eu(nazov, reg, obm)):
        return None
    cena, cesta = None, ""
    for pd in re.findall(r"<price_details>(.*?)</price_details>", it, re.S):
        if tag(pd, "currency") != "EUR" or tag(pd, "country") != "DE":
            continue
        try:
            spolu = float(tag(pd, "price")) + float(tag(pd, "shipping") or 0)
        except ValueError:
            continue
        m = re.search(r"kinguin\.net/category/([^?\]]+)", pd)
        if m and (cena is None or spolu < cena):
            cena, cesta = spolu, m.group(1)
    if not cena or cena < 1:
        return None
    cena = round(cena, 2)
    if tema == "fortnite" and cena > 50:      # predražené zberateľské balíčky nechceme
        return None
    hodnota = cena
    m = re.search(r"(?:€\s?(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s?(?:EUR|€))", nazov, re.I)
    if m:
        h = float((m.group(1) or m.group(2)).replace(",", "."))
        if h < cena:                         # karta drahšia ako jej hodnota = nevýhodné
            return None
        hodnota = h
    try:
        ks = int(tag(it, "g:quantity") or 0)
    except ValueError:
        ks = 0
    return {"tema": tema, "t": nazov[:110], "o": hodnota, "n": cena,
            "d": round((hodnota - cena) / hodnota * 100) if hodnota > cena else 0,
            "img": tag(it, "g:image_link"), "plat": tag(it, "g:platform"), "ks": ks,
            "url": f"https://www.kinguin.net/category/{cesta}?r=x8mammnuu0q1j&data1=web-{tema}"}


def sledovane():
    """Appid hier, ktoré Skrbloot pozná (história + aktuálne zľavy)."""
    ids = set()
    try:
        ids |= set(json.load(open(os.path.join(KOREN, "data", "history.json"))))
    except Exception as e:
        print("! history.json:", e)
    try:
        ids |= {str(d["appid"]) for d in json.load(open(os.path.join(KOREN, "data", "deals.json")))["zlavy"]}
    except Exception as e:
        print("! deals.json:", e)
    return ids


def main():
    chcem = sledovane()
    print("Sledovaných hier:", len(chcem))
    proc = subprocess.Popen(["curl", "-sS", "--fail", "--compressed", "--max-time", "1500", URL],
                            stdout=subprocess.PIPE)
    vysledok, darceky, buf, n = {}, {}, "", 0
    kredity = {}
    konzoly = {}
    temy = {}
    while True:
        kus = proc.stdout.read(1 << 20)
        if not kus:
            break
        buf += kus.decode("utf-8", "replace")
        casti = buf.split("</item>")
        buf = casti.pop()
        for it in casti:
            n += 1
            ko = spracuj_konzolu(it)
            if ko and (ko["kluc"] not in konzoly or ko["n"] < konzoly[ko["kluc"]]["n"]):
                konzoly[ko["kluc"]] = ko
            tm = spracuj_temu(it)
            if tm and (tm["t"] not in temy or tm["n"] < temy[tm["t"]]["n"]):
                temy[tm["t"]] = tm
            k = spracuj_kredit(it)
            if k and (k["kluc"] not in kredity or k["n"] < kredity[k["kluc"]]["n"]):
                kredity[k["kluc"]] = k
            r = spracuj_polozku(it)
            if not r or r[0] not in chcem:
                continue
            sid, cena, cesta, nazov, typ = r
            # hlavná cena je vždy z kľúča; Steam darček (Altergift) ide zvlášť, na webe je len ako ďalšia možnosť
            kam = darceky if typ == "g" else vysledok
            if sid not in kam or cena < kam[sid][0]:
                kam[sid] = [cena, cesta, nazov[:90], typ]
    if proc.wait() != 0 or n < 10000:
        sys.exit(f"Feed sa nepodarilo stiahnuť celý (položiek {n}) - kinguin.json nemením.")
    # predplatné, ktoré vychádza na mesiac výrazne drahšie ako iná dĺžka tej istej služby, vyhodíme
    na_mesiac = {}
    for (sluzba, dlzka), k in kredity.items():
        if isinstance(dlzka, int) and dlzka > 0:
            na_mesiac[sluzba] = min(na_mesiac.get(sluzba, 1e9), k["n"] / dlzka)
    kredity = {kl: k for kl, k in kredity.items()
               if not (isinstance(kl[1], int) and kl[1] > 0 and k["n"] / kl[1] > na_mesiac[kl[0]] * 1.3)}
    dnes = datetime.date.today().isoformat()
    obchod = [{"sid": "kg" + k["id"], "t": k["t"], "p": k["p"], "f": "k", "cat": "s", "s": "Kinguin",
               "o": k["o"], "n": k["n"], "d": k["d"], "min": k["n"], "hist": [[dnes, k["n"]]], "img": k["img"],
               "url": f"https://www.kinguin.net/category/{k['cesta']}?r=x8mammnuu0q1j&data1=web-kredity"}
              for k in sorted(kredity.values(), key=lambda k: (k["p"], k["kluc"][0], k["n"]))]
    # konzolové kľúče: z každej konzoly 40 najlepšie hodnotených / najpredávanejších
    for p in ("Xbox", "PS5", "PS4", "Switch"):
        najlepsie = sorted((k for k in konzoly.values() if k["p"] == p), key=lambda k: -k["skore"])[:40]
        obchod += [{"sid": "kg" + k["id"], "t": k["t"], "p": p, "f": "k", "cat": "h", "s": "Kinguin",
                    "o": k["n"], "n": k["n"], "d": 0, "min": k["n"], "hist": [[dnes, k["n"]]], "img": k["img"],
                    "url": f"https://www.kinguin.net/category/{k['cesta']}?r=x8mammnuu0q1j&data1=web-konzola"}
                   for k in najlepsie]
    # témy: z každej najviac 30 ponúk, najprv s najväčšou zľavou a najviac kusmi na sklade
    tem_out = {}
    for t in TEMY:
        vyber = sorted((x for x in temy.values() if x["tema"] == t), key=lambda x: (-x["d"], -min(x["ks"], 100), x["n"]))[:30]
        tem_out[t] = sorted(({k: v for k, v in x.items() if k not in ("tema", "ks")} for x in vyber), key=lambda x: x["n"])
    print("Témy:", {t: len(v) for t, v in tem_out.items()})
    print(f"Položiek vo feede: {n}, hier s kľúčom: {len(vysledok)}, s darčekom: {len(darceky)}, kreditov a predplatného: {len(obchod)}")
    json.dump({"aktualizovane": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
               "hry": vysledok, "darceky": darceky, "obchod": obchod, "temy": tem_out}, open(VYSTUP, "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
