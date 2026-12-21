"""Master Cinematography Guide data (single source: FlixSyncTV cinematography_service.py + July MCG supplement)."""
import json, os
_PATH = os.path.join(os.path.dirname(__file__), "mcg_guide.json")
with open(_PATH, encoding="utf-8") as fh:
    GUIDE = json.load(fh)
