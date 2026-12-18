"""Týždenný e-mail so zľavami cez Brevo (zoznam „Skrbloot odberatelia“).

Volá ho bot.py raz týždenne. Potrebuje secret BREVO_API_KEY.
E-mail obsahuje {{ unsubscribe }} – Brevo doň vloží odkaz na odhlásenie.
"""
import json, os, html, datetime, urllib.request

API = "https://api.brevo.com/v3"
ZOZNAM = int(os.environ.get("BREVO_LIST_ID", "3"))
ZOZNAM_CZ = int(os.environ.get("BREVO_LIST_ID_CZ", "4"))   # odberatelia zo skrbloot.cz (český e-mail, ceny v Kč)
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


_KURZ = []


def kurz_czk():
    """Kurz EUR/CZK z ČNB (rovnako ako web skrbloot.cz), pri chybe 24,3."""
    if not _KURZ:
        k = 24.3
        try:
            url = "https://www.cnb.cz/cs/financni-trhy/devizovy-trh/kurzy-devizoveho-trhu/kurzy-devizoveho-trhu/denni_kurz.txt"
            with urllib.request.urlopen(url, timeout=15) as r:
                for riadok in r.read().decode("utf-8", "replace").splitlines():
                    p = riadok.split("|")
                    if len(p) == 5 and p[3] == "EUR":
                        k = float(p[4].replace(",", ".")) / float(p[2])
        except Exception as e:
            print("Kurz ČNB chyba, beriem 24,3:", e)
        _KURZ.append(k)
    return _KURZ[0]


def kc(x):
    return f"{round(x * kurz_czk()):,}".replace(",", " ") + " Kč"   # celé koruny ako na webe


# texty e-mailu: sk = skrbloot.sk (ceny v €), cs = skrbloot.cz (ceny v Kč)
T = {
    "sk": {"cena": eur, "web": "https://skrbloot.sk", "zadarmo": "🎁 Teraz zadarmo", "do": "stihni do", "kym": "kým akcia trvá",
           "steam": "🔥 Najväčšie zľavy na Steame", "cestina": " · v češtine", "smarty": "🎮 Tipy pre hráčov zo Smarty.sk",
           "hra": "Hra pre", "acc": "Príslušenstvo", "skladom": " · skladom", "pozriet": "Pozrieť ponuku",
           "nadpis": "úlovky týždňa", "uvod": "Ahoj! Tu je to najlepšie, čo som tento týždeň vyhrabal. Ceny k {d}, môžu sa zmeniť.",
           "vsetky": "Všetky zľavy na skrbloot.sk",
           "pata": "Niektoré odkazy sú partnerské: keď cez ne nakúpiš, obchod nám dá malú províziu, cenu ti to nezvyšuje.<br>\nTento e-mail ti chodí, lebo si sa prihlásil na skrbloot.sk.",
           "odhlasit": "Odhlásiť sa", "predmet": "🔥 {t} za {c} a ďalšie úlovky týždňa", "predmet0": "Úlovky týždňa od Skrbloota",
           "kampan": "Úlovky týždňa {d}"},
    "cs": {"cena": kc, "web": "https://skrbloot.cz", "zadarmo": "🎁 Teď zdarma", "do": "stihni do", "kym": "dokud akce trvá",
           "steam": "🔥 Největší slevy na Steamu", "cestina": " · v češtině", "smarty": "🎮 Tipy pro hráče ze Smarty.sk",
           "hra": "Hra pro", "acc": "Příslušenství", "skladom": " · skladem", "pozriet": "Mrknout na nabídku",
           "nadpis": "úlovky týdne", "uvod": "Ahoj! Tady je to nejlepší, co jsem tento týden vyhrabal. Ceny k {d}, můžou se změnit.",
           "vsetky": "Všechny slevy na skrbloot.cz",
           "pata": "Některé odkazy jsou partnerské: když přes ně nakoupíš, obchod nám dá malou provizi, cenu ti to nezvyšuje.<br>\nTento e-mail ti chodí, protože ses přihlásil na skrbloot.cz.",
           "odhlasit": "Odhlásit se", "predmet": "🔥 {t} za {c} a další úlovky týdne", "predmet0": "Úlovky týdne od Skrbloota",
           "kampan": "Úlovky týdne CZ {d}"},
}


def karta(t, img, url, cena, stara, pozn, tlacidlo="Pozrieť ponuku"):
    stara_html = f'<span style="color:#8a8270;text-decoration:line-through;margin-left:8px">{stara}</span>' if stara else ""
    return f'''<tr><td style="padding:10px 0">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#fffdf6;border:2px solid #16140f;border-radius:12px">
<tr><td width="150" style="padding:10px"><a href="{url}"><img src="{img}" width="140" alt="" style="display:block;border-radius:8px;max-width:140px"></a></td>
<td style="padding:10px;font-family:Arial,sans-serif;color:#16140f">
<div style="font-size:16px;font-weight:bold;margin-bottom:4px">{html.escape(t)}</div>
<div style="font-size:13px;color:#5f5848;margin-bottom:6px">{pozn}</div>
<div><span style="font-size:20px;font-weight:bold">{cena}</span>{stara_html}</div>
<a href="{url}" style="display:inline-block;margin-top:8px;background:#16140f;color:#ffd400;text-decoration:none;font-weight:bold;padding:8px 14px;border-radius:8px;font-size:14px">{tlacidlo}</a>
</td></tr></table></td></tr>'''


def zostav(deals, obchod, free, dnes, jazyk="sk"):
    L = T[jazyk]
    cena = L["cena"]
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
        riadky.append(f'<tr><td style="font-family:Arial,sans-serif;font-size:20px;font-weight:bold;padding:18px 0 4px">{L["zadarmo"]}</td></tr>')
        for f in free:
            if f.get("do"):
                do = datetime.date.fromisoformat(f["do"])
                kedy = f"{L['do']} {do.day}. {do.month}."
            else:
                kedy = L["kym"]
            riadky.append(f'<tr><td style="font-family:Arial,sans-serif;padding:4px 0"><a href="{f["url"]}" style="color:#16140f;font-weight:bold">{html.escape(f["t"])}</a> na {html.escape(f["kde"])}, {kedy}</td></tr>')
    riadky.append(f'<tr><td style="font-family:Arial,sans-serif;font-size:20px;font-weight:bold;padding:18px 0 4px">{L["steam"]}</td></tr>')
    for g in steam:
        pozn = f"PC · Steam · −{g['d']} %" + (L["cestina"] if g.get("cz") else "")
        web = (g.get("web") or g["url"]).replace("https://skrbloot.sk", L["web"])
        riadky.append(karta(g["t"], g["img"], web, cena(g["n"]), cena(g["o"]), pozn, L["pozriet"]))
    if darceky:
        riadky.append(f'<tr><td style="font-family:Arial,sans-serif;font-size:20px;font-weight:bold;padding:18px 0 4px">{L["smarty"]}</td></tr>')
        for v in darceky:
            druh = {"h": f"{L['hra']} {v['p']}", "a": L["acc"], "m": "Merch"}.get(v["cat"], "")
            pozn = druh + (f" · −{v['d']} %" if v.get("d") else L["skladom"])
            riadky.append(karta(v["t"], v["img"], v["url"], cena(v["n"]), cena(v["o"]) if v.get("d") else "", pozn, L["pozriet"]))
    obsah = "\n".join(riadky)
    return f'''<!DOCTYPE html><html lang="{"cs" if jazyk == "cs" else "sk"}"><body style="margin:0;background:#f3ecd2">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f3ecd2"><tr><td align="center" style="padding:20px 10px">
<table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%">
<tr><td style="background:#ffd400;border:3px solid #16140f;border-radius:14px;padding:18px;font-family:Arial,sans-serif;color:#16140f">
<div style="font-size:26px;font-weight:bold">Skrb<span style="color:#e3261b">loot</span> · {L["nadpis"]}</div>
<div style="font-size:15px;margin-top:6px">{L["uvod"].format(d=f"{dnes.day}. {dnes.month}. {dnes.year}")}</div>
</td></tr>
{obsah}
<tr><td style="padding:20px 0;font-family:Arial,sans-serif;text-align:center">
<a href="{L["web"]}" style="display:inline-block;background:#e3261b;color:#fff;text-decoration:none;font-weight:bold;padding:12px 22px;border-radius:10px">{L["vsetky"]}</a>
<a href="https://discord.gg/djXUZbKMx" style="display:inline-block;margin-left:8px;background:#5865F2;color:#fff;text-decoration:none;font-weight:bold;padding:12px 22px;border-radius:10px">Náš Discord</a>
</td></tr>
<tr><td style="font-family:Arial,sans-serif;font-size:12px;color:#5f5848;text-align:center;padding-bottom:20px">
{L["pata"]} <a href="{{{{ unsubscribe }}}}" style="color:#5f5848">{L["odhlasit"]}</a>
</td></tr></table></td></tr></table></body></html>'''


def posli_tyzdenny(deals, obchod, free, dnes):
    """Pošle týždenný e-mail: slovenský zoznamu SK, český (ceny v Kč) zoznamu CZ.
    Vráti True, ak sa podarilo (alebo nebolo komu)."""
    hlavna = max(deals, key=lambda g: g["d"]) if deals else None
    for jazyk, zoznam in (("sk", ZOZNAM), ("cs", ZOZNAM_CZ)):
        L = T[jazyk]
        try:
            zoz = volaj(f"/contacts/lists/{zoznam}")
        except Exception as e:
            print(f"Newsletter {jazyk}: zoznam {zoznam} nejde načítať:", e)
            continue
        if not zoz.get("uniqueSubscribers", zoz.get("totalSubscribers", 0)):
            print(f"Newsletter {jazyk}: zatiaľ žiadni odberatelia, nič neposielam.")
            continue
        predmet = (L["predmet"].format(t=hlavna["t"], c=L["cena"](hlavna["n"])) if hlavna else L["predmet0"])
        kamp = volaj("/emailCampaigns", {
            "name": L["kampan"].format(d=dnes.isoformat()), "subject": predmet[:150], "sender": ODOSIELATEL, "replyTo": "skrbloot.sk@gmail.com",
            "htmlContent": zostav(deals, obchod, free, dnes, jazyk), "recipients": {"listIds": [zoznam]},
            "inlineImageActivation": False,
        })
        volaj(f"/emailCampaigns/{kamp['id']}/sendNow", {}, "POST")
        print(f"Newsletter {jazyk} odoslaný, kampaň", kamp["id"])
    return True
