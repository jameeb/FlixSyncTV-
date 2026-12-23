import json,numpy as np; src=open('sound.py').read(); src=src[:src.index("steps(SET")].replace("N=[80,40,38,38,88]","N=[300]").replace("OFF=[0,300,700,1100,1500]; import","OFF=[0]; import"); exec(src)
for t,w,h in json.load(open('steps_150.json')):
    near=np.exp(-((t-7.4)/2.2)**2); g,f,p=(.95,58,.2) if w=='d' else (.35+.55*near,46,-.3); put(thud(f*r.uniform(.9,1.1),20 if h else 27,.8),t,g*(1. if h else .75)*r.uniform(.85,1.1),p)
    n=int(.16*SR); put(nrm(bp(r.randn(n),900,5200))*np.exp(-np.arange(n)/SR*30),t+.01,.13*g,p)                       # leaves and soil under the foot
def roar(d,f0):
    t=np.arange(int(d*SR))/SR; e=np.interp(t/d,[0,.1,.35,.7,1],[0,.8,1,.7,0]); f=f0*np.interp(t/d,[0,.25,1],[.8,1.25,.62])*(1+.04*np.clip(lp(r.randn(len(t)),30)/.02,-3,3)*.4); ph=2*np.pi*np.cumsum(f)/SR; q=np.tanh(3*np.sin(ph)+1.6*np.sin(ph/2+.6))*(.6+.4*np.sign(np.sin(ph/2)))+.55*r.randn(len(t))*(.55+.45*np.sin(ph/2)); y=bp(q,90,380)+.9*bp(q,420,900)+.35*bp(q,1100,2300); return np.tanh(2.2*nrm(y))*e
put(roar(1.5,70),6.5,.62,-.15); put(roar(.8,58),2.4,.2,-.4); put(roar(1.2,54),10.6,.2,-.4)
for i in range(22):                                                                                        # the prey's breath, once a stride
    n=int(.22*SR); put(nrm(bp(r.randn(n),300,1900))*np.sin(np.pi*np.arange(n)/n)**1.5,.25+i/1.75,.11,.3)
ir=r.randn(int(.7*SR),2)*np.exp(-np.arange(int(.7*SR))/SR*7)[:,None]; ir=np.stack([lp(ir[:,c],2600) for c in (0,1)],1); wet=np.stack([fftconvolve(out[:,c],ir[:,c])[:L] for c in (0,1)],1); out+=wet/np.abs(wet).max()*.16
out=out[:int(T*SR)]; out=np.tanh(out*1.25)/1.05; f=np.ones(len(out)); m=int(.4*SR); f[-m:]=np.linspace(1,0,m); wavfile.write('snd11.wav',SR,(out*f[:,None]*32000).clip(-32767,32767).astype(np.int16)); print(T,np.abs(out).max(),len(json.load(open('steps_150.json'))))
