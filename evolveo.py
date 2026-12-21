"""eshop.EVOLVEO.sk (eHUB) - herné príslušenstvo (gamepady, myši, skrinky, nabíjačky ovládačov), len pre skrbloot.sk.

Feed je Google formát. Berieme kategóriu "PC komponenty a herné príslušenstvo" a herné slová v názve.
Zľavu počítame z price/sale_price, históriu si držíme v data/evolveo_hist.json ako pri ostatných obchodoch.
"""
import json, os, re, datetime, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

FEED = "https://feeds.mergado.com/evolveo-sk-evolveo-google-nakupy-sk-ehub-affiliate-943f60c3b769f4e6193d0f07b53a143b.xml"
AFF = "https://ehub.cz/system/scripts/click.php?a_aid=1ea9c589&a_bid=35b8fc62&desturl="
UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; +https://skrbloot.sk)"}
G = "{http://base.google.com/ns/1.0}"
HIST = "data/evolveo_hist.json"
HERNE = re.compile(r"gam|hern|ps5|ps4|playstation|xbox|switch|ovláda|joystick|volant", re.I)


def cena(s):
    m = re.search(r"([\d.,]+)", s or "")
    return float(m.group(1).replace(",", ".")) if m else None


def spracuj(dnes):
    from smarty import platforma
    hist = json.load(open(HIST)) if os.path.exists(HIST) else {}
    od30 = (datetime.date.fromisoformat(dnes) - datetime.timedelta(days=30)).isoformat()
    req = urllib.request.Request(FEED, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        root = ET.parse(r).getroot()
    out = []
    for it in root.iter("item"):
        g = lambda t: (it.findtext(G + t) or it.findtext(t) or "").strip()
        t, kat, url = g("title"), g("product_type"), g("link")
        if "herné príslušenstvo" not in kat.lower() or not HERNE.search(t):
            continue
        if g("availability").replace(" ", "_") != "in_stock" or not url.startswith("https://eshop.evolveo.sk/"):
            continue
        p0, ps = cena(g("price")), cena(g("sale_price"))
        n = ps or p0
        if not n:
            continue
        sid = "ev" + g("id")[:14]
        h = hist.setdefault(sid, [])
        if h and h[-1][0] == dnes:
            h[-1][1] = n
        else:
            h.append([dnes, n])
        hist[sid] = h[-90:]
        pred = [c for d, c in h[:-1] if d >= od30] + ([p0] if p0 and p0 > n else [])
        ref = max(pred) if pred else n
        d = round((ref - n) / ref * 100) if ref > n else 0
        out.append({"sid": sid, "t": t, "p": platforma(t), "f": "b", "cat": "a", "s": "EVOLVEO.sk", "loc": "sk",
                    "o": ref if d >= 5 else n, "n": n, "d": d if d >= 5 else 0, "min": min(c for _, c in h),
                    "hist": h[-60:], "img": g("image_link"), "url": AFF + urllib.parse.quote(url, safe="")})
    json.dump({k: v for k, v in hist.items() if any(o["sid"] == k for o in out)}, open(HIST, "w"), separators=(",", ":"))
    print(f"  EVOLVEO: {len(out)} herných doplnkov")
    return out
