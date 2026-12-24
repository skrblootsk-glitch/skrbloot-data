"""Skrbloot -> Instagram @skrbloot.sk: denný Reel + Stories.

Spúšťa .github/workflows/instagram.yml podvečer. Berie dnešné video a obrázky
z GitHub Release "video" (nahrá ich tam video.yml) a zverejní ich cez
Instagram Graph API. Token stránky je v GitHub Secrets ako FB_PAGE_TOKEN.
Čo už vyšlo, si pamätá v data/ig.json, aby nič nešlo dvakrát.
"""
import json, os, sys, time, datetime, urllib.request, urllib.parse

IG_ID = "17841453035816959"          # @skrbloot.sk (prepojený so stránkou Skrbloot.sk)
API = "https://graph.facebook.com/v21.0/"
REPO = "skrblootsk-glitch/skrbloot-data"
KOREN = os.path.dirname(os.path.abspath(__file__))
STAV = os.path.join(KOREN, "..", "data", "ig.json")
DNES = datetime.date.today().isoformat()


def _token():
    t = os.environ.get("FB_PAGE_TOKEN", "")
    if not t:
        sys.exit("Chýba FB_PAGE_TOKEN")
    return t


def api(cesta, data):
    """POST na Graph API. Vráti JSON alebo None pri chybe."""
    params = dict(data, access_token=_token())
    req = urllib.request.Request(API + cesta, urllib.parse.urlencode(params).encode())
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            chyba = json.loads(e.read().decode()).get("error", {})
        except Exception:
            chyba = {}
        if chyba.get("code") == 190:
            print("! Instagram: token je neplatný alebo vypršal - treba nový FB_PAGE_TOKEN")
        else:
            print(f"! Instagram: chyba {chyba.get('code')}: {chyba.get('message', e)}")
        return None


def assety():
    """Súbory v Release 'video': meno -> (priama URL, dátum nahratia)."""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/tags/video",
                                 headers={"User-Agent": "skrbloot", "Accept": "application/vnd.github+json",
                                          **({"Authorization": "Bearer " + os.environ["GH_TOKEN"]}
                                             if os.environ.get("GH_TOKEN") else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        rel = json.loads(r.read().decode())
    return {a["name"]: (a["browser_download_url"], a["updated_at"][:10]) for a in rel.get("assets", [])}


def priama(url):
    """GitHub odkaz presmeruje na úložisko - Instagramu dáme rovno konečnú adresu."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "skrbloot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.geturl()


def cakaj(kontajner, limit=300):
    """Instagram si video najprv stiahne a spracuje - počkáme, kým je hotové."""
    for _ in range(limit // 10):
        q = urllib.parse.urlencode({"fields": "status_code,status", "access_token": _token()})
        try:
            with urllib.request.urlopen(API + kontajner + "?" + q, timeout=30) as resp:
                info = json.loads(resp.read().decode())
        except Exception as e:
            print("  ! stav:", e); info = {}
        kod = info.get("status_code")
        if kod == "FINISHED":
            return True
        if kod in ("ERROR", "EXPIRED"):
            print("! Instagram nespracoval médium:", info.get("status"))
            return False
        time.sleep(10)
    print("! Instagram: spracovanie trvalo príliš dlho")
    return False


def zverejni(data):
    r = api(f"{IG_ID}/media", data)
    if not r or "id" not in r:
        return None
    if not cakaj(r["id"]):
        return None
    p = api(f"{IG_ID}/media_publish", {"creation_id": r["id"]})
    return (p or {}).get("id")


def main():
    stav = json.load(open(STAV)) if os.path.exists(STAV) else {}
    rucne = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    a = assety()
    if "skrbloot_dnes.mp4" not in a:
        sys.exit("V Release nie je video")
    url, kedy = a["skrbloot_dnes.mp4"]
    if kedy != DNES and not rucne:
        print("Dnešné video ešte nie je hotové (posledné je z", kedy, ") - nič nezverejňujem.")
        return
    popis = ""
    if "popis.txt" in a:
        with urllib.request.urlopen(urllib.request.Request(a["popis.txt"][0], headers={"User-Agent": "skrbloot"}),
                                    timeout=30) as r:
            popis = r.read().decode("utf-8").strip()

    # 1) Reel
    if stav.get("reel") != kedy:
        pid = zverejni({"media_type": "REELS", "video_url": priama(url), "caption": popis,
                        "share_to_feed": "true",
                        "thumb_offset": "1500"})   # obal = titulná obrazovka (1,5 s), nie žltý prvý snímok
        if pid:
            stav["reel"] = kedy
            print("Instagram: Reel zverejnený", pid)

    # 2) Stories (obrázky z dnešného dňa)
    for meno in ("story_hra-dna.jpg", "story_zadarmo.jpg", "story_pod-5-eur.jpg"):
        if meno not in a or a[meno][1] != kedy or stav.get(meno) == kedy:
            continue
        # hra zadarmo sa mení o 17:00: bez čerstvého obrázka (krok „Čerstvé stories“) radšej nič
        if meno == "story_zadarmo.jpg" and not os.path.exists(os.path.join(KOREN, "..", "out", meno)):
            print("Story zadarmo vynechávam, obrázok nie je čerstvý.")
            continue
        pid = zverejni({"media_type": "STORIES", "image_url": priama(a[meno][0])})
        if pid:
            stav[meno] = kedy
            print("Instagram: Story", meno)

    json.dump(stav, open(STAV, "w"), indent=1)


if __name__ == "__main__":
    main()
