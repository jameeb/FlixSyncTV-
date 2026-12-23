"""A real bounding run, read off the wildlife clip: fold up, launch off the back legs, stretch out in the air, land on the front with the hips high, fold again."""
from rig import *
import rig
Mesh.solid=True; Mesh.power=5
class Runner(Beast):
    def __init__(s,k,who,g): Beast.__init__(s,k,who,{}); s.g=g; Mesh.solid=True
    def leg(s,X,L,ph,par):
        g=s.g; h=L['par']=='pel'; a,b,c,d,e=[V(*q) for q in L['j']]; R,o,q=X[par]; f=lambda p:R@(p-o)+q; st=g['stance']; near=L['n'][0]=='N'
        u=(ph-((0. if h else g['front'])+(g['gap'] if near else 0.)))%1.; A=f(a); pit=ang(R[:,0]); XX=g['Xh'] if h else g['Xf']; cx=g['cxh'] if h else g['cxf']; w=(u-st)/(1-st); swing=u>=st; am=g['amph'] if h else g['ampf']
        roll=s.dice(L['n'],np.floor(s.clock-(0 if h else g['front']))) 
        x=XX*(1-2*u/st) if not swing else -XX+2*XX*ss((w-.12)/.80)
        lift=(g['lifth'] if h else g['liftf'])*(1+.15*roll); y=0 if not swing else lift*np.sin(np.pi*np.clip(w,0,1)**(.75 if h else .9))
        tgt=V(a[0]+cx+x+s.dx,L['gy']-y)
        if swing: tgt[1]+=(A[1]-a[1])*np.sin(np.pi*w)*.6
        th=pit*.6+(-am*np.cos(np.pi*u/st) if not swing else am*np.cos(np.pi*w)); B=A+rot(th)@(b-a); l1,l2=np.linalg.norm(c-b),np.linalg.norm(d-c); v0=d-b; side=np.sign(v0[0]*(c-b)[1]-v0[1]*(c-b)[0]); Cc,Dd=ik(B,l1,l2,tgt,side)
        toe=ang(e-d); flat=toe+L['flat']; hang=toe+L['hang']+(.5 if h else .2); k=ss((u+.03)/.06)*(1-ss((u-st*.7)/(st*.5))) if u<st*1.3 else ss((u-.88)/.12); r4=rot(flat*k+hang*(1-k)-toe); n=L['n']
        X[n+'1']=(rot(th),a,A); X[n+'2']=(rot(ang(Cc-B)-ang(c-b)),b,B); X[n+'3']=(rot(ang(Dd-Cc)-ang(d-c)),c,Cc); X[n+'4']=(r4,d,Dd); L['down']=(u<st,u,Dd+r4@(e-d))
    def pose(s,t,dx=0,dy=0,head=0,jaw=0,push=1.):
        g=s.g; s.clock=t*g['hz']+g['off']; ph=s.clock%1; X={}; s.dx=dx; cs=lambda p:np.cos(2*np.pi*(ph-p)); n=np.floor(s.clock); m_=ss(ph); mood=s.dice('b',n)*(1-m_)+s.dice('b',n+1)*m_; am=1+.14*mood
        pit=-g['pitch']*am*cs(.22)+g.get('lean',0); fl=-g['flex']*am*(cs(.95)+.18*np.cos(4*np.pi*(ph-.95))); S=g['stretch']*cs(.42); bob=-g['bob']*am*(cs(.42)+.25*np.cos(4*np.pi*(ph-.42))); m=V(*s.mid); M=m+V(dx,dy+bob+g['sit'])
        X['pel']=(rot(pit+fl),m,M+V(-S*.5,0)); X['chest']=(rot(pit-fl),m,M+V(S*.5,0)); par='chest'; acc=pit-fl
        for i,(nm,a,b,k) in enumerate(s.neck): a=V(*a); R,o,q=X[par]; A=R@(a-o)+q; acc=acc*(1-g['level'])+(head if nm=='head' else 0)+g['nod']*cs(.60)+(g.get('neck',0) if nm!='head' else -g.get('neck',0)*1.6); X[nm]=(rot(acc),a,A); par=nm
        if s.jaw: a=V(*s.jaw[0]); R,o,q=X['head']; X['jaw']=(R@rot(jaw),a,R@(a-o)+q)
        par='pel'; acc=(pit+fl)*.6+g['tail_up']
        for i,(a,b) in enumerate(zip(s.tail,s.tail[1:])): a=V(*a); R,o,q=X[par]; A=R@(a-o)+q; acc+=g['whip']*np.cos(2*np.pi*(ph-.30-.11*i))*(.6+.2*i)+g.get('curl',0); X[f't{i}']=(rot(acc),a,A); par=f't{i}'
        for L in s.legs: s.leg(X,L,ph,L['par'])
        s.XX=X; return X
GD=dict(hz=1.75,off=0.,stance=.25,front=.50,gap=.07,Xh=118,Xf=112,cxh=-8,cxf=40,amph=.42,ampf=.40,lifth=105,liftf=100,pitch=.15,flex=.13,stretch=34,bob=30,sit=6,level=.45,nod=.05,neck=.10,tail_up=.05,whip=.10)
GT=dict(hz=1.40,off=.30,stance=.25,front=.52,gap=.06,Xh=80,Xf=78,cxh=-20,cxf=48,amph=.45,ampf=.38,lifth=62,liftf=58,pitch=.16,flex=.17,stretch=34,bob=22,sit=4,level=.6,nod=.05,tail_up=.35,whip=.16,curl=.06)
runner=lambda w: Runner(drake,'d',GD) if w=='d' else Runner(tiger,'t',GT)
if __name__=='__main__':
    D,T=runner('d'),runner('t'); R=[]; cam=np.array([[1,0,0],[0,1,60.]])
    for i in range(12):
        cv=np.zeros((1080,1920,4),np.float32); cv[...,:3]=150; T.pose((i/12-GT['off'])/GT['hz'],dx=-90); D.pose(i/12/GD['hz'],dx=60); render(T,cv,cam); render(D,cv,cam); cv2.line(cv,(0,985),(1920,985),(0,0,255),1); cv2.line(cv,(0,725),(1920,725),(0,0,255),1); g=cv2.resize(cv[...,:3].clip(0,255).astype(np.uint8)[130:1050,60:1800],(696,368),interpolation=cv2.INTER_AREA); cv2.putText(g,f'{i/12:.2f}',(5,18),0,.55,(0,0,0),1); R.append(g)
    cv2.imwrite('chk.jpg',np.vstack([np.hstack(R[i:i+3]) for i in range(0,12,3)]))
