import json,numpy as np; src=open('snd11.py').read()
src=src.replace('N=[300]','N=[768]').replace("steps_150.json","steps12_384.json").replace("np.exp(-((t-7.4)/2.2)**2)","max(np.exp(-((t-10.6)/2.)**2),np.exp(-((t-22.7)/2.2)**2),.35)").replace("'snd11.wav'","'snd12.wav'")
i=src.index("put(roar(1.5,70)"); j=src.index("ir=r.randn"); src=src[:i]+"""
put(roar(1.5,70),9.9,.60,-.15); put(roar(1.7,74),21.9,.68,-.1); put(roar(.8,58),3.0,.2,-.4); put(roar(.7,60),14.3,.16,-.4); put(roar(1.6,50),28.2,.24,-.45)
import take12 as K
t=0.
for b in np.arange(K.fr[0],768,.25):                                            # one breath a stride, on the prey's own clock
    pass
CD=K.Clock(1.75,0.,[(d,150) for d,_ in K.RT]); q=np.arange(0,768,.25); ph=np.array([CD(f)[0] for f in q])
for k in range(int(ph[0])+1,int(ph[-1])+1): b=np.interp(k+.05,ph,q)/24; n=int(.2*SR); put(nrm(bp(r.randn(n),300,1900))*np.sin(np.pi*np.arange(n)/n)**1.5,b,.10,.3)
for (d,ti) in K.RT:                                                             # rock: a hard landing after each leap
    for s_,g_ in ((d/24+.42,1.),(ti/24+.42,.75)): put(thud(42,14,.9),s_,g_)
"""+src[j:]
exec(src)
