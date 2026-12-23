"""Fur: every hair knows where on the body it grows, so its colour, length and lie come from the animal, not from a picture."""
import numpy as np
from tiger import *
ss=lambda a,b,x:np.clip((x-a)/(b-a),0,1)**2*(3-2*np.clip((x-a)/(b-a),0,1))
def noise(P,f,seed=0):
    r=np.random.RandomState(seed); o=0
    for i in range(6): k=r.normal(0,1,3); k*=f*(1+.55*i)/np.linalg.norm(k); o=o+np.sin(P@k+r.uniform(0,6.3))/(1+.5*i)
    return o/2.4
def local(P): return (P-A(*HC))/A(*HK)+A(*HC)                                       # head in its original proportions
def look(P,N):
    """-> colour (n,3 linear), length m, stiffness of lie, all from the rest pose"""
    x,y,z=P.T; ay=np.abs(y); H=local(P); hx,hy,hz=H.T; ahy=np.abs(hy); head=ss(1.19,1.27,hx)*(z>.70); leg=(z<.52); out=N[:,1]*np.sign(y)
    org=np.array([.36,.135,.036]); deep=np.array([.23,.072,.019]); wht=np.array([.47,.42,.335]); blk=np.array([.012,.010,.009]); n1=noise(P,9,1); n2=noise(P,26,2)
    top=ss(.70,.95,z); base=org*(1-.55*top[:,None])+deep*(.55*top[:,None]); base=base*(1+.10*n2[:,None])
    under=np.where(z>.5,ss(.35,-.55,N[:,2]-.0*z)*ss(.80,.62,z),0); under=np.maximum(under,ss(.15,-.5,out)*ss(.62,.45,z)); under=np.maximum(under,.75*ss(.16,.06,z)*0)
    # torso: broken vertical bands that thin out toward the belly and fork
    w=x+.035*n1+.012*n2+.10*(z-.78)*np.where(x<.25,1.4,-.5); sp=.098; u=w/sp; ph=u-np.floor(u); k=np.floor(u); r=np.random.RandomState(7).uniform(0,1,200)[(k%200).astype(int)]
    wid=.105+.09*r+.05*noise(P,14,4); wid=wid*(1-.55*ss(.72,.56,z))*(.75+.25*ss(.98,.88,z)); d=np.abs(ph-.5); st=ss(wid+.035,wid-.035,d); gap=noise(P*A(1,1,.8),11,5+0); st=st*(1-.95*ss(.35,.62,gap)*(r>.55))
    d2=np.abs(ph-.5-.0)-(.20+.05*r); st=np.maximum(st,ss(.045,.012,np.abs(d2))*(r>.55)*ss(.62,.78,z)*ss(.45,.1,gap))
    # shoulders are nearly bare on a tiger; hind legs are banded right round
    st*=1-.42*ss(.82,.90,x)*ss(1.10,1.02,x)*ss(.40,.55,z)*ss(.92,.84,z); fr=leg*(x>.45); hi=(x<.40)*ss(.62,.52,z)
    zz=(z+.02*n1+.35*(x-.05)*(x<.4))/.066; b=np.abs(zz-np.floor(zz)-.5); hb=ss(.19,.11,b)*ss(.10,.16,z); st=st*(1-hi)+hi*hb*(.35+.65*ss(-.2,.4,out)); zz=(z+.015*n1)/.095; b=np.abs(zz-np.floor(zz)-.5); st=st*(1-fr)+fr*np.maximum(ss(.10,.05,b)*ss(.3,-.5,out),.75*ss(.075,.035,b)*ss(-.4,.2,out)*ss(.30,.42,z))*ss(.16,.24,z)
    tail=(x<-.13)&(z<.84); a=np.hypot(x+.10,z-.86)/.092; b=np.abs(a-np.floor(a)-.5); st=np.where(tail,np.maximum(ss(.27,.17,b),ss(-.92,-.96,x)),st); under=np.where(tail,.25*ss(.3,-.6,N[:,2])+.35*ss(-.55,-.8,x),under)
    # face
    f=np.zeros_like(x); wf=np.zeros_like(x); e=local(EYE[None])[0]; de=np.sqrt((hx-e[0])**2+(ahy-e[1])**2+(hz-e[2])**2)
    wf=np.maximum(wf,ss(.030,.012,np.sqrt(((hx-1.325)/1.5)**2+((ahy-.052)/1.1)**2+(hz-1.032)**2))); wf=np.maximum(wf,ss(1.365,1.395,hx)*ss(.955,.935,hz)); wf=np.maximum(wf,ss(.905,.885,hz)*head); wf=np.maximum(wf,.85*ss(.045,.012,np.sqrt(((hx-1.325)/.8)**2+((hz-.945)/1.3)**2))*(ahy>.045)); wf=np.maximum(wf,.8*ss(.012,.004,np.abs(hz-.978+.35*(ahy-.05)))*ss(.060,.040,np.abs(hx-1.355))*(ahy>.03)); wf=np.maximum(wf,ss(.92,.86,hz)*ss(1.16,1.22,hx)*.9)
    q=(hx-.55*(hz-1.05)+.012*n2)/.030; b=np.abs(q-np.floor(q)-.5); f=np.maximum(f,ss(.20,.11,b)*ss(1.035,1.05,hz)*ss(1.355,1.33,hx)*ss(1.20,1.23,hx)*ss(.075,.055,ahy)*(ahy>.006))
    rr=np.hypot(hx-1.37,(hz-.965)*.95); q=(rr+.006*n2)/.040; b=np.abs(q-np.floor(q)-.5); f=np.maximum(f,ss(.21,.12,b)*ss(.075,.095,rr)*ss(.055,.075,ahy)*ss(1.05,1.02,hz)*ss(.86,.90,hz))
    f=np.maximum(f,ss(.0275,.0215,np.sqrt((hx-e[0])**2+(ahy-e[1])**2+((hz-e[2])/.74)**2))); f=np.maximum(f,ss(.006,.002,np.abs(hz-(.983-.55*(hx-1.365))))*ss(1.352,1.362,hx)*ss(1.392,1.380,hx)*(ahy>.02)); q=(hz-.62*(hx-1.31)+.01*n2)/.021; b=np.abs(q-np.floor(q)-.5); f=np.maximum(f,.9*ss(.18,.10,b)*ss(1.045,1.055,hz)*ss(.012,.02,ahy)*ss(.085,.07,ahy)*ss(1.335,1.31,hx)*ss(1.19,1.215,hx)); f=np.maximum(f,ss(.007,.003,np.abs(hz-.893+.0))*ss(1.32,1.35,hx)); lines=np.abs((hz-.9*(hx-1.42)*.1)/.013%1-.5); f=np.maximum(f,.75*ss(.14,.08,lines)*ss(1.375,1.39,hx)*ss(1.450,1.44,hx)*ss(.932,.924,hz)*ss(.898,.902,hz)*(ahy>.03))
    ear=(hz>1.052)&(ahy>.045)&(hx<1.225); back=N[:,0]<.1; f=np.where(ear,np.where(back,1-ss(.022,.012,np.sqrt((ahy-.085)**2+(hz-1.075)**2)),0),f); wf=np.where(ear,np.where(back,1-f,.75),wf)
    st=st*(1-head)+f*head; under=under*(1-head)+wf*head; c=base*(1-under[:,None])+wht*under[:,None]; c=c*(1-st[:,None])+blk*st[:,None]
    nose=ss(1.462,1.467,hx)*ss(.934,.940,hz)*ss(.030,.026,ahy); c=c*(1-nose[:,None])+np.array([.125,.052,.043])*nose[:,None]
    ln=np.full(len(x),.021); ln+=.022*ss(.62,.52,z)*(z>.5)*ss(.2,-.6,N[:,2]); ln=np.where(z<.45,.012,ln); ln=np.where(z<.12,.007,ln); ln=np.where(tail,.022,ln); ruff=ss(1.10,1.20,hx)*ss(1.33,1.24,hx)*ss(1.06,1.0,hz)*(z>.7); ln+=.036*ruff*ss(.02,.07,ahy+.4*(hz<.9)); face=ss(1.27,1.34,hx)*head; ln=ln*(1-face)+.0075*face; ln=np.where(ear,.008,ln); ln=ln*(1-nose)*(1-ss(.030,.024,de)*.9)
    return c.clip(0,1),ln
def flow(P,N):
    """which way the coat lies"""
    x,y,z=P.T; H=local(P); hx,hy,hz=H.T; F=np.tile(A(-1,0,-.35),(len(x),1)); F[z<.5]=A(-.25,0,-1); t=(x<-.13)&(z<.84); F[t]=A(-.8,0,-.5); h=(hx>1.24)&(z>.7); F[h]=(H[h]-A(1.47,0,.95)); F[h]/=np.linalg.norm(F[h],axis=1,keepdims=True); r=(hx>1.12)&(hx<=1.24)&(z>.7); F[r]=A(-.7,0,-.75)
    F-=N*(F*N).sum(1,keepdims=True); return F/np.maximum(np.linalg.norm(F,axis=1,keepdims=True),1e-6)
def grow_fur(v,f,n,seed=0,wide=False):
    r=np.random.RandomState(seed); T=v[f]; ar=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1); c=local(T.mean(1)); ar*=1+1.6*((c[:,0]>1.24)&(T.mean(1)[:,2]>.7)); i=r.choice(len(f),n,p=ar/ar.sum()); a,b=r.rand(2,n); k=a+b>1; a[k],b[k]=1-a[k],1-b[k]; B=np.stack([1-a-b,a,b],1)
    return i,B.astype(np.float32),r.normal(0,1,(n,6)).astype(np.float32)
def normals(v,f):
    n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); o=np.zeros_like(v)
    for k in range(3): np.add.at(o,f[:,k],n)
    return o/np.maximum(np.linalg.norm(o,axis=1,keepdims=True),1e-12)
