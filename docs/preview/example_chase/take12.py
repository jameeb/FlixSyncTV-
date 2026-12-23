"""32 seconds, one take. A shared pace drives the ground, both runners' clocks and the blur, so feet stay true when the chase speeds up or slows."""
import sys; ARGV=sys.argv[:]; sys.argv=['x','none']
import take; from take import *; import bound; G=take.G_; frame11=take.frame11; LN,AIR,at_,lane=take.LN,take.AIR,take.at_,take.lane; vs=film.speed
N=768; P0=40
PACE=key((-2,1.22),(2,1.30),(5,1.42),(8.5,1.36),(10.5,1.55),(13,1.40),(15.5,1.18),(18,1.24),(21,1.50),(23.5,1.62),(27,1.52),(30,1.36),(34,1.25))
LD=key((-2,1.0),(1.5,1.03),(3.2,1.13),(5.2,1.0),(7.6,1.02),(9.4,.88),(11.4,1.06),(13.6,1.15),(16,.95),(18.4,1.04),(20.6,1.14),(23,.92),(25,1.10),(28,1.0),(34,.90)); LT=key((-2,1.0),(1.8,1.0),(3.8,1.16),(6,1.10),(8.4,1.08),(10,1.16),(12,1.15),(14.4,1.22),(16.8,1.10),(19,1.12),(21.4,1.20),(23.6,1.17),(26,1.20),(30,1.10),(34,1.02))
XD=key((-2,180),(2,130),(4.5,60),(7,130),(9.6,40),(10.8,-10),(12.2,190),(15,230),(18,150),(21,60),(22.8,-20),(24.4,190),(27,330),(30,560),(33,900)); XT=key((-2,-900),(1.2,-560),(4,-270),(7,-210),(9.6,30),(10.7,95),(12,-90),(15,-250),(18,-170),(21,10),(22.8,110),(24,60),(26,-120),(29,-240),(33,-420))
CX=key((-2,1010),(2,960),(5,900),(8,920),(10.6,960),(13,985),(16,960),(19,920),(22.6,965),(25,1010),(28,1050),(32,1130)); CZ=key((-2,.88),(3,.90),(6,.84),(9,.98),(11,1.12),(13,.96),(16.5,.82),(20,.98),(22.6,1.16),(24.6,1.02),(28,.86),(33,.80)); CY=key((-2,585),(6,590),(9,560),(11,540),(13,565),(16.5,610),(20,560),(22.6,536),(25,560),(33,600))
fr=np.arange(-P0,N+60); pace=np.array([float(PACE(f)) for f in fr]); DI=np.concatenate([[0],np.cumsum(pace)[:-1]]); dist=lambda f:float(np.interp(f,fr,DI))
# rocks: where along the path, how near, how big. Both must clear each one.
ROCK=np.load('rock.npy').astype(np.float32); RK=[(5.9,1.30,False),(17.6,1.5,True),(26.2,1.36,False)]; RY=842.
class Clock:
    """Phase over time. Around a jump the stretched moment is held, so the leap is one long flight and not a hop in mid-stride."""
    def __init__(s,hz,off,jumps):
        dt=1/8; s.t=np.arange(-P0,N+60,dt); s.J=np.zeros_like(s.t); ph=off; s.p=np.zeros_like(s.t); jumps=sorted(jumps); fix=[]
        rate=lambda t:hz/24*float(np.interp(t,fr,pace))/1.29
        warp=np.ones_like(s.t)
        for tj,h in jumps: warp[np.abs(s.t-tj)<8]*=.42
        for tj,h in jumps:                                                         # nudge the stride so that the launch comes at the rock
            a=np.searchsorted(s.t,tj-60); b=np.searchsorted(s.t,tj); base=np.sum([rate(t) for t in s.t[:b]]*warp[:b])*dt+off; want=np.round(base-.42)+.42; warp[a:b]*=1+(want-base)/(np.sum([rate(t) for t in s.t[a:b]]*warp[a:b])*dt)
        for i,t in enumerate(s.t): s.p[i]=ph; ph+=rate(t)*warp[i]*dt
        for tj,h in jumps: q=(s.t-tj)/11.5; s.J+=np.where(np.abs(q)<1,h*(1-q*q)**1.15 if False else h*np.clip(1-q*q,0,1)**1.2,0)
        s.warp=warp
    def __call__(s,f): return float(np.interp(f,s.t,s.p)),float(np.interp(f,s.t,s.J))
def meet(t0,L,X,ry):                                                              # when does a runner's middle reach the rock's place on screen
    best=[(abs(rockx(t0,f)-at_x(L,X,f)),f) for f in np.arange(t0*24-40,t0*24+70,.5)]; return min(best)[1]
rockx=lambda t0,f:1120-(dist(f)-dist(t0*24))*vs(RY)
def at_x(L,X,f): s=float(L(f)); return 985+s*(X[1]+float(X[0](f))-985)
RT=[(meet(t,LD,(XD,1140),RY),meet(t,LT,(XT,520),RY)) for t,_,_ in RK]
class R12(bound.Runner):
    def pose(s,t,**k): s.jump=0.; return bound.Runner.pose(s,t,**k)
def lift(B,h):
    """Raise the whole runner by h, feet and all, with the legs tucked a little."""
    if h<.5: return
    for n,(R,o,q) in list(B.XX.items()): B.XX[n]=(R,o,q-np.array([0,h]))
    for L in B.legs: a,u,e=L['down']; L['down']=(False,u,e-np.array([0,h]))
def rocks(g,cam,f,z,place,sprite):
    for (t,sz,fl),_ in zip(RK,RT):
        x=rockx(t,f)
        if -500<x<2600: px,py=place(cam,x,RY); m=np.zeros((H//4,W//4),np.float32); cv2.ellipse(m,(int(px/4),int((py-10*z)/4)),(int(140*sz*z/4)+1,int(20*z/4)+1),0,0,360,1,-1); g*=(1-.6*cv2.resize(cv2.GaussianBlur(m,(0,0),4*z),(W,H)))[...,None]; sprite(g,ROCK,px,py,sz*1.08*z,vs(RY)*.28*z*float(np.interp(f,fr,pace)),.95,fl)
src=take.src
def r(a,b,n=1):
    global src; assert src.count(a)==n,(src.count(a),a); src=src.replace(a,b)
r('frame11(','frame12('); r("passing(MID,span,.0)","passing(MID,span,.0); rocks(g,cam,f,z,place,sprite)"); r("speed(wy)*.42*z*1.29","speed(wy)*.28*z*PN(f)"); src=src.replace("v*.42*z*1.29","v*.34*z*PN(f)")
G.update(rocks=rocks,PN=lambda f:float(np.interp(f,fr,pace))); exec(src,G); frame12=G['frame12']
class W12(take.W11):
    def step(s,p=1.29):
        k=p/1.0
        for q in s.p: v=vs(q[6])*k; q[0]+=q[2]-v*.95; q[1]+=q[3]; q[3]*=.92; q[4]*=1.08; q[5]+=1
        for q in s.chips: q[0]+=q[2]-vs(q[6])*k*.9; q[1]+=q[3]; q[3]+=1.9; q[5]+=.5
        s.p=[q for q in s.p if q[5]<26 and q[0]>-400]; s.chips=[q for q in s.chips if q[1]<q[6]+8 and q[0]>-300]
turn=lambda L,f:float(L(f+3)-L(f-3))/6
def run(want=None,a=0,b=N):
    D,T=bound.runner('d'),bound.runner('t'); CD=Clock(D.g['hz'],D.g['off'],[(d,150) for d,_ in RT]); CT=Clock(T.g['hz'],T.g['off'],[(t,112) for _,t in RT]); Wd=W12(5); LOG=[]; EV=[]
    def pose(B,j,ff):
        C=CD if j=='d' else CT; p,h=C(ff); g=B.g; t=(p-g['off'])/g['hz']; sec=ff/24
        if j=='t':
            near=max(np.exp(-((sec-10.6)/.6)**2),np.exp(-((sec-22.7)/.7)**2)); g['lean']=-.05*near-turn(LT,ff)*3; tired=ss((sec-26)/4); g['level']=.6-.15*tired; B.pose(t,dx=float(XT(ff)),head=-.10*near+.10*tired+.04*np.sin(ff*.05),jaw=-.20+.10*np.sin(ff*.11)+.22*near)
        else: g['lean']=-turn(LD,ff)*3; B.pose(t,dx=float(XD(ff)),head=.05*np.sin(ff*.07)-.05*(h>20),jaw=0)
        lift(B,h)
    for f in range(-16,b):
        LN.update(d=float(LD(f)),t=float(LT(f))); pose(T,'t',f); pose(D,'d',f); p=float(np.interp(f,fr,pace))
        for j,B in (('t',T),('d',D)): q=[L['down'][0] for L in B.legs]; AIR[j]=float(np.mean(q)>0)*.6+.4*float(np.mean(q))
        Wd.feet(T,'t',.75,LOG,f); Wd.feet(D,'d',1.,LOG,f)
        if f>=a and (want is None or f in want):
            k=lambda s,q:np.sin(f*.09+s)*.6+np.sin(f*.23+2*s)*.3+np.sin(f*.61+q)*.12
            cam=camera(float(CX(f))+20*k(.4,1),float(CY(f))+10*k(2.,3),float(CZ(f)),f,.35); g=frame12(D,T,Wd,f,dist(f)+300,cam,pose,True,0,7 if want is None else 3)
            sun=np.sin(dist(f)*.021)+.6*np.sin(dist(f)*.047+1); g*=(1+.075*sun)*np.float32([1-.035*sun,1,1+.03*sun]); yield f,grade(g,f)                 # they pass through shade and sun
        Wd.step(p)
    json.dump([x for x in LOG if x[0]>=0],open(f'steps12_{a}.json','w'))
if __name__=='__main__':
    print('jumps (s)',[(round(a/24,2),round(b/24,2)) for a,b in RT],flush=True)
    if ARGV[1]=='look':
        w=[int(x) for x in ARGV[2].split(',')] if len(ARGV)>2 else [20,80,132,140,148,156,164,200,240,254,262,300,380,420,428,436,470,520,540,548,560,628,640,690,750]; R=[]
        for f,g in run(set(w),0,max(w)+1): g=cv2.resize(g,(640,360),interpolation=cv2.INTER_AREA); cv2.putText(g,f'{f/24:.1f}',(4,16),0,.5,(255,255,255),1); R.append(g)
        while len(R)%3: R.append(R[0]*0)
        cv2.imwrite('chk.jpg',np.vstack([np.hstack(R[i:i+3]) for i in range(0,len(R),3)]))
    else:
        a,b=int(ARGV[2]),int(ARGV[3]); O=f'/mnt/user-data/outputs/chase_10/part_{a:03d}.mp4'; P=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-c:v','libx264','-crf','19','-preset','veryfast','-pix_fmt','yuv420p',O],stdin=subprocess.PIPE)
        for f,g in run(None,a,b): P.stdin.write(np.ascontiguousarray(g[...,::-1]).tobytes())
        P.stdin.close(); P.wait()
