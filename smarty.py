"""Smarty.sk cez eHUB – herné produkty z XML feedu s affiliate odkazmi.

Feed nemá pôvodnú cenu, preto si ceny ukladáme sami (data/smarty_hist.json)
a zľavu počítame oproti najvyššej cene za posledných 30 dní.
"""
import json, os, re, datetime, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

FEED = os.environ.get("SMARTY_FEED") or \
    "https://app.dotidot.io/data_feed_exports/11154.xml?token=b7ea114e6f6007a1"
AFF = "https://ehub.cz/system/scripts/click.php?a_aid=1ea9c589&a_bid=363310dd&desturl="
# Smarty.cz (eHUB, schválené 21. 12. 2026): rovnaké ID produktov ako Smarty.sk, ceny v Kč
FEED_CZ = os.environ.get("SMARTY_CZ_FEED") or \
    "https://app.dotidot.io/data_feed_exports/11153.xml?token=56a1a1393a3374fd"
AFF_CZ = "https://ehub.cz/system/scripts/click.php?a_aid=1ea9c589&a_bid=1651aa06&desturl="
NA_SKLADE_CZ = re.compile(r"^(Skladem|K dodání ihned)", re.I)
UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; +https://skrbloot.sk)"}

HRY = {  # kategória vo feede -> (platforma, formát)
    "Hry na PS5": ("PS5", "b"), "Hry na PS4": ("PS4", "b"),
    "Hry na Nintendo Switch": ("Switch", "b"), "Hry na Nintendo Switch 2": ("Switch", "b"),
    "Hry na Xbox Series": ("Xbox", "b"), "Hry na Xbox One": ("Xbox", "b"),
    "Hry na PC": ("PC", "b"),
    "Digitálne hry na Xbox Series": ("Xbox", "k"), "Digitálne hry na Xbox One": ("Xbox", "k"),
    "Digitálne hry na PC": ("PC", "k"), "Digitálne hry na systém PS4": ("PS4", "k"),
}
PRISLUSENSTVO = {"Herné ovládače", "Konzoly", "VR Headsety", "Herné sedačky",
                 "Konzolové príslušenstvo", "Herné sety", "Retro konzola"}
LEN_HERNE = {"Slúchadlá", "Myši", "Klávesnice", "Podložky", "Mikrofóny"}
HERNE_SLOVA = re.compile(r"gaming|hern[éáýí]|gamer|razer|hyperx|steelseries|logitech g|"
                         r"corsair|turtle beach|\brog\b|genesis|trust gxt|roccat|"
                         r"playstation|dualsense|xbox|nintendo|pulse", re.I)
MERCH = {"Funko POP!", "Figúrky", "LEGO", "Pokémon karty", "Plyšové hračky",
         "Hrnčeky", "Tričká", "Kľúčenky", "MTG karty", "One Piece karty", "Yu-Gi-Oh! karty"}
KREDITY = {"Digitálne kredity"}   # PSN a Roblox karty, Xbox Game Pass
NA_SKLADE = re.compile(r"^(Na sklade|Skladom|K dodání ihned)", re.I)
LACNE = 55   # koľko najlacnejších hier na každú platformu ukážeme navyše k najnovším (nech lacné hry nezapadnú)
LIMIT = {"h": 45, "a": 200, "m": 150, "s": 60}   # koľko položiek bez zľavy ukážeme (na platformu pri hrách)


def platforma(nazov):
    n = nazov.lower()
    if "ps5" in n or "dualsense" in n or "playstation 5" in n: return "PS5"
    if "ps4" in n or "dualshock" in n or "playstation 4" in n: return "PS4"
    if "xbox" in n: return "Xbox"
    if "switch" in n or "nintendo" in n: return "Switch"
    return "PC"


def nacitaj_feed(url=None):
    req = urllib.request.Request(url or FEED, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r:
        for _, el in ET.iterparse(r, events=("end",)):
            if el.tag != "SHOPITEM":
                continue
            g = lambda t: (el.findtext(t) or "").strip()
            alt = [x.text.strip() for x in el.findall("IMGURL_ALTERNATIVE") if x.text]
            yield {
                "id": g("ITEM_ID"), "t": re.sub(r"\?{2,}", "", g("PRODUCTNAME") or g("PRODUCT")).replace("  ", " ").replace("Videokamera", "Videogame").strip(),  # zlý preklad vo feede (LEGO Movie 2)
                "url": g("URL"), "img": alt[0] if alt else g("IMGURL"),
                "n": g("PRICE_VAT"), "kat": g("CATEGORYTEXT"), "vyr": g("MANUFACTURER"),
                "typ": g("ITEM_TYPE"), "sklad": g("STORE_STATUS"),
            }
            el.clear()


def zarad(x):
    """Vráti (cat, platforma, formát) alebo None, ak produkt nechceme."""
    k = x["kat"]
    if k in HRY:
        return ("h",) + HRY[k]
    if k in PRISLUSENSTVO:
        return ("a", platforma(x["t"]), "b")
    if k in LEN_HERNE and HERNE_SLOVA.search(x["t"] + " " + x["vyr"]):
        return ("a", platforma(x["t"]), "b")
    if k in MERCH:
        return ("m", "Merch", "b")
    if k in KREDITY:
        n = x["t"].lower()
        return ("s", "Xbox" if "xbox" in n else "PS5" if "playstation" in n else "PC", "k")
    return None


def ceny_cz(dnes, od30):
    """Smarty.cz: {id: {"n": cena Kč, "o": pôvodná, "d": zľava %, "u": affiliate odkaz, "h": história}}.
    Ak feed zlyhá, vráti {} a český web ukáže Smarty.sk ako doteraz."""
    cesta = "data/smarty_cz_hist.json"
    hist = json.load(open(cesta)) if os.path.exists(cesta) else {}
    out = {}
    try:
        for x in nacitaj_feed(FEED_CZ):
            if x["typ"] != "new" or not NA_SKLADE_CZ.match(x["sklad"]) or not x["id"].isdigit():
                continue
            if not x["url"].startswith("https://www.smarty.cz/"):
                continue
            try:
                n = int(round(float(x["n"].replace(",", "."))))
            except ValueError:
                continue
            if n <= 0:
                continue
            h = hist.setdefault(x["id"], [])
            if h and h[-1][0] == dnes:
                h[-1][1] = n
            else:
                h.append([dnes, n])
            hist[x["id"]] = h[-90:]
            pred = [c for d, c in h[:-1] if d >= od30]
            ref = max(pred) if pred else n
            d = round((ref - n) / ref * 100) if ref > n else 0
            out[x["id"]] = {"t": x["t"], "n": n, "o": ref if d >= 5 else n, "d": d if d >= 5 else 0,
                            "u": AFF_CZ + urllib.parse.quote(x["url"], safe=""), "h": h[-60:]}
    except Exception as e:
        print("Smarty.cz feed zlyhal:", e)
        return {}
    od90 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=90)).isoformat()
    json.dump({k: v for k, v in hist.items() if k in out or v[-1][0] >= od90}, open(cesta, "w"), separators=(",", ":"))
    print(f"Smarty.cz: {len(out)} produktov na sklade")
    return out


def vypredane(kat, dnes, od90):
    """Hry, ktoré vypadli zo skladu, si 90 dní pamätáme (data/smarty_vypredane.json), aby ich stránka
    /cena/<nazov>-<sid> neskončila chybou 404, ale ukázala „vypredané“ s poslednou cenou a inými možnosťami.
    {sid: [posledný deň na sklade, ...riadok katalógu]}"""
    cesta = "data/smarty_vypredane.json"
    try: v = json.load(open(cesta))
    except Exception: v = {}
    try: stare = json.load(open("data/smarty_hry.json"))
    except Exception: stare = {}
    for sid, z in (stare.get("hry") or {}).items():
        if sid not in kat: v[sid] = [stare.get("aktualizovane") or dnes] + z
    v = {k: x for k, x in v.items() if k not in kat and x[0] >= od90}
    json.dump(v, open(cesta, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"Smarty: {len(v)} vypredaných hier si ešte pamätáme")


def spracuj(dnes):
    """Stiahne feed, aktualizuje históriu a vráti zoznam produktov pre web."""
    cesta = "data/smarty_hist.json"
    hist = json.load(open(cesta)) if os.path.exists(cesta) else {}
    od30 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=30)).isoformat()
    vsetky = []
    cz = ceny_cz(dnes, od30)
    for x in nacitaj_feed():
        if x["typ"] != "new" or not NA_SKLADE.match(x["sklad"]):
            continue
        z = zarad(x)
        if not z:
            continue
        try:
            n = round(float(x["n"].replace(",", ".")), 2)
        except ValueError:
            continue
        if n <= 0 or not x["url"].startswith("https://www.smarty.sk/"):
            continue
        h = hist.setdefault(x["id"], [])
        if h and h[-1][0] == dnes:
            h[-1][1] = n            # posledná cena dňa
        else:
            h.append([dnes, n])
        hist[x["id"]] = h[-90:]
        pred = [c for d, c in h[:-1] if d >= od30]
        ref = max(pred) if pred else n
        d = round((ref - n) / ref * 100) if ref > n else 0
        cat, p, f = z
        vsetky.append({
            "sid": x["id"], "t": x["t"], "p": p, "f": f, "cat": cat, "s": "Smarty.sk",
            "o": ref if d >= 5 else n, "n": n, "d": d if d >= 5 else 0,
            "min": min(c for _, c in h), "hist": h[-60:], "img": x["img"],
            "url": AFF + urllib.parse.quote(x["url"], safe=""),
        })
        if x["id"] in cz:
            vsetky[-1]["czs"] = cz[x["id"]]

    # zľavnené berieme všetky, ostatné len výber (novšie produkty = vyššie ID)
    zlavy = [v for v in vsetky if v["d"]]
    ostatne = sorted((v for v in vsetky if not v["d"]), key=lambda v: -(int(v["sid"]) if v["sid"].isdigit() else 0))
    pocty, vyber = {}, []
    for v in ostatne:
        kluc = (v["cat"], v["p"] if v["cat"] == "h" else "")
        if pocty.get(kluc, 0) < LIMIT[v["cat"]]:
            pocty[kluc] = pocty.get(kluc, 0) + 1
            vyber.append(v)
    mam = {v["sid"] for v in vyber}
    lacne = {}
    for v in sorted((v for v in ostatne if v["cat"] == "h" and v["sid"] not in mam), key=lambda v: v["n"]):
        if lacne.get(v["p"], 0) < LACNE:
            lacne[v["p"]] = lacne.get(v["p"], 0) + 1
            vyber.append(v)
    zlavy.sort(key=lambda v: -v["d"])

    # históriu vypredaných držíme ešte 90 dní: keď sa vrátia na sklad, minimum ostane pravdivé
    od90 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=90)).isoformat()
    aktivne = {v["sid"] for v in vsetky}
    hist = {k: v for k, v in hist.items() if k in aktivne or v[-1][0] >= od90}
    json.dump(hist, open(cesta, "w"), separators=(",", ":"))
    # katalóg všetkých hier na sklade pre stránky /cena/<nazov>-<sid> na webe
    kat = {v["sid"]: [v["t"], v["p"], v["url"], v["img"], v["n"], v["f"]] + ([v["czs"]["n"], v["czs"]["u"]] if "czs" in v else [])
           for v in vsetky if v["cat"] == "h"}
    vypredane(kat, dnes, od90)
    json.dump({"aktualizovane": dnes, "hry": kat}, open("data/smarty_hry.json", "w"),
              ensure_ascii=False, separators=(",", ":"))
    print(f"Smarty: {len(vsetky)} herných produktov na sklade (z toho {sum(1 for v in vsetky if 'czs' in v)} aj na Smarty.cz), so zľavou {len(zlavy)}, "
          f"na web {len(zlavy) + len(vyber)}, v katalógu hier {len(kat)}")
    return zlavy + vyber
