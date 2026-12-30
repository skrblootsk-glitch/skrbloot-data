# Plastelína: každý tvar sa nafúkne (výška podľa vzdialenosti od okraja), osvetlí a dostane odtlačky prstov.
import numpy as np, cv2, cairocffi as cairo, math, random, os
FONTY=os.environ.get('SKR_FONTY') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'fonts')
def spl(P,closed=True,n=10):
    P=[np.array(p,float) for p in P]; Q=[P[-1]]+P+[P[0],P[1]] if closed else [2*P[0]-P[1]]+P+[2*P[-1]-P[-2]]; o=[]
    for i in range(1,len(Q)-2):
        for k in range(n): u=k/n; o.append(.5*(2*Q[i]+(Q[i+1]-Q[i-1])*u+(2*Q[i-1]-5*Q[i]+4*Q[i+1]-Q[i+2])*u*u+(3*Q[i]-Q[i-1]-3*Q[i+1]+Q[i+2])*u**3))
    return o if closed else o+[P[-1]]
def el(x,y,rx,ry=None,n=18,a=0): 
    c,s=math.cos(math.radians(a)),math.sin(math.radians(a)); return [(x+rx*math.cos(i*2*math.pi/n)*c-(ry or rx)*math.sin(i*2*math.pi/n)*s,y+rx*math.cos(i*2*math.pi/n)*s+(ry or rx)*math.sin(i*2*math.pi/n)*c) for i in range(n)]
def k(P,f,r=26,sm=True,line=None,t=1.): return dict(P=P,f=f,r=r,sm=sm,line=line,t=t)
def tx(t,x,y,v,f,r=9,font='ArchivoBlack-Regular.ttf',mw=None,tien=1.): # nápis vytlačený z plastelíny, stred v x,y
    from PIL import Image, ImageDraw, ImageFont
    import os
    p=os.path.join(FONTY,font); F=ImageFont.truetype(p,int(v))
    while mw and F.getlength(t)>mw: v-=2; F=ImageFont.truetype(p,int(v))
    b=F.getbbox(t,anchor='ls'); w,h=b[2]-b[0]+8,b[3]-b[1]+8; m=Image.new('L',(w,h),0); ImageDraw.Draw(m).text((4-b[0],4-b[1]),t,font=F,fill=255,anchor='ls'); x0,y0=x-w/2,y-h/2
    return dict(P=[(x0,y0),(x0+w,y0),(x0+w,y0+h),(x0,y0+h)],f=f,r=r,sm=False,line=None,t=tien,M=np.array(m).astype(np.float32)/255)
def odt(H,W,rng): # hrboľky a odtlačky prstov
    n=lambda s: cv2.resize(rng.normal(0,1,(max(3,int(H/s)+3),max(3,int(W/s)+3))).astype(np.float32),(W,H),interpolation=cv2.INTER_CUBIC)
    h=n(46)*2.6+n(17)*.75+n(5)*.12; yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    for _ in range(max(1,int(H*W/52000))):
        cx,cy,a,R=rng.uniform(0,W),rng.uniform(0,H),rng.uniform(0,3.14),rng.uniform(26,40); X=(xx-cx)*math.cos(a)+(yy-cy)*math.sin(a); Y=-(xx-cx)*math.sin(a)+(yy-cy)*math.cos(a); d=np.sqrt((X/1.0)**2+(Y/1.35)**2); w=np.exp(-(d/R)**4); h+=w*(.20*np.sin(np.sqrt(X**2*1.4+(Y+18)**2)*1.15)-1.3)
    return h
Lx=np.array([-.46,-.62,.64]); Lx=Lx/np.linalg.norm(Lx); Hv=(Lx+np.array([0,0,1.])); Hv/=np.linalg.norm(Hv)
def svetlo(h,C,rng,m=None):
    gx=cv2.Sobel(h,cv2.CV_32F,1,0,ksize=3)/8; gy=cv2.Sobel(h,cv2.CV_32F,0,1,ksize=3)/8; nz=1/np.sqrt(gx*gx+gy*gy+1); d=np.clip((-gx*Lx[0]-gy*Lx[1]+Lx[2])*nz,0,1); s=np.clip((-gx*Hv[0]-gy*Hv[1]+Hv[2])*nz,0,1)**34
    sh=.36+.86*d; o=C*sh[...,None]; o+=((1-sh)[...,None].clip(0,1))*C*np.array([.10,.02,.0],np.float32); return o+(s*62)[...,None]
class S:
    def __init__(s,T,pad=44,seed=1,sh=1.):
        rng=np.random.default_rng(seed); j=random.Random(seed); s.img=None
        Ps=[(spl([(x+j.uniform(-1.3,1.3),y+j.uniform(-1.3,1.3)) for x,y in q['P']],q['line'] is None) if q['sm'] else [np.array(p,float) for p in q['P']]) for q in T]; A=np.vstack([np.array(p) for p in Ps]); x0,y0=np.floor(A.min(0)-pad).astype(int); x1,y1=np.ceil(A.max(0)+pad).astype(int); W,H=int(x1-x0),int(y1-y0); s.px,s.py,s.W,s.H=-x0,-y0,W,H
        rgb=np.zeros((H,W,3),np.float32); al=np.zeros((H,W),np.float32)
        for q,P in zip(T,Ps):
            sf=cairo.ImageSurface(cairo.FORMAT_A8,W,H); c=cairo.Context(sf); c.translate(-x0,-y0); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(*P[0]); [c.line_to(*p) for p in P[1:]]
            if q['line']: c.set_line_width(q['line']); c.stroke()
            else: c.close_path(); c.fill()
            sf.flush(); m=np.frombuffer(sf.get_data(),np.uint8).reshape(H,sf.get_stride())[:,:W].astype(np.float32)/255
            if 'M' in q: # nápis
                m=np.zeros((H,W),np.float32); X,Y=int(round(P[0][0]-x0)),int(round(P[0][1]-y0)); mm=q['M']; m[Y:Y+mm.shape[0],X:X+mm.shape[1]]=mm
            r=q['r']; d=cv2.distanceTransform((m>.5).astype(np.uint8),cv2.DIST_L2,5); u=np.clip(d/r,0,1); h=np.sqrt(np.clip(1-(1-u)**2,0,1))*r*.92; h=cv2.GaussianBlur(h,(0,0),max(1.2,r*.07))+odt(H,W,rng)*min(1,r/18)
            z=min(1.6,r/22)*q['t']; 
            if z>0: S_=cv2.GaussianBlur(cv2.warpAffine(m,np.float32([[1,0,7*z],[0,1,11*z]]),(W,H)),(0,0),6*z)*.50*sh; rgb*=(1-S_)[...,None]; al=al+S_*(1-al)
            col=np.array(q['f'],np.float32)[None,None]*(1+.035*cv2.resize(rng.normal(0,1,(H//30+3,W//30+3)).astype(np.float32),(W,H),interpolation=cv2.INTER_CUBIC))[...,None]; C=svetlo(h,col,rng); rgb=rgb*(1-m[...,None])+C*m[...,None]; al=al*(1-m)+m
        s.img=np.dstack([np.clip(rgb[...,::-1],0,255),np.clip(al,0,1)*255]).round().astype(np.uint8)
def stena(H,W,f,seed=3,tehly=True,hrb=1.5):
    rng=np.random.default_rng(seed); h=odt(H,W,rng)*hrb; yy,xx=np.mgrid[0:H,0:W].astype(np.float32); wx=xx+5*np.sin(yy*.02); wy=yy+5*np.sin(xx*.017)
    if tehly: r=np.floor(wy/104); a=np.minimum((wy%104),104-(wy%104)); v=(wx+(r%2)*110)%220; b=np.minimum(v,220-v); d=np.minimum(a,b); h+=np.sqrt(np.clip(1-(1-np.clip(d/15,0,1))**2,0,1))*13; C=np.array(f,np.float32)[None,None]*(1+.06*np.sin(r*2.3+np.floor((wx+(r%2)*110)/220)*4.1))[...,None]
    else: C=np.broadcast_to(np.array(f,np.float32),(H,W,3)).copy()
    return np.clip(svetlo(h,C,rng)[...,::-1],0,255).astype(np.uint8)
def draw(fr,I,sp,M,al=1.):
    M=M@np.array([[1,0,-sp.px],[0,1,-sp.py],[0,0,1.]]); h,w=I.shape[:2]; C=(M@np.array([[0,w,w,0],[0,0,h,h],[1,1,1,1]]))[:2]; x0,y0=np.maximum(0,np.floor(C.min(1))).astype(int); x1=min(fr.shape[1],int(np.ceil(C[0].max()))); y1=min(fr.shape[0],int(np.ceil(C[1].max())))
    if x1<=x0 or y1<=y0: return
    m=M[:2].copy(); m[:,2]-=[x0,y0]; X=cv2.warpAffine(I,m,(int(x1-x0),int(y1-y0)),flags=cv2.INTER_LINEAR)
    if al<1: X=cv2.convertScaleAbs(X,alpha=al)
    r=fr[y0:y1,x0:x1]; fr[y0:y1,x0:x1]=cv2.add(cv2.multiply(r,cv2.cvtColor(255-X[...,3],cv2.COLOR_GRAY2BGR),scale=1/255.),X[...,:3])
def T(x,y): return np.array([[1,0,x],[0,1,y],[0,0,1.]])
def R(a): a=math.radians(a); return np.array([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1.]])
def Z(x,y=None): return np.diag([x,x if y is None else y,1.])
# ---------- farby ----------
VRECE,VTMA,ZAP,ZLA,ZLT,CER,BIE,TMA,PIR=(196,136,66),(104,66,28),(214,164,96),(255,208,30),(202,154,14),(226,48,34),(250,246,236),(34,28,26),(110,40,34)
def posun(q,dx,dy,s=1.): # posunie a zmenší skupinu tvarov
    o=[]
    for z in q: z=dict(z); z['P']=[(x*s+dx,y*s+dy) for x,y in z['P']]; z['r']=max(3,z['r']*s); z['line']=z['line']*s if z['line'] else None; o.append(z)
    return o
def skrbloot(o='ok',tlap='',minca=True): # vrece s očami; 0,0 = stred spodku, výška asi 640
    c=3.0; f=lambda P:[((x-100)*c,(y-212)*c) for x,y in P]
    q=[k(f(el(74,210,22,11)),VTMA,20),k(f(el(128,210,22,11)),VTMA,20)]
    q+=[k(f([(66,48),(56,30),(70,14),(82,28),(92,6),(106,24),(120,8),(128,30),(142,34),(136,58),(120,72),(82,72),(64,58)]),ZAP,26)]
    q+=[k(f([(62,68),(34,96),(22,140),(30,186),(62,208),(100,212),(140,208),(170,186),(178,140),(166,96),(138,68),(100,66)]),VRECE,120)]
    q+=[k(f([(62,58),(100,68),(140,58),(142,72),(100,82),(60,72)]),VTMA,16)]
    q+=[k(f([(40,158),(68,152),(74,180),(46,186)]),ZAP,10,False)]+[k(f([(x,y),(x+6,y+dy)]),VTMA,5,line=7,t=0) for x,y,dy in ((46,162,-3),(58,159,-3),(50,180,-3),(62,177,-3))]
    q+=[k(f([(140,72),(158,84),(156,98)]),VTMA,6,line=9),k(f([(143,98),(174,106),(166,136),(136,128),(134,110)]),CER,14,False),tx('%',(154-100)*c,(118-212)*c,52,BIE,6)]
    ex=((80,122),(120,122)); r=16
    if o=='sok': q+=[z for x,y in ex for z in (k(f(el(x,y-2,19,20)),BIE,16),k(f(el(x,y-2,6,6)),TMA,6,t=0),k(f(el(x-2,y-5,2,2)),(255,255,255),3,t=0))]+[k(f([(62,92),(78,86),(92,92)]),TMA,8,line=18),k(f([(108,92),(122,86),(138,92)]),TMA,8,line=18),k(f(el(101,154,11,12)),PIR,12,t=.3)]
    elif o=='rad': q+=[k(f([(x-15,y+3),(x,y-12),(x+15,y+3)]),TMA,9,line=20,t=.3) for x,y in ex]+[k(f([(68,142),(100,150),(134,142),(124,166),(100,174),(78,166)]),PIR,16,t=.3),k(f([(76,146),(100,152),(126,146),(122,155),(100,160),(80,155)]),BIE,9,False,t=0),k(f(el(112,156,5,5)),ZLA,6,t=0)]
    elif o=='zly': q+=[z for x,y in ex for z in (k(f(el(x,y,r,13)),BIE,14),k(f(el(x+(5 if x<100 else -5),y+2,7,7)),TMA,7,t=0),k(f(el(x+(3 if x<100 else -7),y-1,2,2)),(255,255,255),3,t=0))]+[k(f([(60,98),(78,104),(95,114)]),TMA,9,line=22),k(f([(140,98),(122,104),(105,114)]),TMA,9,line=22),k(f([(74,152),(100,146),(128,152),(126,162),(100,158),(76,162)]),BIE,8,False),k(f([(100,147),(100,158)]),TMA,3,line=5,t=0),k(f([(87,149),(87,160)]),TMA,3,line=5,t=0),k(f([(113,149),(113,160)]),TMA,3,line=5,t=0)]
    elif o=='ko': q+=[z for x,y in ex for z in (k(f([(x-11,y-11),(x+11,y+11)]),TMA,7,line=17,t=.2),k(f([(x+11,y-11),(x-11,y+11)]),TMA,7,line=17,t=.2))]+[k(f([(80,156),(92,150),(104,156),(118,150)]),TMA,6,line=12,t=0)]
    else: q+=[z for x,y in ex for z in (k(f(el(x,y,r,14)),BIE,14),k(f(el(x+5,y+2,7,7)),TMA,7,t=0),k(f(el(x+3,y-1,2.2,2.2)),(255,255,255),3,t=0))]+[k(f([(62,102),(78,100),(94,108)]),TMA,8,line=19),k(f([(138,102),(122,100),(106,108)]),TMA,8,line=19),k(f([(70,146),(100,156),(134,144),(120,162),(100,166),(80,161)]),PIR,12,t=.3),k(f(el(112,155,5,5)),ZLA,6,t=0),k(f(el(92,156,4.5,4.5)),BIE,5,t=0)]
    if minca: q+=[k(f(el(100,190,23,23)),ZLA,14),k(f(el(100,190,16,16)),ZLT,7,t=.2),tx('€',0,(190-212)*c,84,(255,236,150),8)]
    return q
def ruka(): return [k([(0,0),(14,70),(6,140)],(150,98,40),22,line=52),k(el(4,162,36,34),(168,112,50),28)]
def rukavica(): return [k([(0,0),(10,60),(4,120)],(150,98,40),22,line=50),k([(-34,104),(42,104),(44,140),(-36,140)],BIE,14,False),k([(-46,140),(48,136),(70,190),(56,244),(0,262),(-52,240),(-64,186)],CER,48),k([(44,150),(82,156),(92,196),(62,214)],(204,40,30),24)]
if __name__=='__main__':
    b=np.full((1500,2700,3),(120,150,90),np.uint8)
    def pp(q,x,y,s=1.,sd=1): a=S(q,seed=sd); draw(b,a.img,a,T(x,y)@Z(s))
    for i,o in enumerate(('ok','rad','zly','sok','ko')): pp(ruka(),110+i*530,540); pp(skrbloot(o),300+i*530,720); pp(ruka(),490+i*530,540)
    pp(rukavica(),200,900); pp([k(el(0,0,300,190),CER,90),tx('59,99 €',0,0,130,BIE,14)],800,1050); cv2.imwrite('p.jpg',cv2.resize(b,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA))
