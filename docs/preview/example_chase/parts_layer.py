import cv2,numpy as np
def add(name,img,mask,LY):
    a=cv2.resize(cv2.imread(img),(2576,1449),interpolation=cv2.INTER_CUBIC); a=cv2.addWeighted(a,1.18,cv2.GaussianBlur(a,(0,0),2.),-.18,0); m=cv2.resize(cv2.imread(mask,0),(2576,1449),interpolation=cv2.INTER_CUBIC); m=np.clip((cv2.GaussianBlur(m,(0,0),2.6).astype(np.float32)-128)*2.2+70,0,255)
    y=np.mgrid[:1449,:2576][0]; g_=a.astype(np.float32); gr=((g_[...,1]>g_[...,2]*1.04)&(y<330))[...,None]; l_=g_.mean(2,keepdims=True); a=np.where(gr,l_*np.float32([.92,.97,1.05]),g_).clip(0,255).astype(np.uint8)          # horn tips had forest on them
    k=cv2.erode((m>235).astype(np.uint8),np.ones((5,5))); f=a.astype(np.float32)*k[...,None]; w=k.astype(np.float32); fb=cv2.blur(f,(15,15)); wb=cv2.blur(w,(15,15)); c=np.where((k>0)[...,None],a,np.where((wb>.02)[...,None],fb/np.maximum(wb,.02)[...,None],a)); LY[name]=np.ascontiguousarray(np.dstack([c,m]).clip(0,255).astype(np.uint8))
