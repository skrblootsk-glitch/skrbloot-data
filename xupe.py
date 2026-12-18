"""Xupe.sk a Xupe.cz cez Dognet - herné príslušenstvo a krabicové hry z XML feedu.

Feed má ~190 000 produktov (hlavne elektronika), preto ho čítame prúdom a berieme
len herné kategórie. Pôvodnú cenu feed nemá, ceny si ukladáme do data/xupe_hist.json
a zľavu počítame oproti najvyššej cene za posledných 30 dní (rovnako ako pri Smarty).
Slovenské produkty idú len na skrbloot.sk, české (prepočítané z Kč na €) len na skrbloot.cz.
"""
import json, os, re, datetime, urllib.request, urllib.parse, zlib

FEEDY = {  # loc -> (feed, Dognet kód reklamného kanála, názov obchodu)
    "sk": ("https://www.xupe.sk/api/v3/feeds/ceec183d-3dce-4b9b-9e2f-37662418396e", "HS3IAPRo", "Xupe.sk"),
    "cz": ("https://www.xupe.cz/api/v3/feeds/1fb49b8d-eb53-45ac-9a42-4554131b03fb", "wXrFhAe3", "Xupe.cz"),
}
UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; +https://skrbloot.sk)"}
HIST = "data/xupe_hist.json"

# (regex kategórie SK|CZ, kategória na webe, platforma alebo None = podľa názvu, len herné značky?)
PRAVIDLA = [
    (r"Videohry -> Gamepad", "a", None, False),
    (r"Videohry -> Volant", "a", None, False),
    (r"Herné stoličky|Herní židle", "a", "PC", False),
    (r"Herné stoly|Herní stoly", "a", "PC", False),
    (r"Hráčsky koberec|Hráčský koberec", "a", "PC", False),
    (r"Herné ovládače -> Joysticky|Herní ovladače -> Joysticky", "a", "PC", False),
    (r"PlayStation -> Príslušenstvo konzoly|PlayStation -> Příslušenství konzole", "a", "PS5", False),
    (r"Hra v krabici (od|pre|pro) Nintend", "h", "Switch", False),
    (r"Hra v krabici (pre|pro) Playstation", "h", None, False),
    (r"Hry v (boxe pre|boxu pro) Xbox", "h", "Xbox", False),
    (r"Periférne zariadenia -> (Myška|Klávesnica|Klávesnica \+ myš|Slúchadlo|Podložka pod myš)$|"
     r"Periferní zařízení -> (Myš|Klávesnice|Klávesnice \+ myš|Sluchátka|Sluchátko|Podložka pod myš)$", "a", "PC", True),
]
HERNE = re.compile(r"gaming|hern[éáýíi]|herní|gamer|razer|hyperx|steelseries|logitech g|corsair|"
                   r"turtle beach|\brog\b|genesis|trust gxt|roccat|redragon|glorious|endorfy|"
                   r"white shark|sharkoon|marvo|asus tuf|msi|playstation|dualsense|xbox|nintendo", re.I)
ZLE = re.compile(r"\b(kryt|puzdro|pouzdro|obal|fólia|folie|sklo|kábel|kabel|adaptér|adaptér|"
                 r"náhradn|polštářek|vankúš|nálepk|samolep)", re.I)
MAX_NA_SKUPINU = 20


def platforma(nazov, cat):
    n = nazov.lower()
    if re.search(r"ps5|dualsense|playstation 5", n):
        return "PS5"
    if re.search(r"ps4|dualshock|playstation 4", n):
        return "PS4"
    if "xbox" in n:
        return "Xbox"
    if re.search(r"switch|nintendo|joy-con", n):
        return "Switch"
    return "PS5" if cat == "h" else "PC"


def _tag(it, t):
    m = re.search(r"<" + t + r">(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</" + t + r">", it, re.S)
    if not m:
        return ""
    return (m.group(1).replace("&amp;", "&").replace("&gt;", ">").replace("&lt;", "<")
            .replace("&quot;", '"').replace("&#39;", "'").strip())


def nacitaj(url):
    """Prúdom prejde feed a vráti herné produkty (len základné polia)."""
    req = urllib.request.Request(url, headers={**UA, "Accept-Encoding": "gzip"})
    out = []
    with urllib.request.urlopen(req, timeout=300) as r:
        gz = r.headers.get("Content-Encoding") == "gzip"
        dec = zlib.decompressobj(16 + zlib.MAX_WBITS) if gz else None
        buf = ""
        while True:
            kus = r.read(1 << 20)
            if not kus:
                break
            buf += (dec.decompress(kus) if gz else kus).decode("utf-8", "replace")
            casti = buf.split("</product>")
            buf = casti.pop()
            for it in casti:
                kat = _tag(it, "Category")
                for vzor, cat, plat, len_herne in PRAVIDLA:
                    if re.search(vzor, kat):
                        break
                else:
                    continue
                nazov = _tag(it, "Name")
                if (len_herne and not HERNE.search(nazov)) or ZLE.search(nazov) or _tag(it, "Adult") == "1":
                    continue
                try:
                    cena = float(_tag(it, "Price"))
                except ValueError:
                    continue
                out.append({"id": _tag(it, "Identifier"), "t": nazov, "cat": cat,
                            "p": plat or platforma(nazov, cat), "n": cena,
                            "img": _tag(it, "ImageUrl"), "url": _tag(it, "ProductUrl"),
                            "znacka": bool(HERNE.search(nazov))})
    return out


def spracuj(dnes):
    """Vráti produkty pre web (formát ako shop.json) zo slovenského aj českého Xupe."""
    hist = json.load(open(HIST)) if os.path.exists(HIST) else {}
    od30 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=30)).isoformat()
    try:
        from newsletter import kurz_czk
        kurz = kurz_czk()
    except Exception:
        kurz = 24.3
    vysledok = []
    for loc, (feed, chid, obchod) in FEEDY.items():
        try:
            produkty = nacitaj(feed)
        except Exception as e:
            print(f"  ! Xupe {loc}:", e)
            continue
        print(f"  Xupe {loc}: herných produktov {len(produkty)}")
        vsetky = []
        for x in produkty:
            n = round(x["n"] / kurz, 2) if loc == "cz" else round(x["n"], 2)
            if n <= 0 or (x["cat"] == "a" and n < 10):      # lacné drobnosti nechceme
                continue
            k = f"{loc}:{x['id']}"
            h = hist.setdefault(k, [])
            if h and h[-1][0] == dnes:
                h[-1][1] = n
            else:
                h.append([dnes, n])
            hist[k] = h[-90:]
            pred = [c for d, c in h[:-1] if d >= od30]
            ref = max(pred) if pred else n
            d = round((ref - n) / ref * 100) if ref > n else 0
            # Xupe býva drahší ako iné obchody - na web ide produkt, len keď reálne zlacnel aspoň o 10 %
            if d < 10:
                continue
            vsetky.append({
                "sid": "xu" + loc + x["id"][:13], "t": x["t"], "p": x["p"], "f": "b", "cat": x["cat"],
                "s": obchod, "loc": loc, "o": ref if d >= 5 else n, "n": n, "d": d if d >= 5 else 0,
                "min": min(c for _, c in h), "hist": h[-60:], "img": x["img"],
                "url": f"https://go.dognet.com/?chid={chid}&d1=web&url=" + urllib.parse.quote(x["url"], safe=""),
                "_skore": (d >= 5) * 100 + x["znacka"] * 10,
            })
        # z každej skupiny (kategória + platforma) najviac MAX_NA_SKUPINU: zľavnené a známe značky prvé
        vsetky.sort(key=lambda v: (-v["_skore"], v["sid"]))
        pocty = {}
        for v in vsetky:
            sk = (v["cat"], v["p"])
            if pocty.get(sk, 0) >= MAX_NA_SKUPINU:
                continue
            pocty[sk] = pocty.get(sk, 0) + 1
            v.pop("_skore")
            vysledok.append(v)
    # históriu držíme len pre produkty, ktoré sme videli za posledných 90 dní
    od90 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=90)).isoformat()
    hist = {k: v for k, v in hist.items() if v and v[-1][0] >= od90}
    json.dump(hist, open(HIST, "w"), separators=(",", ":"))
    print(f"  Xupe spolu na web: {len(vysledok)}")
    return vysledok
