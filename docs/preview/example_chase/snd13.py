import json,numpy as np; src=open('snd11.py').read()
i=src.index("for t,w,h in"); j=src.index("def roar"); k=src.index("ir=r.randn"); m=src.index("put(roar(1.5"); 
LEN=dict(A=104,T=72,B=190,C=112,D=172,E=126); ST={}; t=0
for n in 'ATBCDE': ST[n]=t/24; t+=LEN[n]
EV=[]
for n in 'AE': EV+=[(ST[n]+a,w,h,1.) for a,w,h in json.load(open(f'st13_{n}.json')) if a<LEN[n]/24]
for n,a,b in (('T',324,396),('B',110,300),('D',500,672)): EV+=[(ST[n]+x-a/24,w,h,1.) for x,w,h in json.load(open(f'steps12_{a}.json')) if a/24<=x<b/24]
for i_ in range(12):
    for p_,h in ((0,1),(.07,1),(.5,0),(.57,0)):
        x=(i_+p_)/1.7
        if x<LEN['C']/24: EV.append((ST['C']+x,'d',h,.9))
        x=(i_+p_-.58)/1.47
        if 0<x<LEN['C']/24: EV.append((ST['C']+x,'t',h,.8))
s2=src[:i].replace('N=[300]',f'N=[{t}]')+src[src.index("def roar"):m]
TAIL=src[k:]; TT=t
exec(s2)
for t_,w,h,g0 in EV:
    near={'T':1.}.get(max((n for n in ST if ST[n]<=t_),key=lambda n:ST[n]),.6); g,f,p=(.9*g0,58,.2) if w=='d' else ((.35+.5*near)*g0,46,-.3); put(thud(f*r.uniform(.9,1.1),20 if h else 27,.8),t_,g*(1. if h else .75)*r.uniform(.85,1.1),p); n=int(.16*SR); put(nrm(bp(r.randn(n),900,5200))*np.exp(-np.arange(n)/SR*30),t_+.01,.14*g,p)
put(roar(1.5,68),ST['A']+1.55,.55,-.3); put(roar(1.7,74),ST['T']+.7,.72,0); put(roar(1.3,70),ST['B']+5.9,.5,-.2); put(roar(1.6,72),ST['D']+1.4,.62,-.1); put(roar(1.4,52),ST['E']+1.5,.35,-.2)
for x in (ST['C']+.4,ST['C']+2.2,ST['C']+3.6): n=int(.5*SR); put(nrm(bp(r.randn(n),220,2400))*np.sin(np.pi*np.arange(n)/n)**1.4,x,.26,.25)
exec(TAIL.replace("'snd11.wav'","'snd13.wav'").replace("len(json.load(open('steps_150.json')))","len(EV)"))
