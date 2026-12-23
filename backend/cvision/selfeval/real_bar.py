"""Run the inspector + Jamee's frame bar on 150 real owner pictures (env M, OW, INS, P2). Sets what real photos score under the bar."""
import os, json, numpy as np, torch
from PIL import Image
torch.set_num_threads(4)
from cvision.c1model.model import C1Model
from cvision.c1model.data import load_shards
from cvision.selfeval.inspector import Inspector
from cvision.selfeval.bench2 import bar_check
M=os.environ["M"]; OW=os.environ["OW"]
m=C1Model.load(M+"/c1-v0.2-owner","cpu"); ins=Inspector.from_dir(os.environ["INS"],model=m)
cal=json.load(open(os.environ["INS"]+"/calibration.json")); med=float(np.median(cal["real_overall"]))
sh=[os.path.join(OW,d,"shard") for d in sorted(os.listdir(OW)) if os.path.isdir(os.path.join(OW,d,"shard"))]
imgs,metas=load_shards(sh); idx=np.random.default_rng(11).permutation(len(imgs))[:150]
rows=[]
for i in idx:
    pic=Image.fromarray(np.asarray(imgs[i])).resize((m.res,m.res),Image.BICUBIC)
    r=ins.inspect(pic,metas[i]["caption"],metas[i]["style"],model=m,words=False,styles=False)
    it={"overall":r["overall"],"areas":{c:v["score"] for c,v in r["categories"].items() if v.get("score") is not None},"face":{}}
    it.update(bar_check(it,med)); rows.append(it)
bl={}
for r in rows:
    for b in r["bar_blocked_by"]: bl[b]=bl.get(b,0)+1
areas={a:float(np.median([r["areas"][a] for r in rows if a in r["areas"]])) for a in ("texture_detail","object_geometry","facial_anatomy_identity","hands_limbs","body_proportions")}
out={"n":len(rows),"bar_pass":float(np.mean([r["bar_pass"] for r in rows])),"score80":float(np.mean([(r["score100"] or 0)>=80 for r in rows])),"blocked":bl,"median_areas":areas}
json.dump(out,open(os.environ["P2"]+"/bench2/bar_real_pictures.json","w"),indent=1); json.dump(rows,open(os.environ["P2"]+"/bench2/bar_real_rows.json","w")); print(json.dumps(out,indent=1))
