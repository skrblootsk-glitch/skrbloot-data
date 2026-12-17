"""Skrbloot - 3 obrázky do Instagram Stories (1080x1920) z dát bota.

Volá ho video.py po dokončení videa. Vráti zoznam ciest k PNG v out/.
Hore a dole nechávame voľné miesto, lebo tam Instagram kreslí svoje tlačidlá.
"""
import json, os, datetime
from video import STEAM, KOREN, OUT, DATA, DNES, DEN, eur

STYL = r'''<style>
@font-face{font-family:AB;src:url(fonts/ArchivoBlack-Regular.ttf)}
@font-face{font-family:DM;src:url(fonts/DMSans.ttf)}
@font-face{font-family:HN;src:url(fonts/ComicRelief-Bold.ttf)}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;font-family:DM,sans-serif;position:relative}
.ab{font-family:AB}.abs{position:absolute}
body>div{position:absolute;inset:0}
.top{position:absolute;left:70px;right:70px;top:240px;display:flex;align-items:center;gap:16px}
.top svg{width:90px;height:104px}.logo{font:56px AB;color:#fff}.logo b{color:#e3261b;font-weight:400}
.pill{margin-left:auto;background:#ffd400;color:#16140f;font:800 34px DM;padding:10px 24px;border-radius:999px}
.foot{position:absolute;left:0;right:0;bottom:260px;text-align:center}
.foot span{display:inline-block;background:#ffd400;color:#16140f;font:44px AB;padding:18px 36px;border-radius:18px;border:5px solid #16140f;transform:rotate(-2deg)}
.foot small{display:block;margin-top:22px;font:700 34px DM;color:#a79f84}
</style>'''


def _hlava(pill):
    return f'<div class="top"><svg><use href="#sk"/></svg><div class="logo">Skrb<b>loot</b></div><div class="pill">{pill}</div></div>'


def _paticka(text="skrbloot.sk", maly="Odkaz máš v bio 👆", farba="#a79f84"):
    return f'<div class="foot"><span>{text}</span><small style="color:{farba}">{maly}</small></div>'


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def hra_dna():
    pop = [g for g in STEAM if g.get("rev_n", 0) >= 20000 and g.get("d", 0) >= 40]
    if not pop:
        return None
    pop.sort(key=lambda g: -g["d"] * min(g["rev_n"], 200000) ** 0.25)
    g = pop[DEN % min(len(pop), 7)]
    minimum = g["n"] <= g.get("min", g["n"]) and len(g.get("hist", [])) >= 7
    pozn = "Lacnejšie som ju ešte nevidel!" if minimum else (
        f"{g['rev_pct']} % hráčov ju odporúča." if g.get("rev_pct", 0) >= 90 else "Plnú cenu platia len frajeri.")
    t = g["t"]
    fs = 58 if len(t) > 30 else 70 if len(t) > 20 else 84
    return f'''<body style="background:#16140f">{_hlava("Hra dňa")}
<div class="abs" style="left:70px;top:420px;width:940px;height:440px;border-radius:20px;border:6px solid #f3ecd2;box-shadow:16px 16px 0 #000;background:#000 url('{_esc(g["img"])}') center/cover"></div>
<div class="abs ab" style="left:600px;top:360px;background:#e3261b;color:#fff;font-size:92px;padding:10px 30px;border-radius:14px;border:6px solid #16140f;transform:rotate(10deg)">-{g["d"]} %</div>
<div class="abs ab" style="left:60px;right:60px;top:920px;text-align:center;color:#f3ecd2;font-size:{fs}px;line-height:1.05">{_esc(t)}</div>
<div class="abs" style="left:0;right:0;top:1120px;text-align:center"><span class="ab" style="font-size:70px;color:#a79f84;text-decoration:line-through;text-decoration-color:#e3261b;text-decoration-thickness:8px">{eur(g["o"])}</span></div>
<div class="abs ab" style="left:0;right:0;top:1185px;text-align:center;font-size:150px;color:#ffd400">{eur(g["n"])}</div>
<div class="abs" style="left:210px;right:80px;top:1360px;background:#ffd400;color:#16140f;font:700 46px/1.15 HN;padding:20px 26px;transform:rotate(-2deg)">{_esc(pozn)}</div>
<svg class="abs" style="left:50px;top:1310px;width:150px;height:172px;transform:rotate(-8deg)"><use href="#sk"/></svg>
{_paticka()}</body>'''


def zadarmo():
    p = os.path.join(DATA, "free.json")
    hry = json.load(open(p, encoding="utf-8")).get("hry", []) if os.path.exists(p) else []
    hry = [h for h in hry if h.get("do", "9999") >= DNES.isoformat()][:3]
    if not hry:
        return None
    riadky = ""
    for h in hry:
        d = h.get("do")
        do = f"do {int(d[8:10])}. {int(d[5:7])}." if d else ""
        riadky += f'''<div style="background:#fffdf6;border:5px solid #16140f;border-radius:20px;padding:26px 30px;margin-bottom:26px;box-shadow:10px 10px 0 #16140f">
<div class="ab" style="font-size:{50 if len(h["t"]) > 28 else 60}px;line-height:1.05;color:#16140f">{_esc(h["t"])}</div>
<div style="font:700 36px DM;color:#6b6452;margin-top:10px">{_esc(h.get("kde", ""))} · <span style="color:#e3261b">{do}</span></div></div>'''
    return f'''<body style="background:#ffd400">{_hlava("Zadarmo").replace('color:#fff','color:#16140f').replace('class="pill"','class="pill" style="background:#16140f;color:#ffd400"')}
<div class="abs ab" style="left:70px;right:70px;top:420px;font-size:120px;line-height:.95;color:#16140f">Hry úplne<br><span style="background:#e3261b;color:#fff;padding:0 18px">ZADARMO</span></div>
<div class="abs" style="left:70px;right:70px;top:720px">{riadky}</div>
{_paticka("skrbloot.sk", "Stihni si ich vyzdvihnúť! ⏰", "#16140f")}</body>'''


def lacne():
    hry = [g for g in STEAM if g["n"] <= 5 and g.get("rev_n", 0) >= 5000]
    if len(hry) < 3:
        return None
    hry.sort(key=lambda g: -g["rev_n"])
    zac = (DEN * 3) % max(1, min(len(hry), 12) - 2)
    hry = hry[zac:zac + 3]
    riadky = ""
    for g in hry:
        riadky += f'''<div style="display:flex;gap:26px;align-items:center;background:#1d1b15;border:4px solid #f3ecd2;border-radius:20px;padding:18px;margin-bottom:26px">
<div style="width:330px;height:154px;flex:none;border-radius:12px;background:#000 url('{_esc(g["img"])}') center/cover"></div>
<div style="min-width:0"><div class="ab" style="color:#f3ecd2;font-size:{40 if len(g["t"]) > 22 else 48}px;line-height:1.05">{_esc(g["t"])}</div>
<div style="margin-top:12px"><span class="ab" style="color:#ffd400;font-size:58px">{eur(g["n"])}</span>
<span style="background:#e3261b;color:#fff;font:800 34px DM;padding:4px 12px;border-radius:8px;margin-left:10px">-{g["d"]} %</span></div></div></div>'''
    return f'''<body style="background:#16140f">{_hlava("Pod 5 €")}
<div class="abs ab" style="left:70px;right:70px;top:420px;font-size:104px;line-height:1;color:#ffd400">3 hry<br><span style="color:#fff">pod 5 €</span></div>
<div class="abs" style="left:60px;right:60px;top:690px">{riadky}</div>
{_paticka()}</body>'''


def vyrob():
    from playwright.sync_api import sync_playwright
    sym = open(os.path.join(KOREN, "mascot.svgsym"), encoding="utf-8").read()
    os.makedirs(OUT, exist_ok=True)
    cesty = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME") or None,
                               args=["--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for meno, fn in (("hra-dna", hra_dna), ("zadarmo", zadarmo), ("pod-5-eur", lacne)):
            telo = fn()
            if not telo:
                continue
            html = (f'<!DOCTYPE html><html><head><meta charset="utf-8">{STYL}</head>'
                    + telo.replace("<body", f'<body><svg width="0" height="0" style="position:absolute"><defs>{sym}</defs></svg><div', 1)
                    .replace("</body>", "</div></body>"))
            stranka = os.path.join(KOREN, "_s.html")
            open(stranka, "w", encoding="utf-8").write(html)
            pg.goto("file://" + stranka)
            pg.evaluate("Promise.all([document.fonts.ready,...[...document.querySelectorAll('[style*=url]')].map(e=>new Promise(r=>{const m=e.style.backgroundImage.match(/url\\(\"?(.*?)\"?\\)/);if(!m)return r();const i=new Image();i.onload=i.onerror=r;i.src=m[1]}))])")
            pg.wait_for_timeout(300)
            cesta = os.path.join(OUT, f"story_{meno}.png")
            pg.screenshot(path=cesta)
            cesty.append(cesta)
            os.remove(stranka)
        b.close()
    return cesty


if __name__ == "__main__":
    print(vyrob())
