"""Jednorazovo: súťažné video (18. - 23. 12. 2026) -> vyrenderuje ho a zverejní na IG a FB.

python video/sutaz.py render   -> out/sutaz.mp4
python video/sutaz.py post     -> Reel na Instagram + video na Facebook stránku (len raz, pamätá si v data/ig.json)
"""
import json, os, sys, subprocess, urllib.request, urllib.parse
KOREN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOREN)
TEXT = """🎁 SÚŤAŽ: Rozdávame 4 hry na Steame!
Borderlands 2, NFS Heat Deluxe, Dying Light a House Flipper.

Súťaž beží na našom TikToku 👉 @skrbloot
1️⃣ Sleduj @skrbloot na TikToku
2️⃣ Pridaj sa na náš Discord
3️⃣ Pod súťažné video na TikToku napíš, ktorú hru chceš

Žrebujeme 23. 12. o 20:00. Pre SK aj CZ 🇸🇰🇨🇿
Pravidlá a Discord: skrbloot.sk/sutaz
Súťaž nie je sponzorovaná Facebookom, Instagramom ani TikTokom.

#sutaz #steam #hry #gaming #skrbloot"""
HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{font-family:AB;src:url(fonts/ArchivoBlack-Regular.ttf)}
@font-face{font-family:DM;src:url(fonts/DMSans.ttf)}
@font-face{font-family:HN;src:url(fonts/ComicRelief-Bold.ttf)}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;font-family:DM,sans-serif;background:#16140f}
#st{position:absolute;inset:0;overflow:hidden}.abs{position:absolute}.ab{font-family:AB}
</style></head><body>
<svg width="0" height="0" style="position:absolute"><defs>SYMBOL</defs></svg><div id="st"></div>
<script>
const st=document.getElementById("st");
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const ease=x=>1-Math.pow(1-cl(x),3);
const back=x=>{x=cl(x);const c=1.9;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
const p=(t,a,d)=>cl((t-a)/d);
const mascot=(x,y,w,rot=0)=>`<svg class="abs" style="left:${x}px;top:${y}px;width:${w}px;height:${w*1.15}px;transform:rotate(${rot}deg)"><use href="#sk"/></svg>`;
const logo=(dark)=>`<div class="abs" style="left:60px;top:80px;display:flex;align-items:center;gap:16px"><svg style="width:70px;height:80px"><use href="#sk"/></svg><div class="ab" style="font-size:46px;color:${dark?'#fff':'#16140f'}">Skrb<span style="color:#e3261b">loot</span></div></div>`;
const confetti=(t)=>{let h="";for(let i=0;i<40;i++){const x=(i*97)%1080,sp=180+(i*37)%160,y=((t*sp+i*211)%2100)-120;const c=["#e3261b","#ffd400","#4cc27a","#fff"][i%4];h+=`<div class="abs" style="left:${x+Math.sin(t*2+i)*30}px;top:${y}px;width:22px;height:12px;background:${c};transform:rotate(${t*200+i*40}deg);opacity:.85"></div>`}return h};
const G=[["49520","Borderlands 2"],["1222680","NFS Heat Deluxe"],["239140","Dying Light"],["613100","House Flipper"]];
function hook(t){
 let h=`<div class="abs" style="inset:0;background:#ffd400"></div>`+confetti(t)+logo(false);
 const a=back(p(t,.1,.45)),b=back(p(t,.7,.45)),c=back(p(t,1.2,.45)),m=back(p(t,.3,.6));
 h+=`<div class="abs ab" style="left:70px;right:70px;top:260px;font-size:150px;line-height:.98;color:#16140f;transform:scale(${a});opacity:${cl(a)};transform-origin:left">Rozdávam<br>4 hry<br>na Steame</div>`;
 h+=`<div class="abs ab" style="left:70px;top:790px;font-size:84px;white-space:nowrap;color:#fff;background:#e3261b;padding:18px 34px;transform:rotate(-3deg) scale(${b});opacity:${cl(b)};transform-origin:left">SÚŤAŽ 🎁</div>`;
 h+=`<div class="abs" style="left:70px;top:960px;font:800 50px DM;color:#16140f;opacity:${ease(p(t,1.2,.4))}">Zadarmo · SK aj CZ</div>`;
 const bob=Math.sin(t*5)*10;
 h+=mascot(300,1120+(1-cl(m))*700+bob,560,Math.sin(t*3)*3);
 const sb=back(p(t,1.5,.4));
 h+=`<div class="abs" style="left:90px;top:1150px;max-width:330px;background:#fff;border:5px solid #16140f;border-radius:26px;padding:20px 24px;font:700 44px/1.1 HN;color:#16140f;transform:scale(${sb});opacity:${cl(sb)};transform-origin:right bottom">Dnes som štedrý. Nezvykaj si!</div>`;
 return h;
}
function games(t){
 let h=`<div class="abs" style="inset:0;background:#16140f"></div>`+logo(true);
 h+=`<div class="abs ab" style="left:0;right:0;top:210px;text-align:center;font-size:76px;color:#ffd400;opacity:${ease(p(t,0,.3))}">Vyhraj 1 zo 4 hier:</div>`;
 G.forEach((g,i)=>{const k=back(p(t,.3+i*.35,.45));const x=60+(i%2)*500,y=360+Math.floor(i/2)*720;
  h+=`<div class="abs" style="left:${x}px;top:${y}px;width:460px;transform:scale(${k}) rotate(${(i%2?3:-3)*(1-cl(k)*.6)}deg);opacity:${cl(k)}">
   <div style="width:460px;height:600px;border-radius:18px;border:5px solid #f3ecd2;background:#000 url(../assets/sutaz/${g[0]}_v.jpg) center/cover;box-shadow:12px 12px 0 #000"></div>
   <div style="margin-top:14px;text-align:center;font:800 38px DM;color:#f3ecd2;white-space:nowrap">${g[1]}</div></div>`;});
 return h;
}
function steps(t){
 let h=`<div class="abs" style="inset:0;background:#16140f"></div>`+logo(true);
 const a=back(p(t,0,.4));
 h+=`<div class="abs ab" style="left:60px;right:60px;top:250px;font-size:96px;line-height:1;color:#fff;transform:scale(${a});opacity:${cl(a)};transform-origin:left">Stačia<br><span style="color:#ffd400">3 kroky:</span></div>`;
 const S=[["Sleduj","@skrbloot na TikToku"],["Pridaj sa","na náš Discord"],["Napíš do komentu,","ktorú hru chceš"]];
 S.forEach((s,i)=>{const k=back(p(t,.6+i*.7,.45));const y=560+i*330;
  h+=`<div class="abs" style="left:60px;right:60px;top:${y}px;display:flex;align-items:center;gap:34px;transform:translateX(${(1-cl(k))*-300}px) scale(${.8+.2*k});opacity:${cl(k)};transform-origin:left">
   <div class="ab" style="flex:none;width:170px;height:170px;border-radius:50%;background:#ffd400;color:#16140f;font-size:110px;line-height:170px;text-align:center;border:6px solid #f3ecd2">${i+1}</div>
   <div><div class="ab" style="font-size:62px;color:#fff;line-height:1.05">${s[0]}</div><div style="font:800 50px DM;color:#a79f84;margin-top:6px">${s[1]}</div></div></div>`;});
 const n=back(p(t,3.0,.45));
 h+=`<div class="abs" style="left:200px;right:60px;top:1560px;transform:rotate(-3deg) scale(${n});opacity:${cl(n)};transform-origin:left center"><div style="background:#ffd400;color:#16140f;font:700 50px/1.15 HN;padding:22px 28px;box-shadow:8px 8px 0 rgba(0,0,0,.5)">Link na Discord nájdeš na skrbloot.sk/sutaz</div></div>`;
 if(n>0)h+=mascot(20,1530+(1-cl(n))*250,160,-8);
 return h;
}
function cta(t){
 let h=`<div class="abs" style="inset:0;background:#ffd400"></div>`+confetti(t+3);
 const a=back(p(t,.1,.5)),b=back(p(t,.5,.5)),c=back(p(t,1.0,.45));
 h+=mascot(310,170+Math.sin(t*5)*10,460,Math.sin(t*3)*4);
 h+=`<div class="abs ab" style="left:0;right:0;top:760px;text-align:center;font-size:84px;line-height:1.05;color:#16140f;transform:scale(${a});opacity:${cl(a)}">Žrebujeme<br>23. 12. o 20:00</div>`;
 h+=`<div class="abs ab" style="left:70px;right:150px;top:1020px;text-align:center;font-size:76px;color:#fff;background:#16140f;border-radius:24px;padding:30px 0;transform:scale(${b}) rotate(-2deg);opacity:${cl(b)}">skrbloot.sk/sutaz</div>`;
 h+=`<div class="abs" style="left:60px;right:60px;top:1290px;text-align:center;font:800 48px DM;color:#16140f;opacity:${cl(c)};transform:scale(${c})">Výhercov vyhlásime na Discorde<br>aj pod týmto videom 🎮</div>`;
 h+=`<div class="abs" style="left:40px;right:40px;top:1760px;text-align:center;font:500 28px DM;color:#6b6452">Súťaž nie je sponzorovaná TikTokom ani Valve. Pravidlá na skrbloot.sk/sutaz</div>`;
 return h;
}
window.draw=(sc,t)=>{st.innerHTML={hook,games,steps,cta}[sc](t)};
</script></body></html>"""
SC = [("hook", 3.2), ("games", 3.6), ("steps", 4.6), ("cta", 4.0)]


def render():
    from playwright.sync_api import sync_playwright
    html = HTML.replace("SYMBOL", open(os.path.join(KOREN, "mascot.svgsym")).read())
    stranka = os.path.join(KOREN, "_sutaz.html")
    open(stranka, "w").write(html)
    os.makedirs("out", exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto("file://" + stranka); pg.wait_for_timeout(1500)
        for i, (sc, dur) in enumerate(SC):
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", "30", "-c:v", "mjpeg", "-i", "-",
                                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30", f"out/s{i}.mp4"],
                                  stdin=subprocess.PIPE)
            for f in range(int(dur * 30)):
                pg.evaluate(f"draw('{sc}',{f/30})")
                ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                sys.exit("ffmpeg zlyhal")
        b.close()
    open("out/l.txt", "w").write("".join(f"file s{i}.mp4\n" for i in range(len(SC))))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", "out/l.txt", "-c", "copy", "out/sutaz.mp4"], check=True)
    print("Video hotové:", os.path.getsize("out/sutaz.mp4"), "B")


def post():
    import ig
    stav = json.load(open(ig.STAV)) if os.path.exists(ig.STAV) else {}
    url = ig.priama(f"https://github.com/{ig.REPO}/releases/download/video/sutaz.mp4")
    if not stav.get("sutaz_ig"):
        pid = ig.zverejni({"media_type": "REELS", "video_url": url, "caption": TEXT,
                           "share_to_feed": "true", "thumb_offset": "2500"})
        if pid:
            stav["sutaz_ig"] = pid
            print("Instagram: súťažný Reel zverejnený", pid)
    if not stav.get("sutaz_fb"):
        data = {"file_url": url, "description": TEXT.replace("skrbloot.sk/sutaz", "https://skrbloot.sk/sutaz"),
                "title": "Súťaž o 4 hry na Steame", "access_token": ig._token()}
        req = urllib.request.Request("https://graph-video.facebook.com/v21.0/me/videos", urllib.parse.urlencode(data).encode())
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                vid = json.loads(r.read().decode()).get("id")
            if vid:
                stav["sutaz_fb"] = vid
                print("Facebook: súťažné video zverejnené", vid)
        except urllib.error.HTTPError as e:
            print("! Facebook:", e.read().decode()[:400])
    json.dump(stav, open(ig.STAV, "w"), indent=1)


DC_TEXT = """@everyone 🎁 **SÚŤAŽ: Rozdávame 4 hry na Steame!**
Borderlands 2, NFS Heat Deluxe, Dying Light a House Flipper.

**Ako na to:**
1️⃣ Sleduj @skrbloot na TikToku 👉 https://www.tiktok.com/@skrbloot
2️⃣ Buď tu na Discorde ✅ (to už máš 😄)
3️⃣ Pod súťažné video na TikToku napíš, ktorú hru chceš

🗓 Žrebujeme 23. 12. o 20:00. Výhercov vyhlásime tu aj pod videom.
Pravidlá: https://skrbloot.sk/sutaz

🇨🇿 Soutěž je i pro Česko! Sleduj @skrbloot na TikToku a pod video napiš, kterou hru chceš."""


def discord():
    import ig, uuid
    stav = json.load(open(ig.STAV)) if os.path.exists(ig.STAV) else {}
    if stav.get("sutaz_dc"):
        return print("Discord: už bolo poslané")
    hook = os.environ.get("DISCORD_WEBHOOK_NEWS")
    if not hook:
        return print("! Chýba DISCORD_WEBHOOK_NEWS")
    b = uuid.uuid4().hex
    payload = json.dumps({"content": DC_TEXT, "allowed_mentions": {"parse": ["everyone"]}})
    telo = (f"--{b}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n{payload}\r\n"
            f"--{b}\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"sutaz.mp4\"\r\nContent-Type: video/mp4\r\n\r\n").encode()
    telo += open("out/sutaz.mp4", "rb").read() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(hook + "?wait=true", telo, {"Content-Type": f"multipart/form-data; boundary={b}", "User-Agent": "skrbloot"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            stav["sutaz_dc"] = json.loads(r.read().decode()).get("id", "ok")
            print("Discord: oznámenie poslané")
    except urllib.error.HTTPError as e:
        print("! Discord:", e.code, e.read().decode()[:300])
    json.dump(stav, open(ig.STAV, "w"), indent=1)


if __name__ == "__main__":
    {"render": render, "post": post, "discord": discord}[sys.argv[1]]()
