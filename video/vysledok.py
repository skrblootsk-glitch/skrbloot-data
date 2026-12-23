"""Jednorazovo: výsledok súťaže (video z kolesa) -> Reel na Instagram, video na FB, správa na Discord.

Všetko berie z data/vysledok.json: {"video": url, "ig": text, "fb": text, "dc": text}. Čo už vyšlo, si pamätá v data/ig.json.
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request
KOREN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOREN)
import ig


def main():
    v = json.load(open(os.path.join(KOREN, "..", "data", "vysledok.json"), encoding="utf8"))
    if not v.get("video"):
        return print("Výsledok ešte nie je - nič nezverejňujem.")
    stav = json.load(open(ig.STAV)) if os.path.exists(ig.STAV) else {}
    chyba = False
    if v.get("ig") and not stav.get("vysledok_ig"):
        pid = ig.zverejni({"media_type": "REELS", "video_url": v["video"], "caption": v["ig"],
                           "share_to_feed": "true", "thumb_offset": "1000"})
        if pid:
            stav["vysledok_ig"] = pid; print("Instagram: zverejnené", pid)
        else:
            chyba = True
    if v.get("fb") and not stav.get("vysledok_fb"):
        data = {"file_url": v["video"], "description": v["fb"], "title": "Výsledky súťaže o 4 hry", "access_token": ig._token()}
        try:
            with urllib.request.urlopen(urllib.request.Request("https://graph-video.facebook.com/v21.0/me/videos",
                                        urllib.parse.urlencode(data).encode()), timeout=300) as r:
                stav["vysledok_fb"] = json.loads(r.read().decode()).get("id"); print("Facebook: zverejnené", stav["vysledok_fb"])
        except urllib.error.HTTPError as e:
            chyba = True; print("! Facebook:", e.read().decode()[:400])
    hook = os.environ.get("DISCORD_WEBHOOK_NEWS")
    if v.get("dc") and hook and not stav.get("vysledok_dc"):
        telo = json.dumps({"content": v["dc"], "allowed_mentions": {"parse": ["everyone"]}}).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(hook + "?wait=true", telo,
                                        {"Content-Type": "application/json", "User-Agent": "skrbloot"}), timeout=60) as r:
                stav["vysledok_dc"] = json.loads(r.read().decode()).get("id", "ok"); print("Discord: zverejnené")
        except urllib.error.HTTPError as e:
            chyba = True; print("! Discord:", e.code, e.read().decode()[:300])
    json.dump(stav, open(ig.STAV, "w"), indent=1)
    if chyba:
        print("::warning::niečo sa nezverejnilo, pozri vyššie")


if __name__ == "__main__":
    main()
