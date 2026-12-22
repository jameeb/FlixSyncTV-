"""Aggregate a test-bed run: gate check of every arm against the champion stand-in (F0), with the registered gates."""
import sys, os, json, glob, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from physgeo import gates as G, evaluate as EV

R = sys.argv[1]
reg = json.load(open(f'{R}/GATES_REGISTERED.json'))
s = json.dumps(G.GATES, indent=1, sort_keys=True)
import hashlib
assert hashlib.sha256(s.encode()).hexdigest() == reg['sha256'], 'gates changed after registration'
ev = {os.path.basename(p)[5:-5]: json.load(open(p)) for p in glob.glob(f'{R}/eval_*.json')}
tr = {os.path.basename(p)[:-11]: json.load(open(p)) for p in glob.glob(f'{R}/*.train.json')}


def per_clip(e, k):
    d = {}
    for r in e['rows']: d.setdefault(r['clip'], []).append(r[k])
    return np.array([np.nanmean(d[c]) for c in sorted(d)])


champ = 'F0_rgb_continue'
out = {'gates_sha256': reg['sha256'], 'arms': {}}
for name, e in sorted(ev.items()):
    a = e['aggregate']; rec = {'metrics': a}
    if name in tr: rec['train'] = {k: tr[name][k] for k in ('train_sec', 'params_total', 'params_inference', 'rss_gb', 'sha256')}
    if name != champ and champ in ev:
        ci = EV.paired_bootstrap(per_clip(ev[champ], 'traj_err_px'), per_clip(e, 'traj_err_px'))
        rec['traj_vs_champion'] = {'mean_diff': ci[0], 'ci95': [ci[1], ci[2]]}
        g = G.check(a, ev[champ]['aggregate'], ci); rec['gates'] = g; rec['all_pass'] = all(g.values())
        wins = (per_clip(e, 'traj_err_px') < per_clip(ev[champ], 'traj_err_px')).mean(); rec['traj_clip_win_rate'] = float(wins)
    out['arms'][name] = rec
json.dump(out, open(f'{R}/REPORT.json', 'w'), indent=1)
keys = ['traj_err_px', 'accel_err_px', 'vanish_rate', 'area_err', 'psnr', 'flicker', 'motion_ratio']
print('| arm | ' + ' | '.join(keys) + ' | traj diff vs F0 (95% CI) | gates |')
for n, r in out['arms'].items():
    m = r['metrics']; t = r.get('traj_vs_champion')
    gs = '-' if 'gates' not in r else ('ALL PASS' if r['all_pass'] else 'fail: ' + ','.join(k for k, v in r['gates'].items() if not v))
    print(f'| {n} | ' + ' | '.join(f'{m[k]:.3f}' for k in keys) + f" | {'' if not t else f'{t['mean_diff']:+.3f} [{t['ci95'][0]:+.3f},{t['ci95'][1]:+.3f}]'} | {gs} |")
# visual sheet: GT + each arm, first 4 test clips, generated frames 2,5,8,11
from physgeo.train import load
gt = ((load(sys.argv[2] + '/test.npz', ['rgb'])['rgb'][:4] + 1) / 2).permute(0, 1, 3, 4, 2).numpy()
names = ['GT'] + sorted(n for n in ev if os.path.exists(f'{R}/samples_{n}.npy') and n != 'champion_3k')
rows = []
for n in names:
    v = gt if n == 'GT' else np.load(f'{R}/samples_{n}.npy')[:4] / 255.0
    row = np.concatenate([np.concatenate([v[c, f] for f in (1, 4, 7, 11)], 1) for c in range(4)], 1)
    lab8 = np.zeros((32, 220, 3), np.uint8); cv2.putText(lab8, n[:26], (2, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1); lab = lab8 / 255.0
    rows.append(np.concatenate([lab, row], 1))
sheet = np.concatenate(rows, 0); sheet = cv2.resize(sheet, (sheet.shape[1] * 2, sheet.shape[0] * 2), interpolation=cv2.INTER_NEAREST)
cv2.imwrite(f'{R}/visual_sheet.png', (np.clip(sheet, 0, 1)[..., ::-1] * 255).astype(np.uint8))
