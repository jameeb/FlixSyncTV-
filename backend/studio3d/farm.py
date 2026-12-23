"""One of many computers drawing the same film: python farm.py <which> <how many>. RENDER says what to draw."""
import json,os,subprocess,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); k,n=int(sys.argv[1]),int(sys.argv[2]); import acts
R=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'RENDER')))
F=[(s,f) for s in R['shots'] for f in range(0,acts.SHOTS[s],R.get('step',1))]; a,b=len(F)*k//n,len(F)*(k+1)//n; mine=F[a:b]                 # neighbours stay together, so loose skin and shading carry on
for s in dict.fromkeys(x for x,_ in mine):
    f=[y for x,y in mine if x==s]; subprocess.run([sys.executable,os.path.join(os.path.dirname(os.path.abspath(__file__)),'render3d.py'),s,str(f[0]),str(f[-1]+1),str(R.get('step',1)),'out',str(R['wide']),str(R['samples']),str(R['hairs'])],check=True)
