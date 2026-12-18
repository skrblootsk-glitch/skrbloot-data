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
    vysledok, buf, n = {}, "", 0
    while True:
        kus = proc.stdout.read(1 << 20)
        if not kus:
            break
        buf += kus.decode("utf-8", "replace")
        casti = buf.split("</item>")
        buf = casti.pop()
        for it in casti:
            n += 1
            r = spracuj_polozku(it)
            if not r or r[0] not in chcem:
                continue
            sid, cena, cesta, nazov, typ = r
            if sid not in vysledok or cena < vysledok[sid][0]:
                vysledok[sid] = [cena, cesta, nazov[:90], typ]
    if proc.wait() != 0 or n < 10000:
        sys.exit(f"Feed sa nepodarilo stiahnuť celý (položiek {n}) - kinguin.json nemením.")
    print(f"Položiek vo feede: {n}, hier s cenou: {len(vysledok)}")
    json.dump({"aktualizovane": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
               "hry": vysledok}, open(VYSTUP, "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
