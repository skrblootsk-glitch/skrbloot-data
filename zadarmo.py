"""Hry zadarmo navyše k Epicu (Steam -100 %, GOG) a hry v predplatnom (PS Plus, Xbox Game Pass).

Volá ho bot.py. Všetko je v try/except, aby výpadok jedného zdroja nezhodil bota.
"""
import json, re, html, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot; skrbloot.sk)"}
MES = {"January": "január", "February": "február", "March": "marec", "April": "apríl", "May": "máj", "June": "jún",
       "July": "júl", "August": "august", "September": "september", "October": "október", "November": "november",
       "December": "december"}


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def steam(vsetky):
    """Hry so zľavou -100 % zo Steamu (zadarmo navždy). vsetky = výsledok steam_hladaj()."""
    out = []
    for x in vsetky:
        if x.get("d") == 100 and x.get("o"):
            out.append({"t": x["t"], "kde": "Steam", "do": "", "url": f"https://store.steampowered.com/app/{x['appid']}/"})
    return out


def gog():
    url = ("https://catalog.gog.com/v1/catalog?limit=20&price=between:0,0&productType=in:game,pack"
           "&discounted=eq:true&countryCode=SK&currencyCode=EUR&locale=en-US")
    out = []
    for p in json.loads(_get(url)).get("products", []):
        try:
            if float(p["price"]["baseMoney"]["amount"]) > 0 and float(p["price"]["finalMoney"]["amount"]) == 0:
                out.append({"t": p["title"], "kde": "GOG", "do": "", "url": p.get("storeLink") or f"https://www.gog.com/en/game/{p['slug']}"})
        except (KeyError, TypeError, ValueError):
            pass
    return out


def _rss(url):
    t = _get(url)
    for m in re.finditer(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>", t, re.S):
        nazov = html.unescape(m.group(1).replace("<![CDATA[", "").replace("]]>", "")).strip()
        yield nazov, m.group(2).strip()


def _zoznam(text):
    text = re.sub(r"\s+and more\s*$", "", text.strip(), flags=re.I)
    casti = re.split(r",\s*", text)
    if casti and " and " in casti[-1]:
        casti = casti[:-1] + casti[-1].split(" and ")
    return [c.strip() for c in casti if c.strip()][:8]


def predplatne():
    out = []
    try:
        mes, kat = None, None
        for nazov, link in _rss("https://blog.playstation.com/category/ps-plus/feed/"):
            m = re.match(r"PlayStation Plus Monthly Games for (\w+)\s*[:\-–—]\s*(.+)", nazov)
            if m and not mes:
                mes = {"sluzba": "PS Plus Essential", "nadpis": f"Mesačné hry na {MES.get(m.group(1), m.group(1))}",
                       "hry": _zoznam(m.group(2)), "url": link}
            m = re.match(r"PlayStation Plus Game Catalog for (\w+)\s*[:\-–—]\s*(.+)", nazov)
            if m and not kat:
                kat = {"sluzba": "PS Plus Extra a Premium", "nadpis": f"Nové v katalógu na {MES.get(m.group(1), m.group(1))}",
                       "hry": _zoznam(m.group(2)), "url": link}
        out += [x for x in (mes, kat) if x]
    except Exception as e:
        print("  ! PS Plus:", e)
    try:
        for nazov, link in _rss("https://news.xbox.com/en-us/xbox-game-pass/feed/"):
            m = re.match(r"Coming to Xbox Game Pass\s*[:\-–—]\s*(.+)", nazov, re.I)
            if m:
                out.append({"sluzba": "Xbox Game Pass", "nadpis": "Nové hry v Game Passe", "hry": _zoznam(m.group(1)), "url": link})
                break
            if re.search(r"Game Pass", nazov, re.I) and not re.search(r"cloud|free play", nazov, re.I):
                hra = re.sub(r"\s+(Drops|Comes|Arrives|Is Coming|Coming|Now Available|Joins|Launches).*$", "", nazov, flags=re.I)
                out.append({"sluzba": "Xbox Game Pass", "nadpis": "Novinka v Game Passe", "hry": [hra] if hra != nazov else [], "url": link})
                break
    except Exception as e:
        print("  ! Game Pass:", e)
    return out
