"""Couple test, bodies (Dec 25): one cut-out per hand together with what it holds (SAM ViT-L, Apache-2.0), so a hand can move as its own layer
and carry its glass with it, and the body behind it can be rebuilt. Prompted by the hand's own points from the body tracker.
Writes parts.npz (her_r, her_l, him_hands: uint8 masks) and parts_preview.jpg."""
import os, json, numpy as np, torch, cv2
from transformers import SamModel, SamProcessor
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); P = np.load(os.path.join(H, 'prep.npz')); im = P['im']; MK = np.load(os.path.join(H, 'masks.npz'))
sc = P['sc'] / np.percentile(P['sc'], 95)
big = lambda i: (P['boxes'][i][2] - P['boxes'][i][0]) * (P['boxes'][i][3] - P['boxes'][i][1]); two = sorted(sorted(range(len(P['kp'])), key=big)[-2:], key=lambda i: P['kp'][i][23:91, 0].mean())
K = dict(zip(('him', 'her'), [P['kp'][i] for i in two]))
proc = SamProcessor.from_pretrained('facebook/sam-vit-large'); model = SamModel.from_pretrained('facebook/sam-vit-large').eval()
def sam(box, pos, neg):
    pts = [[list(map(float, p)) for p in pos + neg]]; lab = [[1] * len(pos) + [0] * len(neg)]
    x = proc(im, input_boxes=[[list(map(float, box))]], input_points=[pts], input_labels=[lab], return_tensors='pt')
    with torch.no_grad(): o = model(**x, multimask_output=True)
    m = proc.image_processor.post_process_masks(o.pred_masks, x['original_sizes'], x['reshaped_input_sizes'])[0][0].numpy(); iou = o.iou_scores[0, 0].numpy()
    return m, iou
out, info = {}, {}
def hand(name, k, idx, grow_up, grow_down, neg):
    q = k[idx, :2]; c = q.mean(0); w = max(np.ptp(q[:, 0]), np.ptp(q[:, 1]), 20)
    box = [c[0] - 1.1 * w, c[1] - grow_up * w, c[0] + 1.1 * w, c[1] + grow_down * w]
    m, iou = sam(box, [c] + [q[i] for i in (0, 4, 8, 12, 16, 20)], neg)
    area = m.reshape(3, -1).sum(1); b = int(np.argmax(iou * (area > 200)))                 # SAM's own best guess that is not a speck
    out[name] = m[b].astype(np.uint8); info[name] = dict(iou=iou.round(3).tolist(), area=area.tolist(), picked=b, box=[round(float(v)) for v in box])
fk, mk = K['her'], K['him']
hand('her_r', fk, list(range(112, 133)), 2.2, 3.4, [fk[23:91, :2].mean(0), [640, 640], [727, 505], [722, 530]])     # not the water glass on the table behind her glass's foot         # the hand and its wine glass: bowl above the fingers, stem and foot below
hand('her_l', fk, list(range(91, 112)), 1.0, 1.0, [[640, 640]])
hand('him_hands', mk, list(range(91, 133)), 1.2, 1.2, [mk[23:91, :2].mean(0), [640, 640]])     # his hands are clasped: one cut-out for both
np.savez_compressed(os.path.join(H, 'parts.npz'), **out)
v = im.copy()
for n_, col in (('her_r', (255, 0, 0)), ('her_l', (0, 255, 0)), ('him_hands', (0, 128, 255))):
    m = out[n_].astype(bool); v[m] = (v[m] * .45 + np.array(col) * .55).astype(np.uint8)
cv2.imwrite(os.path.join(H, 'parts', 'parts_preview.jpg'), cv2.cvtColor(v, cv2.COLOR_RGB2BGR)); print(json.dumps(info))
