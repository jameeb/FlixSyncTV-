"""Real recorded human motion for 3D Studio's people.

The motion comes from the CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu: "free for use in research and commercial projects worldwide";
the database was created with funding from NSF EIA-0196217), in Bruce Hahne's BVH conversion, where every file starts with a T-pose.
The reader, the fit to our people and the joining of clips are written here.

read(path)            -> Clip: joint names, parents, offsets, per-frame local rotations and root position (BVH units, y up, facing +z)
fit(person, clip)     -> frames for person.Person: Anny 'local-ref' rotations per bone and the root (metres, z up, facing -y)
Both skeletons keep their joints' rest axes lined up with the world, so a rotation found on one carries to the other once the rest poses are matched:
each body part is turned from its own rest direction onto the T-pose direction of the recorded part, and from there follows the recorded turn exactly.
"""
import numpy as np

C = np.array([[1., 0, 0], [0, 0, -1], [0, 1, 0]])                                   # BVH (x left, y up, z forward) -> Anny (x left, z up, -y forward)

# Anny bone -> the recorded joint it follows, and the joint its far end points at
MAP = {'root': ('Hips', None),
       'upperleg01.L': ('LeftUpLeg', 'LeftLeg'), 'lowerleg01.L': ('LeftLeg', 'LeftFoot'), 'foot.L': ('LeftFoot', 'LeftToeBase'),
       'upperleg01.R': ('RightUpLeg', 'RightLeg'), 'lowerleg01.R': ('RightLeg', 'RightFoot'), 'foot.R': ('RightFoot', 'RightToeBase'),
       'spine05': ('LowerBack', 'Spine'), 'spine03': ('Spine', 'Spine1'), 'spine01': ('Spine1', 'Neck1'),
       'neck01': ('Neck', 'Neck1'), 'neck03': ('Neck1', 'Head'), 'head': ('Head', None),
       'clavicle.L': ('LeftShoulder', 'LeftArm'), 'upperarm01.L': ('LeftArm', 'LeftForeArm'), 'lowerarm01.L': ('LeftForeArm', 'LeftHand'),
       'clavicle.R': ('RightShoulder', 'RightArm'), 'upperarm01.R': ('RightArm', 'RightForeArm'), 'lowerarm01.R': ('RightForeArm', 'RightHand')}
NEXT = {'upperleg01.L': 'lowerleg01.L', 'lowerleg01.L': 'foot.L', 'upperleg01.R': 'lowerleg01.R', 'lowerleg01.R': 'foot.R',
        'spine05': 'spine03', 'spine03': 'spine01', 'spine01': 'neck01', 'neck01': 'neck03', 'neck03': 'head',
        'clavicle.L': 'upperarm01.L', 'upperarm01.L': 'lowerarm01.L', 'clavicle.R': 'upperarm01.R', 'upperarm01.R': 'lowerarm01.R'}


def _rot(axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    if axis == 'X': return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == 'Y': return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class Clip:
    def __init__(s, names, parents, offsets, channels=None, data=None, dt=1 / 120, R=None, root=None):
        s.names, s.parents, s.offsets, s.dt = list(names), list(parents), np.array(offsets, float), dt
        s.ix = {n: i for i, n in enumerate(s.names)}; J = len(s.names)
        if R is None:
            n = len(data); s.R = np.tile(np.eye(3), (n, J, 1, 1)); s.root = np.zeros((n, 3)); c0 = 0
            for j, ch in enumerate(channels):                                          # local rotations, in the order the file gives them
                vals = data[:, c0:c0 + len(ch)]; c0 += len(ch)
                for k, name in enumerate(ch):
                    if name.endswith('position'): s.root[:, 'XYZ'.index(name[0])] = vals[:, k]
                rot = [(name[0], k) for k, name in enumerate(ch) if name.endswith('rotation')]
                for f in range(n):
                    M = np.eye(3)
                    for ax, k in rot: M = M @ _rot(ax, vals[f, k])
                    s.R[f, j] = M
        else: s.R, s.root = np.asarray(R, float), np.asarray(root, float); n = len(s.R)
        s.n = n; s.G = np.zeros_like(s.R); s.P = np.zeros((n, J, 3))                             # world rotations and joint positions
        for j in range(J):
            p = parents[j]
            if p < 0: s.G[:, j] = s.R[:, j]; s.P[:, j] = s.root + s.offsets[j]
            else: s.G[:, j] = s.G[:, p] @ s.R[:, j]; s.P[:, j] = s.P[:, p] + np.einsum('fij,j->fi', s.G[:, p], s.offsets[j])

    @property
    def seconds(s): return s.n * s.dt

    def save(s, path, every=5):
        """Compact copy: every 5th frame of a 120 fps file is 24 fps (the T-pose frame 0 is kept first)."""
        from scipy.spatial.transform import Rotation as Rt
        k = [0] + list(range(1, s.n, every)); q = Rt.from_matrix(s.R[k].reshape(-1, 3, 3)).as_quat().reshape(len(k), -1, 4)
        np.savez_compressed(path, names=np.array(s.names), parents=np.array(s.parents), offsets=s.offsets.astype(np.float32), q=q.astype(np.float32), root=s.root[k].astype(np.float32), dt=np.float32(s.dt * every))


def load(path):
    from scipy.spatial.transform import Rotation as Rt
    z = np.load(path); q = z['q']; R = Rt.from_quat(q.reshape(-1, 4)).as_matrix().reshape(q.shape[0], q.shape[1], 3, 3)
    return Clip(z['names'], z['parents'], z['offsets'], R=R, root=z['root'], dt=float(z['dt']))


def read(path):
    T = open(path).read().split(); i = 0; names, parents, offsets, channels, stack = [], [], [], [], []
    while T[i] != 'MOTION':
        w = T[i]
        if w in ('ROOT', 'JOINT'):
            names.append(T[i + 1]); parents.append(stack[-1] if stack else -1); i += 2
        elif w == 'End':
            names.append(names[stack[-1]] + '_end'); parents.append(stack[-1]); i += 2; channels_pending = True
        elif w == '{': stack.append(len(names) - 1); i += 1; offsets.append(None) if False else None
        elif w == '}': stack.pop(); i += 1
        elif w == 'OFFSET':
            while len(offsets) < len(names): offsets.append(None)
            offsets[len(names) - 1] = [float(x) for x in T[i + 1:i + 4]]; i += 4
        elif w == 'CHANNELS':
            k = int(T[i + 1]); while_len = len(names)
            while len(channels) < while_len: channels.append([])
            channels[while_len - 1] = T[i + 2:i + 2 + k]; i += 2 + k
        else: i += 1
    while len(channels) < len(names): channels.append([])
    nf = int(T[i + 2]); dt = float(T[i + 5]); data = np.array(T[i + 6:i + 6 + nf * sum(len(c) for c in channels)], float).reshape(nf, -1)
    return Clip(names, parents, offsets, channels, data, dt)


def _align(a, b):
    """The smallest rotation turning direction a onto direction b."""
    if np.linalg.norm(a) < 1e-9 or np.linalg.norm(b) < 1e-9: return np.eye(3)
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        if c > 0: return np.eye(3)
        u = np.cross(a, [1., 0, 0] if abs(a[0]) < .9 else [0, 1., 0]); u /= np.linalg.norm(u); return 2 * np.outer(u, u) - np.eye(3)   # half a turn about any axis square to a
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)


def fit(person, clip, start=1, stop=None, step=1):
    """The recorded motion on this person. -> list of dicts: rot (Anny local rotations, 3x3), root (4x4: where the body's root is, metres), t (s).
    Frame 0 of the file is its T-pose; the motion starts at frame 1. Distances are scaled by the ratio of leg lengths."""
    L, B0 = person.L, person.rest_bones; par = list(person.m.bone_parents.numpy()) if hasattr(person.m.bone_parents, 'numpy') else list(person.m.bone_parents)
    ix = clip.ix; P0 = clip.P[0]; G0 = clip.G[0]
    head = lambda b: B0[L.index(b), :3, 3]
    A = {}                                                                             # rest (A-pose) -> recorded T-pose, per Anny bone
    for b, (j, k) in MAP.items():
        if k is None or b not in L or j not in ix or k not in ix: A[b] = np.eye(3); continue
        tip = head(NEXT[b]) if b in NEXT else (head(b) + (B0[L.index(b), :3, :3] @ np.array([0, 1., 0])))
        A[b] = _align(tip - head(b), C @ (P0[ix[k]] - P0[ix[j]]))
    leg_c = np.linalg.norm(P0[ix['LeftUpLeg']] - P0[ix['LeftLeg']]) + np.linalg.norm(P0[ix['LeftLeg']] - P0[ix['LeftFoot']])
    leg_a = np.linalg.norm(head('upperleg01.L') - head('lowerleg01.L')) + np.linalg.norm(head('lowerleg01.L') - head('foot.L'))
    k_ = leg_a / leg_c; hip0 = C @ P0[ix['Hips']]
    order = list(range(len(L))); out = []
    for f in range(start, stop or clip.n, step):
        D = {}                                                                         # each bone's world turn away from its own rest
        for i in order:                                                                # Anny lists parents before children
            b = L[i]
            if b in MAP and MAP[b][0] in ix: D[b] = C @ (clip.G[f, ix[MAP[b][0]]] @ G0[ix[MAP[b][0]]].T) @ C.T @ A[b]
            else: D[b] = D[L[par[i]]] if par[i] >= 0 else np.eye(3)
        rot = {}
        for i in order:
            b = L[i]
            if par[i] < 0: continue
            R = D[L[par[i]]].T @ D[b]
            if not np.allclose(R, np.eye(3), atol=1e-6): rot[b] = R
        M = np.eye(4); M[:3, :3] = D['root']; M[:3, 3] = (C @ clip.root[f] - hip0 * np.array([1, 1, 0])) * k_
        M[2, 3] = (C @ clip.root[f])[2] * k_                                            # height of the hips as recorded, scaled to this body
        out.append(dict(rot={b: r for b, r in rot.items() if b != 'root'}, root=M, t=(f - start) * clip.dt))
    return out
