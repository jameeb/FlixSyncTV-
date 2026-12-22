"""Depth for one picture. MoGe (MIT) runs locally on CPU; any other source of a depth map can be passed in instead."""
import os
import numpy as np


def _camera_matrix(fx, fy, cx, cy):
    import torch
    fx, fy = torch.as_tensor(fx), torch.as_tensor(fy)
    K = torch.zeros(*fx.shape, 3, 3, dtype=fx.dtype)
    K[..., 0, 0], K[..., 1, 1], K[..., 0, 2], K[..., 1, 2], K[..., 2, 2] = fx, fy, cx, cy, 1
    return K


def _provide_helper():
    """MoGe imports a helper package but, called the way we call it, uses one formula from it. That formula is written
    here so the package is not needed. If the real package is installed it is used instead."""
    import importlib.util, sys, types
    if 'utils3d' in sys.modules or importlib.util.find_spec('utils3d') or importlib.util.find_spec('utils3d_moge'):
        return
    m = types.ModuleType('utils3d'); m.pt = types.SimpleNamespace(intrinsics_from_focal_center=_camera_matrix)
    sys.modules['utils3d'] = m


def estimate(rgb, level=9):
    """-> depth (H,W) float32 with 0 where the picture has no surface (sky), and focal length in picture widths."""
    import sys, torch
    src, ckpt = os.environ.get('CREATORONE_MOGE_SRC'), os.environ.get('CREATORONE_MOGE_WEIGHTS')
    if not (src and ckpt):
        raise RuntimeError('Set CREATORONE_MOGE_SRC and CREATORONE_MOGE_WEIGHTS, or pass a depth map.')
    if src not in sys.path:
        sys.path.append(src)
    _provide_helper()
    from moge.model.v1 import MoGeModel
    global _MODEL
    if '_MODEL' not in globals():
        _MODEL = MoGeModel.from_pretrained(ckpt).eval()
    with torch.no_grad():
        o = _MODEL.infer(torch.from_numpy(rgb.copy()).permute(2, 0, 1).float() / 255, resolution_level=level, force_projection=False)
    d, m = o['depth'].numpy().astype(np.float32), o['mask'].numpy()
    d[~m | ~np.isfinite(d)] = 0
    return d, float(o['intrinsics'][0, 0])
