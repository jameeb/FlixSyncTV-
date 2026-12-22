# CreatorOne Video Model: post-C4 building blocks (Dec 21 2026)

Nothing here trains, loads weights, or touches C4, P2, v5a/v3/v6 files. Use only after C4 passes
full validation and after the Studio V3 14-scene test.

| Folder | From | What it is | Tested (CPU, 4 cores) |
|---|---|---|---|
| t3_attention/ | zhangzjn/T3-Video @09454d4 (Apache-2.0) | T3 factorized "close + remote" attention for native 4K, rewritten in plain torch, any grid | 21/21; output matches T3's original tensor layout; 12.3x faster than full attention at 12,288 tokens |
| ultravideo_loader/ | xzc-zju/UltraVideo @1095d65 (dataset licence: non-commercial research only) | Metadata reader, 10-caption mapping, ffmpeg CPU decode (scale or native 4K crop), static-clip filter, provenance per clip | 13/13 on generated 4K clips; 16 frames 4K->256x448 in 0.40 s |

## Licence warning (UltraVideo)
license-april-lab.txt allows non-commercial research only and names "product integration or service
improvement" as prohibited commercial use. CreatorOne/FlixSyncTV is commercial. Training the production
model on UltraVideo needs a written licence grant from the dataset owner (APRIL Lab). The loader records
the licence on every clip (REPORT_ONLY by default, STRICT refuses commercial use without a grant).

## Not provided upstream
- T3-Video training code is not released (README TODO). Only inference + the attention change exist.
- T3-Video and UltraWan weights are Wan2.1/Wan2.2 fine-tunes (GPU, multi-GPU scripts). Not used: CreatorOne
  trains its own model; the attention technique is what carries over.
- UltraVideo ships no loader; the exact released column names are not in the paper. The loader finds columns
  by name and accepts a column_map override; check it against the real metadata file once downloaded.

## Run the tests
python test_t3_attention.py        (needs torch, einops)
python test_ultravideo_loader.py   (needs numpy, ffmpeg)
