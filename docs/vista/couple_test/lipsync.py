"""Couple test, AI render step 1: real lip sync. MuseTalk 1.5 (MIT code, weights usable for any purpose) redraws the lower half of the
speaker's face from the take's own voice track, one line at a time. The face boxes come from the plan's own face points, so no face
detector is needed. Frames outside a line, and the listener, are left as rendered.
python lipsync.py take.mp4 out.mp4 [seconds]   (MUSETALK=path to a MuseTalk checkout with its models/ folder; REF=pre|same)"""
import os, sys, json, math, subprocess, tempfile
import cv2, numpy as np, torch
MT = os.environ.get('MUSETALK', 'MuseTalk'); sys.path.insert(0, MT); os.chdir(MT)
from transformers import WhisperModel
from musetalk.utils.utils import load_all_model
from musetalk.utils.audio_processor import AudioProcessor
from musetalk.utils.face_parsing import FaceParsing
from musetalk.utils.blending import get_image
V, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); UPTO = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
FPS = 24; REF = os.environ.get('REF', 'pre'); MATCH = os.environ.get('MATCH', '1') == '1'; MARGIN = 10; torch.set_num_threads(os.cpu_count())
PL = np.load(V[:-4] + '.plan.npz'); LINES = json.load(open(V[:-4] + '.lines.json'))
vae, unet, pe = load_all_model(unet_model_path='models/musetalkV15/unet.pth', vae_type='sd-vae', unet_config='models/musetalkV15/musetalk.json', device=torch.device('cpu'))
ap = AudioProcessor(feature_extractor_path='models/whisper'); whisper = WhisperModel.from_pretrained('models/whisper').eval(); fp = FaceParsing(left_cheek_width=90, right_cheek_width=90)
cap = cv2.VideoCapture(V); frames = []
while True:
    ok, f = cap.read()
    if not ok: break
    frames.append(f)
N = len(frames); H_, W_ = frames[0].shape[:2]


def box(who, i):
    """MuseTalk's own crop rule, on the plan's 68 face points: from the nose bridge as far up as the chin is down, side to side over the face."""
    q = PL[who + '_face'][min(i, N - 1)]; half = q[29]; d = q[:, 1].max() - half[1]
    x1, y1, x2, y2 = int(q[:, 0].min()), int(max(half[1] - d, 0)), int(q[:, 0].max()), int(min(q[:, 1].max() + MARGIN, H_))
    return max(x1, 0), y1, min(x2, W_), y2


def match(gen, ref):
    """Colourist's match: the redrawn face keeps the rendered face's own colour and contrast (Lab mean and spread), so the cheeks do not change colour."""
    a = cv2.cvtColor(gen, cv2.COLOR_BGR2LAB).astype(np.float32); r = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB).astype(np.float32)
    a = (a - a.reshape(-1, 3).mean(0)) / (a.reshape(-1, 3).std(0) + 1e-6) * r.reshape(-1, 3).std(0) + r.reshape(-1, 3).mean(0)
    return cv2.cvtColor(np.clip(a, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def crop(i, b):
    x1, y1, x2, y2 = b; return cv2.resize(frames[i][y1:y2, x1:x2], (256, 256), interpolation=cv2.INTER_LANCZOS4)


with torch.no_grad(), tempfile.TemporaryDirectory() as tmp:
    for li, l in enumerate(LINES):
        if l['start'] >= UPTO: break
        who = l['who']; i0 = int(round(l['start'] * FPS)); wav = os.path.join(tmp, f'{li}.wav')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', str(i0 / FPS), '-t', str(l['seconds'] + .2), '-i', V, '-vn', '-ac', '1', '-ar', '16000', wav], check=True)
        feats, ln = ap.get_audio_feature(wav); ch = ap.get_whisper_chunk(feats, 'cpu', torch.float32, whisper, ln, fps=FPS, audio_padding_length_left=2, audio_padding_length_right=2)
        n = min(len(ch), N - i0); r0 = max(i0 - 6, 0)          # the reference: the same face a quarter second before the line, mouth shut
        if REF == 'open':                                      # the reference: the frame of this line where the drawn mouth is open widest
            mo = np.nan_to_num(PL[who + '_mouth'][i0:i0 + int(l['seconds'] * FPS)]); r0 = i0 + int(np.argmax(mo)) if len(mo) else r0
        ref = vae.encode_latents(vae.preprocess_img(crop(r0, box(who, r0)), half_mask=False)) if REF in ('pre', 'open') else None
        for a in range(0, n, 8):
            idx = list(range(i0 + a, i0 + min(a + 8, n))); bs = [box(who, i) for i in idx]; lat = []
            for i, b in zip(idx, bs):
                c = crop(i, b); m = vae.encode_latents(vae.preprocess_img(c, half_mask=True))
                lat.append(torch.cat([m, ref if ref is not None else vae.encode_latents(vae.preprocess_img(c, half_mask=False))], 1))
            out = vae.decode_latents(unet.model(torch.cat(lat), torch.tensor([0]), encoder_hidden_states=pe(ch[a:a + len(idx)])).sample)
            for i, b, o in zip(idx, bs, out):
                x1, y1, x2, y2 = b; g = cv2.resize(o.astype(np.uint8), (x2 - x1, y2 - y1))
                if MATCH: g = match(g, frames[i][y1:y2, x1:x2])
                frames[i] = get_image(frames[i], g, [x1, y1, x2, y2], mode='jaw', fp=fp)
        print('line', li, who, n, 'frames', flush=True)
    end = min(N, int(UPTO * FPS)); silent = os.path.join(tmp, 'v.mp4')
    ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W_}x{H_}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)
    for f in frames[:end]: ff.stdin.write(f.tobytes())
    ff.stdin.close(); ff.wait()
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', silent, '-i', V, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', OUT], check=True)
print('done', OUT)
