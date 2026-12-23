"""Couple test, step 1b on GitHub's CPU machine: one clean cut-out per person (SAM ViT-L, Apache-2.0), prompted by the detector's box and the person's own body points.
The rig's own fallback cut (GrabCut) took a slab of the table with him and only her face, so it is not used. Writes masks.npz."""
import os, json, numpy as np, torch
from transformers import SamModel, SamProcessor
H = os.path.dirname(os.path.abspath(__file__)); P = np.load(os.path.join(H, 'prep.npz')); im = P['im']
sc = P['sc'] / np.percentile(P['sc'], 95); order = sorted(range(len(P['kp'])), key=lambda i: P['kp'][i][23:91, 0].mean())
big = lambda i: (P['boxes'][i][2] - P['boxes'][i][0]) * (P['boxes'][i][3] - P['boxes'][i][1]); two = sorted(sorted(range(len(P['kp'])), key=big)[-2:], key=lambda i: P['kp'][i][23:91, 0].mean())      # the two at the table are the two biggest; people behind her overlap her face
proc = SamProcessor.from_pretrained('facebook/sam-vit-large'); model = SamModel.from_pretrained('facebook/sam-vit-large').eval(); out = {}
for who, i in zip(('him', 'her'), two):
    k, s = P['kp'][i], sc[i]; pos = [k[23:91].mean(0)] + [k[j] for j in (5, 6, 7, 8, 9, 10) if s[j] > .3]
    other = P['kp'][two[1] if who == 'him' else two[0]]; neg = [other[23:91].mean(0), [512, 575] if who == 'him' else [770, 570], [640, 640]]      # the other person, the plate, the table
    pts = [[list(map(float, p)) for p in pos + neg]]; lab = [[1] * len(pos) + [0] * len(neg)]
    x = proc(im, input_boxes=[[list(map(float, P['boxes'][i]))]], input_points=[pts], input_labels=[lab], return_tensors='pt')
    with torch.no_grad(): o = model(**x, multimask_output=True)
    m = proc.image_processor.post_process_masks(o.pred_masks, x['original_sizes'], x['reshaped_input_sizes'])[0][0].numpy(); iou = o.iou_scores[0, 0].numpy(); b = int(iou.argmax())
    out[who] = m[b].astype(np.uint8); print(json.dumps(dict(who=who, iou=iou.round(3).tolist(), picked=b, area=int(m[b].sum()))))
np.savez_compressed(os.path.join(H, 'masks.npz'), **out)
