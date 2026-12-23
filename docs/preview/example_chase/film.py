import cv2; cv2.setNumThreads(1)
import numpy as np,os,sys,subprocess,ctypes
from rig import *
rs=np.random.RandomState(4); im=cv2.imread('src.png').astype(np.float32); F=cv2.imread('far.png').astype(np.float32); H=int(os.environ.get('TALL',1080)); W=H*16//9; Q=H/1080; FPS=24; HOR=305.; SP=.0863          # the ground's own speed in px per frame at each height; it matches the planted feet
speed=lambda y:np.maximum(SP*(y-HOR),0)
# far forest: soft, slow. The fog hides that it was rebuilt
far=cv2.GaussianBlur(F,(0,0),11); far=np.vstack([far,np.repeat(far[-1:],440,0)]); _k=np.clip((np.arange(len(far))-380)/130.,0,1)[:,None,None]; far=(far*(1-_k)+np.float32([62,84,80])*_k).astype(np.float32); fl=far.shape[1]
def cutout(poly,box,feather=2.5,extra=None):
    m=np.zeros((1080,1920),np.uint8); cv2.fillPoly(m,[np.int32(poly)],255); a=cv2.GaussianBlur(m,(0,0),feather).astype(np.float32)
    if extra is not None: a*=extra
    x0,y0,x1,y1=box; return np.dstack([im,a])[y0:y1,x0:x1].copy()
big=cutout([(965,-20),(1105,-20),(1112,120),(1128,205),(1190,180),(1205,190),(1135,245),(1145,320),(1165,400),(1180,432),(1160,446),(925,446),(945,425),(985,400),(1003,330),(1000,230),(985,120)],(890,0,1215,450))
lt=cutout([(-20,-20),(200,-20),(185,80),(165,170),(150,260),(150,330),(130,420),(110,520),(125,600),(-20,600)],(0,0,215,610))
lt=np.hstack([lt[:,::-1][:, :], lt])                                                   # a whole trunk from the half the picture shows
rt=cutout([(1690,-20),(1890,-20),(1880,150),(1870,300),(1885,420),(1895,560),(1800,622),(1655,630),(1720,480),(1735,350),(1712,200),(1690,100)],(1640,0,1910,640))
grn=np.clip((im[...,1]-im[...,2]-4)/10,0,1)*np.clip((im[...,1]-22)/25,0,1); grn=cv2.GaussianBlur(grn,(0,0),1.2)
fern1=cutout([(0,790),(180,815),(330,900),(430,860),(410,960),(300,1080),(0,1080)],(0,780,440,1080),4,grn); fern2=cutout([(1410,540),(1700,530),(1700,700),(1420,710)],(1405,530,1710,715),6,grn)
leaf=im[925:1075,1010:1900]; leaf=np.vstack([leaf,leaf[::-1]]); leaf=np.hstack([leaf,leaf[:,::-1]]); leaf=np.vstack([leaf]*3); leaf=np.ascontiguousarray(leaf,np.float32)
def sprite(cv_,s,x,y,z,blur=0,gain=1.,flip=False,al=1.):                              # x,y = bottom centre in output pixels
    w,h=int(s.shape[1]*z),int(s.shape[0]*z)
    if x+w/2+blur<0 or x-w/2-blur>W or w<2: return
    q=cv2.resize(s,(w,h),interpolation=cv2.INTER_AREA if z<1 else cv2.INTER_LINEAR); q=q[:,::-1] if flip else q; a=q[...,3:]/255*al; q=np.dstack([q[...,:3]*a*gain,a]); b=int(blur)//2*2+1
    if b>1: q=cv2.copyMakeBorder(q,0,0,b,b,cv2.BORDER_CONSTANT); q=cv2.blur(q,(b,1))
    X,Y=int(round(x-q.shape[1]/2)),int(round(y-q.shape[0])); x0,y0,x1,y1=max(X,0),max(Y,0),min(X+q.shape[1],W),min(Y+q.shape[0],H)
    if x1<=x0 or y1<=y0: return
    q=q[y0-Y:y1-Y,x0-X:x1-X]; d=cv_[y0:y1,x0:x1]; d[...,:3]=d[...,:3]*(1-q[...,3:])+q[...,:3]
# things that pass: (sprite, place along the path, foot height, size, flip, shade)
span=9000; TREES=[]
for i in range(26): y=rs.uniform(535,570); TREES.append((big,rs.uniform(0,span),y,rs.uniform(.95,1.35)*(y/450),rs.rand()<.5,rs.uniform(.75,1.)))
for i in range(12): TREES.append((rt,(i+rs.uniform(.1,.7))*span/12,rs.uniform(625,650),rs.uniform(1.03,1.4),rs.rand()<.5,rs.uniform(1.15,1.4)))
FERN=[(fern2 if rs.rand()<.6 else fern1,rs.uniform(0,span),y,rs.uniform(.5,.9),rs.rand()<.5,rs.uniform(.8,1.1)) for y in np.sort(rs.uniform(575,690,120))]; MID=[(fern2,rs.uniform(0,span),y,rs.uniform(.6,1.),rs.rand()<.5,rs.uniform(.85,1.1)) for y in np.sort(rs.uniform(700,770,46))]
FRONT=[(fern1,(i+rs.uniform(0,.8))*span*1.5/11,rs.uniform(1120,1190),rs.uniform(1.0,1.5),rs.rand()<.5,.55) for i in range(11)]; TREES.sort(key=lambda t:t[2])
puff=np.zeros((128,128,4),np.float32); yy,xx=np.mgrid[:128,:128]; r=np.hypot(xx-64,yy-64)/64; n=cv2.resize(rs.rand(9,9).astype(np.float32),(128,128),interpolation=cv2.INTER_CUBIC)*.6+cv2.resize(rs.rand(24,24).astype(np.float32),(128,128),interpolation=cv2.INTER_CUBIC)*.4
puff[...,:3]=(92,118,140); puff[...,3]=255*np.clip(1-r,0,1)**1.3*np.clip(n*1.5,0,1)
class World:
    def __init__(s,seed): s.rs=np.random.RandomState(seed); s.p=[]; s.chips=[]; s.fire=[]; s.was={}
    def feet(s,B,who,scale):
        for L in B.legs:
            dn,u,e=L['down']; k=who+L['n']
            if dn and not s.was.get(k): 
                for _ in range(3): s.p.append([e[0]+s.rs.randn()*14,e[1]+4,s.rs.uniform(-3,1),s.rs.uniform(-2.2,-.6),scale*s.rs.uniform(.3,.5),0,e[1],s.rs.uniform(.2,.36)])
            if not dn and s.was.get(k):
                for _ in range(int(14*scale*(1+4*G('soil',0)))): s.chips.append([e[0]+s.rs.randn()*10*G('soil',0),e[1],s.rs.uniform(-16,4)+G('soil',0)*s.rs.normal(6,14),s.rs.uniform(-15,-4)-G('soil',0)*abs(s.rs.normal(0,6)),s.rs.uniform(2.5,9)*scale,s.rs.uniform(0,6),e[1]])
                for _ in range(2): s.p.append([e[0],e[1],s.rs.uniform(-7,-2),s.rs.uniform(-3,-1),scale*s.rs.uniform(.3,.55),0,e[1],s.rs.uniform(.25,.42)*(1+.8*G('soil',0))])
            s.was[k]=dn
    def step(s):
        for q in s.p: v=speed(q[6]); q[0]+=q[2]-v*.93; q[1]+=q[3]; q[3]*=.92; q[4]*=1.09; q[5]+=1
        for q in s.chips: q[0]+=q[2]-speed(q[6]); q[1]+=q[3]; q[3]+=1.9; q[5]+=.5
        for q in s.fire: q[0]+=q[2]; q[1]+=q[3]; q[2]=q[2]*.9-3.2; q[3]-=.35; q[4]*=1.07; q[5]+=1
        s.p=[q for q in s.p if q[5]<26 and q[0]>-300]; s.chips=[q for q in s.chips if q[1]<q[6]+8 and q[0]>-60]; s.fire=[q for q in s.fire if q[5]<q[6]]
def place(c,x,y): return c[0,0]*x+c[0,1]*y+c[0,2],c[1,0]*x+c[1,1]*y+c[1,2]
def frame(D,T,Wd,f,dist,cam,pose,front=True,dof=0,sub=7):
    """dist: how far the runners have come, in units of ground speed 1. cam: 2x3 world -> output."""
    z=cam[0,0]; inv=lambda y:(y-cam[1,2])/z; ys=np.arange(H); wy=inv(ys).astype(np.float32); g=np.zeros((H,W,3),np.float32)
    # far
    y0=np.clip((wy*.92+20),0,far.shape[0]-1).astype(np.float32); offx=(dist*speed(420)*.55)%fl; mx=(((np.arange(W)-cam[0,2])/z+offx)%(fl-1)).astype(np.float32); g[:]=cv2.remap(far,np.repeat(mx[None],H,0),np.repeat(y0[:,None],W,1),cv2.INTER_LINEAR)
    fog=np.float32([98,120,112]); k=np.clip((wy-150)/400,0,1)*.28; g=g*(1-k[:,None,None])+fog*k[:,None,None]
    top=562; o=np.empty((H,W,3),np.float32); dep=(top-HOR)/np.maximum(wy-HOR,1.); row=(np.clip((1-dep*.0)*0+ (1/np.maximum(dep,1e-3)),0,9)*0+ (230*(1.-dep)*1.55)).clip(0,899); sc=(1.35*dep/z).astype(np.float32)
    off=np.full(H,(dist*speed(top)*1.35+ (W/2-cam[0,2])*0)%leaf.shape[1],np.float32)+((W/2-cam[0,2]-985*z)*sc); bl=(speed(wy)*.5*z).astype(np.float32); s0=int(np.clip(np.searchsorted(wy,top),0,H))
    if s0<H:
        o[:]=0; C.ground(vp(o),H,W,vp(leaf),*leaf.shape[:2],vp(np.ascontiguousarray(row,np.float32)),vp(sc),vp(np.ascontiguousarray(off,np.float32)),vp(np.ascontiguousarray(bl)),s0); sh=np.clip((wy-top)/60,0,1)[:,None,None]; lit=(1.0-.35*np.clip((wy-850)/230,0,1))[:,None,None]
        hz=(.38*np.clip(1-(wy-top)/170,0,1))[:,None,None]; o=o*lit*np.float32([.9,1.02,1.0])*(1-hz)+np.float32([58,82,82])*hz; g=np.where((wy>=top)[:,None,None],g*(1-sh)+o*sh,g)
    def passing(S,span_,fogk):
        for s,x,y,q,fl_,sh in S:
            v=speed(y); X=(x-dist*v)%span_-1200; px,py=place(cam,X,y); sprite(g,s,px,py+4*z,q*z,v*.5*z,sh*(1-fogk*.5),fl_); 
    passing([t for t in TREES if t[2]<600],span,.5)
    a=.24; g[:]=g*(1-a*np.clip((700-wy)/200,0,1)[:,None,None])+fog*(a*np.clip((700-wy)/200,0,1)[:,None,None])
    passing([t for t in TREES if t[2]>=600],span,.05); passing(FERN,span,.1)
    if dof: g=cv2.GaussianBlur(cv2.resize(g,(W//3,H//3),interpolation=cv2.INTER_AREA),(0,0),dof/3*Q); g=cv2.resize(g,(W,H),interpolation=cv2.INTER_LINEAR)
    def shadow(x,y,w,h,a_):
        px,py=place(cam,x,y); m=np.zeros((H//4,W//4),np.float32); cv2.ellipse(m,(int(px/4),int(py/4)),(max(1,int(w*z/4)),max(1,int(h*z/4))),0,0,360,1,-1); m=cv2.resize(cv2.GaussianBlur(m,(0,0),5*z),(W,H)); g[:]*=(1-a_*m)[...,None]
    def dust(lo,hi):
        for q in Wd.p:
            if lo<=q[6]<hi: px,py=place(cam,q[0],q[1]); a_=q[7]*min(1,q[5]/2)*(1-q[5]/26)**1.2; sprite(g,puff,px,py+64*q[4]*z,q[4]*1.5*z,speed(q[6])*.25*z,1.,False,a_)
        for q in Wd.chips:
            if lo<=q[6]<hi: px,py=place(cam,q[0],q[1]); crumb(g,px,py,q,z)
    def beast(B,j,gain):
        cv_=np.zeros((H,W,4),np.float32)
        for i in range(sub):
            pose(B,j,f+(i/sub-.5)*.5); c1=np.zeros((H,W,4),np.float32); render(B,c1,cam,gain); cv_+=c1/sub
        pose(B,j,f); return cv_
    ct=beast(T,'t',.88); m=T.XX['pel'][2]; shadow(m[0]+30,652,300,16,.5); shadow(m[0]+30,650,190,9,.35)
    dust(0,600); a_=ct[...,3:]; q=ct[...,:3]*.96+np.float32([98,120,112])*.04*a_; g[:]=g*(1-a_)+q; dust(600,800); passing(MID,span,.0)
    cd=beast(D,'d',1.06); m=D.XX['pel'][2]; shadow(m[0]+20,908,330,22,.55); shadow(m[0]+30,906,210,12,.4); dust(800,2000); a_=cd[...,3:]; g[:]=g*(1-a_)+cd[...,:3]
    # eye and breath
    R,o_,q_=D.XX['head']; eye=R@(V(1525,360)-o_)+q_; px,py=place(cam,*eye); glow(g,px,py,7*z,(10,60,230),.55+.12*np.sin(f*.9)); 
    for q in Wd.fire:
        px,py=place(cam,q[0],q[1]); l=1-q[5]/q[6]; glow(g,px,py,q[4]*z,(12+30*l,70+80*l,240),.085*l**1.2)
    if front: passing(FRONT,span*1.5,0)
    return g
def crumb(g,px,py,q,z):
    if not G('soil',0):
        r_=q[4]*z; c_=np.array([px,py]); dd=np.array([np.cos(q[5]),np.sin(q[5])]); e_=np.array([-dd[1],dd[0]]); cv2.fillConvexPoly(g,np.int32([(c_+dd*r_+np.array([speed(q[6])*.2*z,0]))*8,(c_+e_*r_*.6)*8,(c_-dd*r_*.8)*8,(c_-e_*r_*.5)*8]),(24,32,42),cv2.LINE_AA,3); return
    # loose soil: a few clods, many grains, each fading as it flies; the streak follows its own path, not the camera's
    h=(q[4]*37.7)%1; r_=max(.55,q[4]*z*(.12+.42*h**3)); vx=(q[2]-speed(q[6])*.55)*.16*z; vy=q[3]*.30*z; L=np.hypot(vx,vy); R=int(L/2+r_*2)+4; x0,y0=int(px)-R,int(py)-R
    if x0<0 or y0<0 or x0+2*R>=W or y0+2*R>=H: return
    m=np.zeros((2*R,2*R),np.float32); n=max(2,int(L/max(r_,.8))+1); Y_,X_=np.mgrid[:2*R,:2*R]
    for i_ in range(n): t_=(i_/(n-1)-.5); m=np.maximum(m,np.exp(-((X_-(px-x0+vx*t_))**2+(Y_-(py-y0+vy*t_))**2)/(r_*r_))*(1-abs(t_)*.9))
    m=(m*min(1,.35+r_*2.2/(L+1)))[...,None]; s_=g[y0:y0+2*R,x0:x0+2*R]; s_[:]=s_*(1-m)+np.float32([20,30,42])*(.7+.8*h)*m
def glow(g,x,y,r,col,a):
    R=int(r*2.5)+2; x0,y0,x1,y1=max(0,int(x)-R),max(0,int(y)-R),min(W,int(x)+R),min(H,int(y)+R)
    if x1<=x0 or y1<=y0: return
    Y,X=np.mgrid[y0:y1,x0:x1]; m=a*np.exp(-((X-x)**2+(Y-y)**2)/(r*r)); g[y0:y1,x0:x1]+=m[...,None]*np.float32(col)
THUD=G('weight',0.)
def camera(cx,cy,z,f,shake=1.):
    if THUD: p_=((f+20)/24*2.35)%1; cy+=THUD*(9*np.exp(-((p_-.60)%1)*9)+5*np.exp(-((p_-.10)%1)*9))*np.sin(f*1.9)
    n=lambda s,a:np.sin(f*.53+s)*.5+np.sin(f*1.31+2*s)*.3+np.sin(f*.21+3*s)*.6; cx+=n(1.,0)*5*shake; cy+=n(4.,0)*6*shake
    z*=Q; return np.array([[z,0,W/2-cx*z],[0,z,H/2-cy*z]],float)
E=lambda x:float(ss(x)); lerp=lambda a,b,x:a+(b-a)*E(x)
# --- the chase, shot by shot: length, camera, where each animal is
CL=G('close',0.); SW=G('swipe',0.)
def S1(f,n): u=f/n; return dict(cam=(lerp(985,965,u),lerp(545,535,u),lerp(1.05,1.14,u)),t=dict(dx=lerp(-150,-40+.7*CL,u)),d=dict(dx=lerp(50,20,u)),front=True)
def S2(f,n): u=f/n; r=E((u-.18)/.2)*(1-E((u-.8)/.2)); return dict(cam=(lerp(725,775,u),lerp(345,335,u),lerp(1.85,2.15,u)),t=dict(dx=0,jaw=.20*(1-r)*-1+.05*r,head=-.07*r+.04*(1-r)),d=dict(dx=lerp(330,260,u)),front=False,dof=5)
def S3(f,n): u=f/n; r=E((u-.3)/.15)*(1-E((u-.7)/.25)); return dict(cam=(lerp(1440,1465,u),lerp(395,385,u),lerp(1.9,2.1,u)),t=dict(dx=-120),d=dict(dx=0,head=.07*r-.03,neck=.03*r),front=False,dof=5,fire=.3<u<.62)
def S4(f,n): u=f/n; return dict(cam=(lerp(1090,1130,u),lerp(780,770,u),1.75),t=dict(dx=-60),d=dict(dx=0),front=True,dof=3)
def S5(f,n):
    u=f/n; l=E((u-.12)/.2)*(1-E((u-.42)/.2)); go=max(0,u-.40)/.60
    return dict(cam=(lerp(965,1010,u),lerp(545,560,u),lerp(1.16,1.04,u)),t=dict(dx=lerp(-60,30+CL,u/.35)-(60+CL)*E((u-.4)/.5),dy=-46*l,head=-.08*l,jaw=-.1*(1-l),swipe=SW*(E((u-.17)/.09)-E((u-.33)/.12))),d=dict(dx=lerp(20,0,u/.3)+980*go**2.1,neck=.04*E((u-.38)/.1),dy=SW*16*(E((u-.24)/.06)-E((u-.36)/.12)),stretch=1),front=True,fast=1+.12*E((u-.38)/.1))
SHOTS=[(S1,80),(S2,40),(S3,38),(S4,38),(S5,88)]; OFF=[0,300,700,1100,1500]
def grade(g,f):
    g=np.clip(g,0,None); g=g*1.06; g=255*(1-np.exp(-g/255*1.35))/(1-np.exp(-1.35)); g=128+(g-128)*1.10-3; lum=g.mean(2,keepdims=True); g=lum+(g-lum)*1.06
    Y,X=VIG; g=g*VIG_; g+=np.random.RandomState(f).normal(0,2.2,(H//1,W//1,1)).astype(np.float32); return g.clip(0,255).astype(np.uint8)
Y,X=np.mgrid[:H,:W]; VIG=(Y,X); VIG_=(1-.30*np.clip(np.hypot((X-W/2)/(W/2),(Y-H/2)/(H/2))-.45,0,1)**1.5)[...,None].astype(np.float32)
def shot(k,want=None):
    S,n=SHOTS[k]; D,T=Beast(drake,'d'),Beast(tiger,'t'); Wd=World(k); dist=OFF[k]*1.; info=[]
    for f in range(-14,n):
        p=S(max(f,0),n); fast=p.get('fast',1.); dist+=fast; q=lambda g_:S(min(max(g_,0),n),n)
        def pose(B,j,ff):
            a=q(ff); kw=dict(a[j]); B.pose((ff+OFF[k]+20)/FPS,**kw)
        pose(T,'t',f); pose(D,'d',f); Wd.feet(T,'t',.62); Wd.feet(D,'d',1.0)
        if p.get('fire') and f>=0:
            R,o_,q_=D.XX['head']; m=R@(V(1592,428)-o_)+q_; 
            pm=getattr(Wd,'pm',m); Wd.pm=m
            for _ in range(46): h=Wd.rs.rand(); vx,vy=Wd.rs.uniform(8,24),Wd.rs.normal(2.5,2.2); q0=m*(1-h)+pm*h; Wd.fire.append([q0[0]+vx*h,q0[1]+vy*h,vx,vy,Wd.rs.uniform(3,9)*(1+h),h,Wd.rs.uniform(4,14)])
            for _ in range(3): Wd.fire.append([m[0],m[1],Wd.rs.uniform(12,26),Wd.rs.uniform(-6,8),1.6,0,Wd.rs.uniform(10,22)])
        if f>=0:
            info.append((f,D.XX,T.XX,[(L['n'],L['down'][0]) for B in (T,D) for L in B.legs]))
            if want is None or f in want: yield f,grade(frame(D,T,Wd,f,dist,camera(*p['cam'],f+OFF[k]),pose,p.get('front',True),p.get('dof',0)),f+OFF[k])
        Wd.step()
OUT=os.environ.get('OUT','')
if __name__=='__main__':
    if sys.argv[1]=='look':
        R=[]
        for k,(S,n) in enumerate(SHOTS):
            for f,g in shot(k,{int(n*.2),int(n*.55),int(n*.9)}): R.append(cv2.resize(g,(720,405),interpolation=cv2.INTER_AREA))
        cv2.imwrite('chk.jpg',np.vstack([np.hstack(R[i:i+3]) for i in range(0,len(R),3)]))
    else:
        k=int(sys.argv[2]); P=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-c:v','libx264','-crf','16','-preset','medium','-pix_fmt','yuv420p',f'{OUT}s{k}.mp4'],stdin=subprocess.PIPE)
        for f,g in shot(k): P.stdin.write(np.ascontiguousarray(g[...,::-1]).tobytes())
        P.stdin.close(); P.wait()
