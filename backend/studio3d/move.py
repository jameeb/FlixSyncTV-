"""How the tiger moves. Feet are planted in the world; the body is carried by them; breath, muscle and loose skin follow the body."""
import numpy as np
from tiger import J,A,BONES,EYE,HC,HK,hg
ss=lambda a,b,x:float(np.clip((x-a)/(b-a),0,1)**2*(3-2*np.clip((x-a)/(b-a),0,1)))
def Ry(a): c,s=np.cos(a),np.sin(a); return np.array([[c,0,s],[0,1,0],[-s,0,c]])      # + tips the nose down
def Rz(a): c,s=np.cos(a),np.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1.]])
def Rx(a): c,s=np.cos(a),np.sin(a); return np.array([[1,0,0],[0,c,-s],[0,s,c.item() if hasattr(c,'item') else c]])
def turnto(a,b):
    a,b=a/np.linalg.norm(a),b/np.linalg.norm(b); v=np.cross(a,b); c=a@b; K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+K+K@K/(1+c+1e-9)
def ik(p,q,l1,l2,hint):
    d=q-p; L=np.linalg.norm(d); m=(l1+l2)*.997
    if L>m: q=p+d*m/L; d=q-p; L=m
    L=max(L,abs(l1-l2)+.02); u=d/np.linalg.norm(d); a=(l1*l1-l2*l2+L*L)/(2*L); h=np.sqrt(max(l1*l1-a*a,0)); n=hint-u*(hint@u); n/=np.linalg.norm(n); return p+u*a+n*h,q
WALK=dict(duty=.64,stride=1.02,ph=dict(LH=.0,LF=.25,RH=.5,RF=.75),lift=.085,liftf=.10,cxf=-.02,cxh=.02)
RUN=dict(duty=.24,stride=3.05,ph=dict(LH=.0,RH=.09,LF=.50,RF=.60),lift=.24,liftf=.27,cxf=.10,cxh=.13)
mix=lambda a,b,g:a+(b-a)*g
REST=dict(F=J['knuckle'],H=J['ankle'])
def pose(c):
    """c: phase, run 0..1, low (crouch m), breath 0..1, yaw/pitch/tilt of the head, look, ears, jaw, tail sway, still 0..1 (standing), sit (rear down m), steer"""
    g=c.get('run',0.); ph=c['phase']; low=c.get('low',0.); stl=c.get('still',0.); amp=1-stl; W={k:mix(WALK[k],RUN[k],g) for k in WALK if k!='ph'}; tw=2*np.pi
    X={}
    wv=lambda p,k=1:np.cos(tw*k*(ph-p))
    bob=mix(.012*wv(.12,2),-.055*0+.060*wv(.36)+.018*wv(.90,2),g)*amp; pit=mix(.012*wv(.2,2),-.155*wv(.20),g)*amp; flex=mix(.02*wv(.1,2),.30*wv(.93)+.05*wv(.93,2),g)*amp; roll=mix(.035*wv(.3),.03*wv(.3),g)*amp; sway=mix(.045*wv(.05),.02*wv(.1),g)*amp; surge=.05*g*wv(.30)*amp
    sit=c.get('sit',0.); root=A(.42,0,.80)+A(surge,.010*wv(.3)*amp*(1-g),bob-low); Rr=Rz(c.get('steer',0.)*.3)@Rx(roll)@Ry(pit)
    def put(n,R,o,at): X[n]=(R,J_(o),at)
    J_=lambda o:J[o] if isinstance(o,str) else o
    P=lambda n,o:X[n][0]@(J_(o)-X[n][1])+X[n][2]
    X['loin']=(Rr,J['root'],root); Rh=Rr@Rz(-sway)@Ry(-flex*.75-sit*1.1); put('hips',Rh,A(.22,0,.82),P('loin',A(.22,0,.82))+A(0,0,-sit*.10)); Rc=Rr@Rz(sway*.8+c.get('steer',0.)*.25)@Ry(flex*.60+c.get('chestdown',0.)); put('chest',Rc,A(.52,0,.80),P('loin',A(.52,0,.80)))
    hp,hy,ht=c.get('hpitch',0.),c.get('hyaw',0.),c.get('htilt',0.)                    # the head is held level: it undoes most of what the chest does
    lvl=mix(.85,.80,g); body=pit+flex*.60+c.get('chestdown',0.); Rn=Rz(hy*.45+c.get('steer',0.)*.5)@Ry(body*(1-lvl)+c.get('neckdown',0.)+.05*g*wv(.55)*amp); put('neck',Rn,J['neck'],P('chest','neck')); Rs=Rz(hy)@Rx(ht)@Ry(hp+.05*(g+.25)*wv(.50)*amp); put('skull',Rs,J['skull'],P('neck','skull')); jw=c.get('jaw',0.); put('jaw',Rs@Ry(jw),hg((1.285,0,.905)),P('skull',hg((1.285,0,.905))))
    a=mix(.0,-.0,g); lift=mix(c.get('tail',.10),.62,g); swt=c.get('tsway',0.)
    R=Rh@Ry(lift*.55+.10*g*wv(.1)); par='hips'
    for i in range(5):
        n=f't{i}'; k=i+1; put(n,R,J[n],P(par,n)); par=n; R=R@Ry(-mix(.02,-.10,g)*(1 if i<3 else -1.2)+.10*g*wv(.18+.09*i)*amp)@Rz(swt*(.35+.18*i)*np.sin(c.get('tphase',0.)-.75*i)+.03*np.sin(c.get('tphase',0.)*.6-i))
    tight={}
    for s,y in (('L',1),('R',-1)):
        M=A(1,y,1); m=lambda n:J[n]*M
        for F in 'FH':
            fr=F=='F'; u=(ph-W_ph(g,s+F))%1; d=W['duty']; S=W['stride']*d; rest=(J['knuckle'] if fr else J['ankle'])*M; sw=u>=d; q=(u-d)/(1-d); cx=(W['cxf'] if fr else W['cxh'])
            x=S*(.5-u/d) if not sw else S*(-.5+ (3*q*q-2*q**3)*1.0 if g<.5 else -.5+ss(.06,.88,q)); z=0 if not sw else (W['liftf'] if fr else W['lift'])*np.sin(np.pi*min(1,q**(.80 if fr else .72)))
            if stl>0: x=x*amp; z=z*amp; cx=cx*amp
            sp=c.get('spread',{}).get(s+F,0.)
            foot=rest+A(cx+x+sp,-y*.02*g,z); plant=1. if not sw else 0.
            pitch=0.
            if sw: pitch=(mix(.95,1.25,g) if fr else mix(.75,1.05,g))*np.sin(np.pi*min(1,q*1.12))**1.0*amp-(.18*ss(.75,1.,q)*(1-ss(.98,1.,q)))*amp
            else: k=u/d; pitch=mix(.45,.85,g)*ss(.72,1.,k)*amp
            Rp=Ry(pitch) if fr else Ry(pitch*.9); toe0=(J['toe'] if fr else J['htoe'])*M
            if not sw and pitch>0: tip=foot+(toe0-rest)*A(.75,1,1); foot=tip-Rp@((toe0-rest)*A(.75,1,1))                       # heel peels off, toes stay
            if fr:
                # the shoulder blade is not fixed to the skeleton: it rides up under load and swings with the leg
                load=plant*np.sin(np.pi*min(1,u/d)) if not sw else 0; reach=np.clip((foot[0]-rest[0])/.45,-1,1); up=(.035*load+c.get('blade',0.))*(1-.3*g); Rb=Rc@Ry(-.30*reach*mix(.75,1.15,g)); top=P('chest',m('scap')+A(0,0,.02))+Rc@A(.02*reach,0,up); X[s+'scap']=(Rb,m('scap')+A(0,0,.02),top); sh=P(s+'scap',m('shoulder')); wr=foot+Rp@Ry(-.10)@(m('wrist')-rest) if False else foot+Ry(pitch*.55)@(m('wrist')-rest)
                l1=np.linalg.norm(J['elbow']-J['shoulder']); l2=np.linalg.norm(J['wrist']-J['elbow']); el,wr2=ik(sh,wr,l1,l2,A(-1,y*.12,-.15)); R1=turnto(m('elbow')-m('shoulder'),el-sh); R2=turnto(m('wrist')-m('elbow'),wr2-el); X[s+'upper']=(R1,m('shoulder'),sh); X[s+'fore']=(R2,m('elbow'),el); R3=turnto(rest-m('wrist'),foot-wr2) if np.linalg.norm(foot-wr2)>1e-6 else np.eye(3); X[s+'fpaw']=(R3,m('wrist'),wr2); X[s+'toe']=(Ry(min(pitch,0)*.5+ (0 if not sw else pitch*1.15)) if sw else np.eye(3),rest,X[s+'fpaw'][0]@(rest-m('wrist'))+wr2)
                bend=np.linalg.norm(wr2-sh)/(l1+l2); tight[s+'F']=(load,1-bend)
            else:
                hi=P('hips',m('hip')); an=foot; hk=an+Rp@Ry(mix(.0,.10,g))@(m('hock')-rest); l1=np.linalg.norm(J['knee']-J['hip']); l2=np.linalg.norm(J['hock']-J['knee']); kn,hk2=ik(hi,hk,l1,l2,A(1,y*.18,.1)); R1=turnto(m('knee')-m('hip'),kn-hi); R2=turnto(m('hock')-m('knee'),hk2-kn); R3=turnto(rest-m('hock'),an-hk2); X[s+'thigh']=(R1,m('hip'),hi); X[s+'shin']=(R2,m('knee'),kn); X[s+'hpaw0']=(R3,m('hock'),hk2); at=R3@(rest-m('hock'))+hk2; X[s+'hpaw']=(np.eye(3) if not sw and pitch<=0 else Ry(pitch*(.35 if not sw else 1.)),rest,at); X[s+'htoe']=X[s+'hpaw'] if sw else (np.eye(3),toe0-A(.03,0,0),X[s+'hpaw'][0]@(toe0-A(.03,0,0)-rest)+at)
                load=plant*np.sin(np.pi*min(1,u/d)); tight[s+'H']=(load,1-np.linalg.norm(hk2-hi)/(l1+l2))
    c['_tight']=tight; c['_X']=X; return X
def W_ph(g,k): return mix(WALK['ph'][k],RUN['ph'][k] if RUN['ph'][k]-WALK['ph'][k]<.6 else RUN['ph'][k]-1,g)
class Skin:
    def __init__(s,v,W,N):
        s.v,s.W,s.N=v,W,N; x,y,z=v.T; ay=np.abs(y); b=lambda c,r:np.exp(-(((v*A(1,0,1)+np.c_[0*x,ay,0*x]-A(*c))/A(*r))**2).sum(1)); s.rib=b((.66,.15,.74),(.30,.20,.20))+.5*b((.40,.10,.70),(.22,.20,.16)); s.belly=b((.42,0,.62),(.30,.16,.10)); s.side=y>0
        s.m=dict(tri=b((.86,.15,.60),(.09,.09,.11)),delt=b((1.0,.15,.72),(.08,.08,.10)),glut=b((.06,.15,.76),(.14,.10,.13)),ham=b((-.01,.14,.60),(.09,.09,.11)),quad=b((.20,.17,.62),(.09,.09,.11)),fore=b((.87,.14,.40),(.05,.06,.09)),calf=b((.05,.14,.42),(.07,.07,.08))); s.z=s.vz=0.; s.lag=np.zeros(3); s.vel=np.zeros(3); s.last=None
    def __call__(s,X,c,dt=1/24):
        q=np.zeros((len(BONES),4)); D=np.zeros((len(BONES),4))
        for i,n in enumerate(BONES): R,o,p=X[n]; t=p-R@o; q[i]=quat(R); D[i]=.5*qmul(np.r_[0,t],q[i])
        dom=q[s.W.argmax(1)]; sg=np.where(dom@q.T<0,-1.,1.); w=s.W*sg; Q=w@q; E=w@D; L=np.linalg.norm(Q,axis=1,keepdims=True); Q/=L; E/=L
        v=s.v.copy(); br=c.get('breath',0.); T=c['_tight']; v+=s.N*(s.rib*.0135*br)[:,None]*c.get('bdepth',1.); v+=s.N*(s.belly*.010*br)[:,None]
        for sd,mk in (('L',s.side),('R',~s.side)):
            lf,bf=T[sd+'F']; lh,bh=T[sd+'H']; k=mk*(.010+.008*c.get('run',0)); f=s.m['tri']*lf+s.m['delt']*(.6*(1-lf)+.2)*.7+s.m['fore']*lf*.5+s.m['glut']*lh+s.m['quad']*lh*.8+s.m['ham']*(bh*1.6)+s.m['calf']*lh*.6; v+=s.N*(k*f)[:,None]
        a=X['chest'][2]-(s.last if s.last is not None else X['chest'][2]); s.last=X['chest'][2].copy(); s.vel+=(-s.lag*420-s.vel*16-(a-getattr(s,'pa',a))/dt/dt*.55)*dt; s.vel=np.clip(s.vel,-1.2,1.2); s.lag=np.clip(s.lag+s.vel*dt,-.03,.03); s.pa=a; v+=(s.belly*1.0+.35*s.rib)[:,None]*s.lag*A(.5,1,1)                      # loose skin arrives late
        N=rot(Q,s.N); p=rot(Q,v); t=2*(E[:,1:]*Q[:,:1]-E[:,:1]*Q[:,1:]+np.cross(Q[:,1:],E[:,1:])); return p+t,N
def quat(R):
    t=np.trace(R)
    if t>0: r=np.sqrt(1+t); s=.5/r; return np.array([.5*r,(R[2,1]-R[1,2])*s,(R[0,2]-R[2,0])*s,(R[1,0]-R[0,1])*s])
    i=int(np.argmax(np.diag(R))); j,k=(i+1)%3,(i+2)%3; r=np.sqrt(1+R[i,i]-R[j,j]-R[k,k]); s=.5/r; q=np.zeros(4); q[i+1]=.5*r; q[0]=(R[k,j]-R[j,k])*s; q[j+1]=(R[j,i]+R[i,j])*s; q[k+1]=(R[k,i]+R[i,k])*s; return q
def qmul(a,b): return np.r_[a[0]*b[0]-a[1:]@b[1:],a[0]*b[1:]+b[0]*a[1:]+np.cross(a[1:],b[1:])]
def rot(Q,v): t=2*np.cross(Q[:,1:],v); return v+Q[:,:1]*t+np.cross(Q[:,1:],t)
if __name__=='__main__':
    import sys,cv2; from fur import normals; d=np.load('tiger_mesh.npz'); v,f,W=d['v'].astype(float),d['f'],d['W'].astype(float); N=normals(v,f); S=Skin(v,W,N); R=[]
    from fur import look; col,_=look(v,N)
    def draw(p,n,view=0,w=640,h=400,sc=235):
        if view==0: a,b,dp=p[:,0]*sc+w*.40,h*.93-p[:,2]*sc,p[:,1]*-1
        T=f[(np.arange(len(f))%1)==0]; o=np.argsort(dp[T].mean(1)); im=np.full((h,w,3),60,np.uint8); sh=np.clip(.35+.65*(n@A(.3,-.6,.75)),.12,1)[:,None]*np.clip(col*1.9,0,1)**.45*255; P=np.stack([a,b],1); L=(P*8).astype(np.int32); C=sh[T].mean(1)[:,::-1]; nn=n[T].mean(1)[:,1]
        cv2.line(im,(0,int(h*.93)),(w,int(h*.93)),(90,90,90),1)
        for t in o:
            if nn[t]<.1: cv2.fillConvexPoly(im,L[T[t]],C[t].tolist(),cv2.LINE_8,3)
        return im
    for g in (0.,1.):
        for i in range(12 if g else 6): c=dict(phase=i/(12 if g else 6),run=g,low=.10 if not g else .03,neckdown=.12*(1-g)); X=pose(c); p,n=S(X,c); im=draw(p,n); cv2.putText(im,f'{"run" if g else "walk"} {c["phase"]:.2f}',(6,18),0,.55,(255,255,255),1); R.append(im)
    cv2.imwrite('v.jpg',np.vstack([np.hstack(R[i:i+3]) for i in range(0,18,3)]))
