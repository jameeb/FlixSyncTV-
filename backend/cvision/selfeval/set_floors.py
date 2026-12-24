"""Write Jamee's frame-bar floors (25th percentile of real pictures per key area) into an inspector's calibration.json.
  python -m cvision.selfeval.set_floors ROWS_JSON INSPECTOR_DIR"""
import json
import os
import sys

import numpy as np

from .bench2 import FRAME_KEY_AREAS

rows = json.load(open(sys.argv[1]))
fl = {a: float(np.percentile([r["areas"][a] for r in rows if a in r["areas"] and r["areas"][a] > 0], 25))
      for a in FRAME_KEY_AREAS if any(a in r["areas"] and r["areas"][a] > 0 for r in rows)}
p = os.path.join(sys.argv[2], "calibration.json")
cal = json.load(open(p))
cal["frame_floors"] = fl
cal["frame_floors_note"] = "25th percentile of real owner pictures per key area (inspector-2, styles=False)"
json.dump(cal, open(p, "w"))
print(json.dumps(fl, indent=1))
