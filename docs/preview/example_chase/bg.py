import cv2,numpy as np
im=cv2.imread('src.png'); d=cv2.imread('drake_m.png',0)|cv2.imread('tiger_m.png',0)
m=cv2.dilate(d,np.ones((25,25),np.uint8))
def P(p): cv2.fillPoly(m,[np.int32(p)],255)
P([(190,330),(345,340),(345,470),(190,470)]); P([(430,580),(640,580),(960,560),(960,780),(640,780),(430,620)]); P([(270,560),(560,540),(560,670),(270,670)]); P([(810,780),(940,780),(940,950),(810,950)]); P([(1010,740),(1190,740),(1190,950),(1010,950)]); P([(1315,140),(1480,140),(1480,260),(1315,260)]); P([(1560,380),(1740,300),(1740,480),(1560,480)])
far=im.copy(); fm=m.copy(); fm[:,:250]=255; fm[:,1620:]=255; fm[640:]=255

import ctypes; C=ctypes.CDLL('./fill.so'); vp=ctypes.c_void_p
def fill(a,k,lv=5):
    P=[(a.astype(np.float32),(k>0).astype(np.uint8))]
    for _ in range(lv-1): x,h=P[-1]; P.append((cv2.resize(x,(x.shape[1]//2,x.shape[0]//2),interpolation=cv2.INTER_AREA),(cv2.resize(h.astype(np.float32),(x.shape[1]//2,x.shape[0]//2),interpolation=cv2.INTER_AREA)>0).astype(np.uint8)))
    cur=nx=ny=None
    for n,(x,h) in enumerate(P[::-1]):
        H,W=h.shape
        if cur is None: cur=cv2.inpaint(x.astype(np.uint8),h,5,cv2.INPAINT_TELEA).astype(np.float32); nx=np.zeros((H,W),np.int32); ny=nx.copy()
        else:
            up=cv2.resize(cur,(W,H),interpolation=cv2.INTER_LINEAR); cur=np.where(h[...,None]>0,up,x); yy,xx=np.mgrid[:H,:W]; a_=np.minimum(yy//2,nx.shape[0]-1),np.minimum(xx//2,nx.shape[1]-1); nx,ny=(nx[a_]*2+xx%2).astype(np.int32),(ny[a_]*2+yy%2).astype(np.int32)
        cur=np.ascontiguousarray(cur,np.float32); h=np.ascontiguousarray(h); nx=np.ascontiguousarray(nx); ny=np.ascontiguousarray(ny)
        C.fill(cur.ctypes.data_as(vp),h.ctypes.data_as(vp),H,W,12 if n==0 else 6 if n<lv-1 else 2,nx.ctypes.data_as(vp),ny.ctypes.data_as(vp),int(n>0))
    return cur.clip(0,255).astype(np.uint8)
def job(a,k):
    q=cv2.resize(a,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA); h=(cv2.resize(k,(q.shape[1],q.shape[0]),interpolation=cv2.INTER_AREA)>0).astype(np.uint8); f=cv2.resize(fill(q,h),(a.shape[1],a.shape[0]),interpolation=cv2.INTER_CUBIC); w=cv2.GaussianBlur(cv2.dilate(k,np.ones((9,9))),(0,0),3)[...,None]/255.; return (f*w+a*(1-w)).astype(np.uint8)
F=job(far[:640],fm[:640]); cv2.imwrite('far.png',np.hstack([F,F[:,::-1]]))
g=im[620:]; gm=m[620:].copy(); gm[:260,1460:]=255; gm[:200,:300]=255
G=job(g,gm); cv2.imwrite('ground.png',np.hstack([G,G[:,::-1]])); cv2.imwrite('chk.jpg',cv2.resize(np.vstack([F,G]),(1440,825)))
