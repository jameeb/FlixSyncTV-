import os,json,inspect; os.environ['CHASE']=json.dumps({'soil':1})
import cv2; cv2.setNumThreads(1)
import film; from film import *; import bound; from scipy.interpolate import PchipInterpolator as PI
N=300; FAST=1.29
key=lambda *p:PI([a*24 for a,_ in p],[b for _,b in p])
LD=key((-1,1.0),(1.2,1.02),(2.8,1.13),(4.6,.90),(5.9,.86),(7.4,1.04),(9.2,1.12),(10.6,.98),(12.6,.93)); LT=key((-1,1.02),(1.6,1.0),(3.3,1.20),(5.2,1.08),(6.6,1.10),(8.0,1.18),(9.8,1.20),(11.2,1.12),(12.6,1.08))       # how near the camera: the prey swerves, the hunter follows late and cuts the corner
XD=key((-1,150),(1.5,90),(3.6,20),(5.6,70),(6.9,-40),(8.0,10),(9.4,190),(11,330),(12.6,470)); XT=key((-1,-560),(1.2,-330),(3.2,-190),(4.8,-120),(6.4,40),(7.3,105),(8.3,10),(9.6,-90),(11,-150),(12.6,-250))
CX=key((-1,960),(1.6,940),(4.,905),(6.2,960),(8,975),(9.6,1030),(11,1075),(12.6,1090)); CZ=key((-1,.86),(3,.90),(5.6,.93),(7.4,.97),(9,.95),(12.6,.86))
lane=lambda s:np.array([[s,0,985*(1-s)],[0,s,HOR*(1-s)],[0,0,1.]])
def turn(L,f): return float(L(f+3)-L(f-3))/6                                    # which way it is swerving
src=inspect.getsource(film.frame).replace('def frame(','def frame11(')
def r(a,b):
    global src; assert src.count(a)==1,(src.count(a),a); src=src.replace(a,b)
r("render(B,c1,cam,gain)","render(B,c1,(np.vstack([cam,[0,0,1]])@lane(LN[j]))[:2],gain)")
r("m=T.XX['pel'][2]; shadow(m[0]+30,652,300,16,.5); shadow(m[0]+30,650,190,9,.35)","m=at_('t',T.XX['pel'][2]+V(20,0)); y_=at_('t',V(0,652))[1]; air=.55+.45*AIR['t']; shadow(m[0],y_,290*LN['t'],16,.55*air); shadow(m[0],y_-2,180*LN['t'],9,.4*air)")
r("m=D.XX['pel'][2]; shadow(m[0]+20,908,330,22,.55); shadow(m[0]+30,906,210,12,.4)","m=at_('d',D.XX['pel'][2]+V(20,0)); y_=at_('d',V(0,908))[1]; air=.55+.45*AIR['d']; shadow(m[0],y_,320*LN['d'],22,.6*air); shadow(m[0],y_-2,200*LN['d'],12,.45*air)")
r("dust(0,600)","dust(0,560)"); r("dust(600,800)","dust(560,790)"); r("dust(800,2000)","dust(790,2000)"); r("eye=R@(V(1525,360)-o_)+q_","eye=at_('d',R@(V(1525,360)-o_)+q_)")
r("speed(wy)*.5*z","speed(wy)*.42*z*1.29"); r("v*.5*z","v*.42*z*1.29"); r("cd=beast(D,'d',1.06)","cd=beast(D,'d',1.0)")
LN={}; AIR={}; at_=lambda j,p:(lane(LN[j])@np.array([p[0],p[1],1.]))[:2]
G_=dict(film.__dict__); G_.update(lane=lane,LN=LN,at_=at_,AIR=AIR); exec(src,G_); frame11=G_['frame11']
_q=im[925:1075,1010:1900].copy(); _w=np.linspace(0,1,220)[None,:,None]; _q[:,:220]=_q[:,:220]*_w+_q[:,-220:]*(1-_w); _q=_q[:,:-220]; _q=np.hstack([_q]*3)                       # one seamless strip instead of a mirrored one
_L=[]
for _i in range(8): _p=np.roll(_q[::-1] if _i%2 else _q,_i*283,1); _L.append(_p)
_o=_L[0]
for _p in _L[1:]: _v=np.linspace(0,1,24)[:,None,None]; _o=np.vstack([_o[:-24],_o[-24:]*(1-_v)+_p[:24]*_v,_p[24:]])
G_['leaf']=np.ascontiguousarray(_o,np.float32); assert G_['leaf'].shape[0]>=899,G_['leaf'].shape
film.TREES[:]=[(a,b,c,d*1.16,e,g) for a,b,c,d,e,g in film.TREES]; film.FRONT[:]=[(a,b,c+125,d*1.1,e,g) for a,b,c,d,e,g in film.FRONT]
class W11(World):
    def feet(s,B,who,scale,LOG,f):
        for L in B.legs:
            dn,u,e=L['down']; k=who+L['n']; e=at_(who,e); sc=scale*LN[who]; h=L['par']=='pel'
            if dn and not s.was.get(k):
                LOG.append((f/24,who,h)); 
                for _ in range(3): s.p.append([e[0]+s.rs.randn()*12,e[1]+3,s.rs.uniform(-2,3),s.rs.uniform(-2,-.5),sc*s.rs.uniform(.28,.5),0,e[1],s.rs.uniform(.22,.4)])
            if not dn and s.was.get(k):
                m=1.7 if h else .8                                                 # the back legs do the throwing
                for _ in range(int(40*sc*m)): sp=min(s.rs.gamma(3.,3.),24)*(1 if h else .7); an=s.rs.normal(2.25,.38); vx,vy=sp*np.cos(an),-abs(sp*np.sin(an)); ag=s.rs.uniform(0,2.2); s.chips.append([e[0]+s.rs.normal(0,9)*sc+(vx-speed(e[1])*.5)*ag,e[1]+s.rs.normal(0,3)*sc+vy*ag+.95*ag*ag-2,vx,vy+1.9*ag,s.rs.uniform(2,9)*sc,s.rs.uniform(0,6),e[1]])      # soil sprays in a cone, a few clods far, most of it near
                for _ in range(int(3*m)): s.p.append([e[0],e[1],s.rs.uniform(-8,-1),s.rs.uniform(-3.4,-1),sc*s.rs.uniform(.35,.65),0,e[1],s.rs.uniform(.26,.46)])
            s.was[k]=dn
def run(want=None,a=0,b=N):
    D,T=bound.runner('d'),bound.runner('t'); Wd=W11(3); LOG=[]
    def pose(B,j,ff):
        t=(ff+40)/24
        if j=='t': near=np.exp(-((ff/24-7.1)/.55)**2); B.g['lean']=-.05*near-turn(LT,ff)*3; B.pose(t,dx=float(XT(ff)),head=-.10*near,jaw=-.16+.14*np.sin(ff*.11)+.16*near)
        else: B.g['lean']=-turn(LD,ff)*3; B.pose(t,dx=float(XD(ff)),head=.05*np.sin(ff*.07))
    for f in range(-16,b):
        LN.update(d=float(LD(f)),t=float(LT(f))); pose(T,'t',f); pose(D,'d',f)
        for j,B in (('t',T),('d',D)): AIR[j]=float(np.mean([L['down'][0] for L in B.legs])>0)*.6+.4*float(np.mean([L['down'][0] for L in B.legs]))
        Wd.feet(T,'t',.75,LOG,f); Wd.feet(D,'d',1.,LOG,f)
        if f>=a and (want is None or f in want):
            k=lambda s,q:np.sin(f*.09+s)*.6+np.sin(f*.23+2*s)*.3+np.sin(f*.61+q)*.12
            cam=camera(float(CX(f))+16*k(.4,1),575+9*k(2.,3),float(CZ(f)),f,.35); g=frame11(D,T,Wd,f,(f+300)*FAST,cam,pose,True,0,7 if want is None else 4); yield f,grade(g,f)
        Wd.step()
    json.dump([x for x in LOG if x[0]>=0],open(f'steps_{a}.json','w'))
if __name__=='__main__':
    if sys.argv[1]=='look':
        w=[10,40,66,90,112,134,150,160,166,172,178,190,210,240,280]; R=[cv2.resize(g,(640,360),interpolation=cv2.INTER_AREA) for f,g in run(set(w))]; cv2.imwrite('chk.jpg',np.vstack([np.hstack(R[i:i+3]) for i in range(0,15,3)]))
    else:
        a,b=int(sys.argv[2]),int(sys.argv[3]); P=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-c:v','libx264','-crf','17','-preset','medium','-pix_fmt','yuv420p',f'o{a}.mp4'],stdin=subprocess.PIPE)
        for f,g in run(None,a,b): P.stdin.write(np.ascontiguousarray(g[...,::-1]).tobytes())
        P.stdin.close(); P.wait()
