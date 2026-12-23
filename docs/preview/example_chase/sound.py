import numpy as np; from scipy.signal import butter,sosfilt,fftconvolve; from scipy.io import wavfile
SR=48000; N=[80,40,38,38,88]; T=sum(N)/24; L=int(T*SR)+SR; r=np.random.RandomState(1); out=np.zeros((L,2)); st=np.cumsum([0]+N)/24
bp=lambda x,a,b,o=2:sosfilt(butter(o,[a,b],'band',fs=SR,output='sos'),x)
lp=lambda x,b,o=2:sosfilt(butter(o,b,fs=SR,output='sos'),x)
def put(x,t,g=1.,pan=0.):
    i=int(t*SR); x=x[:max(0,L-i)]; out[i:i+len(x),0]+=x*g*np.sqrt((1-pan)/2); out[i:i+len(x),1]+=x*g*np.sqrt((1+pan)/2)
nrm=lambda x:x/np.abs(x).max()
w=nrm(bp(r.randn(L),120,900)); out+=(w*(.6+.4*np.sin(np.arange(L)/SR*2.1)))[:,None]*.05                     # air rushing past
def thud(f,d,grit):
    t=np.arange(int(.22*SR))/SR; return nrm(np.sin(2*np.pi*(f*t+18*(1-np.exp(-t*30))/30*3))*np.exp(-t*d))+grit*nrm(lp(r.randn(len(t)),3200))*np.exp(-t*38)
OFF=[0,300,700,1100,1500]; import os,sys,json; SET=json.loads(os.environ.get('CHASE','{}')); OUT=os.environ.get('OUT','')
UP=SET.get('steps_up',1.)
def steps(hz,off,ph,k,g,f,pan):
    for i,n in enumerate(N):
        for p in ph:
            for c in range(-2,400):
                t=(c+p-off)/hz-(OFF[i]+20)/24                                                     # the same clock as the picture
                if 0<=t<n/24: put(thud(f*r.uniform(.9,1.1),26,.5),st[i]+t,UP*g*k[i]*r.uniform(.8,1.1),pan)
steps(SET.get('d.hz',2.35),.0,(.0,.11,.42,.54),(.5,.22,.4,.95,.5),.55,62,.25); steps(SET.get('t.hz',2.05),.35,(.0,.10,.46,.55),(.28,.5,.12,.3,.32),.5,48,-.3)
def roar(d,f0):
    t=np.arange(int(d*SR))/SR; e=np.interp(t/d,[0,.1,.35,.7,1],[0,.8,1,.7,0]); f=f0*np.interp(t/d,[0,.25,1],[.8,1.25,.62])*(1+.05*lp(r.randn(len(t)),30)/.02*.2); ph=2*np.pi*np.cumsum(f)/SR; src=np.tanh(3*np.sin(ph)+1.6*np.sin(ph/2+.6))*(.6+.4*np.sign(np.sin(ph/2)))+.55*r.randn(len(t))*(.55+.45*np.sin(ph/2))
    y=1.0*bp(src,90,380)+.9*bp(src,420,900)+.35*bp(src,1100,2300); return np.tanh(2.2*nrm(y))*e
put(roar(1.35,74),st[1]+.18,.62,-.1); put(roar(.9,62),st[4]+.35,.42,-.25); put(roar(1.1,55),.3,.16,-.4)
t=np.arange(int(.75*SR))/SR; put(nrm(bp(r.randn(len(t)),250,2600))*np.interp(t,[0,.04,.3,.75],[0,1,.6,0]),st[2]+.45,.42,.3); put(nrm(lp(r.randn(len(t)),260))*np.interp(t,[0,.05,.4,.75],[0,1,.5,0]),st[2]+.45,.4,.3)
ir=r.randn(int(.7*SR),2)*np.exp(-np.arange(int(.7*SR))/SR*7)[:,None]; ir=np.stack([lp(ir[:,c],2600) for c in (0,1)],1); wet=np.stack([fftconvolve(out[:,c],ir[:,c])[:L] for c in (0,1)],1); out+=wet/np.abs(wet).max()*.16
out=out[:int(T*SR)]; out=np.tanh(out*1.3)/1.05; f=np.ones(len(out)); m=int(.35*SR); f[-m:]=np.linspace(1,0,m); wavfile.write(OUT+'snd.wav',SR,(out*f[:,None]*32000).clip(-32767,32767).astype(np.int16)); print(T,np.abs(out).max())
