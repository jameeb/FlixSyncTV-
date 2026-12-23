"""33 seconds in six shots, on the real forest: two shots where they run through the picture itself, one new angle, three tracking."""
import sys; A_=sys.argv[:]; sys.argv=['x','none']
import take12 as K12; from take12 import *; import bound,parts_layer as PL
F=cv2.imread('/mnt/user-data/uploads/f3cf143a-image.jpg'); F=cv2.resize(F,(1920,1080),interpolation=cv2.INTER_CUBIC); F=cv2.addWeighted(F,1.45,cv2.GaussianBlur(F,(0,0),1.6),-.45,0).astype(np.float32)
q=1920/1344; pl=lambda p,f: cv2.GaussianBlur(cv2.fillPoly(np.zeros((1080,1920),np.uint8),[np.int32(np.array(p)*q)],255),(0,0),f).astype(np.float32)/255
LOG_=pl([(120,500),(205,476),(228,470),(200,442),(168,424),(180,421),(238,461),(300,456),(274,430),(284,430),(322,454),(382,434),(400,441),(478,427),(548,418),(560,430),(600,440),(612,462),(575,476),(562,498),(520,512),(400,528),(300,552),(200,560),(150,540)],1.3)
NEAR=pl([(-9,-9),(125,-9),(118,110),(104,200),(78,260),(85,370),(112,470),(180,566),(300,612),(395,680),(430,770),(-9,770)],2.0)
# tracking shots: the far forest is now the real one, crisp, instead of a rebuilt blur
_a=F[:640,290:1430]; _a=np.vstack([_a,np.repeat(_a[-1:],440,0)]); _w=np.linspace(0,1,200)[None,:,None]
def loop_(L): 
    o=L[0]
    for p in L[1:]: o=np.hstack([o[:,:-200],o[:,-200:]*(1-_w)+p[:,:200]*_w,p[:,200:]])
    o=np.hstack([o[:,-200:]*(1-_w)+o[:,:200]*_w,o[:,200:-200]]); return o
_f=loop_([_a,_a[:,::-1]*np.float32([.96,.97,.96]),_a[:,150:],_a[:,::-1][:,90:]]); _f=cv2.GaussianBlur(_f,(0,0),2.2); _k=np.clip((np.arange(len(_f))-560)/80.,0,1)[:,None,None]; _f=(_f*(1-_k)+np.float32([48,66,62])*_k).astype(np.float32); G['far']=np.ascontiguousarray(_f); G['fl']=_f.shape[1]
film.TREES[:]=[t for i,t in enumerate(film.TREES) if t[2]>=600 or i%2]
# the drakehorse seen from the front quarter
PL.add('d3_body','/mnt/user-data/uploads/7bf34cf3-image.jpg','n/d3_m.png',LY)
S=lambda L:[tuple(np.array(p)*q) for p in L]
d3NF,d3FF,d3NH=S([(765,395),(745,465),(842,512),(850,585),(868,640)]),S([(890,415),(905,482),(965,532),(975,600),(1005,645)]),S([(610,390),(632,455),(640,540),(650,580),(680,595)]); d3T=S([(590,410),(530,480),(465,495)])
c3=lambda n,a,b,r:(n,*S([a,b]),r*q)
d3=dict(mid=S([(715,345)])[0],hz=1.7,off=0,neck=[('n1',*S([(835,305),(885,240)]),.25),('head',*S([(885,240),(965,300)]),.35)],jaw=None,tail=d3T,stance=.25,X=1,lift=1,bob=1,bphase=0,pitch=0,flex=0,fphase=0,tamp=0,
 legs=[dict(n='NH',j=d3NH,ph=0,cx=0,gy=d3NH[3][1],amp=.3,bias=0,flat=0,hang=.4,peel=0,par='pel'),dict(n='FF',j=d3FF,ph=0,cx=0,gy=d3FF[3][1],amp=.3,bias=0,flat=-.2,hang=.3,peel=0,par='chest'),dict(n='NF',j=d3NF,ph=0,cx=0,gy=d3NF[3][1],amp=.3,bias=0,flat=-.2,hang=.3,peel=0,par='chest')],
 layers=dict(d3_body=[c3('pel',(715,345),(610,340),70),c3('chest',(715,345),(850,350),75),c3('n1',(835,305),(885,240),46),c3('head',(900,215),(965,290),62)]+[(f't{i}',a,b,36) for i,(a,b) in enumerate(zip(d3T,d3T[1:]))]+lb('NH',d3NH,(60,42,30,34))+lb('NF',d3NF,(56,44,32,40))+lb('FF',d3FF,(56,44,32,40))))
G3=dict(bound.GD,Xh=60,Xf=70,cxh=0,cxf=20,pitch=.10,flex=.07,stretch=16,bob=40,lifth=70,liftf=95,amph=.3,ampf=.34,neck=.04,tail_up=.05,level=.5,nod=.06)
class Bk:                                                                          # a runner's own clock on a still picture: distance made good equals step length
    def __init__(s,who,x0,t0,pace,lane_,jump=None): s.who,s.x0,s.t0,s.pace,s.lane=who,x0,t0,pace,lane_; s.B=bound.runner(who); s.v=vs(908 if who=='d' else 652)*pace; s.jump=jump
    def at(s,f):
        L=float(s.lane(f)); g=s.B.g; t=f-s.t0; ph=g['off']+g['hz']/24*s.pace/1.29*t; h=0
        if s.jump:
            tj,H_=s.jump; w=9/ s.pace; base=g['off']+g['hz']/24*s.pace/1.29*(tj-s.t0); shift=np.round(base-.42)+.42-base; ph+=shift*ss((t+s.t0-tj+60)/50); u=(f-tj)/w
            if abs(u)<1: ph=(np.round(base-.42)+.42)+(ph-(np.round(base-.42)+.42))*(.35+.65*abs(u)); h=H_*np.clip(1-u*u,0,1)**1.15
        s.B.pose((ph-g['off'])/g['hz'],dx=s.x0+s.v*t,head=0,jaw=-.12+.12*np.sin(f*.1)) ; lift(s.B,h); return L
def still(f,R,cam,Wd,n,front_log):
    z=cam[0,0]; M=cam.astype(np.float32); g=cv2.warpAffine(F,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE); ex=lambda m:cv2.warpAffine(m,M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)[...,None]; base=g.copy()
    def drawdust(lo,hi):
        for p in Wd.p:
            if lo<=p[6]<hi: px,py=film.place(cam,p[0],p[1]); film.sprite(g,film.puff,px,py+64*p[4]*z,p[4]*1.5*z,0,1.,False,p[7]*min(1,p[5]/2)*(1-p[5]/60)**1.2)
        for p in Wd.chips:
            if lo<=p[6]<hi: px,py=film.place(cam,p[0],p[1]); film.crumb(g,px,py,p,z)
    last=0
    for r_ in R:
        cv_=np.zeros((H,W,4),np.float32)
        for i in range(n):
            L=r_.at(f+(i/n-.5)*.34); c1=np.zeros((H,W,4),np.float32); render(r_.B,c1,(np.vstack([cam,[0,0,1]])@lane(L))[:2],.80 if r_.who=='t' else .92); cv_+=c1/n
        L=r_.at(f); LN[r_.who]=L; gy=HOR+(908-HOR if r_.who=='d' else 652-HOR)*L; m=at_(r_.who,r_.B.XX['pel'][2]); down=np.mean([l['down'][0] for l in r_.B.legs]); px,py=film.place(cam,m[0]+30*L,gy); sh=np.zeros((H//4,W//4),np.float32); cv2.ellipse(sh,(int(px/4),int(py/4)),(int(300*L*z/4)+1,int(22*L*z/4)+1),0,0,360,1,-1); sh=cv2.resize(cv2.GaussianBlur(sh,(0,0),5*z),(W,H)); g*=(1-(.30+.35*min(1,down*2))*sh)[...,None]
        a=cv_[...,3:]; fog=np.float32([92,112,106]); k=.10 if r_.who=='t' else .03; g[:]=g*(1-a)+cv_[...,:3]*(1-k)+fog*k*a
        if front_log and r_.who=='t' and f<r_.jump[0]+2: lm=ex(LOG_); g[:]=g*(1-lm)+base*lm
        drawdust(last,gy+30); last=gy+30
    nm=ex(NEAR); g[:]=g*(1-nm)+base*nm; return g
class Ws(take.W11):
    def step(s):
        for p in s.p: p[0]+=p[2]*.6; p[1]+=p[3]*.5; p[2]*=.94; p[3]*=.95; p[4]*=1.035; p[5]+=1
        for p in s.chips: p[0]+=p[2]*.7; p[1]+=p[3]*.7; p[3]+=1.0; p[5]+=.3
        s.p=[p for p in s.p if p[5]<60]; s.chips=[p for p in s.chips if p[1]<p[6]+6]
def plate(R,camf,n,flog,want,sub):
    Wd=Ws(9); L_=[]
    for f in range(n):
        for r_ in R: LN[r_.who]=r_.at(f); Wd.feet(r_.B,r_.who,.8 if r_.who=='t' else 1.,L_,f)
        if want is None or f in want: yield f,grade(still(f,R,camera(*camf(f),f,.5),Wd,sub,flog),f)
        Wd.step()
    STEPS.append(L_)
STEPS=[]
def shotA(want,sub):
    return plate([Bk('t',-700,16,.80,key((0,1.02),(44/24,1.03),(62/24,1.21),(4,1.27),(8,1.33)),(51.,48)),Bk('d',-1330,0,.76,key((0,.90),(5,.95)))],lambda f:(lerp(925,995,f/130),lerp(503,540,(f-60)/50),1.075),126,True,want,sub)
def shotE(want,sub):
    return plate([Bk('t',-420,14,.68,key((0,1.12),(3,1.20),(6,1.24))),Bk('d',-420,0,.66,key((0,.98),(2.4,1.04),(6,1.08)))],lambda f:(lerp(1010,1140,f/80),lerp(585,600,f/100),1.24),126,False,want,sub)
def shotC(want,sub):
    D=bound.Runner(d3,'d',G3); T=bound.runner('t'); BG=cv2.GaussianBlur(F,(0,0),4); n=112
    for f in range(n):
        if want is not None and f not in want: continue
        u=f/n; z=lerp(1.22,1.42,u); cam=camera(lerp(1080,1150,u),lerp(400,392,u)+4*np.sin(f*.21),z,f,.7); s=lerp(1.75,1.42,u); X=np.float32([[s*Q,0,W/2-(980-4.*(f-n/2)*-1)*s*Q],[0,s*Q,H/2-430*s*Q]]); g=cv2.warpAffine(BG,X,(W,H),borderMode=cv2.BORDER_REFLECT); g=cv2.blur(g,(int(16*Q)|1,1))
        cv_=np.zeros((H,W,4),np.float32)
        for i in range(sub): t=(f+(i/sub-.5)*.5)/24; T.pose(t*1.05+.2,dx=lerp(-60,130,u),dy=0,jaw=-.1+.12*np.sin(f*.1)); c1=np.zeros((H,W,4),np.float32); ks=lerp(.98,1.22,u); render(T,c1,(np.vstack([cam,[0,0,1]])@np.array([[ks,0,330-330*ks+40],[0,ks,420-420*ks-10],[0,0,1.]]))[:2],.80); cv_+=c1/sub
        cv_=cv2.GaussianBlur(cv_,(0,0),2.4*Q); a=cv_[...,3:]; g=g*(1-a)+cv_[...,:3]*.93+np.float32([92,112,106])*.07*a
        for i in range(9):
            sp=film.FERN[i*7][0]; v=30+3*(i%4); x=((i*400-f*v)%3600)-700; film.sprite(g,sp,x*Q,(1010+30*(i%3))*Q,(2.0+.25*(i%3))*Q,v*.6*Q,.6,bool(i%2))
        cv_=np.zeros((H,W,4),np.float32)
        for i in range(sub): t=(f+(i/sub-.5)*.5)/24; D.pose(t,dx=6*np.sin(t*2)); c1=np.zeros((H,W,4),np.float32); render(D,c1,cam,.95); cv_+=c1/sub
        a=cv_[...,3:]; g=g*(1-a)+cv_[...,:3]
        for i in range(5):
            v=70+6*i; x=((i*900-f*v)%4600)-1300; film.sprite(g,film.fern1,x*Q,(1230+20*(i%3))*Q,(1.7+.2*(i%2))*Q,v*.6*Q,.40,bool(i%2))
        yield f,grade(g,f)
def track(a,b,cam=None):
    def go(want,sub):
        old=(K12.CX,K12.CY,K12.CZ)
        if cam: K12.CX,K12.CY,K12.CZ=cam
        try:
            for f,g in K12.run(None if want is None else {w+a for w in want},a,b): yield f-a,g
        finally: K12.CX,K12.CY,K12.CZ=old
    return go
tcam=(key((-2,600),(13.4,560),(16.6,640),(40,640)),key((-2,400),(13.4,420),(16.6,395),(40,395)),key((-2,1.65),(13.4,1.62),(16.6,1.95),(40,1.95)))
SH=[('A',shotA,126),('T',track(324,396,tcam),72),('B',track(110,300),190),('C',shotC,112),('D',track(500,672),172),('E',shotE,126)]
if __name__=='__main__':
    if A_[1]=='look':
        R=[]; 
        for nm,go,n in SH:
            if nm not in A_[2]: continue
            w=[int(n*x) for x in ((.1,.22,.34,.42,.48,.56,.66,.8,.93) if len(A_[2])==1 else (.15,.4,.7))]
            for f,g in go(set(w),3): g=cv2.resize(g,(640,360),interpolation=cv2.INTER_AREA); cv2.putText(g,f'{nm} {f}',(4,16),0,.5,(255,255,255),1); R.append(g)
        cv2.imwrite('chk.jpg',np.vstack([np.hstack(R[i:i+3]) for i in range(0,len(R),3)]))
    else:
        for nm in A_[2]:
            go,n=[(g,n) for k,g,n in SH if k==nm][0]; P=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-c:v','libx264','-crf','19','-preset','veryfast','-pix_fmt','yuv420p',f'/mnt/user-data/outputs/chase_10/p13_{nm}.mp4'],stdin=subprocess.PIPE)
            for f,g in go(None,7): P.stdin.write(np.ascontiguousarray(g[...,::-1]).tobytes())
            P.stdin.close(); P.wait()
            if STEPS: json.dump(STEPS[-1],open(f'st13_{nm}.json','w')); STEPS.clear()
