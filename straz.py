"""Stráženie ceny: ľudia si na webe nastavia hru a cieľovú cenu (atribút STRAZ_ID v Brevo).
Bot každé spustenie skontroluje aktuálne ceny na Steame (SK) a keď cena klesne na cieľ, pošle e-mail
a stráženie danej hry u daného človeka zmaže."""
import json, html, urllib.request, urllib.parse, time
from newsletter import volaj, eur, ZOZNAM, ODOSIELATEL

UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; skrbloot.sk)"}


def kontakty():
    vsetky, offset = [], 0
    while True:
        r = volaj(f"/contacts/lists/{ZOZNAM}/contacts?limit=500&offset={offset}")
        k = r.get("contacts", [])
        vsetky += k
        if len(k) < 500:
            return vsetky
        offset += 500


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


def nazov(appid):
    try:
        url = f"https://store.steampowered.com/api/appdetails?appids={appid}&cc=sk&l=slovak"
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return json.load(r)[appid]["data"]["name"]
    except Exception:
        return "Tvoja hra"


def mail(email, appid, meno, cena, povodna, ciel):
    url = f"https://store.steampowered.com/app/{appid}/"
    img = f"https://cdn.akamai.steamstatic.com/steam/apps/{appid}/header.jpg"
    m = html.escape(meno)
    zlava = f" (−{round(100 - cena / povodna * 100)} %)" if povodna > cena else ""
    telo = f'''<div style="font-family:Arial,sans-serif;max-width:560px;margin:0 auto;color:#16140f">
<h2 style="margin:0 0 6px">Skrbloot ulovil tvoju hru! 🎯</h2>
<p style="margin:0 0 14px">Strážil som <b>{m}</b> a cena klesla pod tvojich {eur(ciel)}.</p>
<a href="{url}"><img src="{img}" alt="{m}" width="460" style="width:100%;max-width:460px;border-radius:10px;border:2px solid #16140f"></a>
<p style="font-size:22px;margin:14px 0"><b>{eur(cena)}</b><span style="color:#8a8270">{zlava}</span></p>
<p><a href="{url}" style="background:#e3261b;color:#fff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:bold">Pozrieť na Steame</a></p>
<p style="font-size:13px;color:#8a8270;margin-top:22px">Zľavy sa rýchlo menia, cena platí v čase odoslania. Stráženie tejto hry som teraz vypol –
ak ju chceš strážiť znova, nastav si ju na <a href="https://skrbloot.sk">skrbloot.sk</a>.</p></div>'''
    volaj("/smtp/email", {"sender": ODOSIELATEL, "replyTo": {"email": "skrbloot.sk@gmail.com"},
                          "to": [{"email": email}], "subject": f"🎯 {meno} je za {eur(cena)}",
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
                ludia.append((k["email"], p))
    if not ludia:
        print("Stráženie: nikto nič nestráži."); return
    ceny = ceny_steam({a for _, p in ludia for a in p})
    poslane, mena = 0, {}
    for email, p in ludia:
        zmena = False
        for a, ciel in list(p.items()):
            if a in ceny and 0 < ceny[a][0] <= ciel:
                if a not in mena:
                    mena[a] = nazov(a)
                try:
                    mail(email, a, mena[a], ceny[a][0], ceny[a][1], ciel)
                    del p[a]; zmena = True; poslane += 1
                except Exception as e:
                    print("Stráženie mail chyba:", e)
        if zmena:
            volaj(f"/contacts/{urllib.parse.quote(email)}",
                  {"attributes": {"STRAZ_ID": ";".join(f"{a}:{c}" for a, c in p.items())}}, "PUT")
    print(f"Stráženie: {len(ludia)} ľudí, {len(ceny)} hier, poslaných upozornení {poslane}.")
