"""Skrbloot -> Facebook stránka Skrbloot.sk (automatické príspevky cez Graph API).

Token stránky je v GitHub Secrets ako FB_PAGE_TOKEN (nevyprší). Bot zverejní
najviac jeden hlavný príspevok denne (podvečer) a k tomu nové hry zadarmo.
Čo už vyšlo, si pamätá v data/posted.json (kľúče fb:...).
"""
import json, os, datetime, urllib.request, urllib.parse

API = "https://graph.facebook.com/"
WEB = "https://skrbloot.sk"
HASHTAGY = "#zlavynahry #steam #hry #gaming #slovensko #skrbloot"


def _eur(x):
    return f"{x:.2f}".replace(".", ",") + " €"


def _volaj(cesta, data):
    token = os.environ.get("FB_PAGE_TOKEN", "")
    data = dict(data, access_token=token)
    req = urllib.request.Request(API + cesta, urllib.parse.urlencode(data).encode())
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            chyba = json.loads(e.read().decode()).get("error", {})
        except Exception:
            chyba = {}
        kod = chyba.get("code")
        if kod == 190:
            print("  ! Facebook: token je neplatný alebo vypršal - treba vygenerovať nový FB_PAGE_TOKEN")
        else:
            print(f"  ! Facebook: chyba {kod}: {chyba.get('message', e)}")
        return None


def foto(obrazok, text):
    """Príspevok s obrázkom. Vráti id alebo None."""
    r = _volaj("me/photos", {"url": obrazok, "caption": text})
    return (r or {}).get("post_id") or (r or {}).get("id")


def odkaz(text, link):
    """Textový príspevok s náhľadom odkazu. Vráti id alebo None."""
    r = _volaj("me/feed", {"message": text, "link": link})
    return (r or {}).get("id")


def _hra_dna(deals, poslane, dnes):
    """Najlepšia zľava, ktorá na FB ešte nebola posledných 30 dní."""
    def bola(d):
        p = poslane.get(f"fbhra:{d['appid']}")
        return p and (dnes - datetime.date.fromisoformat(p[0])).days < 30
    for d in deals:
        if not bola(d) and d.get("img"):
            return d
    return None


def text_hra(d):
    riadky = [f"🎮 Hra dňa: {d['t']}",
              f"💸 {_eur(d['n'])} namiesto {_eur(d['o'])} (-{d['d']} %)",
              f"👍 {d['rev_pct']} % kladných recenzií na Steame" + (" · v češtine" if d.get("cz") else "")]
    if d["n"] <= d.get("min", d["n"]) and len(d.get("hist", [])) >= 7:
        riadky.append("🏆 Najnižšia cena, akú sme zatiaľ videli!")
    kg = d.get("kg")
    if kg and kg[0] < d["n"] - 0.005:
        riadky.append(f"🔑 Ako kľúč ešte lacnejšie: {_eur(kg[0])}")
    riadky += ["", f"Graf ceny a kde je najlacnejšie 👉 {d['web']}", "", HASHTAGY]
    return "\n".join(riadky)


def text_top(deals):
    # každá hra má vlastný odkaz na svoju stránku (graf ceny + lacnejší kľúč), nie len na hlavnú stránku
    top = deals[:5]
    riadky = ["🔥 TOP 5 zliav dňa na Steame", ""]
    for i, d in enumerate(top, 1):
        kg = d.get("kg")
        kluc = f", kľúč {_eur(kg[0])}" if kg and kg[0] < d["n"] - 0.005 else ""
        riadky.append(f"{i}. {d['t']} - {_eur(d['n'])} (-{d['d']} %){kluc}")
        if d.get("web"):
            riadky.append(f"👉 {d['web']}")
    riadky += ["", f"Všetky overené zľavy: {WEB}", "", HASHTAGY]
    return "\n".join(riadky)


def text_zadarmo(g):
    if g.get("do"):
        do = datetime.date.fromisoformat(g["do"])
        kedy = f"⏰ Stihni si ju vziať do {do.day}. {do.month}."
    else:
        kedy = "⏰ Stihni si ju vziať, kým akcia trvá."
    return "\n".join([f"🎁 ZADARMO: {g['t']}",
                      f"Na {g['kde']} úplne zadarmo, hra ti ostane navždy.", kedy, "",
                      f"Všetky hry zadarmo 👉 {WEB}/hry-zadarmo", "", "#hryzadarmo #freegames #gaming #skrbloot"])


def spusti(deals, free, poslane, dnes_iso, teraz, rucne=False):
    """Zavolá bot.py. poslane je slovník z posted.json (upraví ho)."""
    if not os.environ.get("FB_PAGE_TOKEN"):
        return
    dnes = datetime.date.fromisoformat(dnes_iso)
    hodina_sk = (teraz.hour + 1) % 24  # SEČ; v lete o hodinu menej, nevadí

    # 1) hlavný príspevok dňa - podvečer (od 16:00) alebo hneď pri ručnom spustení
    # ručné spustenie zverejní hneď, ale nikdy nie v noci (ľudia by príspevok nevideli)
    if f"fb:{dnes_iso}" not in poslane and (hodina_sk >= 16 or (rucne and 8 <= hodina_sk <= 22)) and deals:
        if dnes.weekday() in (1, 3, 5):          # ut, št, so: TOP 5
            pid = odkaz(text_top(deals), deals[0].get("web") or WEB)
            co = "TOP 5"
        else:                                     # po, st, pi, ne: hra dňa
            d = _hra_dna(deals, poslane, dnes)
            pid = foto(d["img"], text_hra(d)) if d else None
            co = f"hra dňa {d['t']}" if d else "-"
            if pid and d:
                poslane[f"fbhra:{d['appid']}"] = [dnes_iso, d["n"]]
        if pid:
            poslane[f"fb:{dnes_iso}"] = [dnes_iso, 0]
            print(f"  Facebook: zverejnené ({co})")

    # 2) nové hry zadarmo - cez deň, najviac jedna za spustenie
    if 8 <= hodina_sk <= 21:
        for g in free:
            kluc = f"fbfree:{g['url']}:{g.get('do', '')}"
            if kluc in poslane:
                continue
            if odkaz(text_zadarmo(g), g["url"]):
                poslane[kluc] = [dnes_iso, 0]
                print(f"  Facebook: zadarmo {g['t']}")
            break
