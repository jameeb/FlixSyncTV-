"""Physics and geometry for CreatorOne (adapted from MMPhysVideo, arXiv 2604.02817). CPU only, nothing downloaded.

  perception   CPU annotators: subject masks, 3D point maps, 3D tracks, and the perceptual video (paper encoding)
  taxonomy     17 physics primitives + gravity, Jamee's 8 categories, 1-5 scores from measured tracks or captions, IRBL sampler
  model        dual-stream RGB + perception with zero-init two-way links; single-stream student + relation distillation
  studio_v3    3D Studio V3 reference tracks -> exact perception (no estimation)
  judge        VISTA's physics judge (subjects that vanish mid-picture, teleport, or change size in one step)
  scene/dataset/train/evaluate/gates/report/rescore   the CPU test bed and its locked gates
Experimental: nothing here changes v5a, its 57 gates, C4 or any video model's weights."""
__version__ = "0.2.0-vista"
