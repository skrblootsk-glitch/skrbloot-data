"""Výber hier a popisov pre plastelínové scénky (kreslí ich sceny.py). Volá ho video2.py.

armady - dve známe hry podobného žánru, viac spokojných hráčov na Steame vyhráva
box    - jedna známa hra s veľkou zľavou, Skrbloot z ceny vybije zľavu
vaha   - koľko známych hier sa zmestí do ceny kebabu, pizze, burgra alebo lístka do kina
Ceny jedla sú len približné, preto je vo videu napísané "asi". Hry sa 60 dní neopakujú."""
import datetime, itertools, math, os, random, re
import video2 as v2
import sceny

NIE = re.compile(r"\bsex|hentai|hunie|nadia|\blust|porn|furry|succubus|wallpaper|soundpad|rpg maker|playtest|\bdemo\b|dlc|soundtrack", re.I)
ZNAKY = re.compile(r"^[A-Za-z0-9 :'’&.!,+\-éöüáíó]+$")


def meno(t):
    """Krátky názov, ktorý sa zmestí na obrazovku."""
    t = t.replace("—", "-").replace("–", "-")
    t = v2.kratke_meno(t)
    t = re.sub(r"\s*-\s*(remastered|definitive.*|enhanced.*|complete.*|ultimate.*|game of the year.*|director.*)$", "", t, flags=re.I)
    t = re.sub(r":?\s*(the )?(complete|ultimate|enhanced|legendary|deluxe|gold|standard|anniversary) edition$", "", t, flags=re.I)
    t = re.sub(r"^(sid meier['’]s|tom clancy['’]s|the elder scrolls v:)\s*", "", t, flags=re.I)
    return t.strip().rstrip(":-, ").strip()


def _hry(den, min_rev, filter_):
    hr = (v2.DNES - datetime.timedelta(days=60)).isoformat()
    ned = {int(a) for a, d in v2.POUZITE.items() if d >= hr}
    o = []
    for g in v2.STEAM:
        if g.get("rev_n", 0) < min_rev or not g.get("appid") or g["appid"] in ned or NIE.search(g["t"]) or not filter_(g):
            continue
        m = meno(g["t"])
        if len(m) > 26 or not ZNAKY.match(m):
            continue
        o.append(dict(g, m=m, poz=round(g["rev_n"] * g["rev_pct"] / 100)))
    return sorted(o, key=lambda g: -g["rev_n"])


def _obaly(hry, kam):
    """Stiahne zvislé obaly; False, keď niektorá hra zvislý obal nemá (vyberie sa iná)."""
    for g in hry:
        sub, zv = v2.stiahni_obal(g, kam)
        if not sub or not zv:
            NEMA.add(g["appid"])
            return False
        g["img"] = os.path.join(kam, sub)
    return True


NEMA = set()
znacka = lambda m: "#" + re.sub(r"[^a-z0-9]", "", m.lower())
eur = v2.eur


def armady(video, kam, r):
    zoz = _hry(v2.DEN, 15000, lambda g: g["rev_pct"] >= 70)[:36]
    for _ in range(8):
        P = [g for g in zoz if g["appid"] not in NEMA]
        dvojice = []
        for a, b in itertools.combinations(P, 2):
            pom = max(a["poz"], b["poz"]) / max(1, min(a["poz"], b["poz"]))
            if not 1.05 <= pom <= 1.6:
                continue
            spol = len(set(a.get("g") or []) & set(b.get("g") or []))
            dvojice.append((spol * 1.2 + math.log(min(a["poz"], b["poz"])) + r.random() * 1.2, a["appid"], b["appid"], a, b))
        if not dvojice:
            return None
        a, b = max(dvojice, key=lambda x: x[:3])[3:]
        if r.random() < .5:
            a, b = b, a
        if _obaly((a, b), kam):
            break
    else:
        return None
    naj = max(a["poz"], b["poz"])
    jedn = next((u for u in (2000, 1000, 500, 200, 100, 50) if naj / u >= 230), 50)
    P = dict(hry=[a, b], vit=0 if a["poz"] > b["poz"] else 1, seed=v2.DEN, jedn=jedn, vzhlad=v2.DEN, pata=f"Ceny a recenzie zo Steamu k {v2.DNES.day}. {v2.DNES.month}. {v2.DNES.year}")
    sceny.vyrob("armady", P, video)
    j = f"{jedn:,}".replace(",", " ")
    popis = r.choice([
        f"{a['m']} alebo {b['m']}? 😈 Každý vojačik = {j} spokojných hráčov. Napíš 1 alebo 2 👇",
        f"Dve armády, jeden víťaz ⚔️ {a['m']} proti {b['m']}. Sedí ti to? Napíš 1 alebo 2 👇",
        f"Kto má väčšiu armádu hráčov, {a['m']} alebo {b['m']}? ⚔️ Tipni si, kým odpočítavame, a napíš 1 alebo 2 👇"])
    return popis, [znacka(a["m"]), znacka(b["m"]), "#steam", "#pcgaming"], [a["appid"], b["appid"]]


def box(video, kam, r):
    zoz = _hry(v2.DEN, 12000, lambda g: g["o"] >= 19 and g["d"] >= 60 and g["rev_pct"] >= 72)
    for _ in range(8):
        P = [g for g in zoz if g["appid"] not in NEMA][:7]
        if not P:
            return None
        g = r.choice(P)
        if _obaly((g,), kam):
            break
    else:
        return None
    sceny.vyrob("box", dict(hry=[g], vzhlad=v2.DEN // 3, pata=f"Cena zo Steamu k {v2.DNES.day}. {v2.DNES.month}. {v2.DNES.year}"), video)
    popis = r.choice([
        f"{g['m']} za {eur(g['o'])}? Skrbloot povedal nie 🥊 Berieš za {eur(g['n'])}? Napíš ÁNO alebo NIE 👇",
        f"Cenovka {eur(g['o'])} si začala, Skrbloot to dokončil 🥊 {g['m']} teraz za {eur(g['n'])}. ÁNO alebo NIE? 👇",
        f"Osem rán a z {eur(g['o'])} ostalo {eur(g['n'])} 🥊 Dal by si toľko za {g['m']}? ÁNO alebo NIE 👇"])
    return popis, [znacka(g["m"]), "#steam", "#zlavy", "#pcgaming"], [g["appid"]]


JEDLA = [("kebab", "Jeden kebab alebo {h}? 🥙🎮", "KEBAB", "#kebab"), ("pizza", "Jedna pizza alebo {h}? 🍕🎮", "PIZZA", "#pizza"),
         ("burger", "Jeden burger alebo {h}? 🍔🎮", "BURGER", "#burger"), ("kino", "Lístok do kina alebo {h}? 🍿🎮", "KINO", "#kino")]


def vaha(video, kam, r):
    kluc, zac, slovo, tag = JEDLA[(v2.DEN * 2 // 7) % len(JEDLA)]
    cena = sceny.JEDLO[kluc][1]
    zoz = _hry(v2.DEN, 8000, lambda g: g["n"] <= cena * .5 and g["rev_pct"] >= 75)
    for _ in range(8):
        P = [g for g in zoz if g["appid"] not in NEMA][:20]
        naj = None
        for n in (5, 4, 3):
            for k in itertools.combinations(P, n):
                s = sum(g["n"] for g in k)
                if cena * .78 <= s <= cena:
                    sk = sum(math.log(g["rev_n"]) for g in k) / n + (0, 0, 0, 0, .9, .9)[n] + r.random() * .25
                    if naj is None or sk > naj[0]:
                        naj = (sk, k)
        if not naj:
            return None
        k = sorted(naj[1], key=lambda g: -g["n"])
        if _obaly(k, kam):
            break
    else:
        return None
    sceny.vyrob("vaha", dict(hry=k, jedlo=kluc, cena=cena, pata=f"Ceny hier zo Steamu k {v2.DNES.day}. {v2.DNES.month}. {v2.DNES.year}"), video)
    h = f"{len(k)} {'hry' if len(k) < 5 else 'hier'}"
    return zac.format(h=h) + f" Napíš {slovo} alebo HRY 👇", [tag, "#steam", "#zlavy", "#pcgaming"], [g["appid"] for g in k]


def vyrob(styl, video, kam):
    """Vráti (popis, tagy, použité appid) alebo None, keď na scénku nie je dosť hier."""
    von = {"armady": armady, "box": box, "vaha": vaha}[styl](video, kam, random.Random(v2.DEN * 7 + len(styl)))
    if von:
        print("Scénka:", styl, "|", von[0])
    return von
