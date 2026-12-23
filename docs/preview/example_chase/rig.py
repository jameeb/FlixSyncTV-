import cv2,numpy as np,ctypes,os,json
SET=json.loads(os.environ.get('CHASE','{}')); G=lambda k,d: SET.get(k,d)
C=ctypes.CDLL('./ras.so'); vp=lambda a:a.ctypes.data_as(ctypes.c_void_p); K=2576/1920; Z=np.load('layers.npz'); LY={k:np.ascontiguousarray(Z[k]) for k in Z}
for k_ in ('d_body','d_fh'):                                  # the picture's dust is painted on the back feet: take it off, or they vanish into the ground
    t_=LY[k_]; y_,x_=np.mgrid[:t_.shape[0],:t_.shape[1]]; w_=np.clip((y_/K-770)/90,0,1)*np.clip((1190-x_/K)/15,0,1); c_=t_[...,:3].astype(np.float32); l_=c_.mean(2,keepdims=True); n_=np.clip((l_-62)*1.15+38,8,200)*np.float32([.92,.98,.95]); t_[...,:3]=(c_*(1-w_[...,None])+n_*w_[...,None]).clip(0,255).astype(np.uint8)
V=lambda *a:np.array(a,float); rot=lambda a:np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]); ang=lambda v:np.arctan2(v[1],v[0]); wrap=lambda a:(a+np.pi)%(2*np.pi)-np.pi
ss=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
class Mesh:
    power=5; solid=False
    def __init__(s,layer,bones,step=9):                       # bones: [(name,a,b,radius)]
        s.T=LY[layer]; a=cv2.resize(s.T[...,3],(1920,1080)); a=cv2.dilate(a,np.ones((2*step+1,)*2)); ys,xs=np.nonzero(a>8); y0,y1,x0,x1=ys.min()-step,ys.max()+step,xs.min()-step,xs.max()+step
        gx=np.arange(x0,x1+step,step); gy=np.arange(y0,y1+step,step); X,Y=np.meshgrid(gx,gy); s.r=np.stack([X.ravel(),Y.ravel()],1).astype(float); s.uv=np.ascontiguousarray(s.r*K,np.float32); w=len(gx); q=[]
        for j in range(len(gy)-1):
            for i in range(w-1):
                cx,cy=int(gx[i]+step/2),int(gy[j]+step/2)
                if 0<=cx<1920 and 0<=cy<1080 and a[cy,cx]>8: k=j*w+i; q+=[(k,k+1,k+w),(k+1,k+w+1,k+w)]
        s.ix=np.ascontiguousarray(q,np.int32); s.names=[b[0] for b in bones]; W=[]
        for n,p,e,r in bones:
            p,e=V(*p),V(*e); d=e-p; t=np.clip(((s.r-p)@d)/(d@d),0,1); W.append(1/((np.linalg.norm(s.r-(p+t[:,None]*d),axis=1)/r)**Mesh.power+.01))
        W=np.array(W).T; s.W=W/W.sum(1,keepdims=True); s.quiet=a
    def at(s,X,solid=None):
        if not (Mesh.solid if solid is None else solid):
            p=np.zeros_like(s.r)
            for i,n in enumerate(s.names): R,o,q=X[n]; p+=s.W[:,i:i+1]*((s.r-o)@R.T+q)
            return p
        # joints that keep their thickness: blend the turns themselves, not the turned points, so a bent wrist does not collapse
        a=[];b=[]
        for n in s.names: R,o,q=X[n]; h=np.exp(.5j*np.arctan2(R[1,0],R[0,0])); t=q-R@o; a.append(h); b.append((t[0]+1j*t[1])*np.conj(h))
        a=np.array(a);b=np.array(b); d=a[s.W.argmax(1)]; g=np.where((d[:,None]*np.conj(a)[None]).real<0,-1.,1.); w=s.W*g; A=w@a; B=w@b; L=np.abs(A); A/=L; B/=L; z=s.r[:,0]+1j*s.r[:,1]; z=A*A*z+B*A; return np.stack([z.real,z.imag],1)
    def draw(s,cv,X,cam,gain=1.,extra=None):                  # X[name]=(R,origin,newpos)
        p=s.at(X)
        if extra is not None: p+=extra(s.r)
        p=np.ascontiguousarray(p@cam[:,:2].T+cam[:,2],np.float32); C.tris(vp(cv),*cv.shape[:2],vp(s.T),*s.T.shape[:2],vp(p),vp(s.uv),vp(s.ix),len(s.ix),ctypes.c_float(gain)); return p
def ik(b,l1,l2,d,side):
    v=d-b; L=np.clip(np.linalg.norm(v),abs(l1-l2)+2,(l1+l2)*.995); u=v/np.linalg.norm(v); d=b+u*L; a=(l1*l1-l2*l2+L*L)/(2*L); h=np.sqrt(max(0,l1*l1-a*a)); return b+u*a+side*h*np.array([-u[1],u[0]]),d
hash_=lambda k:sum((i+1)*ord(c) for i,c in enumerate(k))
class Beast:
    def __init__(s,k,who='',st=None):
        import copy; s.__dict__.update(copy.deepcopy(k)); st=SET if st is None else st; s.vary=st.get('vary',0); s.sit=st.get(who+'.sit',0.); s.settle=st.get('settle',.07); s.snarl=st.get(who+'.snarl',0.); s.nod=st.get(who+'.nod',0.); Mesh.power=st.get(who+'.grip_of_bones',5); Mesh.solid=bool(st.get('solid_joints',0))
        for q in ('X','lift','bob','hz','stance','flex','pitch','tamp'): setattr(s,q,st.get(f'{who}.{q}',getattr(s,q)))
        for L in s.legs: L['amp']*=st.get(who+'.amp',1.); L['peel']*=st.get(who+'.peel',1.); L['cx']+=st.get(who+'.as_drawn',0.)*((L['j'][3][0]-L['j'][0][0])-L['cx'])
        s.M={n:Mesh(n,b) for n,b in s.layers.items()}
    def dice(s,k,n): return np.random.RandomState((hash_(k)*7919+int(n)*104729+11)%(2**31)).uniform(-1,1)
    def leg(s,X,L,ph,par):
        a,b,c,d,e=[V(*q) for q in L['j']]; R,o,q=X[par]; f=lambda p:R@(p-o)+q; st=s.stance; u=(ph-L['ph'])%1.; A=f(a); pit=ang(R[:,0])
        sw=ss((u-st)/(1-st)); swing=u>=st; w=(u-st)/(1-st)
        x=s.X*(1-2*u/st) if not swing else -s.X+2*s.X*sw
        y=0 if not swing else s.lift*L.get('up',1)*(1+.45*s.vary*s.dice(L['n'],np.floor(s.clock-L['ph'])))*np.sin(np.pi*w**.8)**1.2
        ref=a[0]+L['cx']; tgt=V(ref+x+s.dx,L['gy']+s.dy0-y)
        if swing: tgt[1]+= (A[1]-a[1]-s.dy0)*np.sin(np.pi*w)*.8           # in the air a foot goes with the body, on the ground it stays put
        if s.swipe and L['n']=='NF': tgt=tgt*(1-s.swipe)+(A+R@V(178,150)+V(26*s.swipe,0))*s.swipe
        th=pit+L['amp']*np.sin(2*np.pi*(u-st/2+.25))*(-1)+L['bias']; r1=rot(th); B=A+r1@(b-a)
        l1,l2=np.linalg.norm(c-b),np.linalg.norm(d-c); v0=d-b; side=np.sign(v0[0]*(c-b)[1]-v0[1]*(c-b)[0]); Cc,D=ik(B,l1,l2,tgt,side)
        toe=ang(e-d); flat=toe+L['flat']; hang=toe+L['hang']; k=ss(u/.05)*(1-ss((u-st*.75)/(st*.6))) if u<st*1.35 else ss((u-1+s.settle)/s.settle); peel=L['peel']*np.exp(-((u-st*1.1)/.07)**2)
        r4=rot(flat*k+hang*(1-k)+peel-toe); n=L['n']; X[n+'1']=(r1,a,A); X[n+'2']=(rot(ang(Cc-B)-ang(c-b)),b,B); X[n+'3']=(rot(ang(D-Cc)-ang(d-c)),c,Cc); X[n+'4']=(r4,d,D); L['down']=(u<st,u,D+r4@(e-d))
    def pose(s,t,dx=0,dy=0,head=0,jaw=0,neck=0,stretch=1.,swipe=0.):
        s.swipe=swipe
        s.clock=t*s.hz+s.off; ph=s.clock%1; w=2*np.pi*ph; X={}; s.dx,s.dy0=dx,dy; n_=s.clock-.25; n0=np.floor(n_); m_=ss(n_-n0); s.mood=s.dice('b',n0)*(1-m_)+s.dice('b',n0+1)*m_
        bob=-s.bob*(1+.4*s.vary*s.mood)*np.cos(w-s.bphase); pit=s.pitch*np.sin(w-s.bphase-.5); fl=s.flex*np.cos(w-s.fphase); m=V(*s.mid); Mn=m+V(dx+4*np.sin(w),dy+bob+s.sit)
        X['pel']=(rot(pit+fl),m,Mn); X['chest']=(rot(pit-fl),m,Mn)
        par='chest'; acc=ang(X['chest'][0][:,0])
        for i,(n,a,b,g) in enumerate(s.neck):
            a=V(*a); R,o,q=X[par]; A=R@(a-o)+q; acc=acc*(1-g)+(neck if i<len(s.neck)-1 else head)+s.nod*np.sin(w-s.bphase-1.2-.6*i)*(1+.5*s.mood)+.035*(1+.8*s.vary*s.mood)*np.sin(w-s.bphase-1.-.5*i); X[n]=(rot(acc),a,A); par=n
        if s.jaw: jaw=jaw+s.snarl*(.5*np.sin(w*.5+1.)-.75); a=V(*s.jaw[0]); R,o,q=X['head']; X['jaw']=(R@rot(jaw),a,R@(a-o)+q)
        par='pel'; acc=ang(X['pel'][0][:,0])
        for i,(a,b) in enumerate(zip(s.tail,s.tail[1:])):
            a=V(*a); R,o,q=X[par]; A=R@(a-o)+q; acc+=s.tamp*np.sin(w-s.bphase-.9-.75*i)*(.5+.25*i)+.03*np.sin(t*2.1-i); X[f't{i}']=(rot(acc),a,A); par=f't{i}'
        for L in s.legs: s.leg(X,L,ph,L['par'])
        s.XX=X; return X
def lb(n,j,r): return [(f'{n}{i+1}',a,b,q) for i,(a,b,q) in enumerate(zip(j,j[1:],r))]
D_T=[(985,625),(925,640),(860,682),(740,742),(620,712),(560,642),(450,598)]
NH=[(985,590),(990,695),(888,748),(868,862),(892,915)]; NF=[(1235,585),(1215,690),(1305,765),(1252,850),(1225,890)]; FF=[(1370,640),(1392,695),(1447,757),(1420,842),(1405,900)]; FHh=[(1090,630),(1105,730),(1048,782),(1090,868),(1150,915)]
dneck=[('n1',(1290,540),(1380,410),.25),('n2',(1380,410),(1450,320),.3),('head',(1450,320),(1575,440),.35)]
drake=dict(mid=(1125,560),hz=2.35,off=.0,stance=.27,X=86,lift=95,bob=17,bphase=2.6,pitch=.055,flex=.05,fphase=.6,tamp=.05,neck=dneck,jaw=None,tail=D_T,
 legs=[dict(n='FH',j=FHh,ph=.0,cx=-5,gy=855,amp=.30,bias=0,flat=0,hang=.5,peel=.5,par='pel',up=.8),dict(n='NH',j=NH,ph=.11,cx=-15,gy=868,amp=.33,bias=-.05,flat=-.25,hang=.55,peel=.5,par='pel',up=.8),
       dict(n='FF',j=FF,ph=.42,cx=22,gy=862,amp=.38,bias=0,flat=-1.15,hang=0,peel=.45,par='chest'),dict(n='NF',j=NF,ph=.54,cx=15,gy=872,amp=.38,bias=0,flat=-1.35,hang=0,peel=.45,par='chest')],
 layers=dict(d_tail=[('pel',(1060,600),(985,625),40)]+[(f't{i}',a,b,r) for i,(a,b,r) in enumerate(zip(D_T,D_T[1:],(44,44,34,28,26,26)))],d_fh=lb('FH',FHh,(48,32,24,34)),d_ff=lb('FF',FF,(38,30,26,34)),
  d_body=[('pel',(1125,570),(985,560),88),('chest',(1125,570),(1300,590),92)]+[(n,a,b,r) for (n,a,b,_),r in zip(dneck,(66,60,78))]+lb('NH',NH,(64,40,28,36))+lb('NF',NF,(52,40,28,36))))
T_T=[(338,400),(290,432),(235,436),(211,398),(236,360)]; tNH=[(385,400),(392,515),(322,575),(306,640),(322,658)]; tNF=[(600,415),(572,505),(655,558),(690,610),(702,630)]; tFF=[(822,440),(803,510),(848,548),(856,592),(858,606)]; tFH=[(492,470),(505,545),(440,582),(442,642),(456,655)]
tneck=[('n1',(640,330),(720,290),.2),('head',(720,290),(800,300),.35)]
tiger=dict(mid=(505,390),hz=2.05,off=.35,stance=.26,X=66,lift=62,bob=16,bphase=2.6,pitch=.07,flex=.10,fphase=.6,tamp=.09,neck=tneck,jaw=((748,345),(795,430)),tail=T_T,
 legs=[dict(n='FH',j=tFH,ph=.0,cx=-10,gy=645,amp=.36,bias=0,flat=0,hang=.5,peel=.4,par='pel',up=.8),dict(n='NH',j=tNH,ph=.10,cx=-35,gy=648,amp=.4,bias=0,flat=0,hang=.5,peel=.4,par='pel',up=.8),
       dict(n='FF',j=tFF,ph=.46,cx=25,gy=625,amp=.4,bias=0,flat=-.3,hang=.3,peel=.4,par='chest'),dict(n='NF',j=tNF,ph=.55,cx=35,gy=625,amp=.42,bias=0,flat=-.2,hang=.3,peel=.4,par='chest')],
 layers=dict(t_fh=lb('FH',tFH,(45,34,26,30)),t_ff=lb('FF',tFF,(36,32,28,32)),
  t_body=[('pel',(505,390),(400,370),80),('chest',(505,390),(620,360),92)]+[('n1',(640,330),(700,290),70),('head',(740,250),(815,320),88),('jaw',(775,405),(800,430),26)]+[(f't{i}',a,b,r) for i,(a,b,r) in enumerate(zip(T_T,T_T[1:],(26,24,24,26)))]+lb('NH',tNH,(56,40,30,30))+lb('NF',tNF,(52,44,36,40))))
def render(B,cv,cam,gain=1.): 
    for n in B.M: B.M[n].draw(cv,B.XX,cam,gain*(.9 if n[-2:] in('ff','fh') else 1))
if __name__=='__main__':
    D,T=Beast(drake),Beast(tiger); cam=np.array([[1,0,0],[0,1,60.]]); R=[]
    for i in range(12):
        cv=np.zeros((1080,1920,4),np.float32); cv[...,:3]=(150,150,150); T.pose(i/12/T.hz,jaw=.0); D.pose(i/12/D.hz); render(T,cv,cam); render(D,cv,cam); cv2.line(cv,(0,985),(1920,985),(0,0,255),1); cv2.line(cv,(0,725),(1920,725),(0,0,255),1); R.append(cv2.resize(cv[...,:3].clip(0,255).astype(np.uint8)[150:1050,180:1680],(750,450),interpolation=cv2.INTER_AREA))
    cv2.imwrite('chk.jpg',np.vstack([np.hstack(R[i:i+3]) for i in range(0,12,3)]))
