"""Týždenný e-mail so zľavami cez Brevo (zoznam „Skrbloot odberatelia“).

Volá ho bot.py raz týždenne. Potrebuje secret BREVO_API_KEY.
E-mail obsahuje {{ unsubscribe }} – Brevo doň vloží odkaz na odhlásenie.
"""
import json, os, html, datetime, urllib.request

API = "https://api.brevo.com/v3"
ZOZNAM = int(os.environ.get("BREVO_LIST_ID", "3"))
ODOSIELATEL = {"name": "Skrbloot", "email": os.environ.get("BREVO_SENDER", "novinky@skrbloot.sk")}
NUDA = ("podložk", "kľúčenk", "náhodn", "booster", "chinese", "japanese", "hrnček", "tričko")


def volaj(cesta, data=None, metoda=None):
    req = urllib.request.Request(API + cesta, json.dumps(data).encode() if data is not None else None,
                                 {"api-key": os.environ["BREVO_API_KEY"], "Content-Type": "application/json",
                                  "Accept": "application/json"}, method=metoda)
    with urllib.request.urlopen(req, timeout=30) as r:
        telo = r.read()
        return json.loads(telo) if telo else {}


def eur(x):
    return f"{x:.2f}".replace(".", ",") + " €"


def karta(t, img, url, cena, stara, pozn):
    stara_html = f'<span style="color:#8a8270;text-decoration:line-through;margin-left:8px">{stara}</span>' if stara else ""
    return f'''<tr><td style="padding:10px 0">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#fffdf6;border:2px solid #16140f;border-radius:12px">
<tr><td width="150" style="padding:10px"><a href="{url}"><img src="{img}" width="140" alt="" style="display:block;border-radius:8px;max-width:140px"></a></td>
<td style="padding:10px;font-family:Arial,sans-serif;color:#16140f">
<div style="font-size:16px;font-weight:bold;margin-bottom:4px">{html.escape(t)}</div>
<div style="font-size:13px;color:#5f5848;margin-bottom:6px">{pozn}</div>
<div><span style="font-size:20px;font-weight:bold">{cena}</span>{stara_html}</div>
<a href="{url}" style="display:inline-block;margin-top:8px;background:#16140f;color:#ffd400;text-decoration:none;font-weight:bold;padding:8px 14px;border-radius:8px;font-size:14px">Pozrieť ponuku</a>
</td></tr></table></td></tr>'''


def zostav(deals, obchod, free, dnes):
    pop = sorted([g for g in deals if g.get("rev_n", 0) >= 5000], key=lambda g: -g["d"])
    steam = pop[:6]
    dar = [v for v in obchod if 15 <= v["n"] <= 120 and not any(s in v["t"].lower() for s in NUDA)]
    dar.sort(key=lambda v: (-v.get("d", 0), v["cat"]))
    videne, darceky = set(), []
    for v in dar:
        k = " ".join(v["t"].lower().split()[:3])
        if k not in videne and len(darceky) < 4:
            videne.add(k)
            darceky.append(v)
    riadky = []
    if free:
        riadky.append('<tr><td style="font-family:Arial,sans-serif;font-size:20px;font-weight:bold;padding:18px 0 4px">🎁 Teraz zadarmo</td></tr>')
        for f in free:
            if f.get("do"):
                do = datetime.date.fromisoformat(f["do"])
                kedy = f"stihni do {do.day}. {do.month}."
            else:
                kedy = "kým akcia trvá"
            riadky.append(f'<tr><td style="font-family:Arial,sans-serif;padding:4px 0"><a href="{f["url"]}" style="color:#16140f;font-weight:bold">{html.escape(f["t"])}</a> na {html.escape(f["kde"])}, {kedy}</td></tr>')
    riadky.append('<tr><td style="font-family:Arial,sans-serif;font-size:20px;font-weight:bold;padding:18px 0 4px">🔥 Najväčšie zľavy na Steame</td></tr>')
    for g in steam:
        pozn = f"PC · Steam · −{g['d']} %" + (" · v češtine" if g.get("cz") else "")
        riadky.append(karta(g["t"], g["img"], g.get("web") or g["url"], eur(g["n"]), eur(g["o"]), pozn))
    if darceky:
        riadky.append('<tr><td style="font-family:Arial,sans-serif;font-size:20px;font-weight:bold;padding:18px 0 4px">🎮 Tipy pre hráčov zo Smarty.sk</td></tr>')
        for v in darceky:
            druh = {"h": f"Hra pre {v['p']}", "a": "Príslušenstvo", "m": "Merch"}.get(v["cat"], "")
            pozn = druh + (f" · −{v['d']} %" if v.get("d") else " · skladom")
            riadky.append(karta(v["t"], v["img"], v["url"], eur(v["n"]), eur(v["o"]) if v.get("d") else "", pozn))
    obsah = "\n".join(riadky)
    return f'''<!DOCTYPE html><html><body style="margin:0;background:#f3ecd2">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f3ecd2"><tr><td align="center" style="padding:20px 10px">
<table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%">
<tr><td style="background:#ffd400;border:3px solid #16140f;border-radius:14px;padding:18px;font-family:Arial,sans-serif;color:#16140f">
<div style="font-size:26px;font-weight:bold">Skrb<span style="color:#e3261b">loot</span> · úlovky týždňa</div>
<div style="font-size:15px;margin-top:6px">Ahoj! Tu je to najlepšie, čo som tento týždeň vyhrabal. Ceny k {dnes.day}. {dnes.month}. {dnes.year}, môžu sa zmeniť.</div>
</td></tr>
{obsah}
<tr><td style="padding:20px 0;font-family:Arial,sans-serif;text-align:center">
<a href="https://skrbloot.sk" style="display:inline-block;background:#e3261b;color:#fff;text-decoration:none;font-weight:bold;padding:12px 22px;border-radius:10px">Všetky zľavy na skrbloot.sk</a>
<a href="https://discord.gg/djXUZbKMx" style="display:inline-block;margin-left:8px;background:#5865F2;color:#fff;text-decoration:none;font-weight:bold;padding:12px 22px;border-radius:10px">Náš Discord</a>
</td></tr>
<tr><td style="font-family:Arial,sans-serif;font-size:12px;color:#5f5848;text-align:center;padding-bottom:20px">
Niektoré odkazy sú partnerské: keď cez ne nakúpiš, obchod nám dá malú províziu, cenu ti to nezvyšuje.<br>
Tento e-mail ti chodí, lebo si sa prihlásil na skrbloot.sk. <a href="{{{{ unsubscribe }}}}" style="color:#5f5848">Odhlásiť sa</a>
</td></tr></table></td></tr></table></body></html>'''


def posli_tyzdenny(deals, obchod, free, dnes):
    """Vytvorí kampaň a hneď ju odošle. Vráti True, ak sa podarilo (alebo nebolo komu)."""
    zoz = volaj(f"/contacts/lists/{ZOZNAM}")
    if not zoz.get("uniqueSubscribers", zoz.get("totalSubscribers", 0)):
        print("Newsletter: zatiaľ žiadni odberatelia, nič neposielam.")
        return True
    hlavna = max(deals, key=lambda g: g["d"]) if deals else None
    predmet = (f"🔥 {hlavna['t']} za {eur(hlavna['n'])} a ďalšie úlovky týždňa" if hlavna
               else "Úlovky týždňa od Skrbloota")
    kamp = volaj("/emailCampaigns", {
        "name": f"Úlovky týždňa {dnes.isoformat()}", "subject": predmet[:150], "sender": ODOSIELATEL, "replyTo": "skrbloot.sk@gmail.com",
        "htmlContent": zostav(deals, obchod, free, dnes), "recipients": {"listIds": [ZOZNAM]},
        "inlineImageActivation": False,
    })
    volaj(f"/emailCampaigns/{kamp['id']}/sendNow", {}, "POST")
    print("Newsletter odoslaný, kampaň", kamp["id"])
    return True
