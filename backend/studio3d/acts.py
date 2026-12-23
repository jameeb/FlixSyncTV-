"""One 30 second scene for the tiger, alone: it waits and breathes, it looks, it stalks, it coils, it runs. Everything is a function of time, so any frame can be drawn anywhere."""
import numpy as np
from move import *
FPS=24; SHOTS=dict(wait=168,face=84,stalk=180,coil=54,run=132,front=102)
def nz(t,f,s): return (np.sin(t*f*6.283+s*1.7)+.6*np.sin(t*f*2.17*6.283+s*3.1)+.35*np.sin(t*f*4.3*6.283+s*5.3))/1.95
def key(t,*k): a=[p[0] for p in k]; i=int(np.clip(np.searchsorted(a,t)-1,0,len(a)-2)); return k[i][1]+(k[i+1][1]-k[i][1])*ss(a[i],a[i+1],t)
def breath(t,rate): p=(t*rate)%1; return (ss(0,.42,p)*(1-ss(.48,1.,p)))                 # in quicker than out, a pause at the bottom
def blink(t,times): return max([0.]+[1-abs(t-b)/.075 if t<b else 1-abs(t-b)/.12 for b in times if abs(t-b)<.12])
def act(shot,t):
    """-> (c for move.pose, place x, heading, camera dict)"""
    c=dict(still=1.,phase=.30,run=0.,tphase=t*2.2,tsway=.12,breath=breath(t,.42),look=(0.,0.),blink=0.,ears=(0.,0.),bdepth=1.); X=0.; yaw=0.
    if shot=='wait':
        c.update(hyaw=key(t,(0,-.05),(1.2,-.05),(2.0,-.42),(3.6,-.45),(4.3,.10),(5.4,.12),(6.0,-.50),(7.,-.52))+.02*nz(t,.25,1),hpitch=.10+key(t,(0,.02),(4.2,.06),(5.2,-.06),(7,.02))+.012*nz(t,.4,2),htilt=.05*nz(t,.12,3),neckdown=key(t,(0,.02),(5.,.03),(6.4,.20),(7,.22)),low=.012+.006*nz(t,.21,4)+key(t,(0,0),(5.8,0),(7,.05)),spread=dict(LF=.07,RF=-.06,LH=-.10,RH=.09),steer=.02*nz(t,.1,5),blink=blink(t,(1.1,2.1,4.2,5.9)),jaw=.004+.010*c['breath'],ears=(.5*np.exp(-((t-2.9)/.07)**2)+.35*np.exp(-((t-3.12)/.07)**2)+.10*nz(t,.3,6),.45*np.exp(-((t-4.9)/.08)**2)+.10*nz(t,.27,7)))
        c['look']=(key(t,(0,0),(1.0,-.0),(1.15,-.28),(2.0,-.05),(3.3,0),(3.45,.30),(4.3,0),(5.7,0),(5.8,-.25),(6.3,0),(7,0)),.0); cam=dict(at=(3.6-.32*t/7,-2.55+.12*t/7,.80),to=(.78,-.02,.70),mm=48)
    elif shot=='face':
        t2=t+7; c.update(hyaw=-.50+.03*nz(t2,.3,1)+key(t,(0,0),(1.7,0),(2.3,.10),(3.5,.10)),hpitch=.13+.018*nz(t2,.4,2)-.015*c['breath'],neckdown=.22,low=.055,spread=dict(LF=.07,RF=-.06,LH=-.10,RH=.09),blink=blink(t,(1.05,2.75)),jaw=.004+.016*c['breath'],ears=(.12*nz(t2,.5,6)-.25*ss(1.5,2.4,t),.12*nz(t2,.45,7)-.25*ss(1.5,2.4,t)),breath=breath(t2,.62)); c['look']=(key(t,(0,.02),(.9,.02),(1.0,-.14),(1.9,-.14),(2.0,.04),(3.5,.04)),-.02); cam=dict(at=(2.62-.10*t/3.5,-1.72+.05*t/3.5,.86),to=(1.17,-.20,.80),mm=82,focus=1)
    elif shot=='stalk':
        v=.62; X=v*t; low=key(t,(0,.07),(2,.12),(6,.20),(7.5,.22)); c.update(still=0.,phase=.1+X/WALK['stride'],low=low,neckdown=.30+.10*ss(1,5,t),hpitch=.06+.012*nz(t,.4,2),hyaw=-.04+.03*nz(t,.2,1),blade=.030,chestdown=.03,tail=-.10,tsway=.10,jaw=.004,breath=breath(t,.55),blink=blink(t,(1.8,5.0)),ears=(-.25+.06*nz(t,.5,6),-.25+.06*nz(t,.4,7))); cam=dict(at=(X+.95-.15*t/7.5,-3.75,.62),to=(X+.52,0,.50),mm=50)
    elif shot=='coil':
        k=ss(0,.9,t); wig=np.sin(t*2*np.pi*2.6)*ss(.5,.9,t)*(1-ss(1.45,1.6,t)); go=ss(1.58,1.80,t); X=0 if t<1.6 else 3.2*(t-1.6)**2*1.35+.25*(t-1.6); c.update(still=1-go,phase=.88+.30*ss(1.55,1.95,t)+max(0,t-1.95)*1.9,run=ss(1.22,1.64,t),low=.27*k*(1-.8*go),chestdown=.05*k*(1-go),neckdown=.42*(1-.7*go),hpitch=.08,sit=.02*k*(1-go),steer=.04*wig,spread={a:b*(1-go) for a,b in dict(LF=.10,RF=.02,LH=.16+.02*wig,RH=.10-.02*wig).items()},blade=.055*(1-go),tail=-.15,tsway=.35*(1-go),tphase=t*7.,jaw=.004,breath=breath(t,.9),ears=(-.45,-.45)); cam=dict(at=(2.15,-3.55,.42),to=(.62+.55*max(0,t-1.62),0,.42),mm=48)
    else:
        v=7.9; f=v/RUN['stride']; X=v*t; c.update(still=0.,run=1.,phase=.2+f*t,low=.045,hpitch=.05+.01*nz(t,.7,2),hyaw=.02*nz(t,.4,1),neckdown=.05,tail=.3,tsway=.10,tphase=t*8,jaw=.014+.012*np.cos(2*np.pi*(f*t+.1)),breath=.5+.5*np.cos(2*np.pi*(f*t+.35)),bdepth=1.4,ears=(-.6+.05*nz(t,1.3,6),-.6+.05*nz(t,1.2,7)))
        if shot=='run': cam=dict(at=(X+.75-.35*np.cos(t*.5),-4.5,.72+.02*nz(t,1.1,8)),to=(X+.52+.05*nz(t,.5,9),0,.62+.015*nz(t,1.4,3)),mm=46)
        else: c['hyaw']+=-.10; cam=dict(at=(X+5.2-.25*t,-2.3+.12*t,.62+.02*nz(t,1.2,8)),to=(X+.70,-.02,.70+.02*nz(t,1.4,3)),mm=58)
    c['blink']=max(c['blink'],0.); return c,X,yaw,cam
