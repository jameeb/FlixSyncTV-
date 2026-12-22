"""Locked promotion gates for the physics/geometry branch. Registered (written with a sha256) BEFORE any arm trains;
never edited afterwards. A candidate is compared with the champion stand-in (RGB-only continuation with the same
number of steps) on the same 96 held-out clips x 3 sampling seeds."""
import json, hashlib, sys

GATES = {
    'version': 1,
    'champion': 'F0_rgb_continue (same fine-tune steps); compute-matched control F0x2 reported alongside',
    'eval': {'clips': 96, 'sampling_seeds': [0, 1, 2], 'ddim_steps': 20, 'cond_frames': 2, 'frames': 12},
    'physics_required': {
        'traj_err_px': 'candidate mean <= champion mean * 0.95 AND paired 95% CI of (cand - champ) entirely < 0',
        'accel_err_px': 'candidate mean <= champion mean * 1.02',
    },
    'no_regression_required': {
        'psnr': 'candidate >= champion - 0.10 dB',
        'flicker': 'candidate <= champion + 0.002 (absolute, background temporal diff above ground truth)',
        'motion_ratio': 'candidate within [0.8, 1.2] AND |cand - 1| <= |champ - 1| + 0.05',
        'vanish_rate': 'candidate <= champion + 0.01 (identity persistence)',
        'area_err': 'candidate <= champion * 1.05 (3D size / depth consistency)',
    },
    'inference_overhead': 'promoted production form must be single-stream: params and step time within 1% of the champion',
    'rule': 'every required gate must pass; no averaging across gates; failures reported per gate',
}


def check(c, ch, ci_traj):
    r = {}
    r['traj_err_px'] = c['traj_err_px'] <= ch['traj_err_px'] * 0.95 and ci_traj[2] < 0
    r['accel_err_px'] = c['accel_err_px'] <= ch['accel_err_px'] * 1.02
    r['psnr'] = c['psnr'] >= ch['psnr'] - 0.10
    r['flicker'] = c['flicker'] <= ch['flicker'] + 0.002
    r['motion_ratio'] = 0.8 <= c['motion_ratio'] <= 1.2 and abs(c['motion_ratio'] - 1) <= abs(ch['motion_ratio'] - 1) + 0.05
    r['vanish_rate'] = c['vanish_rate'] <= ch['vanish_rate'] + 0.01
    r['area_err'] = c['area_err'] <= ch['area_err'] * 1.05
    return r


if __name__ == '__main__':
    s = json.dumps(GATES, indent=1, sort_keys=True)
    json.dump({'gates': GATES, 'sha256': hashlib.sha256(s.encode()).hexdigest()}, open(sys.argv[1], 'w'), indent=1)
    print(hashlib.sha256(s.encode()).hexdigest())
