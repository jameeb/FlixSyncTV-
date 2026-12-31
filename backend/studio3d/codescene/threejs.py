"""A scene plan as a Three.js web page: the scene plays in any browser at once, before (or instead of) a Blender film.

Idea taken from img2threejs (img2threejs/img2threejs, Apache-2.0): the scene as procedural Three.js code that a
page runs, checked by plain geometry before anything is drawn. No img2threejs code is copied.

What the page shows: sky, ground, sun and lamps (with their animated strength), boxes, the city, towers (the falling
ones topple over), smoke and fire as soft particle clouds, debris thrown out, the camera moving along its path and
following its target, and titles. People's own models and rigged creatures appear as a labelled stand-in of the
right size (their files are not put into a web page). Plain scene axes: x right, y forward, z up."""
import json

THREE = "https://cdn.jsdelivr.net/npm/three@0.149.0/build/three.min.js"


def problems(plan):
    """geometry checks that need no drawing: things that sit inside each other or under the ground"""
    out = []; boxes = []
    for t in plan.get("things", []):
        k = t.get("kind"); at = t.get("at", [0, 0, 0])
        if k in ("block", "tower"):
            if k == "block": sx, sy, sz = t.get("size", [1, 1, 1])
            else: sx = sy = t.get("width", 6.0); sz = t.get("floors", 8) * t.get("floor_h", 3.0)
            boxes.append((t.get("id", k), at[0] - sx / 2, at[0] + sx / 2, at[1] - sy / 2, at[1] + sy / 2, at[2], at[2] + sz))
            if at[2] < -1e-6: out.append({"what": "under_ground", "id": t.get("id", k)})
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            ov = [min(a[2 * k + 2], b[2 * k + 2]) - max(a[2 * k + 1], b[2 * k + 1]) for k in range(3)]
            if all(o > .05 for o in ov): out.append({"what": "inside_each_other", "id": a[0], "other": b[0]})
    for p in (plan.get("camera") or {}).get("path", []):
        if len(p) == 4 and p[3] < .05: out.append({"what": "camera_under_ground", "t": p[0]}); break
    return out


def to_html(plan, title="3D Studio scene"):
    data = json.dumps(plan).replace("</", "<\\/")
    return """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>html,body{margin:0;height:100%%;background:#111;color:#eee;font:14px system-ui}#bar{position:fixed;left:12px;bottom:12px;display:flex;gap:8px;align-items:center}
button{background:#222;color:#eee;border:1px solid #555;border-radius:6px;padding:6px 10px}#t{min-width:60px}</style></head><body>
<div id="bar"><button id="play">Pause</button><span id="t">0.0 s</span></div>
<script src="%s"></script><script>
const P=%s;const T=THREE;const D=P.seconds||4;const W=innerWidth,H=innerHeight;
const r=new T.WebGLRenderer({antialias:true});r.setSize(W,H);r.setPixelRatio(Math.min(devicePixelRatio,2));r.shadowMap.enabled=true;document.body.appendChild(r.domElement);
const s=new T.Scene();const c3=a=>new T.Color(a[0]/255,a[1]/255,a[2]/255);const V=(x,y,z)=>new T.Vector3(x,z,-y);   // scene z-up -> three y-up
const sky=(P.sky||{}).colour||[150,170,190];s.background=c3(sky);if((P.sky||{}).fog)s.fog=new T.FogExp2(c3(sky),.004*(P.sky.fog));
s.add(new T.HemisphereLight(c3(sky),0x222222,.6*((P.sky||{}).strength??1)));
const g=new T.Mesh(new T.PlaneGeometry(400,400),new T.MeshStandardMaterial({color:c3((P.ground||{}).colour||[70,74,62]),roughness:.95}));g.rotation.x=-Math.PI/2;g.receiveShadow=true;s.add(g);
const keyed=[];const lerpKeys=(k,t)=>{if(!k||!k.length)return null;if(t<=k[0][0])return k[0].slice(1);for(let i=1;i<k.length;i++)if(t<=k[i][0]){const a=k[i-1],b=k[i],u=(t-a[0])/Math.max(b[0]-a[0],1e-6),e=u*u*(3-2*u);return a.slice(1).map((v,j)=>v+(b[j+1]-v)*e)}return k[k.length-1].slice(1)};
const ids={};let rnd=(P.seed||0)+1;const R=()=>{rnd=(rnd*16807)%%2147483647;return rnd/2147483647};
for(const L of (P.lights||[{kind:'sun'}])){
 if(L.kind==='sun'){const l=new T.DirectionalLight(c3(L.colour||[255,244,228]),(L.strength??3)*.6);const a=(L.angle||[50,0,30]).map(x=>x*Math.PI/180);
  l.position.copy(V(Math.sin(a[0])*Math.sin(a[2])*-80,Math.sin(a[0])*Math.cos(a[2])*80,Math.cos(a[0])*80));l.castShadow=true;l.shadow.camera.left=l.shadow.camera.bottom=-80;l.shadow.camera.right=l.shadow.camera.top=80;s.add(l);
  if(L.keys)keyed.push(t=>{l.intensity=lerpKeys(L.keys.map(k=>[k[0],k[1]]),t)[0]*.6})}
 else{const l=new T.PointLight(c3(L.colour||[255,180,110]),1,0,2);const a=L.at||[0,0,3];l.position.copy(V(...a));s.add(l);const base=(L.strength??500)/400;
  keyed.push(t=>{let e=L.keys?lerpKeys(L.keys.map(k=>[k[0],k[1]]),t)[0]/400:base;if(L.flicker)e*=1-L.flicker*Math.abs(Math.sin(t*23+Math.sin(t*7)));l.intensity=e})}}
const box=(sz,col,emit)=>new T.Mesh(new T.BoxGeometry(sz[0],sz[2],sz[1]),new T.MeshStandardMaterial({color:c3(col),roughness:.8,emissive:emit?c3(col):0x000000,emissiveIntensity:emit||0}));
function clouds(t,col,fire){const n=fire?90:140,m=new T.SpriteMaterial({color:c3(col),transparent:true,opacity:fire?.5:.32,depthWrite:false,blending:fire?T.AdditiveBlending:T.NormalBlending});const grp=new T.Group();const sz=t.size||[8,8,10],at=t.at||[0,0,0];
 const ps=[];for(let i=0;i<n;i++){const p=new T.Sprite(m.clone());p.userData={x:(R()-.5)*sz[0]*.6,y:(R()-.5)*sz[1]*.6,z:R()*sz[2],sp:.5+R(),k:R()*6};grp.add(p);ps.push(p)}
 grp.position.copy(V(...at));s.add(grp);const st=t.start||0;keyed.push(tt=>{const on=tt>=st;grp.visible=on;const u=tt-st;for(const p of ps){const d=p.userData;const h=(d.z+u*(t.rise??(fire?3:1.5))*d.sp)%%(sz[2]*(1+(t.grow||0)));
  p.position.set(d.x*(1+h/sz[2]*.6),h,-d.y*(1+h/sz[2]*.6));const k=(fire?2.2:4)*(1+h/sz[2])*Math.max(sz[0],1)/8;p.scale.set(k,k,1);p.material.opacity=(fire?.55:.3)*(1-h/(sz[2]*1.4))}});
 if(fire){const l=new T.PointLight(0xff8a3c,2.5,0,2);l.position.copy(V(at[0],at[1],at[2]+sz[2]*.4));s.add(l);keyed.push(tt=>{l.intensity=tt>=st?2+Math.sin(tt*19)*.6:0})}return grp}
for(const t of (P.things||[])){const at=t.at||[0,0,0];let o=null;
 if(t.kind==='block'){const sz=t.size||[1,1,1];o=box(sz,t.colour||[150,150,150],t.emit);o.position.copy(V(at[0],at[1],at[2]+sz[2]/2));o.castShadow=true;s.add(o);
  if(t.path)keyed.push(tt=>{const p=lerpKeys(t.path,tt);o.position.copy(V(p[0],p[1],p[2]+sz[2]/2))})}
 else if(t.kind==='city'){const cn=t.centre||[0,30,0],rows=t.rows||5,cols=t.cols||7,sp=t.spacing||14,lo=t.low||8,hi=t.high||45;
  for(let i=0;i<rows;i++)for(let j=0;j<cols;j++){if(R()<.12)continue;const h=lo+(hi-lo)*Math.pow(R(),1.5),w=sp*(.55+R()*.25);const b=box([w,w,h],t.colour||[120,124,130],(t.windows||0)*.15);
   b.position.copy(V(cn[0]+(j-(cols-1)/2)*sp,cn[1]+i*sp,h/2));b.castShadow=true;s.add(b)}}
 else if(t.kind==='tower'){const n=3,w=t.width||6,fh=t.floor_h||3,fl=t.floors||8,pc=w/n;const grp=new T.Group();const pieces=[];
  for(let f=0;f<fl;f++)for(let i=0;i<n;i++)for(let j=0;j<n;j++){const b=box([pc*.98,pc*.98,fh*.98],t.colour||[150,140,128]);const p0=V(at[0]+(i-1)*pc,at[1]+(j-1)*pc,at[2]+fh*(f+.5));b.position.copy(p0);b.castShadow=true;grp.add(b);pieces.push([b,p0.clone(),f])}
  s.add(grp);if(t.falls_at!=null){const push=t.push||[0,-1,0],k=(t.strength||6)*.4;keyed.push(tt=>{const u=Math.max(0,tt-t.falls_at);for(const [b,p0,f] of pieces){const hgt=p0.y;const fall=Math.min(hgt-fh/2,4.9*u*u);
   const out=f/fl*k*u;b.position.set(p0.x+push[0]*out,Math.max(fh*.49,hgt-fall),p0.z-push[1]*out);b.rotation.z=u?Math.min(1.2,u*.8*(f/fl)):0}})}o=grp}
 else if(t.kind==='smoke')o=clouds(t,t.colour||[70,68,66],false);
 else if(t.kind==='fire')o=clouds(t,[255,140,60],true);
 else if(t.kind==='debris'){const grp=new T.Group(),bits=[];for(let i=0;i<(t.count||120);i++){const b=box([t.size||.4,t.size||.4,t.size||.4],t.colour||[110,104,96]);const d=new T.Vector3(R()-.5,R()*.8+.2,R()-.5).normalize().multiplyScalar((t.speed||12)*(.5+R()*.5));grp.add(b);bits.push([b,d])}
  const a0=V(...at);s.add(grp);keyed.push(tt=>{const u=tt-(t.start||1);grp.visible=u>=0&&u<(t.life||3);for(const [b,d] of bits){b.position.set(a0.x+d.x*u,Math.max(.2,a0.y+d.y*u-4.9*u*u),a0.z+d.z*u);b.rotation.set(u*5,u*3,0)}});o=grp}
 else if(t.kind==='model'||t.kind==='creature'){const h=t.height||1.8;o=box([h*.5,h*1.1,h],[90,140,150],.35);o.position.copy(V(at[0],at[1],at[2]+h/2));o.castShadow=true;s.add(o);
  if(t.path)keyed.push(tt=>{const p=lerpKeys(t.path,tt);o.position.copy(V(p[0],p[1],p[2]+h/2))})}
 if(o)ids[t.id||t.kind]=o}
const cam=new T.PerspectiveCamera(30,W/H,.1,3000);const C=P.camera||{path:[[0,0,-10,2]]};const fovOf=mm=>2*Math.atan(12/mm)*180/Math.PI;
const tgt=new T.Vector3();function placeCam(t){const p=lerpKeys(C.path,t);cam.position.copy(V(...p));if(C.shake){cam.position.x+=Math.sin(t*31)*C.shake;cam.position.y+=Math.sin(t*27+1)*C.shake}
 const mm=C.lens_keys?lerpKeys(C.lens_keys,t)[0]:(C.lens||35);cam.fov=fovOf(mm);cam.updateProjectionMatrix();
 if(typeof C.look==='string'&&ids[C.look]){const bb=new T.Box3().setFromObject(ids[C.look]);bb.getCenter(tgt)}else if(Array.isArray(C.look))tgt.copy(V(...C.look));else tgt.copy(V(p[0],p[1]+10,p[2]));cam.lookAt(tgt)}
const titles=(P.titles||[]).map(x=>{const d=document.createElement('div');d.textContent=x.text;d.style.cssText='position:fixed;left:0;right:0;top:42%%;text-align:center;font:700 '+(42*(x.size||1))+'px system-ui;letter-spacing:.08em;color:#f0ece4;text-shadow:0 2px 12px #000;opacity:0;transition:opacity .3s';document.body.appendChild(d);return [d,x]});
let t0=performance.now(),paused=false,tp=0;document.getElementById('play').onclick=e=>{paused=!paused;e.target.textContent=paused?'Play':'Pause';if(!paused)t0=performance.now()-tp*1000};
addEventListener('resize',()=>{r.setSize(innerWidth,innerHeight);cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix()});
(function loop(){requestAnimationFrame(loop);if(!paused)tp=((performance.now()-t0)/1000)%%D;for(const f of keyed)f(tp);placeCam(tp);for(const [d,x] of titles)d.style.opacity=(tp>=x.at_time&&tp<=x.at_time+(x.hold||2))?1:0;
 document.getElementById('t').textContent=tp.toFixed(1)+' s';r.render(s,cam)})();
</script></body></html>""" % (title.replace("<", ""), THREE, data)
