"""3D Studio's renderer: Blender's Cycles, on any computer, no graphics card. python render3d.py <shot> <first> <last> <step> <out> [wide] [samples] [hairs]
Writes the tiger alone with its shadow on a clear background, so it can stand in any 3D world."""
import sys,os
if os.environ.get('BPY_DIR'): sys.path.insert(0,os.environ['BPY_DIR'])
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy,numpy as np,time
from mathutils import Vector,Matrix
import tiger,fur,move,acts
from fur import *
SEG=6
def mat(n): M=bpy.data.materials.new(n); M.use_nodes=True; return M,M.node_tree
def ride(shot,t):
    """When the camera travels with the animal, both are drawn standing still and the world is what moves: only the limbs blur."""
    c,X,y,cam=acts.act(shot,t)
    if shot!='coil': cam=dict(cam,at=(cam['at'][0]-X,)+tuple(cam['at'][1:]),to=(cam['to'][0]-X,)+tuple(cam['to'][1:])); X=0.
    return c,X,y,cam
class Tiger:
    def __init__(s,hairs):
        if os.path.exists('tiger_mesh.npz'): d=np.load('tiger_mesh.npz'); s.v,s.f,W=d['v'].astype(float),d['f'],d['W'].astype(float)
        else: s.v,s.f,L=tiger.build(); W=tiger.weights(s.v,L); np.savez('tiger_mesh.npz',v=s.v,f=s.f,W=W)
        v,f=s.v,s.f; s.N=normals(v,f); s.skin=move.Skin(v,W,s.N); C=bpy.context.scene.collection
        me=bpy.data.meshes.new('t'); me.from_pydata(v.tolist(),[],f.tolist()); me.polygons.foreach_set('use_smooth',[True]*len(f)); o=bpy.data.objects.new('t',me); C.objects.link(o); s.me=me; col,_=look(v,s.N); a=me.color_attributes.new('col','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.c_[col*.7,np.ones(len(v))].astype(np.float32).ravel()); me.attributes.new('velocity','FLOAT_VECTOR','POINT')
        M,T=mat('skin'); b=T.nodes['Principled BSDF']; q=T.nodes.new('ShaderNodeAttribute'); q.attribute_name='col'; T.links.new(q.outputs['Color'],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.45; me.materials.append(M)
        i,B,rr=grow_fur(v,f,hairs); P=(v[f[i]]*B[:,:,None]).sum(1); Nr=(s.N[f[i]]*B[:,:,None]).sum(1); Nr/=np.linalg.norm(Nr,axis=1,keepdims=True); c,l=look(P,Nr); k=l>.002; s.i,s.B,s.rr,s.l=i[k],B[k],rr[k],l[k]*(1+.22*rr[k,0]).clip(.4,1.7); s.F0=flow(P[k],Nr[k]); n=len(s.i); s.P0=P[k]
        hc=bpy.data.hair_curves.new('fur'); hc.add_curves([SEG]*n); R=hc.attributes['radius'] if 'radius' in hc.attributes else hc.attributes.new('radius','FLOAT','POINT'); th=(.00042+.00006*np.clip(s.rr[:,4],-1,1))*np.sqrt(np.clip(s.l/.02,.35,1.6))*np.sqrt(420000/hairs); R.data.foreach_set('value',(th[:,None]*np.linspace(1,.12,SEG)[None]).astype(np.float32).ravel()); ca=hc.attributes.new('col','FLOAT_COLOR','CURVE'); ca.data.foreach_set('color',np.c_[np.clip(c[k]*(1+.16*s.rr[:,5:6]),0,1),np.ones(n)].astype(np.float32).ravel()); hc.attributes.new('velocity','FLOAT_VECTOR','POINT')
        M,T=mat('fur'); T.nodes.clear(); out=T.nodes.new('ShaderNodeOutputMaterial'); hb=T.nodes.new('ShaderNodeBsdfHairPrincipled'); hb.model='CHIANG'; hb.parametrization='COLOR'; q=T.nodes.new('ShaderNodeAttribute'); q.attribute_name='col'; T.links.new(q.outputs['Color'],hb.inputs['Color']); hb.inputs['Roughness'].default_value=.40; hb.inputs['Radial Roughness'].default_value=.55; T.links.new(hb.outputs[0],out.inputs[0]); hc.materials.append(M); C.objects.link(bpy.data.objects.new('fur',hc)); s.hc=hc
        wr=np.random.RandomState(3); wh=[]
        for sd in (1,-1):
            for row in range(4):
                for k_ in range(5): p=hg((1.395+.012*k_,0,.905+.0085*row)); d_=A(-.35+.13*k_,sd,.10*(row-1.6)); L_=.13*(1.05-.12*k_)*wr.uniform(.8,1.1); t=np.linspace(0,1,8)[:,None]; wh.append(A(p[0],sd*(.066-.004*k_),p[2])+d_/np.linalg.norm(d_)*L_*t+A(-.02,0,-.030)*t*t*wr.uniform(.6,1.4))
        s.wh=np.array(wh); w=bpy.data.hair_curves.new('wh'); w.add_curves([8]*len(wh)); R=w.attributes['radius'] if 'radius' in w.attributes else w.attributes.new('radius','FLOAT','POINT'); R.data.foreach_set('value',np.tile(np.linspace(.0006,.0001,8),len(wh)).astype(np.float32)); M,T=mat('wh'); T.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.8,.78,.72,1); w.materials.append(M); C.objects.link(bpy.data.objects.new('wh',w)); s.w=w; s.eyes=[s.eye(1),s.eye(-1)]; s.lids=[s.lid(1),s.lid(-1)]
        H=local(v); s.ear=[(ss(1.045,1.075,H[:,2])*(H[:,0]<1.24)*(H[:,1]*q>.035),hg((1.200,.078*q,1.040))) for q in (1,-1)]; s.prev=None
    def eye(s,sd):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,radius=.0208); e=bpy.context.object; bpy.ops.object.shade_smooth(); e.rotation_mode='QUATERNION'; M,T=mat('eye'); b=T.nodes['Principled BSDF']; g=T.nodes.new('ShaderNodeTexCoord'); se=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(g.outputs['Object'],se.inputs[0]); cr=T.nodes.new('ShaderNodeValToRGB'); mr=T.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value=.0055; mr.inputs[2].default_value=.0208; T.links.new(se.outputs['Z'],mr.inputs[0]); T.links.new(mr.outputs[0],cr.inputs[0]); E=cr.color_ramp.elements; E[0].position=0; E[0].color=(.012,.008,.005,1); E[1].position=1; E[1].color=(.002,.002,.002,1)
        for p,k in ((.10,(.02,.010,.003,1)),(.17,(.05,.022,.004,1)),(.50,(.36,.17,.022,1)),(.78,(.42,.24,.04,1)),(.93,(.006,.004,.002,1))): z=E.new(p); z.color=k
        T.links.new(cr.outputs[0],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.05; b.inputs['Coat Weight'].default_value=1; b.inputs['Coat Roughness'].default_value=0; e.data.materials.append(M); return e
    def lid(s,sd):
        a=np.linspace(0,np.pi,24); b=np.linspace(0,np.pi*.44,14); V=[(.0222*np.sin(q)*np.cos(p),.0222*np.cos(q) if 0 else .0222*np.cos(p) if 0 else .0222*np.sin(q)*np.sin(p),.0222*np.cos(q)) for q in b for p in np.linspace(0,2*np.pi,24,endpoint=False)]; F=[(i*24+j,i*24+(j+1)%24,(i+1)*24+(j+1)%24,(i+1)*24+j) for i in range(13) for j in range(24)]; me=bpy.data.meshes.new('lid'); me.from_pydata(V,[],F); me.polygons.foreach_set('use_smooth',[True]*len(F)); M,T=mat('lid'); T.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.16,.075,.03,1); T.nodes['Principled BSDF'].inputs['Roughness'].default_value=.7; me.materials.append(M); o=bpy.data.objects.new('lid',me); o.rotation_mode='QUATERNION'; bpy.context.scene.collection.objects.link(o); return o
    def body(s,c,X,dt):
        c=dict(c); B=move.pose(c); p,N=s.skin(B,c,dt); Rs,o,q=B['skull']; sk=lambda x:(x-o)@Rs.T+q
        for (w,piv),e in zip(s.ear,c['ears']):
            R=Rs@move.Rz(e*.9)@move.Ry(-.25*abs(e))@Rs.T; pv=sk(piv); w=w[:,None]; p=p*(1-w)+w*((p-pv)@R.T+pv); N=N*(1-w)+w*(N@R.T)
        p=p+A(X,0,0); return p,N,B,sk
    def strands(s,p,N,B,t,run):
        f=s.f[s.i]; P=(p[f]*s.B[:,:,None]).sum(1); Nr=(N[f]*s.B[:,:,None]).sum(1); Nr/=np.linalg.norm(Nr,axis=1,keepdims=True); Q=s.Q[f[:,0]]; D=move.rot(Q,s.F0); wv=.10*np.sin(s.P0[:,0]*9+s.P0[:,2]*7-t*(5+9*run))+.06*np.sin(s.P0[:,0]*23-t*(8+13*run)); D=D+A(-.35*run,0,0); D-=Nr*(D*Nr).sum(1,keepdims=True); D/=np.maximum(np.linalg.norm(D,axis=1,keepdims=True),1e-6); sd=np.cross(Nr,D); u=np.linspace(0,1,SEG)[None,:,None]; up=(.50+.10*s.rr[:,1]+wv*.8*(.3+run))[:,None,None]*(1-.18*run)
        return (P[:,None]+s.l[:,None,None]*(Nr[:,None]*(up*(u-.42*u*u))+D[:,None]*(.30*u+.62*u*u)+sd[:,None]*((.10*s.rr[:,2:3])[:,None]*u+(.07*s.rr[:,3:4]+.5*wv[:,None]*.3)[:,None]*u*u))).astype(np.float32)
    def quats(s,B):
        q=np.array([move.quat(B[n][0]) for n in BONES]); W=s.skin.W; dom=q[W.argmax(1)]; Q=(W*np.where(dom@q.T<0,-1.,1.))@q; s.Q=Q/np.linalg.norm(Q,axis=1,keepdims=True)
    def set(s,shot,f):
        dt=1/24; out=[]
        for h in (-14,-13,-12,-11,-10,-9,-8,-7,-6,-5,-4,-3,-2,-1,0) if s.prev!=(shot,f-1) else (0,): c,X,yaw,cam=ride(shot,(f+h)*dt); p,N,B,sk=s.body(c,X,dt)      # loose skin needs a little past
        s.prev=(shot,f); s.quats(B); H=s.strands(p,N,B,f*dt,c['run']); e=.004; keep=[getattr(s.skin,k) for k in ('lag','vel','last','pa')]; keep=[k.copy() if hasattr(k,'copy') else k for k in keep]; c2,X2,_,_=ride(shot,f*dt+e); p2,N2,B2,_=s.body(c2,X2,1e-9 if 0 else e); 
        for k,q in zip(('lag','vel','last','pa'),keep): setattr(s.skin,k,q)
        Q1=s.Q; s.quats(B2); H2=s.strands(p2,N2,B2,f*dt+e,c2['run']); s.Q=Q1; vel=lambda a,b:((b-a)/e).astype(np.float32).ravel()
        s.me.vertices.foreach_set('co',p.astype(np.float32).ravel()); s.me.attributes['velocity'].data.foreach_set('vector',np.clip(vel(p,p2),-25,25)); s.me.update(); s.hc.attributes['position'].data.foreach_set('vector',H.ravel()); s.hc.attributes['velocity'].data.foreach_set('vector',np.clip(vel(H,H2),-25,25)); s.hc.update_tag(); s.w.attributes['position'].data.foreach_set('vector',(sk(s.wh.reshape(-1,3))+A(X,0,0)).astype(np.float32).ravel()); s.w.update_tag()
        Rs=B['skull'][0]
        for sd,e_,l_ in ((1,s.eyes[0],s.lids[0]),(-1,s.eyes[1],s.lids[1])):
            w=sk(EYE*A(1,sd,1))+A(X,0,0); d=Rs@move.Rz(c['look'][0])@move.Ry(-c['look'][1])@A(1,.30*sd,-.02); e_.location=w; e_.rotation_quaternion=Vector(d).to_track_quat('Z','X'); l_.location=w; b=c['blink']; up=Rs@move.Ry(.02+1.22*b)@A(-.12,.10*sd,1); l_.rotation_quaternion=Vector(up).to_track_quat('Z','X')
        return cam,X
def stage(wide,samples):
    S=bpy.context.scene
    def light(e,l,to,s,c): L=bpy.data.lights.new('l','AREA'); L.energy=e; L.size=s; L.color=c; q=bpy.data.objects.new('l',L); q['o']=l; S.collection.objects.link(q); q.rotation_euler=(Vector(to)-Vector(l)).to_track_quat('-Z','Y').to_euler(); return q
    R=[light(520,(-1.6,3.4,3.6),(.5,0,.5),2.6,(.93,1.,.93)),light(150,(2.6,-3.2,3.6),(.6,0,.6),3.2,(.95,1.,.90)),light(26,(.5,-1.2,.10),(.5,0,.6),2.5,(1.,.80,.55))]
    W=bpy.data.worlds.new('w'); S.world=W; W.use_nodes=True; b=W.node_tree.nodes['Background']; b.inputs[0].default_value=(.20,.27,.20,1); b.inputs[1].default_value=.75
    bpy.ops.mesh.primitive_plane_add(size=60); g=bpy.context.object; g.is_shadow_catcher=True; C=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',C); S.collection.objects.link(co); S.camera=co; S.render.engine='CYCLES'; S.cycles.samples=samples; S.cycles.use_adaptive_sampling=True; S.cycles.adaptive_threshold=.03; S.cycles.use_denoising=True; S.cycles.max_bounces=5; S.cycles.transparent_max_bounces=8; S.render.film_transparent=True; S.render.use_motion_blur=True; S.render.motion_blur_shutter=.45; S.render.fps=24; S.render.resolution_x=wide; S.render.resolution_y=wide*9//16; S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.render.image_settings.file_format='PNG'; S.render.image_settings.color_mode='RGBA'; S.render.use_persistent_data=False; return co,R,g
if __name__=='__main__':
    a=sys.argv[1:]; shot,f0,f1,st,out=a[0],int(a[1]),int(a[2]),int(a[3]),a[4]; wide=int(a[5]) if len(a)>5 else 1280; sp=int(a[6]) if len(a)>6 else 32; hairs=int(a[7]) if len(a)>7 else 420000
    bpy.ops.wm.read_factory_settings(use_empty=True); co,L,g=stage(wide,sp); T=Tiger(hairs); import render_presets; render_presets.install(); os.makedirs(out,exist_ok=True)
    for f in range(f0,min(f1,acts.SHOTS[shot]),st):
        q=time.time(); cam,X=T.set(shot,f); co.location=cam['at']; co.data.lens=cam['mm']; co.rotation_euler=(Vector(cam['to'])-Vector(cam['at'])).to_track_quat('-Z','Y').to_euler(); g.location=(X,0,0)
        for l in L: l.location=Vector(l['o'])+Vector((X,0,0))
        if cam.get('focus'): co.data.dof.use_dof=True; co.data.dof.aperture_fstop=2.8; co.data.dof.focus_distance=(Vector(cam['at'])-T.eyes[1].location).length
        else: co.data.dof.use_dof=False
        bpy.context.scene.render.filepath=f'{out}/{shot}_{f:04d}.png'; bpy.ops.render.render(write_still=True); print('frame',shot,f,round(time.time()-q,1),flush=True)
