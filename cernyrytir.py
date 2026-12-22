"""ČernýRytíř.cz cez eHUB - doskové hry, zberateľské karty a doplnky (len pre skrbloot.cz).

Feed (Heureka formát, ~5 000 produktov, ceny v Kč) nemá pôvodnú cenu, preto si ceny
ukladáme do data/cernyrytir_hist.json a zľavu počítame oproti najvyššej cene za 30 dní.
Na web ide kategória "d" (Doskové hry), ceny prepočítané na € (web .cz ich ukáže v Kč).
"""
import json, os, re, datetime, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

FEED = "https://app.dotidot.io/data_feed_exports/11065.xml?token=46f34b9c22744c88"
AFF = "https://ehub.cz/system/scripts/click.php?a_aid=1ea9c589&a_bid=eb29b5d4&desturl="
UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; +https://skrbloot.sk)"}
HIST = "data/cernyrytir_hist.json"
# kategória vo feede -> štítok na webe a koľko kusov najviac (obaly, farby, knihy a komiksy vynecháme)
KATEGORIE = [(re.compile(r"Stolní hry \| Deskové hry"), "Deskovka", 80),
             (re.compile(r"Stolní hry \| Karetní hry|Sběratelství \| Sběratelské karty"), "Karty", 70),
             (re.compile(r"Sběratelství \| Sběratelské modely"), "Figurky", 50)]


def nacitaj():
    req = urllib.request.Request(FEED, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r:
        for _, el in ET.iterparse(r, events=("end",)):
            if el.tag != "SHOPITEM":
                continue
            g = lambda t: (el.findtext(t) or "").strip()
            yield {"id": g("ITEM_ID"), "t": g("PRODUCT") or g("PRODUCTNAME"), "url": g("URL"),
                   "img": g("IMGURL"), "n": g("PRICE_VAT"), "kat": g("CATEGORYTEXT"),
                   "sklad": g("AVAILABILITY"), "dod": g("DELIVERY_DATE")}
            el.clear()


def spracuj(dnes):
    hist = json.load(open(HIST)) if os.path.exists(HIST) else {}
    od30 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=30)).isoformat()
    try:
        from newsletter import kurz_czk
        kurz = kurz_czk()
    except Exception:
        kurz = 24.3
    vsetky = []
    for x in nacitaj():
        if x["sklad"] != "in stock" or not x["url"].startswith("https://cernyrytir.cz/"):
            continue
        try:
            czk = float(x["n"].replace(",", "."))
        except ValueError:
            continue
        if czk < 150:                      # drobnosti vynecháme
            continue
        stitok = next((st for vz, st, _ in KATEGORIE if vz.search(x["kat"])), None)
        if not stitok:
            continue
        n = round(czk / kurz, 2)
        h = hist.setdefault(x["id"], [])
        if h and h[-1][0] == dnes:
            h[-1][1] = n
        else:
            h.append([dnes, n])
        # ceny sú v Kč, do € ich prepočítavame denným kurzom: rozdiel do 0,5 % je len kurz, nie zmena ceny
        for e in h:
            if abs(e[1] - n) <= n * .005:
                e[1] = n
        hist[x["id"]] = h[-90:]
        pred = [c for d, c in h[:-1] if d >= od30]
        ref = max(pred) if pred else n
        d = round((ref - n) / ref * 100) if ref > n else 0
        vsetky.append({
            "sid": "cr" + x["id"][:13], "t": x["t"], "p": stitok, "f": "b", "cat": "d",
            "s": "ČernýRytíř.cz", "loc": "cz", "o": ref if d >= 5 else n, "n": n, "d": d if d >= 5 else 0,
            "min": min(c for _, c in h), "hist": h[-60:], "img": x["img"],
            "url": AFF + urllib.parse.quote(x["url"], safe=""),
        })
    # zľavnené prvé, potom zvyšok v stálom poradí podľa ID (aby sa web nemenil pri každom behu)
    vsetky.sort(key=lambda v: (-v["d"], v["sid"]))
    limit = {st: m for _, st, m in KATEGORIE}
    pocty, vyber = {}, []
    for v in vsetky:
        if pocty.get(v["p"], 0) < limit[v["p"]]:
            pocty[v["p"]] = pocty.get(v["p"], 0) + 1
            vyber.append(v)
    od90 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=90)).isoformat()
    json.dump({k: v for k, v in hist.items() if v and v[-1][0] >= od90}, open(HIST, "w"), separators=(",", ":"))
    print(f"  ČernýRytíř: {len(vsetky)} produktov skladom, na web {len(vyber)}")
    return vyber
