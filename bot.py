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
    "max_strany": 4,          # 4 × 100 výsledkov zo Steamu
    "discord_max": 8,         # max. nových zliav na Discord za jedno spustenie
}
UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; +https://skrbloot.netlify.app)",
      "Accept-Language": "sk,en;q=0.8"}
TERAZ = datetime.datetime.now(datetime.timezone.utc)
DNES = TERAZ.date().isoformat()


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
    vysledky = []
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
            nazov = re.search(r'<span class="title">(.*?)</span>', r, re.S)
            pct = re.search(r'class="discount_pct"[^>]*>\s*-?(\d+)%', r)
            orig = re.search(r'class="discount_original_price"[^>]*>(.*?)</div>', r, re.S)
            fin = re.search(r'class="discount_final_price[^"]*"[^>]*>(.*?)</div>', r, re.S)
            rec = re.search(r'data-tooltip-html="[^"]*?(\d+)% of the ([\d,\.]+) user reviews', r)
            if not (nazov and pct and orig and fin):
                continue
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
                    "url": f"https://store.epicgames.com/p/{slug}" if slug else "https://store.epicgames.com/free-games",
                })
    return vystup


def main():
    os.makedirs("data", exist_ok=True)
    historia = json.load(open("data/history.json")) if os.path.exists("data/history.json") else {}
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

    deals, zamietnute = [], 0
    for x in vsetky:
        if not (x["o"] and x["n"]) or x["n"] <= 0:
            zamietnute += 1; continue
        if x["d"] < PRAVIDLA["min_zlava"] or x["rev_n"] < PRAVIDLA["min_recenzii"] or x["rev_pct"] < PRAVIDLA["min_hodnotenie"]:
            zamietnute += 1; continue
        k = str(x["appid"])
        h = historia.setdefault(k, [])
        if not h or h[-1][0] != DNES:
            h.append([DNES, x["n"]])
        else:
            h[-1][1] = min(h[-1][1], x["n"])
        historia[k] = h[-200:]
        x.update({
            "p": "PC", "s": "Steam", "f": "k", "cat": "h",
            "cz": x["appid"] in cz,
            "min": min(c for _, c in historia[k]),
            "hist": historia[k][-60:],
            "img": f"https://cdn.akamai.steamstatic.com/steam/apps/{x['appid']}/header.jpg",
            "url": f"https://store.steampowered.com/app/{x['appid']}/",
        })
        deals.append(x)

    # najprv hity: veľká zľava × obľúbenosť
    deals.sort(key=lambda d: (-(d["d"] * min(d["rev_n"], 200000) ** 0.25)))
    deals = deals[:150]

    try:
        free = epic_zadarmo()
    except Exception as e:
        print("  ! Epic sa nepodaril:", e)
        free = json.load(open("data/free.json"))["hry"] if os.path.exists("data/free.json") else []

    json.dump({"aktualizovane": TERAZ.isoformat(timespec="minutes"), "zlavy": deals},
              open("data/deals.json", "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"aktualizovane": TERAZ.isoformat(timespec="minutes"), "hry": free},
              open("data/free.json", "w"), ensure_ascii=False, indent=1)
    json.dump(historia, open("data/history.json", "w"), separators=(",", ":"))

    nove = [d for d in deals if d["appid"] not in stare and (d["d"] >= 60 or (d["n"] <= d["min"] and len(d["hist"]) >= 7))]
    hook = os.environ.get("DISCORD_WEBHOOK")
    for d in nove[:PRAVIDLA["discord_max"]]:
        text = (f"**{d['t']}** za **{d['n']:.2f} €** (−{d['d']} %) na Steame"
                + (" · historické minimum!" if d["n"] <= d["min"] and len(d["hist"]) >= 7 else "")
                + (" · CZ" if d["cz"] else "") + f"\n{d['url']}")
        if hook and stare:   # pri úplne prvom spustení Discord nespamujeme
            req = urllib.request.Request(hook, json.dumps({"content": text, "username": "Skrbloot"}).encode(),
                                         {"Content-Type": "application/json", **UA})
            try:
                urllib.request.urlopen(req, timeout=20); time.sleep(1)
            except Exception as e:
                print("  ! Discord:", e)
        else:
            print("[Discord – len výpis]", text.replace("\n", "  "))

    print(f"\nHotovo: {len(deals)} zliav na web, zamietnutých {zamietnute}, "
          f"hry v češtine {sum(d['cz'] for d in deals)}, zadarmo {len(free)}, nových {len(nove)}.")


if __name__ == "__main__":
    main()
