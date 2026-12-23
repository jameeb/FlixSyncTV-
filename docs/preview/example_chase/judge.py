import sys,json,os,cv2,numpy as np; sys.path.insert(0,'/home/claude/agnes_work/backend')
import rig,film; from rig import *; from vista import creatures as Cr; from scipy.io import wavfile
NAME={'d':'drakehorse','t':'tiger'}
def body(st,ks):
    """One run through the given shots with no picture drawn. -> measures"""
    CL=st.get('close',0.); film.CL=CL; film.SW=st.get('swipe',0.); o={}; acc={w:dict(g=[],r=[],s=[],m=[],l=[]) for w in 'dt'}; gap=[]
    for k in ks:
        S,n=film.SHOTS[k]
        for w,spec in (('d',drake),('t',tiger)):
            B=Beast(spec,w,st); T=[]; 
            for f in range(n):
                p=S(f,n); B.pose((f+film.OFF[k]+20)/24,**{a:b for a,b in p[w].items()}); T.append((B.XX,[L['down'] for L in B.legs],p.get('fast',1.)))
                if f%4==0:
                    for name,M in B.M.items():
                        pos=M.at(B.XX)
                        c=M.r[M.ix].mean(1); seen=(M.quiet[np.clip(c[:,1].astype(int),0,1079),np.clip(c[:,0].astype(int),0,1919)]>8)*1.; al=cv2.resize(M.T[...,3],(1920,1080)); seen=al[np.clip(c[:,1].astype(int),0,1079),np.clip(c[:,0].astype(int),0,1919)]/255.+1e-6; acc[w]['s'].append(Cr.skin(M.r,pos,M.ix,seen))
            for j,L in enumerate(B.legs):
                ft=np.array([X[L['n']+'4'][2] for X,_,_ in T]); dn=[d[j][0] for _,d,_ in T]; gy=L['gy']; v=np.array([film.speed(np.float64(L['j'][-1][1]))*fa for *_,fa in T]); g,r=Cr.feet(ft,dn,v,gy); acc[w]['g']+=g; acc[w]['r']+=r
            an=np.array([[ang(X[b][0][:,0]) for b in X] for X,_,_ in T]); acc[w]['m'].append(Cr.smooth(an))
            ys=[]                                                                     # whole strides, timed exactly, with the leaps of the scene left out
            c0=np.ceil((film.OFF[k]+20)/24*B.hz+B.off)
            for q in range(int(n/24*B.hz)+3):
                e=[]
                for i in range(24): B.pose((c0+q+i/24-B.off)/B.hz); e.append(B.XX['pel'][2][1])
                ys.append(np.ptp(e))
            acc[w]['l']+=ys
            if w=='t' and k in(0,4): paw=[X['NF4'][2][0] for X,_,_ in T]
            if w=='d' and k in(0,4): tail=[X['t1'][2][0] for X,_,_ in T]
        if k in(0,4): gap.append(np.min(np.array(tail)-np.array(paw)))
    for w in 'dt':
        a=acc[w]; N=NAME[w]; o[f'feet_grip:{N}']=max(0,1-float(np.median(a['g']))); o[f'feet_reach:{N}']=float(np.mean(a['r'])); o[f'skin_holds:{N}']=float(np.percentile(a['s'],5)); o[f'moves_smoothly:{N}']=float(np.mean(a['m'])); o[f'strides_vary:{N}']=Cr.vary(a['l'])
    if gap and st.get('_all',1): o['danger']=float(np.clip(1-min(gap)/300,0,1))
    return {k:round(v,3) for k,v in o.items()}
def pictures(frames,ks_f,st,H):
    """frames {(shot, f): BGR}; the reader is told only where feet and bodies are."""
    out={'feet_seen':[], 'light':{'d':[],'t':[]}}
    for (k,f),im in frames.items():
        S,n=film.SHOTS[k]; p=S(f,n); film.W,film.H,film.Q=im.shape[1],im.shape[0],im.shape[0]/1080; cam=film.camera(*p['cam'],f+film.OFF[k])
        B=Beasts(st)['d']; B.pose((f+film.OFF[k]+20)/24,**p['d'])
        for L in B.legs:
            if L['n'] in('NH','NF') and L['down'][0]:
                q=(B.XX[L['n']+'4'][2]+L['down'][2])/2; x,y=film.place(cam,*q); v=Cr.stands_out(im,x,y,17*cam[0,0]); 
                if v is not None: out['feet_seen'].append(v)
    return out
_B={}
def Beasts(st):
    k=json.dumps(st,sort_keys=True); rig.Mesh.solid=bool(st.get('solid_joints',0))
    if k not in _B: _B.clear(); _B[k]={'d':Beast(drake,'d',st),'t':Beast(tiger,'t',st)}
    return _B[k]
def heard(wav,st,ks=(0,3,4)):
    off=np.cumsum([0]+[n for _,n in film.SHOTS]); sr,s=wavfile.read(wav); s=s.astype(float).mean(1)/32768; T=[]; B=Beasts(st)['d']
    for k in ks:
        was=True
        for f8 in range(film.SHOTS[k][1]*8):
            t=(f8/8+film.OFF[k]+20)/24; dn=((t*B.hz+B.off)%1-.54)%1<B.stance
            if dn and not was: T.append(off[k]/24+f8/192)
            was=dn
    return {'steps_heard':round(Cr.steps_heard(s,sr,T),3)}
def whole(path,st,wav):
    c=cv2.VideoCapture(path); F={}; off=np.cumsum([0]+[n for _,n in film.SHOTS]); i=0; lum={'d':[],'t':[]}; crops={'d':[],'t':[]}
    while 1:
        ok,im=c.read()
        if not ok: break
        k=int(np.searchsorted(off,i,'right')-1); f=i-off[k]; S,n=film.SHOTS[k]; p=S(f,n); film.W,film.H,film.Q=im.shape[1],im.shape[0],im.shape[0]/1080; cam=film.camera(*p['cam'],f+film.OFF[k])
        for w in 'dt':
            B=Beasts(st)[w]; B.pose((f+film.OFF[k]+20)/24,**p[w]); m=B.XX['pel']; pt=m[0]@(V(1080,600)-V(*drake['mid']) if w=='d' else V(480,380)-V(*tiger['mid']))+m[2]; x,y=film.place(cam,*pt); r=int(34*cam[0,0])
            if r<x<im.shape[1]-r and r<y<im.shape[0]-r: lum[w].append((k,f,float(im[int(y)-r:int(y)+r,int(x)-r:int(x)+r].mean())))
            if f%16==4 and k in(0,1,2,4):
                box=[(700,130),(1610,930)] if w=='d' else [(300,130),(895,640)]; d=p[w].get('dx',0); a,b=film.place(cam,box[0][0]+d,box[0][1]),film.place(cam,box[1][0]+d,box[1][1]); vis=lambda v,m_:int(np.clip(v,0,m_)); q=im[vis(a[1],im.shape[0]):vis(b[1],im.shape[0]),vis(a[0],im.shape[1]):vis(b[0],im.shape[1])]
                full=(b[0]-a[0])*(b[1]-a[1])
                if q.size/3>.7*full: crops[w].append(q[...,::-1].copy())
        if f%5==2 and k in(0,3,4): F[(k,f)]=im
        i+=1
    o={}; v=pictures(F,None,st,None)['feet_seen']; o['feet_seen:drakehorse']=float(np.mean(v)) if v else 0.
    for w in 'dt': j=[abs(b[2]-a[2]) for a,b in zip(lum[w],lum[w][1:]) if a[0]==b[0] and b[1]==a[1]+1]; o[f'steady_light:{NAME[w]}']=float(np.clip(1-np.percentile(j,95)/25,0,1))
    import torch; from transformers import CLIPModel,CLIPProcessor; M=CLIPModel.from_pretrained('openai/clip-vit-base-patch32',local_files_only=True); Pr=CLIPProcessor.from_pretrained('openai/clip-vit-base-patch32',local_files_only=True)
    src=cv2.imread('src.png')[...,::-1]; ref={'d':src[130:930,700:1610],'t':src[130:640,300:895]}
    with torch.no_grad(): e=lambda ims:torch.nn.functional.normalize(M.get_image_features(**Pr(images=[np.ascontiguousarray(q) for q in ims],return_tensors='pt')),dim=-1).numpy()
    with torch.no_grad(): R={w:e([ref[w]])[0] for w in 'dt'}; E={w:e(crops[w]) for w in 'dt'}
    for w in 'dt': o[f'same_animal:{NAME[w]}']=float(np.mean(E[w]@R[w])); o[f'_other:{NAME[w]}']=float(np.mean(E[w]@R['t' if w=='d' else 'd']))
    o.update(heard(wav,st)); return {k:round(v,3) for k,v in o.items()}
if __name__=='__main__':
    st=json.loads(os.environ.get('CHASE','{}')); import time; t=time.time(); print(json.dumps(body(st,range(5)))); print(time.time()-t)
    if len(sys.argv)>1: print(json.dumps(whole(sys.argv[1],st,sys.argv[2]))); print(time.time()-t)
