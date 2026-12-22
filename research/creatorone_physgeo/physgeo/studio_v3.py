"""3D Studio V3 reference-track adapter.

Studio V3 knows the scene exactly (camera path, scene geometry, object placements), so for Studio-made shots the
perception stream needs no estimation at all: it becomes exact supervision (source='reference' in perception.annotate).
The real Studio V3 export format was not found in the project files, the FlixSyncTV repo or past sessions available to
this task, so this reads a documented JSON layout; map the real export onto it in `from_studio_export` once seen.

Expected layout (one shot):
{
  "fps": 24, "width": W, "height": H,
  "camera": [{"K": [[fx,0,cx],[0,fy,cy],[0,0,1]], "world_to_camera": [[r11,r12,r13,tx],[...],[...]]}, ... one per frame],
  "depth_frames": "optional path to .npy (T,H,W) camera-space depth in scene units",
  "instance_frames": "optional path to .npy (T,H,W) int, 0 = background",
  "objects": [{"id": 1, "name": "DRLAGONSCILLA", "track": [[x,y,z], ... per frame], "rigid": true}, ...]
}
Camera paths also give the shot's motion strength (v5b motion conditioning) and the camera-motion physics
supervision: camera moves are removed from object motion before physics scoring (world-frame tracks)."""
import json, os, numpy as np


def from_studio_export(path, rgb=None):
    j = json.load(open(path)); base = os.path.dirname(path)
    K = np.array(j['camera'][0]['K'], float)
    E = np.array([c['world_to_camera'] for c in j['camera']], float)
    clip = {'K': K, 'R': E[:, :, :3], 't': E[:, :, 3], 'fps': j.get('fps', 24)}
    if j.get('depth_frames'): clip['depth'] = np.load(os.path.join(base, j['depth_frames']))
    if j.get('instance_frames'): clip['inst'] = np.load(os.path.join(base, j['instance_frames']))
    if j.get('objects'):
        clip['centres'] = np.stack([np.array(o['track'], float) for o in j['objects']], 1)
        clip['object_names'] = [o.get('name', str(o['id'])) for o in j['objects']]
    if rgb is not None: clip['rgb'] = rgb
    return clip


def to_studio_export(clip, out_dir, fps=12):
    """Write a test-bed clip in the documented layout (used by the round-trip test and as an example file)."""
    os.makedirs(out_dir, exist_ok=True)
    np.save(f'{out_dir}/depth.npy', clip['depth']); np.save(f'{out_dir}/inst.npy', np.clip(clip['inst'], 0, None))
    cams = [{'K': clip['K'].tolist(), 'world_to_camera': np.concatenate([clip['R'][i], clip['t'][i][:, None]], 1).tolist()} for i in range(len(clip['R']))]
    objs = [{'id': k + 1, 'name': f'object_{k + 1}', 'track': clip['centres'][:, k].tolist(), 'rigid': True} for k in range(clip['centres'].shape[1])]
    j = {'fps': fps, 'width': clip['rgb'].shape[2], 'height': clip['rgb'].shape[1], 'camera': cams, 'depth_frames': 'depth.npy',
         'instance_frames': 'inst.npy', 'objects': objs}
    json.dump(j, open(f'{out_dir}/shot.json', 'w'))
    return f'{out_dir}/shot.json'


def camera_motion_strength(clip):
    """Per-frame camera translation + rotation speed (scene units / radians per frame), for motion conditioning."""
    R, t = clip['R'], clip['t']; eye = np.stack([-R[i].T @ t[i] for i in range(len(R))])
    trans = np.linalg.norm(np.diff(eye, axis=0), axis=1)
    rot = np.array([np.arccos(np.clip((np.trace(R[i + 1] @ R[i].T) - 1) / 2, -1, 1)) for i in range(len(R) - 1)])
    return {'translation': trans, 'rotation': rot, 'mean_translation': float(trans.mean()), 'mean_rotation': float(rot.mean())}
