"""CreatorOne Interactive Graphics Engine: a scene plan (or a model / splat / theater screen) as a live PlayCanvas page.

Engine: PlayCanvas (github.com/playcanvas/engine, MIT), loaded in the browser from jsDelivr, pinned. WebGPU when the
browser has it, otherwise WebGL2 - which also runs without a graphics card (software rendering, e.g. SwiftShader /
llvmpipe), so every machine gets a picture. Physically based materials, soft shadows, Gaussian splats, glTF models with
their animations, and a VR / AR button when the browser offers WebXR.

It previews; it does not replace Blender or MoonRay (they still make the films). Same plan format and same checks as
the Three.js page (threejs.py): x right, y forward, z up."""
import json

VERSION = "2.24.4"
ENGINE = "https://cdn.jsdelivr.net/npm/playcanvas@%s/build/playcanvas.min.mjs" % VERSION

_HEAD = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>html,body{margin:0;height:100%%;background:#111;color:#eee;font:14px system-ui;overflow:hidden}canvas{width:100%%;height:100%%;display:block}
#bar{position:fixed;left:12px;bottom:12px;display:flex;gap:8px;align-items:center}button{background:#222;color:#eee;border:1px solid #555;border-radius:6px;padding:6px 10px}
#dev{opacity:.7}</style></head><body><canvas id="c"></canvas>
<div id="bar"><button id="play">Pause</button><span id="t">0.0 s</span><span id="dev"></span><button id="vr" hidden>VR</button><button id="ar" hidden>AR</button></div>
<script type="module">
import * as pc from '%s';
"""

# shared start: device (WebGPU -> WebGL2), app, XR buttons, z-up helpers
_COMMON = r"""
const canvas=document.getElementById('c');const gpu=new URLSearchParams(location.search).get('webgl')==='1'?['webgl2']:['webgpu','webgl2'];
const device=await pc.createGraphicsDevice(canvas,{deviceTypes:gpu,antialias:true});
const app=new pc.AppBase(canvas);const opt=new pc.AppOptions();opt.graphicsDevice=device;
opt.componentSystems=[pc.RenderComponentSystem,pc.CameraComponentSystem,pc.LightComponentSystem,pc.AnimComponentSystem,pc.GSplatComponentSystem,pc.ScriptComponentSystem];
opt.resourceHandlers=[pc.TextureHandler,pc.ContainerHandler,pc.AnimClipHandler,pc.GSplatHandler];app.init(opt);
app.setCanvasFillMode(pc.FILLMODE_FILL_WINDOW);app.setCanvasResolution(pc.RESOLUTION_AUTO);addEventListener('resize',()=>app.resizeCanvas());
document.getElementById('dev').textContent=device.isWebGPU?'WebGPU':'WebGL2';window.__engine={device:device.isWebGPU?'webgpu':'webgl2',frames:0};
const col=a=>new pc.Color(a[0]/255,a[1]/255,a[2]/255);const V=(x,y,z)=>new pc.Vec3(x,z,-y);   // scene z-up -> PlayCanvas y-up
const mat=(c,opt={})=>{const m=new pc.StandardMaterial();m.diffuse=col(c);m.useMetalness=true;m.metalness=opt.metal??0;m.gloss=opt.gloss??.35;
 if(opt.emit){m.emissive=col(c);m.emissiveIntensity=opt.emit}if(opt.opacity!=null){m.opacity=opt.opacity;m.blendType=opt.add?pc.BLEND_ADDITIVE:pc.BLEND_NORMAL;m.depthWrite=false}m.update();return m};
const ent=(name,parent)=>{const e=new pc.Entity(name);(parent||app.root).addChild(e);return e};
const box=(sz,c,opt,parent)=>{const e=ent('box',parent);e.addComponent('render',{type:'box',material:mat(c,opt),castShadows:true,receiveShadows:true});e.setLocalScale(sz[0],sz[2],sz[1]);return e};
function xrButtons(cam){if(!app.xr)return;for(const [id,type] of [['vr',pc.XRTYPE_VR],['ar',pc.XRTYPE_AR]]){const b=document.getElementById(id);
 const show=()=>{b.hidden=!app.xr.isAvailable(type)};app.xr.on('available:'+type,show);show();b.onclick=()=>cam.camera.startXr(type,pc.XRSPACE_LOCALFLOOR)}}
app.on('update',()=>{window.__engine.frames++});
"""

_PLAN = r"""
const P=__PLAN__;const D=P.seconds||4;
const sky=(P.sky||{}).colour||[150,170,190];app.scene.ambientLight=col(sky).mulScalar(.35*((P.sky||{}).strength??1));
if((P.sky||{}).fog){app.scene.fog.type=pc.FOG_EXP2;app.scene.fog.color=col(sky);app.scene.fog.density=.004*P.sky.fog}
const keyed=[];const lerpKeys=(k,t)=>{if(!k||!k.length)return null;if(t<=k[0][0])return k[0].slice(1);for(let i=1;i<k.length;i++)if(t<=k[i][0]){const a=k[i-1],b=k[i],u=(t-a[0])/Math.max(b[0]-a[0],1e-6),e=u*u*(3-2*u);return a.slice(1).map((v,j)=>v+(b[j+1]-v)*e)}return k[k.length-1].slice(1)};
const gnd=ent('ground');gnd.addComponent('render',{type:'plane',material:mat((P.ground||{}).colour||[70,74,62],{gloss:.1}),receiveShadows:true});gnd.setLocalScale(400,1,400);
let rnd=(P.seed||0)+1;const R=()=>{rnd=(rnd*16807)%2147483647;return rnd/2147483647};const ids={};
for(const L of (P.lights||[{kind:'sun'}])){const l=ent('light');
 if(L.kind==='sun'){const a=(L.angle||[50,0,30]);l.addComponent('light',{type:'directional',color:col(L.colour||[255,244,228]),intensity:(L.strength??3)*.5,castShadows:true,shadowDistance:160,shadowResolution:2048,shadowType:pc.SHADOW_PCF3_32F,shadowBias:.2,normalOffsetBias:.05});
  l.setEulerAngles(a[0]-90+0,a[2],0);if(L.keys)keyed.push(t=>{l.light.intensity=lerpKeys(L.keys.map(k=>[k[0],k[1]]),t)[0]*.5})}
 else{const a=L.at||[0,0,3];l.addComponent('light',{type:'omni',color:col(L.colour||[255,180,110]),range:60,intensity:(L.strength??500)/400});l.setPosition(V(...a));
  const base=(L.strength??500)/400;keyed.push(t=>{let e=L.keys?lerpKeys(L.keys.map(k=>[k[0],k[1]]),t)[0]/400:base;if(L.flicker)e*=1-L.flicker*Math.abs(Math.sin(t*23+Math.sin(t*7)));l.light.intensity=e})}}
function clouds(t,c,fire){const at=t.at||[0,0,0],sz=t.size||[6,6,12],n=fire?90:140,g=ent(fire?'fire':'smoke');g.setPosition(V(...at));const ps=[];
 for(let i=0;i<n;i++){const p=ent('puff',g);p.addComponent('render',{type:'sphere',material:mat(c,{opacity:fire?.45:.25,add:fire,emit:fire?1.5:0}),castShadows:false});
  p.__d={x:(R()-.5)*sz[0]*.6,y:(R()-.5)*sz[1]*.6,z:R()*sz[2],sp:.5+R()};ps.push(p)}
 const st=t.start||0;keyed.push(tt=>{g.enabled=tt>=st;const u=tt-st;for(const p of ps){const d=p.__d;const h=(d.z+u*(t.rise??(fire?3:1.5))*d.sp)%(sz[2]*(1+(t.grow||0)));
  p.setLocalPosition(d.x*(1+h/sz[2]*.6),h,-d.y*(1+h/sz[2]*.6));const k=(fire?1.1:2)*(1+h/sz[2])*Math.max(sz[0],1)/8;p.setLocalScale(k,k,k)}});
 if(fire){const l=ent('firelight');l.addComponent('light',{type:'omni',color:new pc.Color(1,.55,.24),range:40,intensity:2.5});l.setPosition(V(at[0],at[1],at[2]+sz[2]*.4));keyed.push(tt=>{l.light.intensity=tt>=st?2+Math.sin(tt*19)*.6:0})}return g}
for(const t of (P.things||[])){const at=t.at||[0,0,0];let o=null;
 if(t.kind==='block'){const sz=t.size||[1,1,1];o=box(sz,t.colour||[150,150,150],{emit:t.emit,metal:t.metal,gloss:t.gloss});o.setPosition(V(at[0],at[1],at[2]+sz[2]/2));
  if(t.path)keyed.push(tt=>{const p=lerpKeys(t.path,tt);o.setPosition(V(p[0],p[1],p[2]+sz[2]/2))})}
 else if(t.kind==='city'){const cn=t.centre||[0,30,0],rows=t.rows||5,cols=t.cols||7,sp=t.spacing||14,lo=t.low||8,hi=t.high||45;o=ent('city');
  for(let i=0;i<rows;i++)for(let j=0;j<cols;j++){if(R()<.12)continue;const h=lo+(hi-lo)*Math.pow(R(),1.5),w=sp*(.55+R()*.25);const b=box([w,w,h],t.colour||[120,124,130],{emit:(t.windows||0)*.15,gloss:.5},o);b.setPosition(V(cn[0]+(j-(cols-1)/2)*sp,cn[1]+i*sp,h/2))}}
 else if(t.kind==='tower'){const n=3,w=t.width||6,fh=t.floor_h||3,fl=t.floors||8,pc_=w/n;o=ent('tower');const pieces=[];
  for(let f=0;f<fl;f++)for(let i=0;i<n;i++)for(let j=0;j<n;j++){const b=box([pc_*.98,pc_*.98,fh*.98],t.colour||[150,140,128],{},o);const p0=V(at[0]+(i-1)*pc_,at[1]+(j-1)*pc_,at[2]+fh*(f+.5));b.setPosition(p0);pieces.push([b,p0,f])}
  if(t.falls_at!=null){const push=t.push||[0,-1,0],k=(t.strength||6)*.4;keyed.push(tt=>{const u=Math.max(0,tt-t.falls_at);for(const [b,p0,f] of pieces){const fall=Math.min(p0.y-fh/2,4.9*u*u),out=f/fl*k*u;
   b.setPosition(p0.x+push[0]*out,Math.max(fh*.49,p0.y-fall),p0.z-push[1]*out);b.setEulerAngles(0,0,u?Math.min(69,u*46*(f/fl)):0)}})}}
 else if(t.kind==='smoke')o=clouds(t,t.colour||[70,68,66],false);
 else if(t.kind==='fire')o=clouds(t,[255,140,60],true);
 else if(t.kind==='debris'){o=ent('debris');const bits=[];for(let i=0;i<(t.count||120);i++){const s=t.size||.4;const b=box([s,s,s],t.colour||[110,104,96],{},o);const d=new pc.Vec3(R()-.5,R()*.8+.2,R()-.5).normalize().mulScalar((t.speed||12)*(.4+R()*.6));bits.push([b,d])}
  const a0=V(...at);keyed.push(tt=>{const u=tt-(t.start||1);o.enabled=u>=0&&u<(t.life||3);for(const [b,d] of bits){b.setPosition(a0.x+d.x*u,Math.max(.2,a0.y+d.y*u-4.9*u*u),a0.z+d.z*u);b.setEulerAngles(u*290,u*170,0)}})}
 else if(t.kind==='model'||t.kind==='creature'){const h=t.height||1.8;o=box([h*.5,h*1.1,h],[90,140,150],{emit:.35});o.setPosition(V(at[0],at[1],at[2]+h/2));
  if(t.path)keyed.push(tt=>{const p=lerpKeys(t.path,tt);o.setPosition(V(p[0],p[1],p[2]+h/2))})}
 if(o)ids[t.id||t.kind]=o}
const C=P.camera||{path:[[0,0,-10,2]]};const cam=ent('camera');cam.addComponent('camera',{clearColor:col(sky),farClip:3000,nearClip:.1});xrButtons(cam);
const fovOf=mm=>2*Math.atan(12/mm)*180/Math.PI;
function placeCam(t){const p=lerpKeys(C.path,t);const q=V(...p);if(C.shake){q.x+=Math.sin(t*31)*C.shake;q.y+=Math.sin(t*27+1)*C.shake}cam.setPosition(q);
 cam.camera.fov=fovOf(C.lens_keys?lerpKeys(C.lens_keys,t)[0]:(C.lens||35));let tg;
 if(typeof C.look==='string'&&ids[C.look]){const ms=ids[C.look].findComponents('render');tg=ids[C.look].getPosition().clone();if(ms.length){const a=new pc.BoundingBox();a.copy(ms[0].meshInstances[0].aabb);for(const r of ms)for(const mi of r.meshInstances)a.add(mi.aabb);tg=a.center.clone()}}
 else if(Array.isArray(C.look))tg=V(...C.look);else tg=V(p[0],p[1]+10,p[2]);cam.lookAt(tg)}
const titles=(P.titles||[]).map(x=>{const d=document.createElement('div');d.textContent=x.text;d.style.cssText='position:fixed;left:0;right:0;top:42%;text-align:center;font:700 '+(42*(x.size||1))+'px system-ui;letter-spacing:.08em;opacity:0;transition:opacity .4s';document.body.appendChild(d);return [d,x]});
let t0=performance.now(),paused=false,tp=0;document.getElementById('play').onclick=e=>{paused=!paused;e.target.textContent=paused?'Play':'Pause';if(!paused)t0=performance.now()-tp*1000};
app.on('update',()=>{if(!paused)tp=((performance.now()-t0)/1000)%D;for(const f of keyed)f(tp);placeCam(tp);for(const [d,x] of titles)d.style.opacity=(tp>=x.at_time&&tp<=x.at_time+(x.hold||2))?1:0;document.getElementById('t').textContent=tp.toFixed(1)+' s'});
app.start();
"""

# one asset (a glTF model with its animations, or a Gaussian splat), orbit camera, PBR lighting
_ASSET = r"""
const KIND=__KIND__,URL_=__URL__;app.scene.ambientLight=new pc.Color(.35,.37,.4);
const sun=ent('sun');sun.addComponent('light',{type:'directional',intensity:2.2,castShadows:true,shadowDistance:40,shadowType:pc.SHADOW_PCF3_32F,shadowBias:.2,normalOffsetBias:.05});sun.setEulerAngles(45,30,0);
const fill=ent('fill');fill.addComponent('light',{type:'directional',intensity:.6,color:new pc.Color(.7,.8,1)});fill.setEulerAngles(30,210,0);
const gnd=ent('ground');gnd.addComponent('render',{type:'plane',material:mat([60,64,58],{gloss:.15}),receiveShadows:true});gnd.setLocalScale(60,1,60);
const cam=ent('camera');cam.addComponent('camera',{clearColor:new pc.Color(.07,.07,.08),farClip:500,nearClip:.02});xrButtons(cam);
let yaw=30,pitch=-15,dist=4,ctr=new pc.Vec3(0,.8,0),drag=null;
canvas.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY]});addEventListener('pointerup',()=>{drag=null});
addEventListener('pointermove',e=>{if(!drag)return;yaw-=(e.clientX-drag[0])*.3;pitch=Math.max(-85,Math.min(10,pitch-(e.clientY-drag[1])*.3));drag=[e.clientX,e.clientY]});
canvas.addEventListener('wheel',e=>{dist=Math.max(.3,dist*(1+Math.sign(e.deltaY)*.1));e.preventDefault()},{passive:false});
const place=()=>{const r=pc.math.DEG_TO_RAD;cam.setPosition(ctr.x+dist*Math.cos(pitch*r)*Math.sin(yaw*r),ctr.y-dist*Math.sin(pitch*r),ctr.z+dist*Math.cos(pitch*r)*Math.cos(yaw*r));cam.lookAt(ctr)};
let paused=false;document.getElementById('play').onclick=e=>{paused=!paused;e.target.textContent=paused?'Play':'Pause';app.timeScale=paused?0:1};
const a=new pc.Asset('asset',KIND==='splat'?'gsplat':'container',{url:URL_,filename:KIND==='splat'?'scene.ply':'model.glb'});app.assets.add(a);
a.ready(()=>{let e;if(KIND==='splat'){e=ent('splat');e.addComponent('gsplat',{asset:a});e.setEulerAngles(180,0,0)}
 else{e=a.resource.instantiateRenderEntity({castShadows:true,receiveShadows:true});app.root.addChild(e);
  if(a.resource.animations&&a.resource.animations.length){e.addComponent('anim',{activate:true});e.anim.assignAnimation('move',a.resource.animations[0].resource)}}
 const rs=e.findComponents('render');if(rs.length){const b=new pc.BoundingBox();b.copy(rs[0].meshInstances[0].aabb);for(const r of rs)for(const mi of r.meshInstances)b.add(mi.aabb);
  ctr=b.center.clone();dist=Math.max(1,b.halfExtents.length()*3.2);e.translate(0,-(b.center.y-b.halfExtents.y),0);ctr.y-=b.center.y-b.halfExtents.y}
 window.__engine.loaded=true});
a.on('error',m=>{window.__engine.error=String(m);document.getElementById('t').textContent='could not load: '+m});app.assets.load(a);
app.on('update',dt=>{place();document.getElementById('t').textContent=KIND==='splat'?'splat':'model'});app.start();
"""


# CineVerse: the film on a big screen in a dark theater, with seats; look around, or step in with VR
_THEATER = r"""
const URL_=__URL__,START=__START__;app.scene.ambientLight=new pc.Color(.05,.05,.06);
const v=document.createElement('video');v.crossOrigin='anonymous';v.src=URL_;v.loop=false;v.muted=true;v.playsInline=true;v.currentTime=START;
const tex=new pc.Texture(device,{format:pc.PIXELFORMAT_RGBA8,mipmaps:false,minFilter:pc.FILTER_LINEAR,magFilter:pc.FILTER_LINEAR,addressU:pc.ADDRESS_CLAMP_TO_EDGE,addressV:pc.ADDRESS_CLAMP_TO_EDGE});
v.addEventListener('canplaythrough',()=>{tex.setSource(v);v.play().catch(()=>{});window.__engine.loaded=true},{once:true});v.load();
const sm=new pc.StandardMaterial();sm.emissiveMap=tex;sm.emissive=new pc.Color(1,1,1);sm.diffuse=new pc.Color(0,0,0);sm.useLighting=false;sm.update();
const scr=ent('screen');scr.addComponent('render',{type:'plane',material:sm});scr.setLocalScale(12.6,1,5.4);scr.setEulerAngles(90,0,0);scr.setPosition(0,3.6,-8);
const glow=ent('screenlight');glow.addComponent('light',{type:'spot',range:30,intensity:1.2,innerConeAngle:40,outerConeAngle:70,color:new pc.Color(.8,.85,1),castShadows:true,shadowBias:.2,normalOffsetBias:.05});glow.setPosition(0,3.6,-7.6);glow.setEulerAngles(-90,0,0);
const room=mat([18,18,22],{gloss:.1}),seatM=mat([110,22,30],{gloss:.3});
const floor=ent('floor');floor.addComponent('render',{type:'plane',material:room,receiveShadows:true});floor.setLocalScale(24,1,30);
for(const [x,z,w,d] of [[-12,0,.2,30],[12,0,.2,30],[0,-10,24,.2]]){const wl=box([w,d,9],[22,22,28],{gloss:.1});wl.setPosition(x,4.5,z-2)}
for(let r=0;r<6;r++)for(let c=-5;c<=5;c++){const s=box([.7,.7,.5],[110,22,30],{gloss:.3});s.setPosition(c*.95,.25+r*.35,r*1.3+1);const b=box([.7,.12,.9],[90,18,26],{gloss:.3});b.setPosition(c*.95,.65+r*.35,r*1.3+1.4)}
const cam=ent('camera');cam.addComponent('camera',{clearColor:new pc.Color(0,0,0),farClip:200,nearClip:.05,fov:55});cam.setPosition(0,2.3,5.3);cam.lookAt(0,3.4,-8);xrButtons(cam);
let yaw=0,pitch=-5,drag=null;canvas.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY];v.muted=false;v.play().catch(()=>{})});addEventListener('pointerup',()=>{drag=null});
addEventListener('pointermove',e=>{if(!drag)return;yaw-=(e.clientX-drag[0])*.2;pitch=Math.max(-40,Math.min(30,pitch-(e.clientY-drag[1])*.2));drag=[e.clientX,e.clientY]});
document.getElementById('play').onclick=e=>{if(v.paused){v.play();e.target.textContent='Pause'}else{v.pause();e.target.textContent='Play'}};
app.on('update',()=>{if(v.readyState>=2)tex.upload();if(!app.xr||!app.xr.active)cam.setEulerAngles(pitch,yaw,0);document.getElementById('t').textContent=v.currentTime.toFixed(1)+' s'});app.start();
"""


def _page(title, body):
    return (_HEAD % (str(title).replace("<", ""), ENGINE)) + _COMMON + body + "\n</script></body></html>"


def _js(v):
    return json.dumps(v).replace("</", "<\\/")


def to_html(plan, title="3D Studio scene"):
    """the plan as a live PlayCanvas page (same plan format as the Three.js page)"""
    return _page(title, _PLAN.replace("__PLAN__", _js(plan)))


def theater_html(url, start=0.0, title="CineVerse 3D theater"):
    """the film (url: an address the browser may play) on a theater screen, from `start` seconds; VR when offered"""
    if not isinstance(url, str) or url.lower().startswith(("javascript:", "data:text")): raise ValueError("bad url")
    return _page(title, _THEATER.replace("__URL__", _js(url)).replace("__START__", _js(max(0.0, float(start)))))


def asset_html(url, kind="model", title="3D preview"):
    """a glTF/GLB model (with its animations) or a Gaussian splat (.ply) from the asset library, with an orbit camera.
    url: an address the browser may fetch (the studio passes a blob: URL made from the signed-in download)."""
    if kind not in ("model", "splat"): raise ValueError("kind is model or splat")
    if not isinstance(url, str) or url.lower().startswith(("javascript:", "data:text")): raise ValueError("bad url")
    return _page(title, _ASSET.replace("__KIND__", _js(kind)).replace("__URL__", _js(url)))
