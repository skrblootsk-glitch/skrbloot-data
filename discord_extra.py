"""Extra veci pre Discord Skrblootovej bandy (volá ich bot.py pri každom behu).

- Hádaj cenu: v pondelok a štvrtok podvečer anketa v #pokec "Koľko stojí hra na Kinguine?",
  o 24 hodín bot prezradí správnu odpoveď aj s odkazom.
- Týždeň v skratke: v nedeľu podvečer TOP 5 zliav týždňa do #novinky.
- Ping rolí: hry zadarmo zvoní rolu "Hry zadarmo", jedna mega zľava denne rolu "Mega zľavy".
Všetko si pamätá v posted.json (slovník poslane), takže nič nejde dvakrát.
"""
import datetime, json, os, random, time, urllib.request

AVATAR = "https://raw.githubusercontent.com/skrblootsk-glitch/skrbloot-data/main/avatar.png"
UA = {"User-Agent": "Mozilla/5.0 (Skrbloot bot)", "Content-Type": "application/json"}
ROLA_ZADARMO = os.environ.get("DISCORD_ROLA_ZADARMO", "")
ROLA_MEGA = os.environ.get("DISCORD_ROLA_MEGA", "")
HADAJ_OD = "2026-12-28"


def _posli(hook, payload):
    if not hook:
        return False
    req = urllib.request.Request(hook, json.dumps(payload).encode(), UA)
    try:
        urllib.request.urlopen(req, timeout=20); time.sleep(1)
        return True
    except Exception as e:
        print("  ! Discord extra:", e)
        return False


def eur(x):
    return f"{x:.2f}".replace(".", ",") + " €"


def kg_url(d, kde):
    return f"https://www.kinguin.net/category/{d['kg'][1]}?r=x8mammnuu0q1j&data1=discord-{kde}&data2={d['appid']}"


def _navnady(cena, rnd):
    """Tri nesprávne odpovede okolo správnej ceny, aby to nebolo príliš ľahké."""
    out = set()
    for m in rnd.sample([0.4, 0.55, 0.7, 1.35, 1.6, 1.9, 2.4], 7):
        v = round(max(cena * m + rnd.uniform(-0.15, 0.15) * min(cena, 3), 0.29), 2)
        if abs(v - cena) / cena > 0.15 and all(abs(v - o) / v > 0.12 for o in out):
            out.add(v)
        if len(out) == 3:
            break
    return list(out)


def hadaj_cenu(deals, poslane, teraz, hook):
    dnes = teraz.date().isoformat()
    # 1) prezradiť odpoveď na staršiu anketu (po 24 h)
    for k, v in list(poslane.items()):
        if not k.startswith("hadaj:") or len(v) < 3 or v[2].get("prezradene"):
            continue
        info = v[2]
        if teraz < datetime.datetime.fromisoformat(info["cas"]) + datetime.timedelta(hours=24):
            continue
        payload = {"username": "Skrbloot", "avatar_url": AVATAR, "embeds": [{
            "title": f"🎲 Správna odpoveď: {eur(info['kg'])}",
            "url": info["url"],
            "description": (f"**{info['t']}** bol na Kinguine za **{eur(info['kg'])}** "
                            f"(na Steame {eur(info['n'])}, pôvodne {eur(info['o'])}).\n"
                            "Kto trafil, je pravý skrbloot! 💰 Ďalšie hádanie už čoskoro."),
            "color": 0xFFD400,
            "image": {"url": info["img"]} if info.get("img") else None,
            "footer": {"text": "skrbloot.sk · Hádaj cenu"},
        }]}
        payload["embeds"][0] = {k2: v2 for k2, v2 in payload["embeds"][0].items() if v2 is not None}
        if _posli(hook, payload):
            info["prezradene"] = dnes

    # 2) nová anketa v pondelok a štvrtok od 16:00 nášho času
    miestne = teraz + datetime.timedelta(hours=1)
    if miestne.weekday() not in (0, 3) or miestne.hour < 16 or f"hadaj:{dnes}" in poslane or not hook:
        return
    uz = {int(k.split(":")[1]) for k in poslane if k.startswith("hadaj-hra:")}
    kandidati = [d for d in deals if d.get("kg") and d.get("img") and d["kg"][0] >= 1
                 and d["kg"][0] < d["n"] and d.get("rev_n", 0) >= 5000 and d["appid"] not in uz]
    if not kandidati:
        return
    kandidati.sort(key=lambda d: -d.get("rev_n", 0))
    rnd = random.Random(dnes)
    d = rnd.choice(kandidati[:15])
    cena = round(d["kg"][0], 2)
    moznosti = _navnady(cena, rnd) + [cena]
    if len(moznosti) < 4:
        return
    rnd.shuffle(moznosti)
    payload = {"username": "Skrbloot", "avatar_url": AVATAR,
               "content": (f"🎲 **Hádaj cenu!** {d['t']} má na Steame pôvodnú cenu {eur(d['o'])}. "
                           "Koľko podľa teba stojí kľúč na Kinguine? Zahlasuj, zajtra prezradím správnu odpoveď. 🕵️"),
               "poll": {"question": {"text": f"Koľko stojí {d['t']} na Kinguine?"[:300]},
                        "answers": [{"poll_media": {"text": eur(m)}} for m in moznosti],
                        "duration": 24, "allow_multiselect": False}}
    if _posli(hook, payload):
        poslane[f"hadaj:{dnes}"] = [dnes, 0, {
            "cas": teraz.isoformat(), "t": d["t"], "kg": cena, "n": d["n"], "o": d["o"],
            "img": d.get("img"), "url": kg_url(d, "hadaj")}]
        poslane[f"hadaj-hra:{d['appid']}"] = [dnes, 0]


def tyzden(deals, poslane, teraz, hook):
    dnes = teraz.date().isoformat()
    miestne = teraz + datetime.timedelta(hours=1)
    if miestne.weekday() != 6 or miestne.hour < 16 or f"tyzden:{dnes}" in poslane or not hook:
        return
    pred7 = (teraz.date() - datetime.timedelta(days=7)).isoformat()
    vyber = [d for d in deals if d.get("od", "") >= pred7 and d.get("rev_pct", 0) >= 85]
    vyber.sort(key=lambda d: (-d["d"], -d.get("rev_n", 0)))
    riadky = []
    for d in vyber[:5]:
        if d.get("kg") and d["kg"][0] < d["n"] - 0.005:
            kde = f"za **{eur(d['kg'][0])}** na Kinguine"
        else:
            kde = f"za **{eur(d['n'])}** na Steame"
        riadky.append(f"• [{d['t']}]({d.get('web') or d['url']}) -{d['d']} % {kde}")
    if not riadky:
        return
    zadarmo = sum(1 for k, v in poslane.items() if k.startswith("free:") and v[0] >= pred7)
    popis = "\n".join(riadky)
    if zadarmo:
        popis += f"\n\n🎁 Tento týždeň sme ulovili aj **{zadarmo}** {'hru' if zadarmo == 1 else 'hry' if zadarmo < 5 else 'hier'} zadarmo, {'nájdeš ju' if zadarmo == 1 else 'nájdeš ich'} v 🎁│zadarmo-zdarma."
    popis += "\n\nVšetky overené zľavy a porovnanie cien máš na **skrbloot.sk**."
    payload = {"username": "Skrbloot", "avatar_url": AVATAR, "embeds": [{
        "title": "📅 Týždeň v skratke: TOP 5 zliav",
        "url": "https://skrbloot.sk/najlepsie-zlavy",
        "description": popis,
        "color": 0xFFD400,
        "thumbnail": {"url": AVATAR},
        "footer": {"text": "skrbloot.sk · každú nedeľu"},
    }]}
    if _posli(hook, payload):
        poslane[f"tyzden:{dnes}"] = [dnes, 0]


def ping_zadarmo(payload):
    """Pridá do správy o hre zadarmo zvonenie role (ak rola existuje)."""
    if ROLA_ZADARMO:
        payload["content"] = f"<@&{ROLA_ZADARMO}>"
        payload["allowed_mentions"] = {"roles": [ROLA_ZADARMO]}
    return payload


def ping_mega(payload, d, poslane, dnes):
    """Najviac raz denne zazvoní rolu Mega zľavy pri naozaj veľkej zľave."""
    if not ROLA_MEGA or f"mega:{dnes}" in poslane:
        return payload
    if d.get("d", 0) >= 80 and d.get("rev_pct", 0) >= 90 and d.get("rev_n", 0) >= 10000:
        payload["content"] = f"<@&{ROLA_MEGA}> mega zľava!"
        payload["allowed_mentions"] = {"roles": [ROLA_MEGA]}
        poslane[f"mega:{dnes}"] = [dnes, 0]
    return payload


def spusti(deals, poslane, teraz):
    # Hádaj cenu beží od 28. 12. 2026 (pondelok). Vypnúť: v bot.yml pridať env HADAJ_CENU: "0"
    try:
        if teraz.date().isoformat() >= HADAJ_OD and os.environ.get("HADAJ_CENU") != "0":
            hadaj_cenu(deals, poslane, teraz, os.environ.get("DISCORD_WEBHOOK_POKEC"))
    except Exception as e:
        print("  ! Hádaj cenu:", e)
    try:
        tyzden(deals, poslane, teraz, os.environ.get("DISCORD_WEBHOOK_NEWS"))
    except Exception as e:
        print("  ! Týždeň v skratke:", e)
