"""Stráženie ceny: ľudia si na webe nastavia hru a cieľovú cenu (atribút STRAZ_ID v Brevo).
Bot každé spustenie skontroluje aktuálne ceny na Steame (SK) aj na Kinguine a keď lacnejšia z nich klesne na cieľ, pošle e-mail
a stráženie danej hry u daného človeka zmaže."""
import json, html, os, urllib.request, urllib.parse, time
from newsletter import volaj, eur, kc, ZOZNAM, ZOZNAM_CZ, ODOSIELATEL

UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; skrbloot.sk)"}


def kontakty():
    """Kontakty zo slovenského aj českého zoznamu, každý s jazykom (sk/cs). E-mail je len raz."""
    vsetky, videne = [], set()
    zoznamy = [(ZOZNAM, "sk"), (ZOZNAM_CZ, "cs")]
    # ľudia, ktorí chcú len stráženie bez týždenných úlovkov (zoznamy vytvára web pri prvom použití)
    try:
        mena = {x.get("name"): x.get("id") for x in volaj("/contacts/lists?limit=50&offset=0").get("lists", [])}
        for nazov, jazyk in (("Skrbloot - len stráženie ceny SK", "sk"), ("Skrbloot - len stráženie ceny CZ", "cs")):
            if mena.get(nazov):
                zoznamy.append((mena[nazov], jazyk))
    except Exception as e:
        print("Stráženie: zoznamy 'len stráženie' nejde načítať:", e)
    for zoznam, jazyk in zoznamy:
        offset = 0
        while True:
            try:
                r = volaj(f"/contacts/lists/{zoznam}/contacts?limit=500&offset={offset}")
            except Exception as e:
                print(f"Stráženie: zoznam {zoznam} nejde načítať:", e); break
            k = r.get("contacts", [])
            for x in k:
                if x.get("email") not in videne:
                    videne.add(x.get("email")); x["_jazyk"] = jazyk; vsetky.append(x)
            if len(k) < 500:
                break
            offset += 500
    return vsetky


def ceny_steam(appids):
    """appid -> (cena, nazov). Steam vracia viac hier naraz len s filtrom price_overview, názov zvlášť."""
    out, ids = {}, list(appids)
    for i in range(0, len(ids), 50):
        kus = ids[i:i + 50]
        url = ("https://store.steampowered.com/api/appdetails?filters=price_overview&cc=sk&appids="
               + ",".join(kus))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                data = json.load(r)
        except Exception as e:
            print("Steam ceny chyba:", e); continue
        for a in kus:
            po = ((data.get(a) or {}).get("data") or {})
            po = po.get("price_overview") if isinstance(po, dict) else None
            if po:
                out[a] = [po["final"] / 100, po["initial"] / 100]
        time.sleep(1.5)
    return out


def ceny_kinguin():
    """appid -> [cena s poplatkom, "id/slug", názov, typ] z dát, ktoré pripravil kinguin.py."""
    try:
        return {a: k for a, k in json.load(open("data/kinguin.json", encoding="utf-8")).get("hry", {}).items()
                if len(k) < 4 or k[3] != "g"}      # len kľúče, nie Steam darčeky
    except Exception as e:
        print("Kinguin ceny pre stráženie:", e); return {}


def nazov(appid):
    try:
        url = f"https://store.steampowered.com/api/appdetails?appids={appid}&cc=sk&l=slovak"
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return json.load(r)[appid]["data"]["name"]
    except Exception:
        return "Tvoja hra"


TEXTY = {
    "sk": {"nadpis": "Skrbloot ulovil tvoju hru! 🎯", "strazil": "Strážil som <b>{m}</b> a cena klesla pod tvojich {c}.",
           "tlacidlo": "Pozrieť na Steame", "tlkg": "Pozrieť na Kinguine", "kg": "Najlacnejšie je teraz na Kinguine (cena je aj s poplatkom). Na Steame stojí {c}.", "web": "https://skrbloot.sk", "webt": "skrbloot.sk",
           "pata": "Zľavy sa rýchlo menia, cena platí v čase odoslania. Stráženie tejto hry som teraz vypol.\nAk ju chceš strážiť znova, nastav si ju na", "predmet": "🎯 {m} je za {c}"},
    "cs": {"nadpis": "Skrbloot ulovil tvou hru! 🎯", "strazil": "Hlídal jsem <b>{m}</b> a cena klesla pod tvých {c}.",
           "tlacidlo": "Mrknout na Steam", "tlkg": "Mrknout na Kinguin", "kg": "Nejlevnější je teď na Kinguinu (cena je i s poplatkem). Na Steamu stojí {c}.", "web": "https://skrbloot.cz", "webt": "skrbloot.cz",
           "pata": "Slevy se rychle mění, cena platí v době odeslání. Hlídání této hry jsem teď vypnul.\nPokud ji chceš hlídat znovu, nastav si ji na", "predmet": "🎯 {m} je za {c}"},
}


def mail(email, appid, meno, cena, povodna, ciel, jazyk="sk", kg=None, steam=0):
    L = TEXTY.get(jazyk, TEXTY["sk"])
    url = f"https://store.steampowered.com/app/{appid}/"
    if kg:
        url = f"https://www.kinguin.net/category/{kg[1]}?r=x8mammnuu0q1j&data1=mail-straz&data2={appid}"
    img = f"https://cdn.akamai.steamstatic.com/steam/apps/{appid}/header.jpg"
    m = html.escape(meno)
    zlava = f" (−{round(100 - cena / povodna * 100)} %)" if povodna > cena else ""
    # Česko: cieľovú cenu zadávajú na webe v Kč (ukladá sa v €), v e-maile ukážeme Kč a v zátvorke €, ktoré účtuje Steam
    cena_t = (lambda x: f"{kc(x)} ({eur(x)})") if jazyk == "cs" else eur
    telo = f'''<div style="font-family:Arial,sans-serif;max-width:560px;margin:0 auto;color:#16140f">
<h2 style="margin:0 0 6px">{L["nadpis"]}</h2>
<p style="margin:0 0 14px">{L["strazil"].format(m=m, c=cena_t(ciel))}</p>
<a href="{url}"><img src="{img}" alt="{m}" width="460" style="width:100%;max-width:460px;border-radius:10px;border:2px solid #16140f"></a>
<p style="font-size:22px;margin:14px 0"><b>{cena_t(cena)}</b><span style="color:#8a8270">{zlava}</span></p>
{f'<p style="margin:0 0 14px">{L["kg"].format(c=cena_t(steam))}</p>' if kg else ""}<p><a href="{url}" style="background:#e3261b;color:#fff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:bold">{L["tlkg"] if kg else L["tlacidlo"]}</a></p>
<p style="font-size:13px;color:#8a8270;margin-top:22px">{L["pata"]} <a href="{L["web"]}">{L["webt"]}</a>.</p></div>'''
    volaj("/smtp/email", {"sender": ODOSIELATEL, "replyTo": {"email": "skrbloot.sk@gmail.com"},
                          "to": [{"email": email}], "subject": L["predmet"].format(m=meno, c=cena_t(cena)),
                          "htmlContent": telo, "tags": ["straz"]}, "POST")


def spusti():
    ludia = []
    for k in kontakty():
        s = (k.get("attributes") or {}).get("STRAZ_ID")
        if s and not k.get("emailBlacklisted"):
            p = {}
            for x in str(s).split(";"):
                a, _, c = x.partition(":")
                try:
                    p[a] = float(c)
                except ValueError:
                    pass
            if p:
                ludia.append((k["email"], p, k.get("_jazyk", "sk")))
    if not ludia:
        print("Stráženie: nikto nič nestráži."); return
    ceny = ceny_steam({a for _, p, _j in ludia for a in p})
    kgv = ceny_kinguin()
    from bot import kg_ok
    poslane, mena = 0, {}
    for email, p, jazyk in ludia:
        zmena = False
        for a, ciel in list(p.items()):
            if a not in ceny or ceny[a][0] <= 0:
                continue
            k = kgv.get(a)
            lac = k if k and 0 < k[0] < ceny[a][0] - .005 else None
            if min(ceny[a][0], lac[0] if lac else 9e9) <= ciel:
                if a not in mena:
                    mena[a] = nazov(a)
                if lac and not kg_ok(mena[a], lac[2]):      # iný produkt než hra: počíta sa len Steam
                    lac = None
                    if ceny[a][0] > ciel:
                        continue
                try:
                    mail(email, a, mena[a], lac[0] if lac else ceny[a][0], ceny[a][1], ciel, jazyk, lac, ceny[a][0])
                    del p[a]; zmena = True; poslane += 1
                except Exception as e:
                    print("Stráženie mail chyba:", e)
        if zmena:
            volaj(f"/contacts/{urllib.parse.quote(email)}",
                  {"attributes": {"STRAZ_ID": ";".join(f"{a}:{c}" for a, c in p.items())}}, "PUT")
    print(f"Stráženie: {len(ludia)} ľudí, {len(ceny)} hier, poslaných upozornení {poslane}.")
