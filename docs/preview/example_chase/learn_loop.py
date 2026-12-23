import sys,os,json,subprocess,shutil,time; sys.path.insert(0,'/home/claude/agnes_work/backend'); os.environ['TALL']='720'
import judge; from vista import creatures as Cr,watch,dashboard; from vista.memory import ProductionMemory; from vista.experience import Experience
OUT='/mnt/user-data/outputs/chase_10/'; os.makedirs(OUT,exist_ok=True); E=Experience(ProductionMemory('vista_chase')); P='drakehorse_chase'; log=open('loop.log','a')
GAIT={'short low step':{'t.lift':30,'t.as_drawn':.25,'t.X':46,'close':200},'short low step, level back':{'t.lift':30,'t.as_drawn':.4,'t.X':46,'close':200,'t.bob':2,'t.pitch':.03},
 'softer foot':{'d.lift':68,'d.peel':.5,'d.as_drawn':.2},'softer foot, looser hip':{'d.lift':60,'d.peel':.4,'d.as_drawn':.4,'d.amp':.85}}
PLAN={8:('feet_grip:tiger','tiger.gait',['short low step','short low step, level back']),9:('moves_smoothly:drakehorse','drakehorse.gait',['softer foot','softer foot, looser hip']),10:None}
EYE=[('soil',1,'the dirt they throw is real soil now, not flat chips')]
env=lambda st:dict(os.environ,CHASE=json.dumps(st),OMP_NUM_THREADS='1')
def make(n,st):
    pre=f't{n}_'; e=dict(env(st),OUT=pre); a=subprocess.Popen('python3 film.py go 0; python3 film.py go 2',shell=True,env=e); b=subprocess.Popen('python3 film.py go 4; python3 film.py go 1; python3 film.py go 3',shell=True,env=e); a.wait(); b.wait(); subprocess.run(['python3','sound.py'],env=e,check=True)
    open('l2.txt','w').write(''.join(f'file {pre}s{k}.mp4\n' for k in range(5))); f=f'{OUT}chase_video_{n:02d}.mp4'; subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-i','l2.txt','-i',pre+'snd.wav','-c:v','copy','-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart',f],check=True)
    for k in range(5): os.remove(f'{pre}s{k}.mp4')
    return f,pre+'snd.wav'
def score(f,w,st):
    r=json.loads(subprocess.run(['python3','judge.py',f,w],env=env(st),capture_output=True,text=True).stdout.strip().split('\n')[2]) ; m=judge.body(st,range(5)); m.update({k:v for k,v in r.items() if k[0]!='_'}); return m
def record(n,m,st): E.record(P,'chase',dict(by_shot=[],measures=m,not_measured=watch.BLIND['story'],findings=watch.findings(m)),take=n,scene='forest chase',settings=st,models=dict(rig='creature rig',video_model='none'),refs=['tiger and drakehorse picture'],intended=['a tiger hunts a drakehorse; it nearly gets it; the drakehorse breaks away'])
c=json.load(open('card7.json')); st=c['settings']; m=c['m']; hist=[m]
for n in range(8,11):
    m=hist[-1]; tried=[]
    if PLAN[n]:
        k,knob,opts=PLAN[n]; old='as it was'
        def test(v,split): return judge.body({**st,**GAIT.get(v,{})},((0,2,4),(1,3))[split!='tune'])
        t=E.learn(P,k,knob,old,opts,test); tried=[dict(measure=k,setting=knob,old=old,new=t['new'],kept=t['kept'],why=t['why'],slipped=t['slipped'],tune=t['tune'],held=t['held'])]; what=dict(aim=k,setting=knob,value=t['new'],kept=t['kept'])
        if not t['kept']: print('dropped',t,flush=True); break
        st={**st,**GAIT[t['new']]}
    else: q=('swipe',1.,'the tiger swipes at its hips and the drakehorse ducks'); st={**st,q[0]:q[1]}; what=dict(aim='by eye',setting=q[0],value=q[1],say=q[2])
    if n==10: os.environ['TALL']='1080'
    f,w=make(n,st); m2=score(f,w,st); record(n,m2,st); hist.append(m2); d={k:(m[k],m2[k],watch.MARK[k.split(':')[0]]) for k in m2}
    json.dump(dict(n=n,change=what,tried=tried,better={k:v for k,v in d.items() if v[1]-v[0]>=.02},worse={k:v for k,v in d.items() if v[1]-v[0]<=-.02},below={k:v for k,v in d.items() if v[1]<v[2]},settings=st,m=m2),open(f'card{n}.json','w'),indent=1); print(n,what,flush=True)
