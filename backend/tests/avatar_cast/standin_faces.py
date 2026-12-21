"""Stand-in test faces: expression-sheet crops from Jamee's own KTRU cast sheets (his original characters).
The 220 avatars have no images yet, so identity tests borrow these faces. Boxes are (centre x, centre y, half size)
measured on the sheets scaled to 800 px wide."""
import os
from PIL import Image

KTRU = os.environ.get('KTRU_CAST_DIR', '/mnt/project-files/creatorone-video-model/identity_protection/references/ktru_cast')
FACES = {
    'MAYA_REYES': ('CHR-04_MAYA_REYES.jpg', [(515, 62), (595, 62), (675, 62), (755, 62), (555, 160), (635, 160), (715, 160)], 32),
    'HELENA_CRUZ': ('CHR-05_HELENA_CRUZ.jpg', [(47, 362), (125, 362), (203, 362), (282, 362), (358, 362)], 30),
    'RAJ_MEHTA': ('CHR-06_RAJ_MEHTA.jpg', [(52, 58), (122, 58), (192, 58), (262, 58), (332, 58)], 28),
    'LIAN_ZHOU': ('CHR-08_LIAN_ZHOU.jpg', [(62, 383), (160, 383), (262, 383), (362, 383), (462, 383)], 33),
    'ARDEN_ROWE': ('CHR-03_ARDEN_ROWE.jpg', [(43, 78), (122, 78), (43, 168), (122, 168), (43, 250), (122, 250), (43, 330)], 33),
    'SARA_ROWE': ('CHR-11_SARA_ROWE.jpg', [(62, 60), (172, 60), (282, 60), (392, 60), (502, 60)], 40),
}


def available():
    return all(os.path.isfile(os.path.join(KTRU, f)) for f, _, _ in FACES.values())


def crops(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    res = {}
    for name, (f, centres, half) in FACES.items():
        im = Image.open(os.path.join(KTRU, f)).convert('RGB')
        s = im.width / 800.0
        paths = []
        for k, (cx, cy) in enumerate(centres):
            box = (int((cx - half) * s), int((cy - half) * s), int((cx + half) * s), int((cy + half) * s))
            p = os.path.join(out_dir, '%s_%d.png' % (name, k))
            im.crop(box).save(p)
            paths.append(p)
        res[name] = paths
    return res


def voices():
    m = {'ELIAS_ROWE': 'VOX-02_ELIAS_ROWE.mp3', 'ARDEN_ROWE': 'VOX-03_ARDEN_ROWE.mp3', 'MAYA_REYES': 'VOX-04_MAYA_REYES.mp3',
         'HELENA_CRUZ': 'VOX-05_HELENA_CRUZ.mp3', 'RAJ_MEHTA': 'VOX-06_RAJ_MEHTA.mp3', 'AYUMI_TANAKA': 'VOX-07_AYUMI_TANAKA.mp3',
         'LIAN_ZHOU': 'VOX-08_LIAN_ZHOU.mp3', 'HIROSHI_KAIDO': 'VOX-10_HIROSHI_KAIDO.mp3', 'JAX_REAVES': 'VOX-19_JAX_REAVES.mp3'}
    return {k: os.path.join(KTRU, v) for k, v in m.items() if os.path.isfile(os.path.join(KTRU, v))}
