"""A tiger as a body: bones, muscle masses, one skin over them. Metres; x forward, z up, y left. Everything mirrored."""
import numpy as np
from skimage.measure import marching_cubes
A=lambda *v:np.array(v,float)
# joints at rest (left side for the legs)
J=dict(root=A(.42,0,.80),hips=A(.10,0,.80),loin=A(.34,0,.82),chest=A(.72,0,.80),neck=A(1.00,0,.86),skull=A(1.22,0,.97),nose=A(1.50,0,.93),jaw=A(1.27,0,.90),jawtip=A(1.46,0,.855),
 t0=A(-.10,0,.86),t1=A(-.27,0,.75),t2=A(-.44,0,.58),t3=A(-.60,0,.43),t4=A(-.78,0,.355),t5=A(-.98,0,.37),
 scap=A(.93,.09,.92),shoulder=A(1.01,.115,.70),elbow=A(.83,.125,.50),wrist=A(.89,.12,.215),knuckle=A(.90,.12,.075),toe=A(1.02,.12,.035),
 hip=A(.06,.10,.78),knee=A(.23,.135,.52),hock=A(-.10,.12,.285),ankle=A(-.055,.12,.075),htoe=A(.07,.12,.035))
E_=lambda b,c,r,k=.05,rot=0.:('e',b,A(*c),A(*r),k,rot)
C_=lambda b,p,q,r0,r1,k=.05:('c',b,A(*p),A(*q),r0,r1,k)
j=lambda n:tuple(J[n])
MID=[E_('hips',(.06,0,.79),(.21,.150,.175)),E_('loin',(.32,0,.795),(.25,.128,.150)),E_('chest',(.62,0,.735),(.31,.168,.205)),E_('chest',(.90,0,.735),(.20,.150,.215)),E_('chest',(.86,0,.93),(.20,.055,.060)),E_('loin',(.42,0,.665),(.28,.105,.085)),
 C_('neck',(.98,0,.84),(1.19,0,.94),.165,.140),C_('neck',(1.00,0,.70),(1.20,0,.84),.120,.105),
 E_('skull',(1.240,0,.985),(.112,.100,.092),.03),E_('skull',(1.320,0,.980),(.070,.066,.058),.03),C_('skull',(1.31,0,1.018),(1.440,0,.968),.040,.029,.022),E_('skull',(1.405,0,.925),(.058,.050,.040),.025),E_('skull',(1.462,0,.962),(.013,.027,.011),.007),E_('skull',(1.461,0,.947),(.012,.013,.013),.007),
 C_('jaw',(1.29,0,.885),(1.405,0,.874),.046,.034,.012),E_('jaw',(1.428,0,.872),(.028,.030,.026),.012)]
for a,b,r0,r1 in (('t0','t1',.054,.044),('t1','t2',.044,.040),('t2','t3',.040,.038),('t3','t4',.038,.036),('t4','t5',.036,.026)): MID.append(C_(a,j(a),j(b),r0,r1,.06))
SIDE=[E_('scap',(.93,.108,.80),(.115,.055,.190),.045,.25),E_('upper',(.98,.125,.675),(.085,.060,.095),.04),C_('upper',j('shoulder'),j('elbow'),.082,.062,.045),E_('upper',(.86,.128,.60),(.085,.055,.080),.04),C_('fore',j('elbow'),(.875,.122,.34),.064,.047,.03),C_('fore',(.875,.122,.34),j('wrist'),.047,.041,.03),C_('fpaw',j('wrist'),j('knuckle'),.042,.044,.03),E_('fpaw',(.935,.12,.055),(.075,.058,.045),.025),
 E_('thigh',(.10,.110,.70),(.150,.072,.170),.05,-.35),C_('thigh',j('hip'),j('knee'),.120,.078,.05),E_('thigh',(.03,.105,.60),(.090,.055,.120),.045,.2),C_('shin',j('knee'),(.06,.128,.40),.072,.050,.035),C_('shin',(.06,.128,.40),j('hock'),.050,.034,.03),E_('shin',(-.115,.12,.300),(.026,.022,.032),.02),C_('hpaw0',j('hock'),j('ankle'),.034,.036,.025),E_('hpaw',(-.005,.12,.050),(.080,.050,.040),.025),
 E_('skull',(1.290,.066,.930),(.075,.042,.062),.03),E_('skull',(1.418,.031,.918),(.040,.032,.033),.012),E_('skull',(1.340,.050,1.020),(.036,.024,.013),.012),E_('skull',(1.318,.074,.982),(.022,.020,.030),.02),E_('skull',(1.215,.092,.920),(.050,.040,.085),.035)]
for t,(dx,dy) in enumerate(((.000,-.040),(.022,-.014),(.022,.014),(.000,.040))): SIDE.append(E_('toe',(1.005+dx,.12+dy,.034),(.034,.0155,.028),.010)); SIDE.append(E_('htoe',(.062+dx,.12+dy,.032),(.032,.0145,.026),.010))
EAR=[((1.195,.080,1.060),(.030,.012,.050))]
def grow(L_,c,k,sel):
    for i,p in enumerate(L_):
        if not sel(p): continue
        g=lambda q:A(*c)+(q-A(*c))*A(*k)
        L_[i]=(p[0],p[1],g(p[2]),p[3]*A(*k),p[4],p[5]) if p[0]=='e' else (p[0],p[1],g(p[2]),g(p[3]),p[4]*k[1],p[5]*k[1],p[6])
HC=(1.16,0,.92); HK=(1.16,1.24,1.20)
grow(MID,HC,HK,lambda p:p[1] in('skull','jaw')); grow(SIDE,HC,HK,lambda p:p[1]=='skull'); grow(SIDE,(.93,.12,0),(1.16,1.22,1.2),lambda p:p[1] in('fpaw','toe')); grow(SIDE,(0,.12,0),(1.12,1.15,1.15),lambda p:p[1] in('hpaw','htoe'))
hg=lambda q:A(*HC)+(A(*q)-A(*HC))*A(*HK)
def sd(p,P):
    if p[0]=='e':
        _,_,c,r,_,a=p; q=P-c
        if a: q=np.stack([q[:,0]*np.cos(a)+q[:,2]*np.sin(a),q[:,1],-q[:,0]*np.sin(a)+q[:,2]*np.cos(a)],1)
        k=np.linalg.norm(q/r,axis=1); return (k-1)*np.linalg.norm(q,axis=1)/np.maximum(k,1e-6) if False else (k-1)*r.min()*np.clip(k,.6,1.6)
    _,_,a,b,r0,r1,_=p; d=b-a; t=np.clip((P-a)@d/(d@d),0,1); return np.linalg.norm(P-a-t[:,None]*d,axis=1)-(r0+(r1-r0)*t)
def field(P):
    Q=P.copy(); Q[:,1]=np.abs(Q[:,1]); f=np.full(len(P),9.,np.float32)
    for p in MID+SIDE:
        k=p[4] if p[0]=='e' else p[6]; d=sd(p,Q).astype(np.float32); h=np.clip(.5+.5*(f-d)/k,0,1); f=f*(1-h)+d*h-k*h*(1-h)
    for s in (0,):                                                                # ears: shells, open to the front; eye sockets; the mouth line; nostrils
        c,r=EAR[0]; q=(Q-hg(c)); q=np.stack([q[:,0]*np.cos(.35)+q[:,1]*np.sin(.35),-q[:,0]*np.sin(.35)+q[:,1]*np.cos(.35),q[:,2]],1); e=(np.linalg.norm(q/A(.022,.047,.052),axis=1)-1)*.020; i=(np.linalg.norm((q-A(.016,0,.004))/A(.022,.036,.042),axis=1)-1)*.020; e=np.maximum(e,-i); h=np.clip(.5+.5*(f-e)/.014,0,1); f=f*(1-h)+e*h-.014*h*(1-h)
    e=(np.linalg.norm((Q-EYE)/A(1.,1.,.74),axis=1)-.0205); k=.007; h=np.clip(.5-.5*(f+e)/k,0,1); f=f*(1-h)-e*h+k*h*(1-h)
    m=(np.linalg.norm((Q-hg((1.476,.0125,.950)))/A(.012,.006,.006),axis=1)-1)*.006; f=np.maximum(f,-m)
    return f
EYE=hg((1.348,.0490,.996))
BONES=['hips','loin','chest','neck','skull','jaw','t0','t1','t2','t3','t4']+[s+b for s in 'LR' for b in ('scap','upper','fore','fpaw','toe','thigh','shin','hpaw0','hpaw','htoe')]
def build(h=.0085):
    lo,hi=A(-1.06,-.28,-.03),A(1.66,.28,1.26); n=np.ceil((hi-lo)/h).astype(int); g=[lo[i]+h*np.arange(n[i]) for i in range(3)]; F=np.empty(n,np.float32)
    for a in range(0,n[0],24):
        X=np.stack(np.meshgrid(g[0][a:a+24],g[1],g[2],indexing='ij'),-1).reshape(-1,3); F[a:a+24]=field(X).reshape(-1,n[1],n[2])
    v,f,_,_=marching_cubes(F,0,spacing=(h,)*3); v+=lo
    from scipy.sparse import coo_matrix,diags; e=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]); W=coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(len(v),)*2).tocsr(); W.data[:]=1; D=diags(1/np.asarray(W.sum(1)).ravel()); L=D@W
    for _ in range(3): v=v+.5*(L@v-v); v=v-.53*(L@v-v)
    return v,f,L
def weights(v,L):
    """Which bone moves which skin: nearest masses, then spread along the skin so joints fold softly."""
    W=np.zeros((len(v),len(BONES)),np.float32); Q=v.copy(); Q[:,1]=np.abs(Q[:,1]); left=v[:,1]>=0
    for p in MID+SIDE:
        d=np.clip(sd(p,Q),-.02,1); w=np.exp(-(np.maximum(d+.012,0)/.022)**2)*(1. if p[0]=='c' else .8)+1e-9/(d*d+1e-3)
        if any(p is q for q in MID): i=BONES.index(p[1]); W[:,i]=np.maximum(W[:,i],w)
        else:
            for s,m in (('L',left),('R',~left)):
                i=BONES.index(p[1] if p[1]=='skull' else s+p[1]); W[m,i]=np.maximum(W[m,i],w[m])
    W/=W.sum(1,keepdims=True)
    for _ in range(9): W=.5*W+.5*(L@W)
    head=v[:,0]>hg((1.27,0,0))[0]; k=BONES.index('jaw'); lower=head&(v[:,2]<hg((0,0,.893))[2])                       # the lip line: jaw below, skull above
    W[head]=0; W[head,BONES.index('skull')]=1; t=np.clip((v[:,0]-hg((1.27,0,0))[0])/.05,0,1)[lower]; W[lower,k]=t; W[lower,BONES.index('skull')]=1-t
    W[W<.004]=0; return W/W.sum(1,keepdims=True)
if __name__=='__main__':
    import time; t=time.time(); v,f,L=build(); W=weights(v,L); np.savez('tiger_mesh.npz',v=v.astype(np.float32),f=f.astype(np.int32),W=W.astype(np.float32)); print(len(v),len(f),round(time.time()-t,1),v.min(0),v.max(0))
