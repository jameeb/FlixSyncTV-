"""Score collected self-training samples with every inspector area AND the held-out judges, and measure, within each prompt, how well each own measure agrees with the judges (Spearman). Used to pick which own measures to rank by (selftrain rescore). Env: D=data dir, M=models dir, INS=inspector dir, DET=detector dir."""
import os, json, numpy as np, torch
from PIL import Image
torch.set_num_threads(4)
from cvision.c1model.model import C1Model
from cvision.selfeval.inspector import Inspector
from cvision.selfeval.judges import Judges
from cvision.selfeval.diagnose import spearman
D=os.environ["D"]; data=torch.load(D+"/samples.pt",weights_only=False)
m=C1Model.load(os.environ.get("MODEL", os.environ["M"]+"/c1-v0.2-owner"),"cpu"); ins=Inspector.from_dir(os.environ["INS"],model=m); j=Judges(os.environ["DET"])
rows=[]
for p,meta in enumerate(data["meta"]):
    for k in range(data["scores"].shape[1]):
        img=Image.open(f"{D}/img/{p:03d}_{k}.png")
        r=ins.inspect(img,meta["prompt"],meta["style_used"],model=m,words=False,styles=False)
        jd=j.judge(img,meta["prompt"])
        rows.append({"p":p,"k":k,"cat":meta["category"],"overall":r["overall"],"areas":{c:v["score"] for c,v in r["categories"].items() if v.get("score") is not None},
                     "feats":{f:r["features"][f] for f in ("critic_realism","critic_worst_patch") if f in r["features"]},"recog":jd["recognisability"],"hit":jd["prompt_hit"],"defects":len([d for d in r["defects"] if d["severity"]>=0.5])})
json.dump(rows,open(D+"/area_rows.json","w"))
areas=sorted({a for r in rows for a in r["areas"]})+["defects_neg","critic_realism"]
P=max(r["p"] for r in rows)+1
res={}
for a in areas+["overall"]:
    rr,rh=[],[]
    for p in range(P):
        sub=[r for r in rows if r["p"]==p]
        def val(r):
            if a=="overall": return r["overall"]
            if a=="defects_neg": return -r["defects"]
            if a=="critic_realism": return r["feats"].get("critic_realism")
            return r["areas"].get(a)
        v=[val(r) for r in sub]
        if any(x is None for x in v) or np.std(v)==0: continue
        rec=[r["recog"] for r in sub]
        if np.std(rec)>0: rr.append(spearman(v,rec))
        h=[r["hit"] for r in sub]
        if all(x is not None for x in h) and np.std(h)>0: rh.append(spearman(v,h))
    res[a]={"recog_rho":round(float(np.mean(rr)),3) if rr else None,"n":len(rr),"hit_rho":round(float(np.mean(rh)),3) if rh else None,"n_hit":len(rh)}
json.dump(res,open(D+"/area_agreement.json","w"),indent=1)
for a,v in sorted(res.items(), key=lambda x: -(x[1]["recog_rho"] or -9)): print(a,v)
