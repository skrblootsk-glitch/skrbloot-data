"""Skrbloot - plastelínové scénky (od 31. 12. 2026). Volá ich video2.py, každý deň iná.
armady = dve hry proti sebe, 1 vojačik = 1 000 spokojných hráčov; box = Skrbloot vybije z ceny zľavu; kebab = koľko hier za jeden kebab.
Všetko je kreslené kódom (plast.py), z hier sa berie len obal, cena a počet recenzií zo Steamu. Zvuk si skript vyrobí sám."""
import math, os, pickle, random, subprocess, sys, wave
import multiprocessing as mp
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from plast import *
import plast
cv2.setNumThreads(1)
W,H,FPS,SR=1080,1920,30,44100
ANTON=os.path.join(FONTY,'Anton-Regular.ttf'); DM=os.path.join(FONTY,'DMSans.ttf')
BI,ZT,CE,MO,CI=(255,255,255,255),(255,212,40,255),(255,104,78,255),(110,190,255,255),(20,16,14,255)
cl=lambda x:min(1.,max(0.,x)); ez=lambda x:(lambda y:y*y*(3-2*y))(cl(x)); eo=lambda x:1-(1-cl(x))**3
def bk(x,c=1.7): x=cl(x); return 1+(c+1)*(x-1)**3+c*(x-1)**2
def key(t,K,e=ez):
    if t<=K[0][0]: return K[0][1]
    for (a,x),(b,y) in zip(K,K[1:]):
        if t<b: return x+(y-x)*e((t-a)/(b-a))
    return K[-1][1]
eur=lambda x:f"{x:.2f}".replace('.',',')+' €'
def png(slova,font,size,cols=None,stroke=0,ls=0,sc=(20,14,12,255),mw=960,bg=None): # nápis ako BGRA premult; zalomenie rieši volajúci
    slova=slova.split() if isinstance(slova,str) else slova; cols=cols or [BI]*len(slova); cols=(cols+[cols[-1]]*len(slova))[:len(slova)]
    while True:
        f=ImageFont.truetype(font,size)
        if font==DM:
            try: f.set_variation_by_axes([14,800])
            except Exception: pass
        wd=lambda s:sum(f.getlength(c)+ls for c in s)-ls; sp=f.getlength(' ')+ls; tot=sum(map(wd,slova))+sp*(len(slova)-1)
        if tot<=mw or size<24: break
        size-=3
    P=30 if bg else stroke+6; im=Image.new('RGBA',(int(tot)+2*P,int(size*1.5)+2*stroke),(0,0,0,0)); d=ImageDraw.Draw(im)
    if bg: d.rounded_rectangle((0,int(size*.12),im.width-1,im.height-int(size*.06)),int(size*.42),fill=bg)
    x=P; yb=int(size*1.16)+stroke
    for a,c in zip(slova,cols):
        for ch in a: d.text((x,yb),ch,font=f,fill=c,stroke_width=stroke,stroke_fill=sc,anchor='ls'); x+=f.getlength(ch)+ls
        x+=sp-ls
    A=np.array(im).astype(np.float32); A[...,:3]*=A[...,3:4]/255; return A[...,[2,1,0,3]].round().astype(np.uint8)
def dvaR(t,size,mw,cols=None,stroke=6): # dlhý názov na dva riadky
    w=t.split(); R=[t]
    if len(t)>13 and len(w)>1: k_=min(range(1,len(w)),key=lambda i:abs(len(' '.join(w[:i]))-len(' '.join(w[i:])))); R=[' '.join(w[:k_]),' '.join(w[k_:])]
    A=[png(r,ANTON,size if len(R)==1 else int(size*.86),cols,stroke,mw=mw) for r in R]; W_=max(a.shape[1] for a in A); st=int(size*.92); O=np.zeros((A[0].shape[0]+st*(len(A)-1),W_,4),np.uint8)
    for i,a in enumerate(A): x=(W_-a.shape[1])//2; r=O[i*st:i*st+a.shape[0],x:x+a.shape[1]]; r[:]=cv2.add(cv2.multiply(r,cv2.merge([255-a[...,3]]*4),scale=1/255.),a)
    return O
def lep(fr,A,x,y,al=1.,s=1.): # stred v x,y
    if al<=0 or s<=.02: return
    if abs(s-1)>.004: A=cv2.resize(A,None,fx=s,fy=s,interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_LINEAR)
    if al<1: A=cv2.convertScaleAbs(A,alpha=al)
    h,w=A.shape[:2]; x=int(x-w/2); y=int(y-h/2)
    if x>=W or y>=H or x+w<=0 or y+h<=0: return
    xa,ya=max(0,-x),max(0,-y); A=A[ya:min(h,H-y),xa:min(w,W-x)]; x+=xa; y+=ya
    if A.shape[0]<=0 or A.shape[1]<=0: return
    r=fr[y:y+A.shape[0],x:x+A.shape[1]]; r[:]=cv2.add(cv2.multiply(r,cv2.cvtColor(255-A[...,3],cv2.COLOR_GRAY2BGR),scale=1/255.),A[...,:3])
class Obr: # hotový obrázok (obal hry) s rozhraním spritu
    def __init__(s,I,px,py): s.img=I; s.px,s.py=px,py; s.H,s.W=I.shape[:2]
def obal(cesta,w=330,h=495,ram=(250,246,236)): # obal hry v plastelínovom rámiku
    I=cv2.imread(cesta); hh,ww=I.shape[:2]
    if ww/hh>w/h: n=int(hh*w/h); I=I[:,(ww-n)//2:(ww-n)//2+n]
    else: n=int(ww*h/w); I=I[(hh-n)//2:(hh-n)//2+n]
    I=cv2.resize(I,(w,h),interpolation=cv2.INTER_AREA); a=S([k([(-w/2-16,-h/2-16),(w/2+16,-h/2-16),(w/2+16,h/2+16),(-w/2-16,h/2+16)],ram,20,False)],seed=3); X=a.img.copy(); x,y=int(a.px-w/2),int(a.py-h/2); X[y:y+h,x:x+w,:3]=I; X[y:y+h,x:x+w,3]=255; m=np.zeros((h,w),np.uint8); cv2.rectangle(m,(0,0),(w-1,h-1),255,14); m=cv2.GaussianBlur(m,(0,0),6); X[y:y+h,x:x+w,:3]=cv2.multiply(X[y:y+h,x:x+w,:3],cv2.merge([255-(m//2)]*3),scale=1/255.); return Obr(X,a.px,a.py)
def obal_nahrada(meno,cesta): # keď sa obal nestiahne
    im=Image.new('RGB',(600,900),(60,44,96)); d=ImageDraw.Draw(im); f=ImageFont.truetype(ANTON,92); y=260
    for s in meno.upper().split(): d.text((300,y),s,font=f,fill=(255,212,40),anchor='mm'); y+=120
    im.save(cesta)
def pozadie(f,jas=.62,tehly=False,seed=3,hrb=.55): return np.clip(stena(H+80,W+80,f,seed,tehly,hrb).astype(np.float32)*jas,0,255).astype(np.uint8)
def mr(D,fr,M,o='ok',a1=(24,0),a2=(-24,0),ruk='ruka',v=0): # Skrbloot s rukami; a = uhol ruky (0 dole, kladný von)
    d=lambda n,X: draw(fr,D[n][v%len(D[n])].img,D[n][v%len(D[n])],M@X)
    if a1[1]==0: d(ruk,T(-186,-262)@R(a1[0]))
    if a2[1]==0: d(ruk,T(186,-262)@R(a2[0])@Z(-1,1))
    d('m_'+o,np.eye(3))
    if a1[1]: d(ruk,T(-160,-250)@R(a1[0]))
    if a2[1]: d(ruk,T(160,-250)@R(a2[0])@Z(-1,1))
def maskot(D,vyrazy=('ok','rad','zly','sok')):
    for o in vyrazy: D['m_'+o]=[S(skrbloot(o),seed=i) for i in (1,8)]
    D['ruka']=[S(ruka(),seed=i) for i in (1,8)]
def vinet(fr,VG): return cv2.multiply(fr,VG,scale=1/255.)
# ---------- zvuk ----------
class Zvuk:
    def __init__(s,T): s.N=int(T*SR); s.b=np.zeros(s.N,np.float32); s.r=np.random.default_rng(4)
    def pridaj(s,t,x,v=1.): i=int(t*SR); n=min(len(x),s.N-i); (n>0 and i>=0) and s.b.__setitem__(slice(i,i+n),s.b[i:i+n]+x[:n]*v)
    def ton(s,t,f,d,v,pok=6,f2=None,tvar='sin'):
        x=np.arange(int(d*SR))/SR; ff=f if f2 is None else f2+(f-f2)*np.exp(-x*22); p=2*np.pi*np.cumsum(np.broadcast_to(ff,x.shape))/SR; y=np.sin(p) if tvar=='sin' else (np.sin(p)+.45*np.sin(2*p)+.25*np.sin(3*p)+.12*np.sin(5*p))*.6; s.pridaj(t,(y*np.exp(-x*pok)*np.minimum(1,x*400)).astype(np.float32),v)
    def sum(s,t,d,v,pok=12,lo=200,hi=6000):
        import scipy.signal as ss
        x=np.arange(int(d*SR))/SR; b,a=ss.butter(2,[lo/(SR/2),min(.98,hi/(SR/2))],'band'); s.pridaj(t,(ss.lfilter(b,a,s.r.normal(0,1,len(x)))*np.exp(-x*pok)*np.minimum(1,x*300)).astype(np.float32),v)
    def uder(s,t,v=1.): s.ton(t,170,.30,.8*v,13,46); s.sum(t,.12,.5*v,34,300,5000)
    def pop(s,t,v=1.): s.ton(t,420,.12,.5*v,26,1100); s.sum(t,.05,.25*v,60,1500,9000)
    def cink(s,t,v=1.): [s.ton(t+o,f,.7,.20*v,5.5) for f,o in ((1319,0),(1760,.07),(2637,.14))]
    def tik(s,t,v=1.): s.ton(t,1000,.05,.3*v,70); s.sum(t,.02,.2*v,120,2000,9000)
    def pisk(s,t): s.sum(t,.5,.10,3,1800,3600); s.ton(t,2350,.42,.16,3); s.ton(t,2410,.42,.12,3)
    def dav(s,t,d,v=1.): # jasot
        import scipy.signal as ss
        x=np.arange(int(d*SR))/SR; b,a=ss.butter(2,[500/(SR/2),2600/(SR/2)],'band'); n=ss.lfilter(b,a,s.r.normal(0,1,len(x))); m=1+.35*np.sin(2*np.pi*5.2*x)*np.sin(2*np.pi*.9*x); s.pridaj(t,(n*m*np.minimum(1,x*6)*np.minimum(1,(d-x)*2.2)).astype(np.float32),.42*v)
        for i in range(int(d*7)): s.ton(t+s.r.uniform(0,d*.8),s.r.uniform(500,1100),.28,.035*v,5,s.r.uniform(600,1500))
    def hudba(s,styl,do,v=1.): # jednoduchá vlastná slučka: basa, bicie, melódia
        bpm={'pochod':132,'box':140,'kebab':112}[styl]; b=60/bpm; A=dict(pochod=([57,57,64,64,62,62,64,64],[69,72,76,72,74,71,67,71,69,72,76,79,76,74,72,71]),box=([45,45,48,45,50,50,48,43],[69,0,69,72,0,69,67,0,69,0,69,74,72,0,67,0]),kebab=([50,57,51,58,50,57,48,55],[74,75,78,79,78,75,74,0,72,74,75,78,75,74,72,0]))[styl]; hz=lambda m:440*2**((m-69)/12)
        n=0; t=0.
        while t<do-.05:
            m=A[0][n%8]; s.ton(t,hz(m-12 if m>50 else m),b*.9,.16*v,4.5,None,'x'); 
            if n%2==0: s.ton(t,120,.16,.30*v,20,48)
            else: s.sum(t,.13,.13*v,26,900,7000)
            s.sum(t+b/2,.04,.06*v,70,6000,12000)
            if styl=='pochod' and n%4==3: [s.sum(t+b*q,.06,.10*v,40,900,7000) for q in (.25,.5,.75)]
            for q in (0,1):
                h=A[1][(2*n+q)%16]
                if h: s.ton(t+q*b/2,hz(h),b*.55,.055*v,6,None,'x')
            t+=b; n+=1
    def uloz(s,cesta):
        x=np.tanh(s.b/max(.2,np.abs(s.b).max())*1.35)/np.tanh(1.35)*.88; q=int(.35*SR); x[-q:]*=np.linspace(1,0,q)
        with wave.open(cesta,'wb') as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((x*32767).astype(np.int16).tobytes())
# ================= 1. SÚBOJ ARMÁD =================
VOJF=((214,52,40),(44,104,176))
def vojacik(c): return [k(el(-7,96,11,9),TMA,8),k(el(12,96,11,9),TMA,8),k([(-24,30),(24,30),(30,92),(-30,92)],c,20),k(el(0,8,25,25),(246,196,156),20),k([(-30,8),(-27,-24),(0,-40),(27,-24),(30,8),(0,-6)],tuple(int(v*.82) for v in c),14),k(el(9,8,4,5),TMA,3,t=0),k([(34,-46),(34,86)],(120,78,44),6,line=8),k([(24,-44),(34,-76),(44,-44)],(206,212,216),7,False),k(el(-14,60,24,27),tuple(min(255,int(v*1.15+40)) for v in c),15)]
KRAJ=[((96,150,196),.80,(98,150,70)),((226,150,84),.82,(214,176,108)),((150,184,206),.86,(224,232,238)),((84,70,140),.70,(74,112,84)),((196,120,110),.74,(150,130,70))] # obloha, jas, zem
def priprav_armady(P): # P: hry [ {t,img,poz,n,d}, ... ]
    D={}; maskot(D); kr=KRAJ[P.get('vzhlad',0)%len(KRAJ)]; D['bg']=pozadie(kr[0],kr[1]); z=S([k([(-700,0),(-500,-26),(-200,-8),(100,-30),(400,-10),(700,-24),(700,700),(-700,700)],kr[2],46)],seed=4); D['zem']=z
    D['ob']=[obal(g['img']) for g in P['hry']]; D['obs']=[]
    for o in D['ob']: x=o.img.copy(); g=cv2.cvtColor(x[...,:3],cv2.COLOR_BGR2GRAY); x[...,:3]=cv2.merge([g]*3)//2+x[...,:3]//6; D['obs'].append(Obr(x,o.px,o.py))
    D['vs']=S([k(el(0,0,84,84),ZLA,34),tx('VS',0,2,82,CER,11)]); D['kor']=S(posun([k([(-112,20),(-128,-92),(-70,-44),(-38,-124),(0,-52),(38,-124),(70,-44),(128,-92),(112,20),(0,40)],ZLA,18,False)]+[k(el(x,y,15),CER,11) for x,y in ((-128,-98),(-38,-130),(38,-130),(128,-98))],0,0,1.25))
    for i in (0,1):
        D[f'voj{i}']=[]; q=vojacik(VOJF[i])
        for sd in (1,2,3):
            a=S(q,seed=sd,pad=20); f=.45; 
            for r in ((-7,0,7) if sd<3 else (0,)): 
                h,w=a.img.shape[:2]; hh=int(h*f); ww=int(w*f); M=(T(ww/2,hh*.92)@R(r)@Z(f if i==0 else -f,f)@T(-a.px,-a.py-100))[:2]; big=cv2.warpAffine(cv2.GaussianBlur(a.img,(0,0),.9),M,(ww+8,hh+6),flags=cv2.INTER_LINEAR); D[f'voj{i}'].append(big)
        a=S(q,seed=5,pad=20); D[f'pad{i}']=[(lambda M:cv2.warpAffine(cv2.GaussianBlur(a.img,(0,0),.9),M,(64,64),flags=cv2.INTER_LINEAR))((T(32,32)@R(r)@Z(.45)@T(-a.px,-a.py-30))[:2]) for r in range(0,360,30)]
    D['prach']=[S([k(el(0,0,40+8*i,32+6*i),(226,214,186),24)],seed=i+1) for i in range(3)]
    # rozostavenie
    r=random.Random(P['seed']); D['pole']=[]
    for i,g in enumerate(P['hry']):
        n=max(8,round(g['poz']/P.get('jedn',1000))); L=[]; rad=13; stl=math.ceil(n/rad); dx=min(21,472/stl)
        for j in range(n): s_,ra=j//rad,j%rad; L.append((34+s_*dx+r.uniform(-3,3)+(ra%2)*dx/2, 1186+ra*32+r.uniform(-4,4), r.random(), r.randrange(7)))
        L.sort(key=lambda v:v[0]+v[2]*46); D['pole'].append(L)
    D['T1']=png('KTORÁ ARMÁDA',ANTON,122,[BI,BI],10); D['T2']=png('VYHRÁ?',ANTON,168,[ZT],12); D['i']=png(f"1 vojačik = {P.get('jedn',1000):,} spokojných hráčov".replace(',',' '),DM,40,[CI]*6,bg=(255,212,40,255)); D['odp']=[png([str(x)],ANTON,430,[ZT],18) for x in (3,2,1)]; D['men']=[dvaR(g['m'].upper(),58,340) for g in P['hry']]
    V=P['hry'][P['vit']]; O=P['hry'][1-P['vit']]; tis=lambda g:f"{round(g['poz']/1000)} TISÍC"; D['R1']=png('VYHRÁVA',ANTON,130,[ZT],11); D['R2']=png(V['m'].upper(),ANTON,96,None,9); a,b=P['hry']; D['cis']=[png(tis(a),ANTON,104,[CE]*2,10,mw=430),png(tis(b),ANTON,104,[MO]*2,10,mw=430)]; D['sp']=png('toľko spokojných hráčov majú na Steame',DM,38,[CI],bg=(255,255,255,240))
    D['cen']=[png([eur(g['n'])],ANTON,84,[CI],bg=(255,212,40,255)) for g in P['hry']]; D['zl']=[png([f"-{g['d']} %"],ANTON,56,[BI],bg=(226,48,34,255)) for g in P['hry']]; D['K1']=png('KTORÚ',ANTON,122,None,10); D['K2']=png('BERIEŠ TY?',ANTON,160,[ZT,ZT],12); D['K3']=png('Napíš 1 alebo 2 do komentára',DM,48,[CI]*6,bg=(255,212,40,255)); D['w']=png(['skrbloot.sk'],DM,44,[BI],bg=(20,16,14,235)); D['p']=png(P['pata'],DM,28,None,3); D['jd']=[png([x],ANTON,120,[CI],bg=(255,212,40,255)) for x in '12']; return D
A_BOJ,A_KON,A_OT,A_T=3.2,7.6,10.6,13.6
def kresli_armady(D,P,tt):
    t=round(tt*15)/15; v=int(t*15)//2; vit=P['vit']; fr=np.empty((H,W,3),np.uint8); q=9*math.exp(-(t-A_KON)*7)*(t>=A_KON)+(4 if A_BOJ+.35<t<A_KON-.15 else 0); sx,sy=int(q*math.sin(t*91)),int(q*math.cos(t*77)); fr[:]=D['bg'][40+sy:40+sy+H,40+sx:40+sx+W]; C=T(sx,sy); d=lambda s,M,al=1.: draw(fr,s.img,s,C@M,al)
    d(D['zem'],T(540,1140)); L=D['pole']; m=[len(x) for x in L]; mn=min(m); ub=ez((t-A_BOJ-.35)/(A_KON-A_BOJ-.55))*mn if t>A_BOJ else 0; padl=int(ub); nast=ez((t-A_BOJ)/.42)
    zive=[]
    for i in (0,1):
        A=L[i]; ki=min(padl,len(A)); celo=(A[min(ki,len(A)-1)][0]-20) if t>A_BOJ else 0; hop=t>A_KON; zv=[a[0]-celo for a in A[ki:]]; stred_=sum(zv)/max(1,len(zv))
        for j in range(ki,len(A)):
            x,y,r,f=A[j]; x=(x-celo*nast); sm=-1 if i==0 else 1; X=540+sm*x; u=ez((t-A_KON)/.5); X=X*(1-u)+(540+sm*(x-stred_)*2.3)*u+sm*1100*ez((t-A_OT)/.5); yy=y-(5*abs(math.sin(t*11+r*6)) if A_BOJ<t<A_KON else (22*abs(math.sin(t*7+r*6)) if hop else 2*abs(math.sin(t*5+r*6)))); zive.append((y,i,X,yy,(f+(v if A_BOJ<t<A_KON else v//3))%7))
        for j in range(max(0,ki-60),ki): # padajúci
            tj=A_BOJ+.35+(A_KON-A_BOJ-.55)*inv((j+.5)/mn); u=(t-tj)/.55
            if 0<=u<1: x,y,r,f=A[j]; X=540+(-1 if i==0 else 1)*(14+150*u*(.4+r)); Y=y-240*(.5+r)*u+330*u*u; zive.append((2000,2+i,X,Y,int(u*14+r*12)%12))
    for y,i,X,Y,f in sorted(zive,key=lambda z:z[0]): I=D[f'voj{i}'][f] if i<2 else D[f'pad{i-2}'][f]; blit(fr,I,X+sx,Y+sy,i<2)
    if A_BOJ+.4<t<A_KON+.1:
        for j in range(5): s=D['prach'][(j+v)%3]; d(s,T(540+46*math.sin(j*2.1+v*1.7),1190+j*86)@R(v*40+j*70)@Z(.8+.35*math.sin(v*1.3+j)),.72)
    kn=t>=A_KON; ot=ez((t-A_OT)/.35)
    for i,x in ((0,236),(1,844)):
        por=kn and i!=vit; ww=.96; y=606; r=(-3 if i==0 else 3)+1.4*math.sin(t*3+i); X=x; ss=1.
        if t<A_BOJ+.3: ss=1+.02*math.sin(t*6+i)
        elif not kn: r+=2.6*math.sin(t*37+i)
        if por: u=ez((t-A_KON)/.5)*(1-ot); r+=(-13 if i==0 else 13)*u; y+=54*u
        if kn and not por: u=bk((t-A_KON)/.4)*(1-ot); ss=1+.10*u; y-=10*u
        d(D['obs'][i] if por and ot<.5 else D['ob'][i],T(X,y)@R(r)@Z(ww*ss)); lep(fr,D['men'][i],x+sx,(606+302)+sy)
        if kn and not por and ot<.5: d(D['kor'],T(X+(-128 if i==0 else 128),y-238*ww*ss-560*(1-bk((t-A_KON-.1)/.4)))@R((-24 if i==0 else 24)+3*math.sin(t*4))@Z(.60))
        if t>A_OT+.15: lep(fr,D['jd'][i],x-(120 if i==0 else -120),y-250,1,bk((t-A_OT-.15-.1*i)/.25))
        if kn: 
            u=bk((t-A_KON-.55-.15*i)/.25); yy=606+424; lep(fr,D['cis'][i] if ot<.5 else D['cen'][i],x,yy,1,u if ot<.5 else bk((t-A_OT-.35)/.25)); 
            if ot>.5: lep(fr,D['zl'][i],x+(-128 if i==0 else 128),606+214,1,bk((t-A_OT-.5)/.25))
    # rozhodca Skrbloot
    if not kn: o,a=('ok',22+8*math.sin(t*5)) if t<A_BOJ-.25 else ('sok',150+14*math.sin(t*13))
    else: o,a='rad',150+16*math.sin(t*14)
    my=-26*abs(math.sin(t*7))*(1 if kn else .15); mr(D,fr,C@T(540,1040+my)@R(3*math.sin(t*3))@Z(.45),o,(a,0),(-a,0),v=v//2)
    if t<A_BOJ+.2: d(D['vs'],T(540,560)@R(5*math.sin(t*4))@Z(1+.05*math.sin(t*8)))
    fr=vinet(fr,D['VG'])
    if not kn: a=1-ez((t-A_BOJ-.1)/.2); lep(fr,D['T1'],540,136); lep(fr,D['T2'],540,276,1,1+.02*math.sin(tt*7)); lep(fr,D['i'],540,1660,a)
    for j in range(3):
        u=tt-(A_BOJ-1.65+.55*j)
        if 0<=u<.55: lep(fr,D['odp'][j],540,1370,cl(u*12)*(1-cl((u-.42)/.13)),1.5-.5*eo(u/.2))
    if kn and tt<A_OT+.2: a=1-ez((tt-A_OT)/.2); u=bk((tt-A_KON-.1)/.25); lep(fr,D['R1'],540,146,a,u); lep(fr,D['R2'],540,272,a,bk((tt-A_KON-.25)/.25)); lep(fr,D['sp'],540,1122,a*cl((tt-A_KON-.9)/.2))
    if tt>A_OT+.1: lep(fr,D['K1'],540,122,1,bk((tt-A_OT-.1)/.22)); lep(fr,D['K2'],540,284,1,bk((tt-A_OT-.22)/.22)); lep(fr,D['K3'],540,1300,1,bk((tt-A_OT-.6)/.22)); lep(fr,D['w'],540,1400,cl((tt-A_OT-.8)/.2)); lep(fr,D['p'],540,1476,cl((tt-A_OT-.8)/.2))
    return fr
def inv(y): # inverzná k ez
    a,b=0.,1.
    for _ in range(18):
        m=(a+b)/2
        if m*m*(3-2*m)<y: a=m
        else: b=m
    return a
def blit(fr,I,X,Y,dole=True):
    h,w=I.shape[:2]; x=int(X-w/2); y=int(Y-h) if dole else int(Y-h/2)
    if x>=W or y>=H or x+w<=0 or y+h<=0: return
    if x<0 or y<0 or x+w>W or y+h>H:
        xa,ya=max(0,-x),max(0,-y); I=I[ya:min(h,H-y),xa:min(w,W-x)]; x+=xa; y+=ya
        if I.shape[0]<=0 or I.shape[1]<=0: return
    r=fr[y:y+I.shape[0],x:x+I.shape[1]]; r[:]=cv2.add(cv2.multiply(r,cv2.cvtColor(255-I[...,3],cv2.COLOR_GRAY2BGR),scale=1/255.),I[...,:3])
def zvuk_armady(P,cesta):
    z=Zvuk(A_T); z.hudba('pochod',A_T,.75); [z.tik(A_BOJ-1.65+.55*j,2) or z.ton(A_BOJ-1.65+.55*j,660,.3,.22,8) for j in range(3)]; z.pisk(A_BOJ); r=random.Random(2)
    for j in range(46): t=A_BOJ+.35+r.random()*(A_KON-A_BOJ-.5); z.uder(t,.16+.2*r.random()); r.random()<.5 and z.ton(t,r.uniform(1800,3200),.12,.07,22)
    z.uder(A_KON,1.); z.cink(A_KON+.1,1.3); z.dav(A_KON,3.0,.8); z.pop(A_KON+.55); z.pop(A_KON+.7); [z.pop(A_OT+x,.8) for x in (.1,.22,.6)]; z.uloz(cesta)
# ================= 2. SKRBLOOT vs. CENA (box) =================
def cenovka(txt,o='zla'): # nafúkaná cenovka; stred 0,0, polomer asi 270x215
    q=[k(el(-95,212,66,34),(150,26,20),20),k(el(95,212,66,34),(150,26,20),20),k(el(-272,40,52,48),(206,40,30),30),k(el(272,40,52,48),(206,40,30),30),k([(0,-206),(-30,-250),(6,-286),(40,-262)],(240,232,214),8,line=13),k(el(0,0,270,215),CER,95),k(el(0,-182,24,20),ZLA,12)]
    if o=='zla': q+=[z for x in (-82,82) for z in (k(el(x,-92,46,38),BIE,16),k(el(x+(-12),-86,19,19),TMA,7,t=0),k(el(x-18,-94,6,6),(255,255,255),3,t=0))]+[k([(-150,-150),(-84,-134),(-34,-104)],TMA,9,line=24),k([(150,-150),(84,-134),(34,-104)],TMA,9,line=24),k([(-56,128),(0,116),(58,132)],TMA,8,line=17,t=.2)]
    elif o=='bol': q+=[z for x,m in ((-82,1),(82,-1)) for z in (k([(x-34*m,-122),(x+24*m,-94),(x-34*m,-66)],TMA,8,False,line=19,t=.2),)]+[k(el(0,136,44,30),PIR,14,t=.3),k([(-30,122),(30,122),(24,136),(-24,136)],BIE,7,False,t=0)]
    else: q+=[z for x in (-82,82) for z in (k([(x-30,-122),(x+30,-62)],TMA,8,line=20,t=.2),k([(x+30,-122),(x-30,-62)],TMA,8,line=20,t=.2))]+[k([(-50,138),(-16,122),(18,138),(52,122)],TMA,7,line=15,t=0),k(el(34,160,26,30),(240,120,120),12,t=.3)]
    return q+[tx(txt,0,28,122,BIE,13,mw=440)]
def hviezda(n,R1,R2,f,seed=1): r=random.Random(seed); return [k([((R1*r.uniform(.85,1.1) if i%2==0 else R2)*math.cos(i*math.pi/n),(R1*r.uniform(.85,1.1) if i%2==0 else R2)*math.sin(i*math.pi/n)) for i in range(2*n)],f,16,False,t=.6)]
RINGY=[((92,60,140),(226,206,170),(44,104,176)),((40,96,120),(230,214,186),(206,60,44)),((130,56,56),(214,214,206),(40,120,90)),((60,84,60),(232,200,150),(120,60,150))] # stena, plátno, okraj
B_HIT=[2.15,2.90,3.60,4.25,4.85,5.40,5.90]; B_KO,B_V,B_OT,B_T=6.75,8.25,10.4,13.2
B_F=[0,.10,.22,.34,.47,.60,.72,.84,1]
def txo(A): return Obr(A,A.shape[1]/2,A.shape[0]/2)
def priprav_box(P):
    D={}; maskot(D); g=P['hry'][0]; D['rukavica']=[S(rukavica(),seed=i) for i in (1,8)]; ri=RINGY[P.get('vzhlad',0)%len(RINGY)]; D['bg']=pozadie(ri[0],.62)
    D['ring']=S([k([(-760,0),(760,0),(760,900),(-760,900)],ri[1],60,False)],seed=5); D['okraj']=S([k([(-760,0),(760,0),(760,74),(-760,74)],ri[2],30,False)],seed=6)
    D['lano']=[S([k([(-620,0),(-300,9),(0,3),(300,10),(620,0)],c,12,line=27)],seed=i+1) for i,c in enumerate((CER,BIE,(60,130,210)))]; D['stlp']=S([k([(-34,0),(34,0),(38,470),(-38,470)],(70,66,84),24,False),k(el(0,-6,46,34),ZLA,24)]+[k([(-46,90+128*i-26),(46,90+128*i-26),(46,90+128*i+26),(-46,90+128*i+26)],c,16) for i,c in enumerate((CER,BIE,(60,130,210)))])
    r=random.Random(5); far=[(150,100,70),(110,74,150),(84,120,150),(160,130,60),(120,60,80),(70,120,90)]; D['dav']=[]
    for j in range(3):
        q=[]
        for i in range(11): x=-560+i*112+r.uniform(-14,14); y=r.uniform(-10,10); c=far[r.randrange(6)]; q+=[k(el(x,y+74,58,56),c,26),k(el(x,y,36,38),(232,178,138),24),k([(x-38,y-6),(x-30,y-36),(x,y-46),(x+30,y-36),(x+38,y-6),(x,y-18)],[(70,44,30),(40,34,32),(196,150,60),(130,60,34)][r.randrange(4)],12),k(el(x-12,y+4,4,5),TMA,3,t=0),k(el(x+12,y+4,4,5),TMA,3,t=0),k(el(x,y+20,8,6),PIR,4,t=0)]
        D['dav'].append(S(q,seed=j+1))
    ce=[g['o']-(g['o']-g['n'])*f for f in B_F]; D['c']=[S(cenovka(eur(x),'zla' if i==0 else 'bol'),seed=i+1) for i,x in enumerate(ce)]; D['cz']=[D['c'][0]]+[S(cenovka(eur(x),'zla'),seed=i+1) for i,x in enumerate(ce[:-1]) if i>0]; D['cko']=S(cenovka(eur(g['n']),'ko'),seed=3)
    D['hv']=[S(hviezda(9,150,74,ZLA,i)+hviezda(8,84,42,BIE,i+4),seed=i) for i in (1,2,3)]; D['ob']=obal(g['img']); D['kon']=[S([k([(-13,-8),(13,-8),(13,8),(-13,8)],c,6,False,t=.3)],pad=14,seed=2) for c in (CER,ZLA,(60,130,210),(110,190,90),BIE)]
    D['bum']=[txo(png([x],ANTON,120,[ZT],11)) for x in ('BUM!','PRÁSK!','BÁC!','TRESK!','BUM!','PRÁSK!','BÁC!')]; D['ko']=txo(png(['K.O.!'],ANTON,330,[ZT],20))
    D['T1']=png(eur(g['o']).replace(' ',' ')+'?!',ANTON,170,[CE,CE],12); D['T2']=png('TOTO NEZAPLATÍM!',ANTON,112,[BI],10); D['F1']=png('SKRBLOOT vs. CENA',ANTON,122,[ZT,BI,CE],10); D['m']=dvaR(g['m'].upper(),62,520,None,7)
    D['V1']=png(g['m'].upper(),ANTON,112,[BI],10); D['cn']=png([eur(g['n'])],ANTON,178,[CI],bg=(255,212,40,255)); D['co']=png([eur(g['o'])],ANTON,84,[(235,235,235,255)],7); h,w=D['co'].shape[:2]; im=D['co'].copy(); cv2.line(im,(8,int(h*.66)),(w-8,int(h*.44)),(34,48,226,255),13,cv2.LINE_AA); D['co']=im; D['zl']=png([f"-{g['d']} %"],ANTON,92,[BI],bg=(226,48,34,255))
    D['K1']=png('ZA TÚTO CENU',ANTON,112,[BI],10); D['K2']=png('BERIEŠ?',ANTON,176,[ZT],12); D['K3']=png('Napíš ÁNO alebo NIE do komentára',DM,48,[CI],bg=(255,212,40,255)); D['w']=png(['skrbloot.sk'],DM,44,[BI],bg=(20,16,14,235)); D['p']=png(P['pata'],DM,28,None,3); return D
def kresli_box(D,P,tt):
    t=round(tt*15)/15; v=int(t*15)//2; fr=np.empty((H,W,3),np.uint8); q=sum(11*math.exp(-(t-h)*10) for h in B_HIT if h<=t<h+.5)+(26*math.exp(-(t-B_KO)*6) if t>=B_KO else 0); sx,sy=int(q*math.sin(t*91)),int(q*math.cos(t*77)); sx,sy=max(-39,min(39,sx)),max(-39,min(39,sy)); fr[:]=D['bg'][40+sy:40+sy+H,40+sx:40+sx+W]; C=T(sx,sy); d=lambda s,M,al=1.: draw(fr,s.img,s,C@M,al); ko=t>=B_KO; vy=ez((t-B_V)/.4)
    jas=1. if ko else (.45 if any(h<=t<h+.35 for h in B_HIT) else .16)
    for j,y in enumerate((640,720,800)): d(D['dav'][j],T(540+(20 if j%2 else -20),y+40-34*jas*abs(math.sin(t*(8+j)+j*1.7))))
    d(D['stlp'],T(46,850)); d(D['stlp'],T(1034,850)); d(D['ring'],T(540,1230)); [d(D['lano'][i],T(540,938+128*i+4*math.sin(t*9+i)*jas)) for i in range(3)]; d(D['okraj'],T(540,1690))
    # obal hry vzadu
    cs=.66+.24*vy; cy=520+130*vy; d(D['ob'],T(540,cy)@R(1.6*math.sin(t*2.4))@Z(cs)); 
    if vy<.5: lep(fr,D['m'],540+sx,cy+192+sy,1-2*vy)
    # cenovka
    n=sum(h<=t for h in B_HIT); sc=[1.,.94,.87,.80,.73,.66,.60,.54][n]; last=B_HIT[n-1] if n else -9; e=math.exp(-(t-last)*8)*math.cos((t-last)*22) if n else 0; X,Y=800+44*max(0,e),1370
    if not ko:
        nab=1+.03*math.sin(t*5); I=D['c'][n] if n and t-last<.30 else D['cz'][n]; d(I,T(X,Y)@R(10*e+2.5*math.sin(t*4))@Z(sc*nab*(1-.20*e),sc*nab*(1+.13*e))@T(0,-235))
    elif t<B_KO+.75: u=t-B_KO; d(D['c'][8],T(X+220*u,Y-3100*u+900*u*u)@R(760*u)@Z(.52)@T(0,-120))
    if t>B_KO+1.05: u=t-B_KO-1.05; f=Y-60 if u>.28 else -200+(Y+140)*(u/.28)**2; bo=70*abs(math.sin((u-.28)*7))*math.exp(-(u-.28)*3) if u>.28 else 0; d(D['cko'],T(815,f+60-bo)@R(82)@Z(.46)@T(0,-60))
    # Skrbloot
    lu=0; a1,a2=(-38,1),(-62,1); s1=s2=1.; o='sok' if t<1.25 else 'zly'
    for i,h in enumerate(B_HIT):
        u=(t-h+.17)/.17 if t<h else 1-(t-h)/.24
        if 0<u<=1: 
            u=ez(u); lu=u*(74+16*i)
            if i%2==0: a2,s2=(-62-30*u,1),1+.42*u
            else: a1,s1=(-38-54*u,1),1+.62*u
    if t<1.25: a1,a2=(28,0),(-28,0)
    by=-10*abs(math.sin(t*9)); r=2*math.sin(t*5)+lu*.06
    if B_KO-.45<=t<B_KO+.5: # záverečný hák
        u=(t-B_KO+.45)/.45
        if u<1: r=-14*ez(u*1.6) if u<.62 else -14+26*ez((u-.62)/.38); lu=200*ez((u-.55)/.45); a2=(-20+0*u,1) if u<.62 else (-20-150*ez((u-.62)/.38),1); s2=1.1
        else: lu=200*(1-ez((u-1)/1.1)); a2=(-168,1); s2=1.35; r=10*(1-ez((u-1)/1.)); by=-60*math.sin(math.pi*cl((u-1)/1.))
    if ko and t>B_KO+.5: o='rad'; a1,a2=(150+12*math.sin(t*13),0),(-150+12*math.sin(t*13),0); by=-46*abs(math.sin(t*8)); r=5*math.sin(t*8)
    elif ko: o='rad'
    M=C@T(262+lu-44*vy,1420+by+10*vy)@R(r)@Z(.74-.11*vy); vv=v//2; dd=lambda nm,X_: draw(fr,D[nm][vv%2].img,D[nm][vv%2],M@X_)
    if not a1[1]: dd('rukavica',T(-186,-262)@R(a1[0])@Z(.92))
    if not a2[1]: dd('rukavica',T(186,-262)@R(a2[0])@Z(-.92,.92))
    dd('m_'+o,np.eye(3))
    if a1[1]: dd('rukavica',T(-120,-240)@R(a1[0])@Z(.92,.92*s1))
    if a2[1]: dd('rukavica',T(150,-250)@R(a2[0])@Z(-.92,.92*s2))
    for i,h in enumerate(B_HIT):
        u=t-h
        if 0<=u<.17: d(D['hv'][i%3],T(X-235*sc-10,Y-235*sc-20)@R(37*i)@Z(.75+2*u))
        if 0<=tt-h<.42: z=tt-h; d(D['bum'][i],T(560+(60 if i%2 else -40),1010-120*z)@R(-9 if i%2 else 8)@Z(bk(z/.10)*(1-ez((z-.30)/.12))+1e-3))
    if ko and t<B_KO+.2: d(D['hv'][1],T(760,1100)@R(20)@Z(1.7+2*(t-B_KO)))
    if ko: # konfety
        r_=random.Random(8)
        for j in range(54): x0,vx,vy_,f_,c=r_.uniform(0,W),r_.uniform(-60,60),r_.uniform(330,620),r_.uniform(2,8),r_.randrange(5); y=-60-r_.uniform(0,1500)+vy_*(t-B_KO)*1.25; (-40<y<H) and d(D['kon'][c],T(x0+vx*(t-B_KO)+22*math.sin(t*f_+j),y)@R(t*90*f_/3+j*40)@Z(1,max(.25,abs(math.cos(t*f_)))))
    fr=vinet(fr,D['VG'])
    if t<1.95: a=1-ez((tt-1.8)/.15); lep(fr,D['T1'],540,146,a,1+.03*math.sin(tt*9)); (tt>.75 or tt<.04) and lep(fr,D['T2'],540,284,a,bk((tt-.75)/.2) if tt>.04 else 1)
    elif tt<B_KO+.1: lep(fr,D['F1'],540,190,1,bk((tt-1.95)/.2))
    if ko and tt<B_V+.05: z=tt-B_KO; d(D['ko'],T(540,1010)@R(-8)@Z((2.2-1.2*eo(z/.16))*(1-ez((tt-B_V+.12)/.15))+1e-3))
    if tt>=B_V:
        ot=ez((tt-B_OT)/.2)
        if ot<1: lep(fr,D['V1'],540,190,1-ot,bk((tt-B_V)/.25))
        if tt>B_OT+.1: lep(fr,D['K1'],540,124,1,bk((tt-B_OT-.1)/.22)); lep(fr,D['K2'],540,298,1,bk((tt-B_OT-.24)/.22)); lep(fr,D['K3'],540,1496,1,bk((tt-B_OT-.6)/.22)); lep(fr,D['w'],540,1590,cl((tt-B_OT-.8)/.2)); lep(fr,D['p'],540,1660,cl((tt-B_OT-.8)/.2))
        lep(fr,D['co'],500,934,1,bk((tt-B_V-.2)/.22)); lep(fr,D['zl'],800,930,1,bk((tt-B_V-.35)/.22)); lep(fr,D['cn'],668,1096,1,bk((tt-B_V-.55)/.25)*(1+.02*math.sin(tt*8)))
    return fr
def zvuk_box(P,cesta):
    z=Zvuk(B_T); z.hudba('box',B_T,.75); z.pop(.75); [z.ton(1.80+o,f,1.1,v,3.2,None,'x') for o in (0,.0) for f,v in ((784,.30),(1175,.16))]
    for i,h in enumerate(B_HIT): z.sum(h-.12,.12,.12,14,700,3000); z.uder(h,1.); z.ton(h+.03,300-18*i,.22,.16,9,120)
    z.sum(B_KO-.25,.25,.25,5,500,3000); z.uder(B_KO,1.5); z.uder(B_KO+.05,1.); z.ton(B_KO+.05,300,.9,.22,2.2,1900); z.dav(B_KO+.05,4.2,1.); [z.ton(B_KO+.12+o,f,1.,.22,3.4,None,'x') for o in (0,.22,.44) for f in (784,1175)]; z.uder(B_KO+1.33,.7); z.cink(B_V+.55,1.4); [z.pop(B_V+x,.8) for x in (0,.2,.35)]; [z.pop(B_OT+x,.8) for x in (.1,.24,.6)]; z.uloz(cesta)
# ================= 3. NA VÁHE (jedlo proti hrám) =================
PLA,MAS,SAL,RAJ=(236,196,128),(150,84,42),(120,190,60),(226,60,44)
def tvar(y,x=0,m=1.): # oči a úsmev
    return [z for sx in (-1,1) for z in (k(el(x+sx*44*m,y,25*m,28*m),BIE,11),k(el(x+sx*44*m+3,y+4,11*m,13*m),TMA,5,t=0),k(el(x+sx*44*m,y-3,4,4),(255,255,255),2,t=0))]+[k([(x-26*m,y+38*m),(x,y+52*m),(x+26*m,y+38*m)],TMA,6,line=11*m,t=0)]
def j_kebab(): # 0,0 = spodok
    q=[k(el(0,-190,150,120),PLA,46)]
    q+=[k(el(x,y,44,30,a=a),SAL,14) for x,y,a in ((-120,-226,-30),(-66,-276,-10),(0,-292,0),(66,-276,12),(120,-226,32))]+[k(el(x,y,58,19,a=a),MAS,12) for x,y,a in ((-84,-236,-38),(-30,-262,14),(34,-256,-18),(88,-232,34),(0,-228,4))]+[k(el(x,y,30,28),RAJ,13) for x,y in ((-52,-226),(58,-214))]+[k([(-96,-214),(-50,-244),(-10,-214),(36,-240),(92,-210)],BIE,9,line=17)]
    return q+[k([(-152,-196),(-80,-172),(0,-166),(80,-172),(152,-196),(140,-90),(84,-18),(0,0),(-84,-18),(-140,-90)],(226,180,108),52),k([(-122,-66),(-60,-78),(0,-70),(60,-80),(122,-66),(84,-8),(0,10),(-84,-8)],BIE,20),k([(-108,-42),(0,-46),(108,-42)],CER,8,line=16,t=.2)]+tvar(-128)
def j_pizza(): return [k([(-160,-250),(0,-290),(160,-250),(168,-206),(0,-236),(-168,-206)],(206,140,66),24),k([(-150,-222),(0,-250),(150,-222),(20,0),(-20,0)],(255,206,84),32,False)]+[k(el(x,y,31,29),(196,44,36),12) for x,y in ((-84,-186),(84,-186),(0,-60))]+[k(el(x,y,13,10),(70,120,50),6) for x,y in ((-30,-212),(36,-206),(46,-90))]+tvar(-150,0,.95)
def j_burger(): return [k([(-150,-74),(150,-74),(146,-24),(110,0),(-110,0),(-146,-24)],(222,156,74),26),k([(-164,-96),(164,-96),(160,-62),(-160,-62)],MAS,17),k([(-160,-116),(160,-116),(120,-84),(60,-112),(0,-80),(-60,-112),(-120,-84)],(255,204,60),10,False),k([(-168,-126),(-110,-104),(-56,-128),(0,-104),(56,-128),(110,-104),(168,-126),(130,-146),(-130,-146)],SAL,13),k([(-154,-136),(-150,-206),(-90,-272),(0,-292),(90,-272),(150,-206),(154,-136)],(230,164,80),60)]+[k(el(x,y,9,6,a=a),(255,240,200),4,t=.2) for x,y,a in ((-70,-256,-30),(-20,-272,10),(34,-262,40),(84,-244,20),(0,-246,-15))]+tvar(-206)
def j_kino():
    q=[k(el(x,y,34,30),c,17) for x,y,c in ((-96,-250,(255,236,176)),(-40,-282,(255,244,206)),(22,-290,(255,232,160)),(80,-262,(255,244,206)),(-70,-226,(255,244,206)),(-8,-244,(255,232,160)),(50,-230,(255,246,214)),(104,-228,(255,236,176)))]
    q+=[k([(-124,-214),(124,-214),(96,0),(-96,0)],BIE,26,False)]+[k([(a,-212),(a+46,-212),(b+36,-2),(b,-2)],CER,12,False,t=.2) for a,b in ((-120,-94),(-26,-20),(70,56))]; return q+tvar(-128)
JEDLO=dict(kebab=(j_kebab,7.,'KEBAB','ZA JEDEN KEBAB?','KEBAB','kebab',(120,176,160)),pizza=(j_pizza,9.,'PIZZA','ZA JEDNU PIZZU?','PIZZA','pizza',(210,120,90)),burger=(j_burger,8.,'BURGER','ZA JEDEN BURGER?','BURGER','burger',(224,170,80)),kino=(j_kino,8.5,'KINO','ZA LÍSTOK DO KINA?','KINO','lístok do kina',(120,120,190)))
V_0,V_K=2.3,1.42
def v_casy(P): a=V_0+V_K*len(P['hry']); return a+.15,a+2.7,a+5.6 # výsledok, otázka, koniec
def priprav_vaha(P):
    D={}; maskot(D); f=JEDLO[P['jedlo']]; D['bg']=pozadie(f[6],.80); D['stol']=S([k([(-760,0),(760,0),(760,700),(-760,700)],(150,98,56),50,False)],seed=5)
    D['jedlo']=S(f[0](),seed=2); D['rameno']=S([k([(-316,0),(-150,-16),(0,-26),(150,-16),(316,0)],(196,160,70),17,line=36),k(el(0,-24,46,46),ZLA,26),k(el(-316,0,24,24),ZLA,14),k(el(316,0,24,24),ZLA,14)]); D['noha']=S([k([(-20,0),(20,0),(28,560),(-28,560)],(180,146,64),20,False),k([(-170,600),(-130,556),(130,556),(170,600),(150,622),(-150,622)],(196,160,70),24)])
    D['miska']=S([k([(0,0),(-150,238)],(120,96,50),5,line=9),k([(0,0),(150,238)],(120,96,50),5,line=9),k([(-196,232),(0,252),(196,232),(150,292),(0,312),(-150,292)],(214,178,84),26)]); 
    D['ob']=[obal(g['img']) for g in P['hry']]; D['men']=[png(g['m'].upper(),ANTON,84,None,9,mw=900) for g in P['hry']]; D['cen']=[png([eur(g['n'])],ANTON,100,[CI],bg=(255,212,40,255)) for g in P['hry']]
    sp=0; D['su']=[png(['0,00 €'],ANTON,84,[ZT],9)]
    for g in P['hry']: sp+=g['n']; D['su'].append(png([eur(sp)],ANTON,84,[ZT],9))
    D['jc']=png(['asi',f"{P['cena']:g} €".replace('.',',')],ANTON,84,[BI],9); D['T1']=png('KOĽKO HIER KÚPIŠ',ANTON,116,[BI],10); D['T2']=png(f[3],ANTON,136,[ZT],11); N=len(P['hry']); hv='HRY' if 2<=N<=4 else 'HIER'
    D['R0']=png([str(N),hv+'!'],ANTON,250,[ZT],16); D['R1']=png(['SPOLU',eur(sp)],ANTON,112,[BI,ZT],10); D['K1']=png([f[4],'ALEBO'],ANTON,122,[BI],10); D['K2']=png([str(N),hv+'?'],ANTON,170,[ZT],12); D['K3']=png(f"Napíš {f[4]} alebo HRY do komentára",DM,46,[CI],bg=(255,212,40,255)); D['w']=png(['skrbloot.sk'],DM,44,[BI],bg=(20,16,14,235)); D['p']=png(P['pata'],DM,28,None,3); return D
def kresli_vaha(D,P,tt):
    t=round(tt*15)/15; v=int(t*15)//2; N=len(P['hry']); tv,to,tk=v_casy(P); fr=np.empty((H,W,3),np.uint8); PAD=[V_0+V_K*i+1.12 for i in range(N)]; q=sum(9*math.exp(-(t-h)*9) for h in PAD if h<=t<h+.6)+(14*math.exp(-(t-.30)*8) if t>=.30 else 0); sx,sy=int(q*math.sin(t*91)),int(q*math.cos(t*77)); fr[:]=D['bg'][40+sy:40+sy+H,40+sx:40+sx+W]; C=T(sx,sy); d=lambda s,M,al=1.: draw(fr,s.img,s,C@M,al)
    d(D['stol'],T(540,1476)); d(D['noha'],T(540,930))
    # naklonenie: jedlo dole, hry ho postupne vyvážia
    sp=0; th=-13. if t>=.30 else 0
    if t>=.30: th=-13*bk((t-.30)/.45)
    for i,h in enumerate(PAD):
        cel=-13+ (26 if i==N-1 else 13*(sp+P['hry'][i]['n'])/P['cena'])*1.; pred=-13+13*sp/P['cena']; sp+=P['hry'][i]['n']
        if t>=h: u=t-h; w=1-math.exp(-u*5)*math.cos(u*9); th=pred+(( -13+13*sp/P['cena'] if i<N-1 else 7)-pred)*w
    b=T(540,936)@R(th); d(D['rameno'],b); L=(b@np.array([-316,0,1]))[:2]; Pp=(b@np.array([316,0,1]))[:2]; ky=2.2*math.sin(t*3)*math.exp(-0*t)
    dy=-300*(1-cl(t/.30)**2) if t<.30 else 0
    for X,Y,co in ((L[0],L[1],0),(Pp[0],Pp[1],1)):
        M=T(X,Y)@R(ky*(1 if co else -1)); 
        if co==0: sk=1+.10*math.exp(-(t-.30)*7)*math.sin((t-.30)*26) if t>=.30 else 1; d(D['jedlo'],M@T(0,250+dy)@Z(.86*(2-sk),.86*sk))
        else:
            kde=[(-104,-3),(104,4),(-36,2),(38,-5),(0,3)] if N>3 else [(-92,-4),(92,4),(0,0)]
            for i in range(N):
                if t>=PAD[i]: u=t-PAD[i]; x,r=kde[i%len(kde)]; d(D['ob'][i],M@T(x,252-118-(24 if i>1 else 0)-(16 if i>3 else 0)-22*abs(math.sin(u*11))*math.exp(-u*6))@R(r)@Z(.46))
        d(D['miska'],M)
    # Skrbloot pod váhou
    ko=t>=tv; o='rad' if ko or any(h<=t<h+.45 for h in PAD) else ('sok' if t<1.1 else 'ok'); a=150+14*math.sin(t*13) if ko else (150 if o=='rad' else (60 if o=='sok' else 24+7*math.sin(t*5))); my=-44*abs(math.sin(t*8)) if ko else (-26 if o=='rad' else -5*abs(math.sin(t*5)))
    mr(D,fr,C@T(540,1580+my)@R(2.5*math.sin(t*3))@Z(.50),o,(a,0),(-a,0),v=v//2)
    if t>=.30: lep(fr,D['jc'],L[0]+sx,max(1306,L[1]+366)+sy,1,bk((t-.45)/.2))
    n=sum(h<=t for h in PAD)
    if t>V_0: u=t-PAD[n-1] if n else 9; lep(fr,D['su'][n],Pp[0]+sx,Pp[1]+366+sy,1,1+.35*math.exp(-u*9))
    # padajúca hra
    for i,h in enumerate(PAD):
        z=t-(h-1.12)
        if 0<=z<1.12:
            if z<.80: s=bk(z/.22)*1.06; x,y,r=540,640,2*math.sin(z*6); al=1.
            else: u=(z-.80)/.32; s=1.06+(.46-1.06)*ez(u); x=540+(Pp[0]-540)*ez(u); y=640-90*math.sin(math.pi*u)+(Pp[1]+134-640)*u*u; r=(-14)*math.sin(math.pi*u); al=1-ez(u*2.5)
            d(D['ob'][i],T(x,y)@R(r)@Z(s+1e-3)); lep(fr,D['cen'][i],742,846,al,bk((z-.12)/.2) if z<.8 else 1)
    fr=vinet(fr,D['VG'])
    for i,h in enumerate(PAD):
        z=tt-(h-1.12)
        if 0<=z<1.12: lep(fr,D['men'][i],540,276,1-ez((z-.95)/.15),bk(z/.18))
    if tt<V_0: a=1-ez((tt-V_0+.15)/.15); lep(fr,D['T1'],540,190,a); lep(fr,D['T2'],540,340,a,1+.02*math.sin(tt*7))
    if ko and tt<to+.15: a=1-ez((tt-to)/.15); lep(fr,D['R0'],540,300,a,bk((tt-tv)/.25)*(1+.02*math.sin(tt*9))); lep(fr,D['R1'],540,560,a,bk((tt-tv-.35)/.25))
    if tt>to+.1:
        for i in range(N): u=bk((tt-to-.25-.07*i)/.22); w=min(300,960//N); s=min(.62,w/362*.98); draw(fr,D['ob'][i].img,D['ob'][i],T(540+(i-(N-1)/2)*w,650)@R(2*math.sin(tt*3+i))@Z(max(1e-3,s*u)))
        lep(fr,D['K1'],540,170,1,bk((tt-to-.1)/.22)); lep(fr,D['K2'],540,336,1,bk((tt-to-.22)/.22)); lep(fr,D['K3'],540,862,1,bk((tt-to-.6)/.22)); lep(fr,D['w'],540,1632,cl((tt-to-.8)/.2)); lep(fr,D['p'],540,1696,cl((tt-to-.8)/.2))
    return fr
def zvuk_vaha(P,cesta):
    tv,to,tk=v_casy(P); z=Zvuk(tk); z.hudba('kebab',tk,.8); z.uder(.30,1.3); z.ton(.32,240,.5,.2,5,90)
    for i in range(len(P['hry'])): a=V_0+V_K*i; z.pop(a+.03); z.sum(a+.82,.28,.14,5,500,2600); z.uder(a+1.12,.8); z.cink(a+1.14,.8)
    z.dav(tv,2.4,.8); z.uder(tv,1.); z.cink(tv+.1,1.4); z.pop(tv+.35); [z.pop(to+x,.8) for x in (.1,.22,.6)]; z.uloz(cesta)
# ================= spoločné =================
FORMATY={'armady':(priprav_armady,kresli_armady,zvuk_armady,lambda P:A_T),'box':(priprav_box,kresli_box,zvuk_box,lambda P:B_T),'vaha':(priprav_vaha,kresli_vaha,zvuk_vaha,lambda P:v_casy(P)[2])}
_D=_P=_F=None
def _init(sub):
    global _D,_P,_F; _D,_P,f=pickle.load(open(sub,'rb')); _F=FORMATY[f][1]; cv2.setNumThreads(1)
def _cast(q):
    i,a,b,out=q; f=f'{out}.c{i}.mp4'; p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-vf','format=yuv420p','-c:v','libx264','-preset','veryfast','-threads','1','-crf','21','-maxrate','4600k','-bufsize','7M','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',f],stdin=subprocess.PIPE)
    for n in range(a,b): p.stdin.write(_F(_D,_P,n/FPS).tobytes())
    p.stdin.close(); assert p.wait()==0; return f
def priprav(fmt,P):
    D=FORMATY[fmt][0](P); yy,xx=np.mgrid[0:H,0:W].astype(np.float32); d=np.hypot((xx-W*.5)/W,(yy-H*.46)/H*1.05); v=np.clip(1.10-.75*np.clip(d-.24,0,2)**1.25,.35,1); D['VG']=np.dstack([v*246,v*251,v*255]).clip(0,255).astype(np.uint8); return D
def vyrob(fmt,P,video,jadra=None):
    D=priprav(fmt,P); sub=video+'.pkl'; pickle.dump((D,P,fmt),open(sub,'wb')); N=int(FORMATY[fmt][3](P)*FPS); j=jadra or max(1,min(4,os.cpu_count() or 2)); h=[int(N*x/j)//2*2 for x in range(j)]+[N]
    with mp.get_context('spawn').Pool(j,_init,(sub,)) as p: C=p.map(_cast,[(i,h[i],h[i+1],video) for i in range(j)],chunksize=1)
    wav=video+'.wav'; FORMATY[fmt][2](P,wav); zo=video+'.txt'; open(zo,'w').write(''.join(f"file '{os.path.basename(c)}'\n" for c in C)); subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',zo,'-i',wav,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart',video],check=True)
    for f in C+[wav,zo,sub]: os.remove(f)
def nahlad(fmt,P,casy,cesta,n=6):
    D=priprav(fmt,P); I=[cv2.resize(FORMATY[fmt][1](D,P,x),(360,640),interpolation=cv2.INTER_AREA) for x in casy]; I+=[np.zeros_like(I[0])]*(-len(I)%n); cv2.imwrite(cesta,np.vstack([np.hstack(I[j:j+n]) for j in range(0,len(I),n)]),[cv2.IMWRITE_JPEG_QUALITY,88])
