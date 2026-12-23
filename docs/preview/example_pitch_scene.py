"""The Pitch: Marcus proposes, Victor pushes back, Daniel answers. Their own recorded lines; picture: their own portraits."""
import sys,cv2,numpy as np,subprocess,json,os
sys.path.insert(0,'/home/claude/agnes_work/backend'); D='/home/claude/preview/'; ARG=sys.argv[1:]; sys.argv=['x','none','zz']
src=open(D+'scene_desk.py').read(); exec(src[:src.index('for name in sys.argv[2:]')])
from creatorone_memory import lips,delivery,story; from creatorone_memory.story import Shot
fps=24; T=dict(marcus=1.35,victor=7.15,daniel=14.35); END=24.0; n=int(END*fps); big=lambda t:(lambda n,l,st,_:l==1+int(np.argmax(st[1:,4])))(*cv2.connectedComponentsWithStats(t.astype(np.uint8)))
TXT={w:open(D+w+'.txt').read() for w in T}; W={w:delivery.listen(D+w+'.wav',TXT[w],sure=True) for w in T}
m,v,d=T['marcus'],T['victor'],T['daniel']; w=lambda who,name,i=0,e='start':T[who]+[x for x in W[who] if x['word']==name][i][e]
SHOTS=[Shot('marcus',0,m+1.14,'wide',why='a man at work, talking to his page'),
 Shot('marcus',m+1.14,m+3.50,'close',why='the idea he cares about'),
 Shot('victor',m+3.50,v+1.55,'wide',why='the listener stops writing; the pushback starts'),
 Shot('victor',v+1.55,v+3.12,'close',why='the hard word'),
 Shot('marcus',v+3.12,w('victor','but')-.04,'medium',grow=1.05,why='it lands on Marcus'),
 Shot('victor',w('victor','but')-.04,d-.25,'close',grow=1.06,why='the real point'),
 Shot('daniel',d-.25,w('daniel','that')-.12,'wide',why='the third voice settles it'),
 Shot('daniel',w('daniel','that')-.12,w('daniel','and')-.03,'medium',to=(722,250),why='he hands them the schedule on the wall'),
 Shot('daniel',w('daniel','and')-.03,d+8.05,'close',grow=1.05,why='the cost'),
 Shot('marcus',d+8.05,END,'medium',grow=1.05,why='he goes back to the page: the work goes on')]
LINES=[dict(who=x,start=T[x],words=[(T[x]+q['start'],T[x]+q['end'],q['word']) for q in W[x]]) for x in T]
bad=story.check(SHOTS,LINES,END); print('edit:',bad or 'holds',[(s.who,round(s.start,2),round(s.end-s.start,2),s.size) for s in SHOTS])
NAME=dict(marcus='boards',victor='critic',daniel='producer')
SETF=os.environ.get('PITCH_SETTINGS',D+'learned_pitch.json'); SET=json.load(open(SETF)) if os.path.exists(SETF) else {}
def actor(who,**kw):
    st={**{k.split('.')[1]:v for k,v in SET.items() if k.startswith(who+'.')},**kw}; mk={'melt':st['melt']} if 'melt' in st else {}
    q=NAME[who]; z=np.load(D+f'd_{q}.npz'); k=np.load(D+f'kh_{q}.npy'); M=np.load(D+f'm_{q}.npz')
    if who=='daniel': A=Actor(z['im'],z['d'],float(z['f']),np.load(D+'k_producer.npy'),mask=M['body'],front=[big(M['tab']),M['hand']],**mk); return dress(A,st)
    A=Actor(z['im'],z['d'],float(z['f']),k,mask=M['body'],front=tipped(q,M['hand']),behind='level' if q=='critic' else 'soft',close=.10 if q=='critic' else .015,**mk); A.rest('r',NIB[q])
    if who=='victor': A.mouth_size,A.mouth_inset,A.mouth_taper,A.mouth_lean=.66,.86,1.5,.95
    return dress(A,st)
def dress(A,st):
    for a in ('size','inset','taper','lean'):
        if a in st: setattr(A,'mouth_'+a,st[a])
    return A
R='r'; say=lambda who,**k:delivery.act(W[who],T[who],**k)
ACTS=dict(
 marcus=[dict(do='rest',hand='l'),dict(do='draw',at=.2,to=v+.2,hand=R,nib=NIB['boards'],strokes=BOX+MAN[:1],speed=20),dict(do='look',at=0,yaw=-6,pitch=5,tilt=-2),dict(do='eyes',at=0,x=.2,y=.6)]+say('marcus',weight=.9,to=(.1,.35),away=(.2,.6))+
  [dict(do='look',at=v+2.95,yaw=-3,pitch=-8),dict(do='eyes',at=v+2.95,x=.3,y=-.25),dict(do='face',at=v+3.2,to=v+5.2,brow=.8),dict(do='blink',at=v+3.95),dict(do='look',at=v+6.6,yaw=-5,pitch=1),
   dict(do='look',at=d+7.7,yaw=-6,pitch=-3),dict(do='nod',at=d+8.2,times=1,deg=5),dict(do='look',at=d+8.7,yaw=-5,pitch=5),dict(do='eyes',at=d+8.75,x=.2,y=.6),dict(do='blink',at=d+8.7)],
 victor=[dict(do='rest',hand='l'),dict(do='write',at=0,to=m+4.15,hand=R,span=.20,line=1),dict(do='look',at=0,yaw=-4,pitch=3),dict(do='look',at=m+4.35,yaw=5,pitch=-6),dict(do='lean',at=v-.6,to=d,deg=-2)]+say('victor',weight=.65,to=(.15,-.1),away=(-.3,.4)),
 daniel=[dict(do='eyes',at=0,x=0,y=0),dict(do='look',at=0,yaw=1,pitch=0)]+say('daniel',weight=1.0,to=(0,0),away=(-.45,.45))+
  [dict(do='reach',at=d+3.0,to=d+6.4,hand='l',by=(.07,-.15,-.12),fade=.95),dict(do='hold',at=d+3.0,to=d+6.4,hand='l',turn=(0,-5,-9),fade=1.1),dict(do='beat',hand='l',times=[w('daniel','three')+.1,w('daniel','days')+.2]),
   dict(do='look',at=w('daniel','sequence'),yaw=7,pitch=-1),dict(do='eyes',at=w('daniel','sequence')-.05,x=.6,y=-.1),dict(do='look',at=w('daniel','days')+.1,yaw=0,pitch=0),dict(do='eyes',at=w('daniel','days')+.1,x=0,y=0),dict(do='lean',at=d+3.6,to=d+6.6,deg=2.5)])
def travel(who,t):
    """The writing hand stays near where the picture shows it: t is the share of the first plan's distance it may cover."""
    out=[]
    for a in ACTS0[who]:
        a=dict(a)
        if a['do']=='draw': nb=np.array(a['nib'],float); a['strokes']=[[tuple(nb+t*(np.array(q_)-nb)) for q_ in st] for st in a['strokes']]; a['speed']=max(a.get('speed',34)*t,5)
        if a['do']=='write': a['span']=a.get('span',.22)*t; a['size']=a.get('size',.016)*max(t,.6)
        out.append(a)
    return out
ACTS0=dict(ACTS)
for w_ in T:
    if w_+'.travel' in SET: ACTS[w_]=travel(w_,SET[w_+'.travel'])
def play(who):
    A=actor(who); F=perform(A,ACTS[who],n,fps,seed=11,lips=lips.track(lips.said(D+who+'.wav',TXT[who],sure=True),n,fps,start=T[who])); q=NAME[who]
    PG=list(ink(A,F,ACTS[who],fps,R,NIB[q])) if who!='daniel' else [None]*n; P=[(R_,t*A.unit) for R_,t in poses('locked',n,fps,5,1.0,sway=.0016)]; c=A.k[23:91,:2].mean(0); c=(c[0],c[1]+(28 if who!='daniel' else 70))
    def pic(i,s):
        u=(i/fps-s.start)/max(s.end-s.start,1e-6); im=A.draw(F[i][0],A.face(**F[i][1]),*P[i],1.03,**({} if PG[i] is None else dict(page=PG[i])))[0]; im=cv2.warpAffine(im,story.frame(s,u,c),(1280,720),flags=cv2.INTER_LANCZOS4 if s.size!='wide' else cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE); return story.grade(im,i)
    return A,pic
of=lambda who:[s for s in SHOTS if s.who==who]
if __name__=='__main__' and ARG[0]=='test':
    G=[]
    for who in T:
        A,pic=play(who)
        for s in of(who):
            for x in (.12,.55,.9): G.append((s.start+x*(s.end-s.start),cv2.resize(pic(int((s.start+x*(s.end-s.start))*fps),s),(640,360),interpolation=3)))
    G=[g for _,g in sorted(G,key=lambda g:g[0])]; [cv2.imwrite(D+f'ps{j}.jpg',np.vstack([np.hstack(G[i:i+3]) for i in range(j*15,min(j*15+15,len(G)),3)])[:,:,::-1]) for j in (0,1)]
if __name__=='__main__' and ARG[0]=='part':
    os.makedirs(D+'parts',exist_ok=True)
    only=[int(a) for a in ARG[1:] if a.isdigit()]
    for who in [a for a in ARG[1:] if not a.isdigit()]:
        A,pic=play(who); json.dump({h:np.asarray(p[:n]).astype(int).tolist() for h,p in A.pen.items()},open(D+f'parts/pen_{who}.json','w'))
        for s in of(who):
            if only and SHOTS.index(s) not in only: continue
            i0=round(s.start*fps); i1=round(s.end*fps); p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','24','-i','-','-c:v','libx264','-crf','14','-pix_fmt','yuv420p',D+f'parts/{SHOTS.index(s):02d}.mp4'],stdin=subprocess.PIPE)
            for i in range(i0,i1): p.stdin.write(pic(min(i,n-1),s).tobytes())
            p.stdin.close(); p.wait(); print(SHOTS.index(s),who,flush=True)
if __name__=='__main__' and ARG[0]=='join':
    import wave; pcm=lambda f:np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-ac','1','-ar','48000','-f','f32le','-'],capture_output=True).stdout,np.float32)
    pens=[(x,json.load(open(D+f'parts/pen_{x}.json')).get('r',[0]*n)) for x in ('marcus','victor')]; y=story.mix([dict(who=x,start=T[x],pcm=pcm(D+x+'.wav')) for x in T],SHOTS,END,pens=pens)
    h=wave.open(D+'scene.wav','wb'); h.setnchannels(1); h.setsampwidth(2); h.setframerate(48000); h.writeframes((np.clip(y,-1,1)*32000).astype(np.int16).tobytes()); h.close(); open(D+'parts/l.txt','w').write(''.join(f"file '{i:02d}.mp4'\n" for i in range(len(SHOTS))))
    subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-i',D+'parts/l.txt','-i',D+'scene.wav','-c:v','libx264','-crf','17','-preset','slow','-pix_fmt','yuv420p','-af','loudnorm=I=-16:TP=-1.5','-ar','48000','-c:a','aac','-b:a','192k','-movflags','+faststart','-t',str(END),D+ARG[1]],check=True)
