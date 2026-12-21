"""Windows a Office kľúče (Dognet): Real-soft.sk pre skrbloot.sk, Ronsoft.cz pre skrbloot.cz.

Feedy sú Google formát (WooCommerce). Na stránku /windows-office-kluc ide výber:
Windows 10/11, Office 2019/2021/2024/365 a balíčky Office + Windows. Ceny Ronsoft.cz
ostávajú v Kč (web ich ukazuje presne), Real-soft.sk v €. Výstup: data/softver.json.
"""
import json, re, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; +https://skrbloot.sk)"}
G = "{http://base.google.com/ns/1.0}"
OBCHODY = [  # loc, obchod, feed, Dognet kanál (Skrbloot / Skrbloot CZ), mena
    ("sk", "Real-soft.sk", "https://real-soft.sk/wp-content/uploads/woo-feed/google/xml/dognet.xml", "HS3IAPRo", "EUR"),
    ("cz", "Ronsoft.cz", "https://ronsoft.cz/wp-content/uploads/woo-feed/google/xml/nakupovani.xml", "wXrFhAe3", "CZK"),
]
NIE = re.compile(r"server|\bcal\b|rds|visio|project|mac|macos|photoshop|acrobat|illustrator|indesign|lightroom|premiere|"
                 r"corel|autodesk|autocad|acronis|eset|antivir|exchange|sql", re.I)
WIN = re.compile(r"windows\s*(10|11)\s*(home|pro)", re.I)
OFF = re.compile(r"office\b[^+|]*?(2019|2021|2024|365)", re.I)


def druh(t):
    w, o = WIN.search(t), OFF.search(t)
    if NIE.search(t) or not (w or o):
        return None
    if w and o:
        return "balik"
    if "+" in t:          # iné balíčky (napr. Windows + niečo) vynecháme
        return None
    return "win" if w else "office"


def rodina(t):
    w, o = WIN.search(t), OFF.search(t)
    return " + ".join(x for x in [f"windows {w.group(1)} {w.group(2).lower()}" if w else "",
                                    f"office {o.group(1)}" if o else ""] if x)


def cena(s):
    m = re.search(r"([\d.,]+)", s or "")
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return None


def nacitaj(feed):
    req = urllib.request.Request(feed, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        root = ET.parse(r).getroot()
    for it in root.iter("item"):
        g = lambda t: (it.findtext(G + t) or it.findtext(t) or "").strip()
        yield {"id": g("id"), "t": g("title"), "url": g("link"), "img": g("image_link"),
               "o": cena(g("price")), "n": cena(g("sale_price")) or cena(g("price")), "sklad": g("availability")}


def spracuj(dnes):
    out = []
    for loc, obchod, feed, chid, mena in OBCHODY:
        try:
            videne, kusy = {}, []
            for x in nacitaj(feed):
                if x["sklad"].replace(" ", "_") != "in_stock" or not x["n"] or not x["url"]:
                    continue
                dr = druh(x["t"])
                if not dr:
                    continue
                if re.search(r"\d+\s*ks\b", x["t"], re.I):   # balenia pre firmy (5 ks, 10 ks) vynecháme
                    continue
                o = x["o"] if x["o"] and x["o"] > x["n"] else x["n"]
                d = round((o - x["n"]) / o * 100) if o > x["n"] else 0
                t = re.sub(r"\s+", " ", x["t"]).strip()
                t = re.sub(r"\s+[–—-]\s+(?!pre Windows).*$", "", t).replace(" – ", " ")   # marketingové dovetky ("– dokumenty") preč
                kluc = rodina(t)   # z rovnakej licencie (napr. Windows 11 Pro) necháme len najlacnejšiu ponuku
                if kluc in videne and videne[kluc]["n"] <= x["n"]:
                    continue
                v = {"sid": f"{loc}{x['id']}", "t": t, "druh": dr, "s": obchod, "loc": loc, "mena": mena,
                     "n": x["n"], "o": o, "d": d if d >= 5 else 0, "img": x["img"],
                     "url": f"https://go.dognet.com/?chid={chid}&d1=web-softver&url=" + urllib.parse.quote(x["url"], safe="")}
                videne[kluc] = v
            kusy = sorted(videne.values(), key=lambda v: ({"win": 0, "office": 1, "balik": 2}[v["druh"]], v["n"]))
            out += kusy[:60]
            print(f"  Softvér {obchod}: {len(kusy)} ponúk (Windows {sum(v['druh'] == 'win' for v in kusy)}, "
                  f"Office {sum(v['druh'] == 'office' for v in kusy)}, balíčky {sum(v['druh'] == 'balik' for v in kusy)})")
        except Exception as e:
            print(f"  ! Softvér {obchod}:", e)
    if out:
        json.dump({"aktualizovane": dnes, "produkty": out}, open("data/softver.json", "w"),
                  ensure_ascii=False, separators=(",", ":"))
    return out
